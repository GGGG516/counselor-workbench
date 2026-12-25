"""
AI 助手本地文件解析与多模板智能映射导入引擎：
- 支持任意非标准 Excel (.xlsx/.xlsm)、CSV/TSV、Word (.docx)、文本 (.txt/.md/.json)
- 自动穿透顶部合并标题行识别真实表头
- 发往大模型时仅发送表头 + 脱敏后的 3 行样例（绝不外传全表真实学生隐私）
- 确认后 100% 本地批量写入学生台账 / 毕业就业 / 谈心谈话 / 待办提醒
"""
import csv
import io
import json
import re
import uuid
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import load_workbook

from app.database import clear_tombstone
from app.routers.talks import _calc_next_date, _get_risk_days, _sync_student_risk

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_TABLE_ROWS = 2000
MAX_DOC_CHARS = 24000

TARGET_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "students": {
        "label": "学生信息台账",
        "required": ["student_no", "name"],
        "fields": [
            {"key": "student_no", "label": "学号（必填）"},
            {"key": "name", "label": "姓名（必填）"},
            {"key": "gender", "label": "性别"},
            {"key": "grade", "label": "年级"},
            {"key": "major", "label": "专业"},
            {"key": "class_name", "label": "班级"},
            {"key": "dorm", "label": "宿舍"},
            {"key": "phone", "label": "本人电话"},
            {"key": "hometown", "label": "籍贯"},
            {"key": "political_status", "label": "政治面貌"},
            {"key": "parent_name", "label": "家长姓名"},
            {"key": "parent_phone", "label": "家长联系方式"},
            {"key": "hobbies", "label": "兴趣爱好"},
            {"key": "specialties", "label": "特长"},
            {"key": "risk_level", "label": "关注等级"},
            {"key": "special_tags", "label": "特殊标记"},
            {"key": "notes", "label": "备注"},
            {"key": "__append_notes__", "label": "合并写入备注"},
        ],
    },
    "employment": {
        "label": "毕业班就业统计",
        "required": ["name"],
        "fields": [
            {"key": "student_no", "label": "学号"},
            {"key": "name", "label": "姓名（必填）"},
            {"key": "class_name", "label": "班级"},
            {"key": "major", "label": "专业"},
            {"key": "status", "label": "就业去向"},
            {"key": "employer", "label": "就业单位/院校"},
            {"key": "industry", "label": "行业类别"},
            {"key": "city", "label": "就业地区"},
            {"key": "salary", "label": "月薪(元)"},
            {"key": "contact", "label": "联系方式"},
            {"key": "notes", "label": "备注"},
            {"key": "__append_notes__", "label": "合并写入备注"},
        ],
    },
    "talks": {
        "label": "谈心谈话记录",
        "required": ["topic"],
        "fields": [
            {"key": "student_no", "label": "学号"},
            {"key": "student_name", "label": "学生姓名"},
            {"key": "talk_date", "label": "谈话日期"},
            {"key": "method", "label": "谈话方式"},
            {"key": "topic", "label": "谈话主题（必填）"},
            {"key": "content", "label": "谈话内容"},
            {"key": "follow_up", "label": "后续跟进"},
            {"key": "risk_level", "label": "风险评估"},
            {"key": "next_talk_date", "label": "复谈日期"},
            {"key": "__append_notes__", "label": "合并写入内容"},
        ],
    },
    "reminders": {
        "label": "待办与日程提醒",
        "required": ["title"],
        "fields": [
            {"key": "title", "label": "待办标题（必填）"},
            {"key": "remind_at", "label": "提醒时间"},
            {"key": "priority", "label": "优先级"},
            {"key": "repeat_type", "label": "重复周期"},
            {"key": "content", "label": "补充说明"},
            {"key": "__append_notes__", "label": "合并写入说明"},
        ],
    },
}

HEADER_KEYWORDS = {
    "学号", "学籍号", "考生号", "姓名", "学生姓名", "性别", "年级", "专业", "班级", "行政班",
    "宿舍", "寝室", "房号", "电话", "手机", "联系方式", "籍贯", "生源地", "政治面貌",
    "家长", "监护人", "爱好", "特长", "关注", "风险", "标记", "标签", "备注",
    "就业", "去向", "单位", "院校", "行业", "地区", "城市", "薪资", "月薪",
    "谈话", "日期", "方式", "主题", "内容", "跟进", "复谈", "待办", "提醒", "标题", "时间", "截止", "序号",
}

