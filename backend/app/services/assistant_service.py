"""
辅导员 AI 随身信息处理引擎：
- 本地智能学生匹配（精准姓名、学号、名字后两字、“小明/阿明”式昵称，支持重名消歧候选）
- 可选本地隐私脱敏与还原（发给云端前自动替换姓名/学号/手机号，拿到结构化动作后在本地还原）
- 支持图文多模态双轨路由（纯文本走主模型；带照片时若配了独立视觉模型，先看图转写再脱敏整理）
- 严格白名单动作（仅允许新建谈心记录、新建待办、更新/新增学生档案，严禁 AI 自动删除）
- 所有写入均由用户点击确认卡片后才真正落库
"""
import json
import re
import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from app.database import _ensure_ai_tables, clear_tombstone, db_session
from app.routers.talks import _calc_next_date, _get_risk_days, _sync_student_risk, get_talk_reminders
from app.services.ai_client import (
    chat_completion,
    extract_json_block,
    get_ai_config,
    get_vision_config,
    vision_chat_completion,
)
from app.services.file_parser import (
    TARGET_SCHEMAS,
    build_masked_table_prompt,
    execute_bulk_import,
    infer_table_mapping,
    parse_uploaded_file,
)

ALLOWED_ACTION_TYPES = {"create_talk", "create_reminder", "upsert_student", "bulk_import"}
VALID_RISK_LEVELS = {"normal", "watch", "key", "high"}
VALID_METHODS = {"面谈", "宿舍走访", "电话", "微信", "家长沟通"}
WEEKDAY_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

PHONE_RE = re.compile(r"(?<!\d)(1[3-9]\d{9})(?!\d)")
IDCARD_RE = re.compile(r"(?<!\d)(\d{17}[\dXx])(?!\d)")
NICKNAME_RE = re.compile(r"[小阿老]([\u4e00-\u9fa5])")


def _load_all_students(conn) -> List[Dict[str, Any]]:
    return [
        dict(r)
        for r in conn.execute(
            "SELECT id, student_no, name, gender, grade, major, class_name, dorm, phone, parent_name, parent_phone, risk_level, special_tags, notes "
            "FROM students ORDER BY class_name, student_no"
        ).fetchall()
    ]