SYNONYMS: Dict[str, Dict[str, List[str]]] = {
    "students": {
        "student_no": ["学号", "学籍号", "学生学号", "编号", "考号", "考生号", "一卡通号", "student_no", "id"],
        "name": ["姓名", "学生姓名", "学生", "名字", "name"],
        "gender": ["性别", "男女", "gender"],
        "grade": ["年级", "届别", "入学年份", "入学年级", "grade"],
        "major": ["专业", "专业名称", "所学专业", "专业方向", "major"],
        "class_name": ["班级", "行政班", "专业班级", "所在班级", "自然班", "class"],
        "dorm": ["宿舍", "宿舍号", "寝室", "寝室号", "住宿", "宿舍楼", "楼栋房号", "房间号", "楼号", "dorm"],
        "phone": ["本人电话", "联系电话", "手机号", "手机号码", "手机", "电话", "学生电话", "本人手机", "联系方式", "phone"],
        "hometown": ["籍贯", "生源地", "户籍", "家庭住址", "来源地", "省份", "hometown"],
        "political_status": ["政治面貌", "党团关系", "面貌", "political"],
        "parent_name": ["家长姓名", "监护人", "父亲姓名", "母亲姓名", "紧急联系人", "家长"],
        "parent_phone": ["家长联系方式", "家长电话", "家长手机", "父母电话", "父母联系方式", "监护人电话", "紧急联系人电话", "家庭电话"],
        "hobbies": ["兴趣爱好", "爱好", "兴趣"],
        "specialties": ["特长", "个人特长", "文体特长", "技能"],
        "risk_level": ["关注等级", "风险等级", "重点等级", "关注类别", "预警等级", "预警类别", "预警", "风险类别", "关注级别"],
        "special_tags": ["特殊标记", "标签", "特殊情况", "重点类型", "困难类型", "资助类别", "心理标签"],
        "notes": ["备注", "说明", "其他", "情况说明", "辅导员备注", "评语", "notes"],
    },
    "employment": {
        "student_no": ["学号", "学籍号", "学生学号"],
        "name": ["姓名", "学生姓名", "毕业生姓名", "学生"],
        "class_name": ["班级", "行政班", "专业班级", "所在班级"],
        "major": ["专业", "专业名称"],
        "status": ["就业去向", "去向", "毕业去向", "就业状态", "落实状态", "去向类别", "就业情况", "状态"],
        "employer": ["就业单位/院校", "就业单位", "签约单位", "录用单位", "工作单位", "单位名称", "升学院校", "录取院校", "单位", "公司"],
        "industry": ["行业类别", "行业", "所属行业", "单位行业"],
        "city": ["就业地区", "就业城市", "工作地点", "工作城市", "地区", "城市", "所在地"],
        "salary": ["月薪(元)", "月薪", "薪资", "起薪", "待遇", "工资", "薪酬"],
        "contact": ["联系方式", "手机号", "手机", "电话", "联系电话", "本人电话"],
        "notes": ["备注", "说明", "跟进情况", "就业备注", "指导记录"],
    },
    "talks": {
        "student_no": ["学号", "学籍号", "学生学号"],
        "student_name": ["学生姓名", "姓名", "谈话对象", "学生"],
        "talk_date": ["谈话日期", "谈话时间", "日期", "时间", "记录日期"],
        "method": ["谈话方式", "方式", "形式", "沟通方式"],
        "topic": ["谈话主题", "主题", "事由", "谈话事由", "问题类型", "类别"],
        "content": ["谈话内容", "内容", "主要内容", "谈话要点", "情况记录", "学生近况", "谈话记录", "纪要"],
        "follow_up": ["后续跟进", "跟进措施", "下一步", "处理措施", "帮扶措施", "跟进计划", "建议"],
        "risk_level": ["风险评估", "风险等级", "关注等级", "预警等级", "等级"],
        "next_talk_date": ["复谈日期", "下次复谈", "计划复谈", "跟进日期"],
    },
    "reminders": {
        "title": ["待办标题", "标题", "事项", "任务", "工作内容", "事项名称", "日程", "主题"],
        "remind_at": ["提醒时间", "截止时间", "时间", "日期", "截止日期", "计划时间", "完成时间"],
        "priority": ["优先级", "重要程度", "紧急程度", "级别"],
        "repeat_type": ["重复周期", "重复", "周期"],
        "content": ["补充说明", "说明", "详情", "备注", "具体要求", "内容"],
    },
}

PII_HEADER_HINTS = ("姓名", "学生", "学号", "学籍", "考号", "电话", "手机", "联系", "家长", "监护", "身份证", "证件", "住址", "地址", "微信", "qq", "邮箱")


def _cell_to_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, bool):
        return "是" if val else "否"
    if isinstance(val, float):
        if val.is_integer():
            return str(int(val))
        return f"{val:.6f}".rstrip("0").rstrip(".")
    if isinstance(val, (datetime, date)):
        if isinstance(val, datetime) and (val.hour or val.minute):
            return val.strftime("%Y-%m-%d %H:%M")
        return val.strftime("%Y-%m-%d")
    return str(val).strip()


def _decode_bytes(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    for enc in ("utf-8", "gb18030", "gbk", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _clean_header_token(text: str) -> str:
    s = re.sub(r"[\*\s（(]*必填[）)]*|\*+$", "", str(text or "").strip())
    return re.sub(r"\s+", "", s).lower()


def _detect_header_row(raw_rows: List[List[str]]) -> int:
    """在前 10 行中自动寻找真正的表头行（跳过顶部合并大标题或说明行，且确保其后至少有 1 行数据）。"""
    if len(raw_rows) <= 1:
        return 0
    best_idx = 0
    best_score = -1e9
    limit = min(10, len(raw_rows) - 1)
    for i in range(limit):
        row = raw_rows[i]
        non_empty = [c.strip() for c in row if c and c.strip()]
        if len(non_empty) < 2:
            continue
        score = len(non_empty) * 1.0
        for cell in non_empty:
            if len(cell) <= 10:
                score += 1.0
                if any(k in cell for k in HEADER_KEYWORDS):
                    score += 4.0
            elif len(cell) <= 18:
                score += 0.3
            # 纯长数字、日期时间或长句更像数据行而不是表头
            if re.fullmatch(r"\d{6,}", cell) or re.search(r"\d{4}[-/年.]\d{1,2}[-/月.]\d{1,2}", cell):
                score -= 4.0
        if score > best_score:
            best_score = score
            best_idx = i
    return best_idx


def _normalize_table_rows(raw_rows: List[List[str]]) -> Tuple[int, List[str], List[List[str]]]:
    cleaned_raw: List[List[str]] = []
    for r in raw_rows:
        vals = [str(c or "").strip() for c in r]
        if any(vals):
            cleaned_raw.append(vals)
    if not cleaned_raw:
        return 0, [], []

    header_idx = _detect_header_row(cleaned_raw)
    raw_headers = cleaned_raw[header_idx]
    max_cols = max([len(raw_headers)] + [len(r) for r in cleaned_raw[header_idx + 1 : header_idx + 30]])
    headers: List[str] = []
    seen: Dict[str, int] = {}
    for c_idx in range(max_cols):
        h = raw_headers[c_idx].strip() if c_idx < len(raw_headers) else ""
        if not h:
            # 若整列均为空则后续丢弃，先占位
            h = f"列{c_idx + 1}"
        if h in seen:
            seen[h] += 1
            h = f"{h}({seen[h]})"
        else:
            seen[h] = 1
        headers.append(h)

    data_rows: List[List[str]] = []
    for r in cleaned_raw[header_idx + 1 :]:
        padded = [r[i].strip() if i < len(r) else "" for i in range(max_cols)]
        if any(padded):
            data_rows.append(padded)
        if len(data_rows) >= MAX_TABLE_ROWS:
            break

    # 裁剪全空的尾部占位列
    keep_cols = []
    for c_idx in range(max_cols):
        orig_h = raw_headers[c_idx].strip() if c_idx < len(raw_headers) else ""
        has_data = any(row[c_idx] for row in data_rows[:50])
        if orig_h or has_data:
            keep_cols.append(c_idx)

    final_headers = [headers[i] for i in keep_cols]
    final_rows = [[row[i] for i in keep_cols] for row in data_rows]
    return header_idx, final_headers, final_rows


def _parse_docx(raw_bytes: bytes) -> Tuple[str, List[List[str]]]:
    """零依赖解析 .docx 段落文字与最大表格。"""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError("无效的 Word (.docx) 文档")
        xml_bytes = zf.read("word/document.xml")

    root = ET.fromstring(xml_bytes)
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

    paragraphs: List[str] = []
    for p in root.iter(f"{ns}p"):
        texts = [t.text for t in p.iter(f"{ns}t") if t.text]
        line = "".join(texts).strip()
        if line:
            paragraphs.append(line)

    best_table: List[List[str]] = []
    for tbl in root.iter(f"{ns}tbl"):
        t_rows: List[List[str]] = []
        for tr in tbl.findall(f"{ns}tr"):
            cells: List[str] = []
            for tc in tr.findall(f"{ns}tc"):
                c_txt = "".join(t.text for t in tc.iter(f"{ns}t") if t.text).strip()
                cells.append(c_txt)
            if any(cells):
                t_rows.append(cells)
        if len(t_rows) >= 2 and len(t_rows[0]) >= 2 and len(t_rows) > len(best_table):
            best_table = t_rows

    return "\n".join(paragraphs)[:MAX_DOC_CHARS], best_table


def parse_uploaded_file(filename: str, raw_bytes: bytes) -> Dict[str, Any]:
    """解析上传文件并返回结构化元数据，支持 Excel / CSV / Word / TXT / MD / JSON。"""
    if not raw_bytes:
        raise ValueError("上传的文件内容为空")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("单个文件不能超过 15 MB")

    safe_name = (filename or "未命名文件").strip()
    lower = safe_name.lower()

    if lower.endswith(".xls"):
        raise ValueError("暂不支持旧版 .xls 二进制格式，请用 Excel 或 WPS 另存为 .xlsx 后再上传")
    if lower.endswith(".doc"):
        raise ValueError("暂不支持旧版 .doc 格式，请用 Word 或 WPS 另存为 .docx 后再上传")

    file_id = "f_" + uuid.uuid4().hex[:14]

    if lower.endswith((".xlsx", ".xlsm")):
        try:
            wb = load_workbook(io.BytesIO(raw_bytes), data_only=True, read_only=True)
        except Exception as e:
            raise ValueError(f"Excel 文件解析失败：{e}")
        sheet_names = list(wb.sheetnames)
        if not sheet_names:
            raise ValueError("Excel 文件中没有工作表")

        chosen_name = sheet_names[0]
        chosen_raw: List[List[str]] = []
        best_count = -1
        for sname in sheet_names:
            ws = wb[sname]
            rows_tmp = [[_cell_to_str(c) for c in row] for row in ws.iter_rows(values_only=True)]
            non_empty_cnt = sum(1 for r in rows_tmp if any(r))
            # 若工作表名含「填写说明」且已有其他数据表，优先跳过说明页
            if "说明" in sname and best_count >= 2:
                continue
            if non_empty_cnt > best_count:
                best_count = non_empty_cnt
                chosen_name = sname
                chosen_raw = rows_tmp
        wb.close()

        h_idx, headers, rows = _normalize_table_rows(chosen_raw)
        if not headers or not rows:
            raise ValueError("未在表格中读取到有效数据行，请确认表格非空")
        return {
            "file_id": file_id,
            "filename": safe_name,
            "file_kind": "table",
            "file_size": len(raw_bytes),
            "sheet_name": chosen_name,
            "sheet_names": sheet_names,
            "header_row_idx": h_idx,
            "headers": headers,
            "rows": rows,
            "row_count": len(rows),
            "text_content": "",
        }

    if lower.endswith((".csv", ".tsv")):
        text = _decode_bytes(raw_bytes)
        delim = "\t" if lower.endswith(".tsv") else ","
        if delim == "," and "\t" in text.splitlines()[0] and "," not in text.splitlines()[0]:
            delim = "\t"
        reader = csv.reader(io.StringIO(text), delimiter=delim)
        raw_rows = [[c.strip() for c in r] for r in reader]
        h_idx, headers, rows = _normalize_table_rows(raw_rows)
        if not headers or not rows:
            raise ValueError("未在 CSV 文件中读取到有效数据行")
        return {
            "file_id": file_id,
            "filename": safe_name,
            "file_kind": "table",
            "file_size": len(raw_bytes),
            "sheet_name": "CSV",
            "sheet_names": ["CSV"],
            "header_row_idx": h_idx,
            "headers": headers,
            "rows": rows,
            "row_count": len(rows),
            "text_content": "",
        }

    if lower.endswith(".docx"):
        doc_text, best_table = _parse_docx(raw_bytes)
        if best_table and len(best_table) >= 2:
            h_idx, headers, rows = _normalize_table_rows(best_table)
            if headers and rows:
                return {
                    "file_id": file_id,
                    "filename": safe_name,
                    "file_kind": "table",
                    "file_size": len(raw_bytes),
                    "sheet_name": "Word表格",
                    "sheet_names": ["Word表格"],
                    "header_row_idx": h_idx,
                    "headers": headers,
                    "rows": rows,
                    "row_count": len(rows),
                    "text_content": doc_text,
                }
        if not doc_text:
            raise ValueError("Word 文档中没有可提取的文字内容")
        return {
            "file_id": file_id,
            "filename": safe_name,
            "file_kind": "document",
            "file_size": len(raw_bytes),
            "sheet_name": "",
            "sheet_names": [],
            "header_row_idx": 0,
            "headers": [],
            "rows": [],
            "row_count": 0,
            "text_content": doc_text,
        }

    if lower.endswith((".txt", ".md", ".json")):
        text = _decode_bytes(raw_bytes).strip()[:MAX_DOC_CHARS]
        if not text:
            raise ValueError("文本文件内容为空")
        return {
            "file_id": file_id,
            "filename": safe_name,
            "file_kind": "document",
            "file_size": len(raw_bytes),
            "sheet_name": "",
            "sheet_names": [],
            "header_row_idx": 0,
            "headers": [],
            "rows": [],
            "row_count": 0,
            "text_content": text,
        }

    raise ValueError("支持上传 .xlsx、.xlsm、.csv、.tsv、.docx、.txt、.md 格式文件")


def _match_header_to_field(header: str, target_table: str) -> str:
    clean = _clean_header_token(header)
    if not clean or clean in ("序号", "编号no", "no", "no.", "id", "index"):
        return ""
    table_syns = SYNONYMS.get(target_table, {})
    # 1. 精确命中同义词
    for field, alias_list in table_syns.items():
        for a in alias_list:
            if clean == a.lower():
                return field
    # 2. 包含命中（避免短词误伤：如「家长电话」不应先命中「电话」）
    ordered_fields = sorted(
        table_syns.items(),
        key=lambda kv: max(len(a) for a in kv[1]),
        reverse=True,
    )
    for field, alias_list in ordered_fields:
        for a in sorted(alias_list, key=len, reverse=True):
            al = a.lower()
            if len(al) >= 2 and al in clean:
                # 防止「家长电话」误落入本人 phone
                if field == "phone" and any(k in clean for k in ("家长", "父母", "监护", "紧急", "家庭")):
                    continue
                if field == "name" and any(k in clean for k in ("家长", "父母", "监护", "专业", "单位", "班级", "课程")):
                    continue
                return field
    return ""


def infer_table_mapping(
    filename: str,
    headers: List[str],
    rows: List[List[str]],
    preferred_target: Optional[str] = None,
) -> Dict[str, Any]:
    """根据文件名与表头，本地启发式推断目标工作台模块与各列映射关系。"""
    fn = (filename or "").lower()
    header_blob = " ".join(headers)

    scores = {"students": 0, "employment": 0, "talks": 0, "reminders": 0}
    if any(k in fn for k in ("就业", "毕业", "去向", "签约", "考研")):
        scores["employment"] += 8
    if any(k in fn for k in ("谈心", "谈话", "走访", "心理", "约谈")):
        scores["talks"] += 8
    if any(k in fn for k in ("待办", "提醒", "日程", "排期", "任务", "工作安排")):
        scores["reminders"] += 8
    if any(k in fn for k in ("学生", "花名册", "名单", "班级", "新生", "台账", "通讯录")):
        scores["students"] += 6

    if any(k in header_blob for k in ("就业", "签约", "去向", "月薪", "薪资", "行业", "录用单位")):
        scores["employment"] += 10
    if any(k in header_blob for k in ("谈话主题", "谈话内容", "谈话方式", "后续跟进", "复谈")):
        scores["talks"] += 10
    if any(k in header_blob for k in ("提醒时间", "截止时间", "待办", "优先级")):
        scores["reminders"] += 10
    if any(k in header_blob for k in ("宿舍", "寝室", "籍贯", "家长", "政治面貌", "学号")):
        scores["students"] += 6

    target = preferred_target if preferred_target in TARGET_SCHEMAS else max(scores, key=lambda k: scores[k])

    mapping: Dict[str, str] = {}
    used_fields = set()
    for h in headers:
        f = _match_header_to_field(h, target)
        if f and f not in used_fields:
            mapping[h] = f
            used_fields.add(f)
        else:
            mapping[h] = ""

    # 若文件名包含班级名（如 “23级汉语言1班花名册.xlsx”）且表中没有班级列，自动给默认班级
    defaults: Dict[str, str] = {}
    if target in ("students", "employment") and "class_name" not in used_fields:
        m_cls = re.search(r"(\d{2,4}级?[\u4e00-\u9fa5]{2,12}\d{1,2}班)", filename or "")
        if m_cls:
            defaults["class_name"] = m_cls.group(1)

    return {
        "target_table": target,
        "column_mapping": mapping,
        "default_values": defaults,
    }


def _mask_sample_cell(header: str, val: str) -> str:
    s = str(val or "").strip()
    if not s:
        return ""
    h_low = (header or "").lower()
    if re.fullmatch(r"\d{17}[\dXx]", s):
        return "[证件号已脱敏]"
    if re.fullmatch(r"1[3-9]\d{9}", s):
        return "[手机号样例]"
    if any(k in h_low for k in ("学号", "学籍", "考号")):
        return f"[学号样例({len(s)}位)]"
    if any(k in h_low for k in ("电话", "手机", "联系")):
        return "[电话样例]"
    if any(k in h_low for k in ("姓名", "家长", "监护", "紧急联系人")) or (h_low == "学生"):
        return "[姓名样例]"
    if any(k in h_low for k in ("身份证", "证件")):
        return "[证件号已脱敏]"
    if any(k in h_low for k in ("住址", "地址")):
        return "[地址样例]"
    # 兜底：替换任何嵌在备注里的手机号与身份证号
    s = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号样例]", s)
    s = re.sub(r"(?<!\d)\d{17}[\dXx](?!\d)", "[证件号已脱敏]", s)
    return s[:40]


def build_masked_table_prompt(file_rec: Dict[str, Any], privacy_mask: bool) -> str:
    """构造发给大模型的精简表格摘要（默认脱敏所有姓名/学号/电话，绝不传全表数据）。"""
    headers: List[str] = file_rec["headers"]
    rows: List[List[str]] = file_rec["rows"]
    sample_rows = rows[:3]

    lines = [
        f"【用户上传的表格文件】",
        f"- file_id: {file_rec['file_id']}",
        f"- 文件名: {file_rec['filename']}（工作表: {file_rec.get('sheet_name') or '默认'}，共 {file_rec['row_count']} 行数据）",
        f"- 原表表头({len(headers)}列): {json.dumps(headers, ensure_ascii=False)}",
    ]
    for idx, r in enumerate(sample_rows, start=1):
        shown = [
            _mask_sample_cell(headers[c], r[c]) if privacy_mask else (r[c][:40] if c < len(r) else "")
            for c in range(len(headers))
        ]
        lines.append(f"- 样例第{idx}行: {json.dumps(shown, ensure_ascii=False)}")
    if file_rec.get("text_content"):
        lines.append(f"- 附带文档摘要: {file_rec['text_content'][:400]}")
    return "\n".join(lines)


def _norm_risk(val: str) -> str:
    s = str(val or "").strip().lower()
    if s in ("high", "高危") or any(k in s for k in ("高危", "一级", "红色", "危机")):
        return "high"
    if s in ("key", "重点") or any(k in s for k in ("重点", "二级", "橙色", "预警")):
        return "key"
    if s in ("watch", "关注") or any(k in s for k in ("关注", "三级", "黄色", "困难")):
        return "watch"
    return "normal"


def _norm_date(val: str, with_time: bool = False) -> str:
    s = str(val or "").strip()
    if not s:
        return ""
    s = s.replace("年", "-").replace("月", "-").replace("日", "").replace("/", "-").replace(".", "-")
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:\s+(\d{1,2}):(\d{1,2}))?", s)
    if m:
        d_part = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        if with_time:
            hh = int(m.group(4)) if m.group(4) else 9
            mm = int(m.group(5)) if m.group(5) else 0
            return f"{d_part} {hh:02d}:{mm:02d}"
        return d_part
    return s