def match_students_in_text(text: str, students: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """多层级模糊匹配文本中提到的学生（精准全名 / 学号 / 名字后两字 / '小明'类称呼）。"""
    if not text or not students:
        return []
    scored: List[Tuple[int, Dict[str, Any]]] = []
    nick_chars = set(NICKNAME_RE.findall(text))

    for s in students:
        name = str(s.get("name") or "").strip()
        sno = str(s.get("student_no") or "").strip()
        score = 0
        if sno and len(sno) >= 4 and sno in text:
            score = max(score, 100)
        if name and name in text:
            score = max(score, 95)
        elif len(name) >= 3 and name[1:] in text:
            score = max(score, 80)
        elif len(name) >= 2 and nick_chars:
            # “小明” 匹配 名字中包含“明”的学生（优先匹配单字名或末字/次字）
            given = name[1:]
            for ch in nick_chars:
                if ch in given:
                    score = max(score, 65 if given == ch else 55)
        if score > 0:
            scored.append((score, s))

    scored.sort(key=lambda x: (-x[0], x[1].get("student_no", "")))
    # 若有精准全名/学号命中，依然保留前 8 个候选以防同句提到多个学生
    return [item[1] for item in scored[:8]]


class PrivacyMasker:
    """在发往大模型前将真实学生姓名、学号、手机号替换为本地临时占位符，响应后在本地精准还原。"""

    def __init__(self, enabled: bool, matched_students: List[Dict[str, Any]]):
        self.enabled = enabled
        self.alias_to_student: Dict[str, Dict[str, Any]] = {}
        self.name_to_alias: List[Tuple[str, str]] = []
        self.token_to_real: Dict[str, str] = {}
        self.masked_student_count = 0
        self.masked_phone_count = 0
        self.masked_idcard_count = 0

        if not enabled:
            return

        for idx, stu in enumerate(matched_students, start=1):
            alias = f"学生#{idx}"
            sno_alias = f"学号#{idx}"
            self.alias_to_student[alias] = stu
            self.token_to_real[alias] = stu["name"]
            if stu.get("student_no"):
                self.token_to_real[sno_alias] = stu["student_no"]
                self.name_to_alias.append((stu["student_no"], sno_alias))
            if stu.get("name"):
                self.name_to_alias.append((stu["name"], alias))
                if len(stu["name"]) >= 3:
                    self.name_to_alias.append((stu["name"][1:], alias))
            if stu.get("phone"):
                p_alias = f"[电话#S{idx}]"
                self.token_to_real[p_alias] = stu["phone"]
                self.name_to_alias.append((stu["phone"], p_alias))
            if stu.get("parent_phone"):
                pp_alias = f"[家长电话#S{idx}]"
                self.token_to_real[pp_alias] = stu["parent_phone"]
                self.name_to_alias.append((stu["parent_phone"], pp_alias))

        # 按长度降序替换，避免短词破坏长词
        self.name_to_alias.sort(key=lambda pair: -len(pair[0]))

    def mask_text(self, text: str) -> str:
        if not self.enabled or not text:
            return text
        out = text
        touched_aliases = set()
        for raw, alias in self.name_to_alias:
            if raw and raw in out:
                out = out.replace(raw, alias)
                if alias.startswith("学生#"):
                    touched_aliases.add(alias)

        # 替换常见“小明”昵称：仅当恰好唯一匹配 1 名候选学生时直接替换，重名时保留“小明”让模型感知昵称
        if len(self.alias_to_student) == 1:
            only_alias, only_stu = next(iter(self.alias_to_student.items()))
            given = str(only_stu.get("name") or "")[1:]
            for m in list(NICKNAME_RE.finditer(out)):
                if m.group(1) in given:
                    out = out.replace(m.group(0), only_alias)
                    touched_aliases.add(only_alias)

        self.masked_student_count = max(self.masked_student_count, len(touched_aliases))

        def _repl_phone(match):
            val = match.group(1)
            for k, v in self.token_to_real.items():
                if v == val:
                    return k
            self.masked_phone_count += 1
            tok = f"[电话#{self.masked_phone_count}]"
            self.token_to_real[tok] = val
            return tok

        out = PHONE_RE.sub(_repl_phone, out)

        def _repl_id(match):
            self.masked_idcard_count += 1
            return "[证件号已脱敏]"

        out = IDCARD_RE.sub(_repl_id, out)
        return out

    def unmask_text(self, text: str) -> str:
        if not self.enabled or not text:
            return text
        out = text
        for tok in sorted(self.token_to_real.keys(), key=len, reverse=True):
            out = out.replace(tok, self.token_to_real[tok])
        return out

    def unmask_obj(self, obj: Any) -> Any:
        if isinstance(obj, str):
            return self.unmask_text(obj)
        if isinstance(obj, list):
            return [self.unmask_obj(x) for x in obj]
        if isinstance(obj, dict):
            return {k: self.unmask_obj(v) for k, v in obj.items()}
        return obj

    def summary_notice(self) -> str:
        if not self.enabled:
            return ""
        parts = []
        if self.masked_student_count:
            parts.append(f"{self.masked_student_count} 位学生标识")
        if self.masked_phone_count:
            parts.append(f"{self.masked_phone_count} 个号码")
        if self.masked_idcard_count:
            parts.append(f"{self.masked_idcard_count} 组证件号")
        if not parts:
            return "已启用本地脱敏保护"
        return "本次对话已本地自动脱敏：" + "、".join(parts)


def _build_local_context(conn, text: str, matched_students: List[Dict[str, Any]], masker: PrivacyMasker) -> str:
    """只把与本次提问强相关的精简局部台账上下文提供给模型，绝不全库发送。"""
    lines = []
    if matched_students:
        lines.append("【可能涉及的在籍学生（按匹配度排序）】")
        for idx, s in enumerate(matched_students, start=1):
            label = f"学生#{idx}" if masker.enabled else s["name"]
            sno_label = f"学号#{idx}" if masker.enabled else s["student_no"]
            lines.append(
                f"- {label} | 学号:{sno_label} | 班级:{s.get('class_name') or '未分班'} | 宿舍:{s.get('dorm') or '未填'} | 当前风险等级:{s.get('risk_level') or 'normal'}"
            )
            # 附带该生最近 2 条谈话主题供上下文参考
            recent_talks = conn.execute(
                "SELECT talk_date, method, topic, risk_level, next_talk_date FROM talks WHERE student_id = ? ORDER BY talk_date DESC, id DESC LIMIT 2",
                (s["id"],),
            ).fetchall()
            for t in recent_talks:
                lines.append(
                    f"  · 历史谈话 {t['talk_date']} ({t['method']}): {masker.mask_text(t['topic'])} [等级:{t['risk_level']}, 复谈:{t['next_talk_date'] or '无'}]"
                )

    # 若用户在询问整体复谈或待办情况，补充精简统计
    if any(k in text for k in ("复谈", "逾期", "高危", "重点", "关注", "待办", "提醒", "安排", "统计", "情况")):
        talk_rems = get_talk_reminders()["items"][:8]
        if talk_rems:
            lines.append("【当前重点复谈队列（按紧迫度前8位）】")
            for idx, r in enumerate(talk_rems, start=1):
                st_label = masker.mask_text(r["name"])
                due_desc = f"逾期{abs(r['days_left'])}天" if r["days_left"] < 0 else ("今日复谈" if r["days_left"] == 0 else f"{r['days_left']}天后")
                lines.append(f"- {st_label} ({r['class_name']}) 等级:{r['risk_level']} | {due_desc} ({r['next_talk_date']})")

        pending_rems = conn.execute(
            "SELECT title, remind_at, priority FROM reminders WHERE is_done = 0 ORDER BY remind_at ASC LIMIT 8"
        ).fetchall()
        if pending_rems:
            lines.append("【当前未完成待办提醒】")
            for r in pending_rems:
                lines.append(f"- [{r['priority']}] {masker.mask_text(r['title'])} ({r['remind_at']})")

    return "\n".join(lines) if lines else "（本次未命中特定学生记录）"


def _build_system_prompt(teacher_name: str, local_ctx: str) -> str:
    today = date.today()
    today_str = today.strftime("%Y-%m-%d")
    weekday = WEEKDAY_CN[today.weekday()]
    return f"""你是「{teacher_name}的辅导员工作台」内置 AI 信息处理助手。
今天日期是 {today_str}（{weekday}）。你的核心任务是帮助高校辅导员快速梳理口述信息、照片文字，并提炼成可直接一键入库的结构化工作台记录。

【当前本地工作台相关上下文】
{local_ctx}

【输出规范（严格遵守）】
你必须输出一个合法 JSON 对象，格式如下，不要输出 JSON 以外的多余寒暄：
{{
  "reply": "面向辅导员的简洁中文回复（清晰总结你识别到的要点、风险提示或回答问题）",
  "actions": [
    // 仅当辅导员表达了记录/新建/修改意图，或上传图片要求整理入库时才填写；纯咨询问答时输出空数组 []
    // 允许的 3 种动作类型（严禁提出任何删除操作）：
    // 1) 新建谈心谈话记录:
    // {{
    //   "type": "create_talk",
    //   "title": "新建谈心谈话记录",
    //   "data": {{
    //     "student_name": "优先使用上下文中的学生名称或占位符(如 学生#1)",
    //     "student_no": "上下文已知则填，否则留空",
    //     "talk_date": "{today_str}",
    //     "method": "面谈 | 宿舍走访 | 电话 | 微信 | 家长沟通",
    //     "topic": "15字以内简明谈话主题",
    //     "content": "条理清晰的谈话要点与学生近况",
    //     "follow_up": "下一步跟进措施（如联系家长、心理评估、学业帮扶等）",
    //     "risk_level": "normal | watch | key | high（涉及自伤/抑郁/严重失眠危机标 high；学业挂科预警/较强焦虑/家庭变故标 key；一般适应或经济困难标 watch；常规沟通标 normal）",
    //     "next_talk_date": "留空字符串即可，系统会按风险周期自动计算；若明确约定了日期则填 YYYY-MM-DD"
    //   }}
    // }}
    // 2) 新建待办提醒:
    // {{
    //   "type": "create_reminder",
    //   "title": "新建待办提醒",
    //   "data": {{
    //     "title": "简明待办标题",
    //     "content": "补充说明",
    //     "remind_at": "YYYY-MM-DD HH:MM（根据今天日期准确推算，未说具体时刻默认 09:00）",
    //     "repeat_type": "once | daily | weekly | monthly",
    //     "priority": "normal | high | low"
    //   }}
    // }}
    // 3) 更新或新增学生档案:
    // {{
    //   "type": "upsert_student",
    //   "title": "更新/新增学生档案",
    //   "data": {{
    //     "student_no": "学号（更新已有学生时若上下文已知则填）",
    //     "name": "学生姓名或占位符",
    //     "gender": "",
    //     "grade": "",
    //     "major": "",
    //     "class_name": "",
    //     "dorm": "",
    //     "phone": "",
    //     "hometown": "",
    //     "parent_name": "",
    //     "parent_phone": "",
    //     "risk_level": "",
    //     "special_tags": "",
    //     "notes": ""
    //   }}
    // }}
    // 4) 批量一键导入用户上传的任意 Excel / CSV / Word 表格文件:
    // {{
    //   "type": "bulk_import",
    //   "title": "批量一键导入表格",
    //   "data": {{
    //     "file_id": "表格元数据中的 file_id",
    //     "target_table": "students | employment | talks | reminders",
    //     "column_mapping": {{
    //       "原表表头名1": "对应系统字段key（不需要的列填空字符串，想保留到备注的额外列填 __append_notes__）"
    //     }},
    //     "default_values": {{
    //       "可选默认字段key": "如文件名含班级名而表内无班级列时可填 class_name"
    //     }}
    //   }}
    // }}
    // 各模块可用系统字段 key：
    // - students: student_no, name, gender, grade, major, class_name, dorm, phone, hometown, political_status, parent_name, parent_phone, hobbies, specialties, risk_level, special_tags, notes, __append_notes__
    // - employment: student_no, name, class_name, major, status, employer, industry, city, salary, contact, notes, __append_notes__
    // - talks: student_no, student_name, talk_date, method, topic, content, follow_up, risk_level, next_talk_date, __append_notes__
    // - reminders: title, remind_at, priority, repeat_type, content, __append_notes__
  ]
}}

原则：
1. 若一句话同时包含“和某学生谈话”以及“提醒我某天做某事”，可以在 actions 里同时输出 2 张卡片。
2. 对无法确定字段留空字符串，绝不编造虚假学号或手机号。
3. 语气专业、克制、简洁，直接帮老师省时间。"""


def save_uploaded_file(filename: str, raw_bytes: bytes) -> Dict[str, Any]:
    """本地解析上传文件并存入 ai_uploaded_files，返回精简预览元数据。"""
    parsed = parse_uploaded_file(filename, raw_bytes)
    with db_session() as conn:
        _ensure_ai_tables(conn)
        conn.execute(
            """
            INSERT INTO ai_uploaded_files (
                file_id, filename, file_kind, file_size, sheet_name, sheet_names_json,
                header_row_idx, headers_json, rows_json, row_count, text_content
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                parsed["file_id"],
                parsed["filename"],
                parsed["file_kind"],
                parsed["file_size"],
                parsed["sheet_name"],
                json.dumps(parsed["sheet_names"], ensure_ascii=False),
                parsed["header_row_idx"],
                json.dumps(parsed["headers"], ensure_ascii=False),
                json.dumps(parsed["rows"], ensure_ascii=False),
                parsed["row_count"],
                parsed["text_content"],
            ),
        )
    inferred = (
        infer_table_mapping(parsed["filename"], parsed["headers"], parsed["rows"])
        if parsed["file_kind"] == "table"
        else None
    )
    return {
        "file_id": parsed["file_id"],
        "filename": parsed["filename"],
        "file_kind": parsed["file_kind"],
        "file_size": parsed["file_size"],
        "sheet_name": parsed["sheet_name"],
        "sheet_names": parsed["sheet_names"],
        "row_count": parsed["row_count"],
        "headers": parsed["headers"],
        "preview_rows": parsed["rows"][:3],
        "text_preview": parsed["text_content"][:220],
        "inferred": inferred,
    }


def _load_uploaded_files(conn, file_ids: List[str]) -> List[Dict[str, Any]]:
    clean_ids = [str(fid).strip() for fid in (file_ids or []) if str(fid).strip()][:3]
    if not clean_ids:
        return []
    placeholders = ",".join("?" for _ in clean_ids)
    rows = conn.execute(
        f"SELECT * FROM ai_uploaded_files WHERE file_id IN ({placeholders})",
        clean_ids,
    ).fetchall()
    by_id: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        by_id[r["file_id"]] = {
            "file_id": r["file_id"],
            "filename": r["filename"],
            "file_kind": r["file_kind"],
            "file_size": r["file_size"],
            "sheet_name": r["sheet_name"],
            "sheet_names": json.loads(r["sheet_names_json"] or "[]"),
            "header_row_idx": r["header_row_idx"],
            "headers": json.loads(r["headers_json"] or "[]"),
            "rows": json.loads(r["rows_json"] or "[]"),
            "row_count": r["row_count"],
            "text_content": r["text_content"] or "",
        }
    return [by_id[fid] for fid in clean_ids if fid in by_id]


def _build_bulk_import_card(
    frec: Dict[str, Any],
    ai_data: Optional[Dict[str, Any]] = None,
    title: str = "",
) -> Dict[str, Any]:
    raw_ai = dict(ai_data or {})
    pref_target = str(raw_ai.get("target_table") or "").strip()
    local_inf = infer_table_mapping(
        frec["filename"],
        frec["headers"],
        frec["rows"],
        preferred_target=pref_target if pref_target in TARGET_SCHEMAS else None,
    )
    target = pref_target if pref_target in TARGET_SCHEMAS else local_inf["target_table"]
    valid_keys = {f["key"] for f in TARGET_SCHEMAS[target]["fields"]}

    ai_map = raw_ai.get("column_mapping") if isinstance(raw_ai.get("column_mapping"), dict) else {}
    merged_map: Dict[str, str] = {}
    for h in frec["headers"]:
        if h in ai_map:
            v = str(ai_map.get(h) or "").strip()
            merged_map[h] = v if v in valid_keys else ""
        else:
            merged_map[h] = local_inf["column_mapping"].get(h, "")

    defaults = dict(local_inf.get("default_values") or {})
    if isinstance(raw_ai.get("default_values"), dict):
        for k, v in raw_ai["default_values"].items():
            if k in valid_keys and str(v or "").strip():
                defaults[k] = str(v).strip()

    return {
        "action_id": uuid.uuid4().hex[:12],
        "type": "bulk_import",
        "title": title or f"批量一键导入 · {TARGET_SCHEMAS[target]['label']}",
        "status": "pending",
        "candidates": [],
        "data": {
            "file_id": frec["file_id"],
            "filename": frec["filename"],
            "sheet_name": frec.get("sheet_name") or "",
            "row_count": frec["row_count"],
            "headers": frec["headers"],
            "sample_rows": frec["rows"][:3],
            "target_table": target,
            "column_mapping": merged_map,
            "default_values": defaults,
        },
    }


def _enrich_actions(
    actions: List[Dict[str, Any]],
    all_students: List[Dict[str, Any]],
    matched_students: List[Dict[str, Any]],
    risk_days: Dict[str, int],
    files_by_id: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """补全动作卡片 ID、默认状态、匹配到的真实学生 ID 以及重名消歧候选列表。"""
    enriched = []
    files_map = files_by_id or {}
    by_sno = {s["student_no"]: s for s in all_students if s.get("student_no")}
    by_name: Dict[str, List[Dict[str, Any]]] = {}
    for s in all_students:
        by_name.setdefault(s["name"], []).append(s)

    for raw in actions:
        if not isinstance(raw, dict):
            continue
        atype = str(raw.get("type") or "").strip()
        if atype not in ALLOWED_ACTION_TYPES:
            continue
        data = dict(raw.get("data") or {})

        if atype == "bulk_import":
            fid = str(data.get("file_id") or "").strip()
            frec = files_map.get(fid)
            if not frec and len(files_map) == 1:
                frec = next(iter(files_map.values()))
            if not frec or frec.get("file_kind") != "table":
                continue
            enriched.append(_build_bulk_import_card(frec, ai_data=data, title=str(raw.get("title") or "")))
            continue

        card: Dict[str, Any] = {
            "action_id": uuid.uuid4().hex[:12],
            "type": atype,
            "title": str(raw.get("title") or {
                "create_talk": "新建谈心谈话记录",
                "create_reminder": "新建待办提醒",
                "upsert_student": "更新/新增学生档案",
            }[atype]),
            "status": "pending",
            "data": data,
            "candidates": [],
        }

        if atype == "create_talk":
            sno = str(data.get("student_no") or "").strip()
            sname = str(data.get("student_name") or "").strip()
            resolved = None
            cands: List[Dict[str, Any]] = []

            if sno and sno in by_sno:
                resolved = by_sno[sno]
            elif sname and sname in by_name:
                if len(by_name[sname]) == 1:
                    resolved = by_name[sname][0]
                else:
                    cands = by_name[sname]
            else:
                local_hits = match_students_in_text(sname, all_students) if sname else matched_students
                if len(local_hits) == 1:
                    resolved = local_hits[0]
                elif len(local_hits) > 1:
                    cands = local_hits
                elif len(matched_students) == 1:
                    resolved = matched_students[0]
                elif len(matched_students) > 1:
                    cands = matched_students

            if resolved:
                data["student_id"] = resolved["id"]
                data["student_no"] = resolved["student_no"]
                data["student_name"] = resolved["name"]
                data["class_name"] = resolved.get("class_name", "")
            elif cands:
                # 若重名或模糊命中多位学生，默认预填第一位并附上完整候选列表供老师一键切换
                first = cands[0]
                data["student_id"] = first["id"]
                data["student_no"] = first["student_no"]
                data["student_name"] = first["name"]
                data["class_name"] = first.get("class_name", "")
                card["candidates"] = [
                    {"id": c["id"], "student_no": c["student_no"], "name": c["name"], "class_name": c.get("class_name", "")}
                    for c in cands[:6]
                ]
            else:
                data["student_id"] = None

            data["talk_date"] = str(data.get("talk_date") or date.today().strftime("%Y-%m-%d")).strip()
            method = str(data.get("method") or "面谈").strip()
            data["method"] = method if method in VALID_METHODS else "面谈"
            risk = str(data.get("risk_level") or "normal").strip().lower()
            data["risk_level"] = risk if risk in VALID_RISK_LEVELS else "normal"
            if not str(data.get("next_talk_date") or "").strip() and data["risk_level"] in risk_days:
                data["next_talk_date"] = _calc_next_date(data["talk_date"], data["risk_level"], risk_days)
            data["topic"] = str(data.get("topic") or "日常谈心谈话").strip()
            data["content"] = str(data.get("content") or "").strip()
            data["follow_up"] = str(data.get("follow_up") or "").strip()

        elif atype == "create_reminder":
            data["title"] = str(data.get("title") or "").strip()
            data["content"] = str(data.get("content") or "").strip()
            data["remind_at"] = str(data.get("remind_at") or f"{date.today().strftime('%Y-%m-%d')} 09:00").strip()
            rep = str(data.get("repeat_type") or "once").strip()
            data["repeat_type"] = rep if rep in ("once", "daily", "weekly", "monthly") else "once"
            pri = str(data.get("priority") or "normal").strip()
            data["priority"] = pri if pri in ("low", "normal", "high") else "normal"
            if not data["title"]:
                continue

        elif atype == "upsert_student":
            sno = str(data.get("student_no") or "").strip()
            sname = str(data.get("name") or "").strip()
            resolved = by_sno.get(sno) if sno else None
            if not resolved and sname and len(by_name.get(sname, [])) == 1:
                resolved = by_name[sname][0]
            if resolved:
                data["student_id"] = resolved["id"]
                data["student_no"] = resolved["student_no"]
                data["name"] = resolved["name"]
                data["is_update"] = True
            else:
                data["student_id"] = None
                data["is_update"] = False
            if not data.get("name") and not data.get("student_no"):
                continue

        enriched.append(card)
    return enriched


def process_chat_turn(
    session_id: Optional[int],
    user_text: str,
    images: Optional[List[str]] = None,
    file_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """处理一轮对话（文本 / 图文 / Excel·CSV·Word 文件），返回助手回复、脱敏说明与可确认入库的动作卡片。"""
    clean_text = (user_text or "").strip()
    clean_images = [img for img in (images or []) if isinstance(img, str) and img.startswith("data:image/")][:3]

    cfg = get_ai_config()
    vcfg = get_vision_config()

    with db_session() as conn:
        _ensure_ai_tables(conn)
        attached_files = _load_uploaded_files(conn, file_ids or [])
        if not clean_text and not clean_images and not attached_files:
            raise ValueError("请输入对话内容，或上传照片 / 表格文件")

        file_badges = [
            {
                "file_id": f["file_id"],
                "filename": f["filename"],
                "file_kind": f["file_kind"],
                "row_count": f["row_count"],
                "sheet_name": f.get("sheet_name") or "",
            }
            for f in attached_files
        ]

        # 1. 创建或获取会话
        if not session_id:
            title_seed = clean_text or (attached_files[0]["filename"] if attached_files else "图片信息整理")
            short_title = title_seed.replace("\n", " ")[:22]
            cur = conn.execute("INSERT INTO ai_sessions (title) VALUES (?)", (short_title,))
            session_id = cur.lastrowid
        else:
            row = conn.execute("SELECT id FROM ai_sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                cur = conn.execute("INSERT INTO ai_sessions (title) VALUES (?)", ((clean_text or "新对话")[:22],))
                session_id = cur.lastrowid

        # 2. 保存用户消息（图片与文件元数据全存本地 SQLite）
        conn.execute(
            "INSERT INTO ai_messages (session_id, role, content, images_json, files_json) VALUES (?, 'user', ?, ?, ?)",
            (
                session_id,
                clean_text,
                json.dumps(clean_images, ensure_ascii=False),
                json.dumps(file_badges, ensure_ascii=False),
            ),
        )
        conn.execute(
            "UPDATE ai_sessions SET updated_at = datetime('now', 'localtime') WHERE id = ?",
            (session_id,),
        )

        # 读取最近 6 条历史上下文
        hist_rows = conn.execute(
            "SELECT role, content FROM ai_messages WHERE session_id = ? ORDER BY id DESC LIMIT 7",
            (session_id,),
        ).fetchall()
        history_msgs = [dict(r) for r in reversed(hist_rows[:-1])]

        all_students = _load_all_students(conn)
        risk_days = _get_risk_days(conn)
        teacher_row = conn.execute("SELECT value FROM settings WHERE key = 'teacher_name'").fetchone()
        teacher_name = teacher_row["value"] if teacher_row and teacher_row["value"] else "韩老师"

    table_files = [f for f in attached_files if f["file_kind"] == "table"]
    doc_files = [f for f in attached_files if f["file_kind"] == "document"]
    files_by_id = {f["file_id"]: f for f in attached_files}

    has_llm = bool(cfg["api_key"] or cfg["base_url"].startswith(("http://127.0.0.1", "http://localhost")))
    # 无大模型 Key 时，若上传了表格文件，依然提供零联网纯本地智能表头映射一键导入！
    if table_files and not has_llm and not clean_images:
        offline_cards = [_build_bulk_import_card(tf) for tf in table_files]
        desc_parts = [
            f"「{c['data']['filename']}」（共 {c['data']['row_count']} 行 → {TARGET_SCHEMAS[c['data']['target_table']]['label']}）"
            for c in offline_cards
        ]
        final_reply = (
            f"已本地解析上传的表格：{'、'.join(desc_parts)}，并自动完成常用表头映射。"
            "请核对或微调下方各列对应字段，点击「确认一键导入」即可批量入库。（如需结合对话指令智能整理，可在「系统设置」配置大模型 API Key。）"
        )
        notice = "本次表格解析与映射 100% 在本地完成，未发送任何数据到外部网络"
        with db_session() as conn:
            cur = conn.execute(
                """
                INSERT INTO ai_messages (session_id, role, content, actions_json, masked_notice)
                VALUES (?, 'assistant', ?, ?, ?)
                """,
                (session_id, final_reply, json.dumps(offline_cards, ensure_ascii=False), notice),
            )
            msg_id = cur.lastrowid
            conn.execute(
                "UPDATE ai_sessions SET updated_at = datetime('now', 'localtime') WHERE id = ?",
                (session_id,),
            )
        return {
            "session_id": session_id,
            "message": {
                "id": msg_id,
                "role": "assistant",
                "content": final_reply,
                "images": [],
                "files": [],
                "actions": offline_cards,
                "masked_notice": notice,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            },
        }

    # 3. 如有图片且配置了独立视觉模型，先由视觉模型精准转写图片内容，再交给本地脱敏 + 主模型整理
    extracted_image_text = ""
    use_two_stage_vision = bool(clean_images) and vcfg["separate"]
    if use_two_stage_vision:
        vis_content: List[Dict[str, Any]] = [
            {
                "type": "text",
                "text": "请准确识别并完整转写以下照片中的所有文字、表格、手写笔记或聊天截图内容（保留人名、时间、事件与关键细节），不要编造未出现的信息。",
            }
        ]
        for img_url in clean_images:
            vis_content.append({"type": "image_url", "image_url": {"url": img_url}})
        extracted_image_text = vision_chat_completion(
            messages=[{"role": "user", "content": vis_content}],
            temperature=0.2,
            max_tokens=2000,
        )

    doc_texts_raw = [f["text_content"][:6000] for f in doc_files if f.get("text_content")]
    combined_for_match = "\n".join(
        [clean_text, extracted_image_text] + doc_texts_raw + [m["content"] for m in history_msgs[-3:]]
    )
    matched_students = match_students_in_text(combined_for_match, all_students)
    masker = PrivacyMasker(enabled=bool(cfg["privacy_mask"]), matched_students=matched_students)

    with db_session() as conn:
        local_ctx = _build_local_context(conn, combined_for_match, matched_students, masker)

    system_prompt = _build_system_prompt(teacher_name, local_ctx)
    llm_messages: List[Dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    for hm in history_msgs[-6:]:
        if hm.get("content"):
            llm_messages.append({"role": hm["role"], "content": masker.mask_text(hm["content"])})

    default_prompt = (
        "请分析我上传的表格表头与样例，匹配对应的工作台模块和字段映射，生成 bulk_import 一键导入卡片。"
        if table_files
        else ("请识别整理文档中的关键信息并提取成工作台记录卡片。" if doc_files else "请帮我识别整理这些照片中的关键信息并提取成工作台记录。")
    )
    masked_user_prompt = masker.mask_text(clean_text or default_prompt)
    if extracted_image_text:
        masked_user_prompt = (
            f"{masked_user_prompt}\n\n【照片识别出的文字内容】\n{masker.mask_text(extracted_image_text)}"
        )
    for tf in table_files:
        masked_user_prompt += "\n\n" + build_masked_table_prompt(tf, privacy_mask=bool(cfg["privacy_mask"]))
    for df in doc_files:
        masked_user_prompt += f"\n\n【用户上传的文档：{df['filename']}】\n{masker.mask_text(df['text_content'][:6000])}"

    if clean_images and not use_two_stage_vision:
        mm_parts: List[Dict[str, Any]] = [{"type": "text", "text": masked_user_prompt}]
        for img_url in clean_images:
            mm_parts.append({"type": "image_url", "image_url": {"url": img_url}})
        llm_messages.append({"role": "user", "content": mm_parts})
        raw_reply = vision_chat_completion(llm_messages, temperature=0.35, max_tokens=2600)
    else:
        llm_messages.append({"role": "user", "content": masked_user_prompt})
        raw_reply = chat_completion(llm_messages, temperature=0.35, max_tokens=2600)

    # 4. 解析结构化 JSON，并在本地还原脱敏占位符
    parsed_reply = ""
    raw_actions: List[Dict[str, Any]] = []
    try:
        obj = extract_json_block(raw_reply)
        if isinstance(obj, dict):
            parsed_reply = str(obj.get("reply") or "").strip()
            if isinstance(obj.get("actions"), list):
                raw_actions = obj["actions"]
    except Exception:
        parsed_reply = raw_reply.strip()
        raw_actions = []

    if not parsed_reply:
        parsed_reply = "已为你整理好以下信息，请核对下方卡片后点击确认入库。" if raw_actions else raw_reply.strip()

    final_reply = masker.unmask_text(parsed_reply)
    unmasked_actions = masker.unmask_obj(raw_actions)
    enriched_actions = _enrich_actions(
        unmasked_actions, all_students, matched_students, risk_days, files_by_id=files_by_id
    )

    # 若上传了表格但模型未生成对应的 bulk_import 卡片，自动补全本地映射卡片方便一键导入
    covered_fids = {
        c["data"].get("file_id")
        for c in enriched_actions
        if c.get("type") == "bulk_import"
    }
    for tf in table_files:
        if tf["file_id"] not in covered_fids:
            enriched_actions.append(_build_bulk_import_card(tf))

    notice = masker.summary_notice()
    if table_files and cfg["privacy_mask"]:
        table_note = "表格仅发送表头与脱敏样例（绝不上传全表名单）"
        notice = f"{notice} · {table_note}" if notice else table_note

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO ai_messages (session_id, role, content, actions_json, masked_notice)
            VALUES (?, 'assistant', ?, ?, ?)
            """,
            (session_id, final_reply, json.dumps(enriched_actions, ensure_ascii=False), notice),
        )
        msg_id = cur.lastrowid
        conn.execute(
            "UPDATE ai_sessions SET updated_at = datetime('now', 'localtime') WHERE id = ?",
            (session_id,),
        )

    return {
        "session_id": session_id,
        "message": {
            "id": msg_id,
            "role": "assistant",
            "content": final_reply,
            "images": [],
            "files": [],
            "actions": enriched_actions,
            "masked_notice": notice,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


def confirm_and_execute_action(
    message_id: Optional[int],
    action_id: str,
    action_type: str,
    data: Dict[str, Any],
) -> Dict[str, Any]:
    """用户点击确认卡片后，真正写入对应业务表并标记该卡片为已入库。"""
    if action_type not in ALLOWED_ACTION_TYPES:
        raise ValueError("不支持的操作类型")

    result_info: Dict[str, Any] = {}
    with db_session() as conn:
        _ensure_ai_tables(conn)

        if action_type == "create_talk":
            sid = data.get("student_id")
            sno = str(data.get("student_no") or "").strip()
            sname = str(data.get("student_name") or "").strip()

            stu_row = None
            if sid:
                stu_row = conn.execute("SELECT id, student_no, name FROM students WHERE id = ?", (int(sid),)).fetchone()
            if not stu_row and sno:
                stu_row = conn.execute("SELECT id, student_no, name FROM students WHERE student_no = ?", (sno,)).fetchone()
            if not stu_row and sname:
                rows = conn.execute("SELECT id, student_no, name FROM students WHERE name = ?", (sname,)).fetchall()
                if len(rows) == 1:
                    stu_row = rows[0]

            if not stu_row:
                raise ValueError("未能唯一匹配到在籍学生，请先在卡片中选择具体学生，或先新增该学生档案")

            topic = str(data.get("topic") or "").strip()
            if not topic:
                raise ValueError("请填写谈话主题")

            talk_date = str(data.get("talk_date") or date.today().strftime("%Y-%m-%d")).strip()
            method = str(data.get("method") or "面谈").strip()
            risk = str(data.get("risk_level") or "normal").strip()
            if risk not in VALID_RISK_LEVELS:
                risk = "normal"
            risk_days = _get_risk_days(conn)
            next_date = str(data.get("next_talk_date") or "").strip()
            if not next_date and risk in risk_days:
                next_date = _calc_next_date(talk_date, risk, risk_days)

            cur = conn.execute(
                """
                INSERT INTO talks (
                    student_id, talk_date, method, topic, content, follow_up,
                    risk_level, next_talk_date, sync_uid, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
                """,
                (
                    stu_row["id"],
                    talk_date,
                    method,
                    topic,
                    str(data.get("content") or "").strip(),
                    str(data.get("follow_up") or "").strip(),
                    risk,
                    next_date,
                    uuid.uuid4().hex,
                ),
            )
            _sync_student_risk(conn, stu_row["id"])
            result_info = {
                "entity": "talk",
                "id": cur.lastrowid,
                "summary": f"已为「{stu_row['name']}」新建谈心谈话记录",
            }

        elif action_type == "create_reminder":
            title = str(data.get("title") or "").strip()
            remind_at = str(data.get("remind_at") or "").strip()
            if not title or not remind_at:
                raise ValueError("请填写提醒标题和提醒时间")
            cur = conn.execute(
                """
                INSERT INTO reminders (title, content, remind_at, repeat_type, priority, sync_uid, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
                """,
                (
                    title,
                    str(data.get("content") or "").strip(),
                    remind_at,
                    str(data.get("repeat_type") or "once").strip(),
                    str(data.get("priority") or "normal").strip(),
                    uuid.uuid4().hex,
                ),
            )
            result_info = {
                "entity": "reminder",
                "id": cur.lastrowid,
                "summary": f"已新建待办提醒「{title}」",
            }

        elif action_type == "upsert_student":
            sid = data.get("student_id")
            sno = str(data.get("student_no") or "").strip()
            name = str(data.get("name") or "").strip()
            existing = None
            if sid:
                existing = conn.execute("SELECT * FROM students WHERE id = ?", (int(sid),)).fetchone()
            if not existing and sno:
                existing = conn.execute("SELECT * FROM students WHERE student_no = ?", (sno,)).fetchone()
            if not existing and name:
                rows = conn.execute("SELECT * FROM students WHERE name = ?", (name,)).fetchall()
                if len(rows) == 1:
                    existing = rows[0]

            if existing:
                def pick(field: str):
                    nv = data.get(field)
                    if nv is not None and str(nv).strip() != "":
                        return str(nv).strip()
                    return existing[field]

                new_notes = existing["notes"] or ""
                incoming_notes = str(data.get("notes") or "").strip()
                if incoming_notes and incoming_notes not in new_notes:
                    new_notes = f"{new_notes}\n{incoming_notes}".strip() if new_notes else incoming_notes

                conn.execute(
                    """
                    UPDATE students SET
                        name=?, gender=?, grade=?, major=?, class_name=?, dorm=?, phone=?,
                        hometown=?, parent_name=?, parent_phone=?, risk_level=?, special_tags=?, notes=?,
                        updated_at=datetime('now', 'localtime')
                    WHERE id=?
                    """,
                    (
                        pick("name"), pick("gender"), pick("grade"), pick("major"),
                        pick("class_name"), pick("dorm"), pick("phone"), pick("hometown"),
                        pick("parent_name"), pick("parent_phone"), pick("risk_level"),
                        pick("special_tags"), new_notes, existing["id"],
                    ),
                )
                result_info = {
                    "entity": "student",
                    "id": existing["id"],
                    "summary": f"已更新学生「{pick('name')}」档案",
                }
            else:
                if not sno or not name:
                    raise ValueError("新增学生必须提供「学号」和「姓名」")
                clear_tombstone(conn, "student", sno)
                cur = conn.execute(
                    """
                    INSERT INTO students (
                        student_no, name, gender, grade, major, class_name, dorm, phone,
                        hometown, parent_name, parent_phone, risk_level, special_tags, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sno, name,
                        str(data.get("gender") or ""), str(data.get("grade") or ""),
                        str(data.get("major") or ""), str(data.get("class_name") or ""),
                        str(data.get("dorm") or ""), str(data.get("phone") or ""),
                        str(data.get("hometown") or ""), str(data.get("parent_name") or ""),
                        str(data.get("parent_phone") or ""),
                        str(data.get("risk_level") or "normal") or "normal",
                        str(data.get("special_tags") or ""), str(data.get("notes") or ""),
                    ),
                )
                result_info = {
                    "entity": "student",
                    "id": cur.lastrowid,
                    "summary": f"已新增学生「{name}（{sno}）」",
                }

        elif action_type == "bulk_import":
            fid = str(data.get("file_id") or "").strip()
            files_found = _load_uploaded_files(conn, [fid]) if fid else []
            if not files_found:
                raise ValueError("未找到对应的已上传表格文件，请重新上传后再导入")
            frec = files_found[0]
            target_table = str(data.get("target_table") or "").strip()
            col_map = data.get("column_mapping") if isinstance(data.get("column_mapping"), dict) else {}
            defaults = data.get("default_values") if isinstance(data.get("default_values"), dict) else {}
            result_info = execute_bulk_import(conn, frec, target_table, col_map, defaults)

        # 更新消息里对应卡片状态为 confirmed
        if message_id and action_id:
            row = conn.execute("SELECT actions_json FROM ai_messages WHERE id = ?", (int(message_id),)).fetchone()
            if row:
                try:
                    acts = json.loads(row["actions_json"] or "[]")
                    for a in acts:
                        if a.get("action_id") == action_id:
                            a["status"] = "confirmed"
                            a["data"] = data
                            a["result_summary"] = result_info.get("summary", "已入库")
                    conn.execute(
                        "UPDATE ai_messages SET actions_json = ? WHERE id = ?",
                        (json.dumps(acts, ensure_ascii=False), int(message_id)),
                    )
                except Exception:
                    pass

    return {"ok": True, **result_info}