def _norm_salary(val: str) -> float:
    s = str(val or "").strip().lower().replace(",", "").replace("元", "").replace("/月", "")
    if not s:
        return 0.0
    mult = 1.0
    if "万" in s or "w" in s:
        mult = 10000.0
    elif "k" in s or "千" in s:
        mult = 1000.0
    m = re.search(r"\d+(?:\.\d+)?", s)
    if not m:
        return 0.0
    return round(float(m.group(0)) * mult, 2)


def _norm_emp_status(val: str) -> str:
    s = str(val or "").strip()
    if not s:
        return "待就业"
    if any(k in s for k in ("签约", "录用", "三方", "已就业", "合同")):
        return "已签约"
    if any(k in s for k in ("考研", "保研", "升学", "读研", "拟录取", "硕士")):
        return "升学考研"
    if any(k in s for k in ("出国", "出境", "留学", "境外")):
        return "出国出境"
    if any(k in s for k in ("考公", "考编", "公务员", "事业编", "选调", "入伍", "西部计划")):
        return "考公考编"
    if "创业" in s:
        return "自主创业"
    if any(k in s for k in ("自由", "灵活")):
        return "自由职业"
    if any(k in s for k in ("待就业", "未就业", "求职", "暂缓")):
        return "待就业"
    return s


def _extract_row_dict(
    headers: List[str],
    row: List[str],
    column_mapping: Dict[str, str],
    default_values: Dict[str, str],
) -> Tuple[Dict[str, str], List[str]]:
    rec: Dict[str, str] = {k: str(v or "").strip() for k, v in (default_values or {}).items() if v is not None}
    extra_notes: List[str] = []
    for idx, h in enumerate(headers):
        target_field = str((column_mapping or {}).get(h) or "").strip()
        if not target_field:
            continue
        val = row[idx].strip() if idx < len(row) else ""
        if not val:
            continue
        if target_field == "__append_notes__":
            extra_notes.append(f"{h}: {val}")
        else:
            if rec.get(target_field) and target_field in ("notes", "content", "special_tags"):
                rec[target_field] = f"{rec[target_field]}；{val}"
            else:
                rec[target_field] = val
    return rec, extra_notes


def execute_bulk_import(
    conn,
    file_rec: Dict[str, Any],
    target_table: str,
    column_mapping: Dict[str, str],
    default_values: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """按确认后的字段映射将完整本地表格批量导入对应工作台数据表。"""
    if target_table not in TARGET_SCHEMAS:
        raise ValueError(f"不支持的导入目标模块：{target_table}")

    headers: List[str] = file_rec["headers"]
    rows: List[List[str]] = file_rec["rows"]
    defaults = default_values or {}

    inserted = 0
    updated = 0
    skipped = 0

    if target_table == "students":
        fields = [
            "student_no", "name", "gender", "grade", "major", "class_name", "dorm",
            "phone", "hometown", "political_status", "parent_name", "parent_phone",
            "hobbies", "specialties", "risk_level", "special_tags", "notes",
        ]
        for row in rows:
            rec, extra = _extract_row_dict(headers, row, column_mapping, defaults)
            sno = rec.get("student_no", "").strip()
            name = rec.get("name", "").strip()
            if not sno or not name:
                skipped += 1
                continue
            if extra:
                rec["notes"] = (f"{rec.get('notes', '')} | " if rec.get("notes") else "") + "；".join(extra)
            rec["risk_level"] = _norm_risk(rec.get("risk_level", "")) if rec.get("risk_level") else ""

            clear_tombstone(conn, "student", sno)
            existing = conn.execute("SELECT * FROM students WHERE student_no = ?", (sno,)).fetchone()
            if existing:
                merged = {}
                for f in fields:
                    nv = rec.get(f, "").strip()
                    if f == "notes" and nv:
                        old_n = (existing["notes"] or "").strip()
                        merged[f] = old_n if nv in old_n else (f"{old_n}\n{nv}".strip() if old_n else nv)
                    else:
                        merged[f] = nv if nv else (existing[f] or "")
                if not merged["risk_level"]:
                    merged["risk_level"] = existing["risk_level"] or "normal"
                conn.execute(
                    """
                    UPDATE students SET
                        name=?, gender=?, grade=?, major=?, class_name=?, dorm=?, phone=?,
                        hometown=?, political_status=?, parent_name=?, parent_phone=?,
                        hobbies=?, specialties=?, risk_level=?, special_tags=?, notes=?,
                        updated_at=datetime('now', 'localtime')
                    WHERE student_no=?
                    """,
                    (
                        merged["name"], merged["gender"], merged["grade"], merged["major"],
                        merged["class_name"], merged["dorm"], merged["phone"], merged["hometown"],
                        merged["political_status"], merged["parent_name"], merged["parent_phone"],
                        merged["hobbies"], merged["specialties"], merged["risk_level"],
                        merged["special_tags"], merged["notes"], sno,
                    ),
                )
                updated += 1
            else:
                conn.execute(
                    """
                    INSERT INTO students (
                        student_no, name, gender, grade, major, class_name, dorm, phone,
                        hometown, political_status, parent_name, parent_phone,
                        hobbies, specialties, risk_level, special_tags, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sno, name, rec.get("gender", ""), rec.get("grade", ""), rec.get("major", ""),
                        rec.get("class_name", ""), rec.get("dorm", ""), rec.get("phone", ""),
                        rec.get("hometown", ""), rec.get("political_status", ""),
                        rec.get("parent_name", ""), rec.get("parent_phone", ""),
                        rec.get("hobbies", ""), rec.get("specialties", ""),
                        rec.get("risk_level", "") or "normal",
                        rec.get("special_tags", ""), rec.get("notes", ""),
                    ),
                )
                inserted += 1

        summary = f"学生台账导入完成：新增 {inserted} 人，更新 {updated} 人" + (f"，跳过不完整行 {skipped} 条" if skipped else "")
        return {"entity": "students", "inserted": inserted, "updated": updated, "skipped": skipped, "summary": summary}

    if target_table == "employment":
        for row in rows:
            rec, extra = _extract_row_dict(headers, row, column_mapping, defaults)
            name = rec.get("name", "").strip()
            sno = rec.get("student_no", "").strip()
            if not name:
                skipped += 1
                continue
            if extra:
                rec["notes"] = (f"{rec.get('notes', '')} | " if rec.get("notes") else "") + "；".join(extra)
            status = _norm_emp_status(rec.get("status", ""))
            salary = _norm_salary(rec.get("salary", ""))
            cls = rec.get("class_name", "").strip()

            existing = None
            if sno:
                existing = conn.execute("SELECT * FROM employment WHERE student_no = ?", (sno,)).fetchone()
            if not existing:
                existing = conn.execute(
                    "SELECT * FROM employment WHERE name = ? AND class_name = ?", (name, cls)
                ).fetchone()

            if existing:
                def pick_e(f: str):
                    nv = rec.get(f, "").strip()
                    return nv if nv else (existing[f] or "")

                conn.execute(
                    """
                    UPDATE employment SET
                        student_no=?, name=?, class_name=?, major=?, status=?, employer=?,
                        industry=?, city=?, salary=?, contact=?, notes=?,
                        updated_at=datetime('now', 'localtime')
                    WHERE id=?
                    """,
                    (
                        sno or existing["student_no"] or "",
                        name,
                        pick_e("class_name"),
                        pick_e("major"),
                        status if rec.get("status") else (existing["status"] or "待就业"),
                        pick_e("employer"),
                        pick_e("industry"),
                        pick_e("city"),
                        salary if rec.get("salary") else (existing["salary"] or 0.0),
                        pick_e("contact"),
                        pick_e("notes"),
                        existing["id"],
                    ),
                )
                updated += 1
            else:
                conn.execute(
                    """
                    INSERT INTO employment (
                        student_no, name, class_name, major, status, employer,
                        industry, city, salary, contact, notes, sync_uid
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sno, name, cls, rec.get("major", ""), status, rec.get("employer", ""),
                        rec.get("industry", ""), rec.get("city", ""), salary,
                        rec.get("contact", ""), rec.get("notes", ""), uuid.uuid4().hex,
                    ),
                )
                inserted += 1

        summary = f"毕业就业统计导入完成：新增 {inserted} 条，更新 {updated} 条" + (f"，跳过空行 {skipped} 条" if skipped else "")
        return {"entity": "employment", "inserted": inserted, "updated": updated, "skipped": skipped, "summary": summary}

    if target_table == "talks":
        risk_days = _get_risk_days(conn)
        valid_methods = {"面谈", "宿舍走访", "电话", "微信", "家长沟通"}
        touched_ids = set()
        for row in rows:
            rec, extra = _extract_row_dict(headers, row, column_mapping, defaults)
            sno = rec.get("student_no", "").strip()
            sname = rec.get("student_name", "").strip()
            stu = None
            if sno:
                stu = conn.execute("SELECT id, name FROM students WHERE student_no = ?", (sno,)).fetchone()
            if not stu and sname:
                hits = conn.execute("SELECT id, name FROM students WHERE name = ?", (sname,)).fetchall()
                if len(hits) == 1:
                    stu = hits[0]
            if not stu:
                skipped += 1
                continue

            topic = rec.get("topic", "").strip() or "表格导入谈话记录"
            content = rec.get("content", "").strip()
            if extra:
                content = (f"{content}\n" if content else "") + "；".join(extra)
            talk_date = _norm_date(rec.get("talk_date", "")) or date.today().strftime("%Y-%m-%d")
            method = rec.get("method", "").strip()
            if method not in valid_methods:
                method = "面谈"
            risk = _norm_risk(rec.get("risk_level", "")) if rec.get("risk_level") else "normal"
            next_date = _norm_date(rec.get("next_talk_date", ""))
            if not next_date and risk in risk_days:
                next_date = _calc_next_date(talk_date, risk, risk_days)

            conn.execute(
                """
                INSERT INTO talks (
                    student_id, talk_date, method, topic, content, follow_up,
                    risk_level, next_talk_date, sync_uid, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
                """,
                (
                    stu["id"], talk_date, method, topic, content,
                    rec.get("follow_up", "").strip(), risk, next_date, uuid.uuid4().hex,
                ),
            )
            touched_ids.add(stu["id"])
            inserted += 1

        for sid in touched_ids:
            _sync_student_risk(conn, sid)

        summary = f"谈心谈话批量导入完成：新增 {inserted} 条" + (f"，未匹配学生跳过 {skipped} 条" if skipped else "")
        return {"entity": "talks", "inserted": inserted, "updated": 0, "skipped": skipped, "summary": summary}

    # reminders
    for row in rows:
        rec, extra = _extract_row_dict(headers, row, column_mapping, defaults)
        title = rec.get("title", "").strip()
        if not title:
            skipped += 1
            continue
        content = rec.get("content", "").strip()
        if extra:
            content = (f"{content}\n" if content else "") + "；".join(extra)
        remind_at = _norm_date(rec.get("remind_at", ""), with_time=True) or f"{date.today().strftime('%Y-%m-%d')} 09:00"
        pri_raw = rec.get("priority", "").strip().lower()
        priority = "high" if any(k in pri_raw for k in ("高", "重要", "紧急", "high")) else ("low" if any(k in pri_raw for k in ("低", "一般", "low")) else "normal")
        rep_raw = rec.get("repeat_type", "").strip().lower()
        repeat_type = "daily" if ("天" in rep_raw or rep_raw == "daily") else ("weekly" if ("周" in rep_raw or rep_raw == "weekly") else ("monthly" if ("月" in rep_raw or rep_raw == "monthly") else "once"))

        conn.execute(
            """
            INSERT INTO reminders (title, content, remind_at, repeat_type, priority, sync_uid, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
            """,
            (title, content, remind_at, repeat_type, priority, uuid.uuid4().hex),
        )
        inserted += 1

    summary = f"待办提醒批量导入完成：新增 {inserted} 条" + (f"，跳过空行 {skipped} 条" if skipped else "")
    return {"entity": "reminders", "inserted": inserted, "updated": 0, "skipped": skipped, "summary": summary}
