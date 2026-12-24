import csv
import io
import re
from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import BaseModel

from app.database import clear_tombstone, db_session, record_tombstone

router = APIRouter(prefix="/api/students", tags=["students"])

RISK_LABELS = {
    "normal": "正常",
    "watch": "关注",
    "key": "重点",
    "high": "高危",
}
RISK_REVERSE = {v: k for k, v in RISK_LABELS.items()}

EXCEL_COLUMNS = [
    ("student_no", "学号"),
    ("name", "姓名"),
    ("gender", "性别"),
    ("grade", "年级"),
    ("major", "专业"),
    ("class_name", "班级"),
    ("dorm", "宿舍"),
    ("phone", "本人电话"),
    ("hometown", "籍贯"),
    ("political_status", "政治面貌"),
    ("parent_name", "家长姓名"),
    ("parent_phone", "家长联系方式"),
    ("hobbies", "兴趣爱好"),
    ("specialties", "特长"),
    ("risk_level", "关注等级"),
    ("special_tags", "特殊标记"),
    ("notes", "备注"),
]


class StudentPayload(BaseModel):
    student_no: str
    name: str
    gender: str = ""
    grade: str = ""
    major: str = ""
    class_name: str = ""
    dorm: str = ""
    phone: str = ""
    hometown: str = ""
    political_status: str = ""
    parent_name: str = ""
    parent_phone: str = ""
    hobbies: str = ""
    specialties: str = ""
    risk_level: str = "normal"
    special_tags: str = ""
    notes: str = ""


class BatchDeletePayload(BaseModel):
    ids: List[int]


def _cell_to_str(val) -> str:
    """清洗 Excel 单元格值，避免数字学号/手机号被 openpyxl 读成带 .0 的浮点数。"""
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    if hasattr(val, "strftime"):
        return val.strftime("%Y-%m-%d")
    return str(val).strip()


def _style_sheet_header(ws, headers):
    header_fill = PatternFill(start_color="25578A", end_color="25578A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    for idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=idx, value=title)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[cell.column_letter].width = max(14, len(title) * 2 + 4)
    ws.row_dimensions[1].height = 26


@router.get("")
def list_students(
    q: str = Query(default=""),
    class_name: str = Query(default=""),
    risk_level: str = Query(default=""),
):
    with db_session() as conn:
        sql = """
            SELECT s.*,
                   (SELECT COUNT(*) FROM talks t WHERE t.student_id = s.id) AS talk_count,
                   (SELECT MAX(talk_date) FROM talks t WHERE t.student_id = s.id) AS last_talk_date
            FROM students s
            WHERE 1=1
        """
        params = []
        if q.strip():
            like = f"%{q.strip()}%"
            sql += """
                AND (
                    s.name LIKE ? OR s.student_no LIKE ? OR s.class_name LIKE ?
                    OR s.dorm LIKE ? OR s.hometown LIKE ? OR s.specialties LIKE ?
                    OR s.hobbies LIKE ? OR s.special_tags LIKE ?
                )
            """
            params.extend([like] * 8)
        if class_name.strip():
            sql += " AND s.class_name = ?"
            params.append(class_name.strip())
        if risk_level.strip():
            sql += " AND s.risk_level = ?"
            params.append(risk_level.strip())

        sql += """
            ORDER BY
                CASE s.risk_level
                    WHEN 'high' THEN 1
                    WHEN 'key' THEN 2
                    WHEN 'watch' THEN 3
                    ELSE 4
                END,
                s.class_name, s.student_no
        """
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]

        # 全局统计与班级选项
        summary_rows = conn.execute(
            "SELECT risk_level, COUNT(*) AS cnt FROM students GROUP BY risk_level"
        ).fetchall()
        risk_counts = {r["risk_level"]: r["cnt"] for r in summary_rows}
        total = sum(risk_counts.values())
        classes = [
            r["class_name"]
            for r in conn.execute(
                "SELECT DISTINCT class_name FROM students WHERE class_name != '' ORDER BY class_name"
            ).fetchall()
        ]

    return {
        "items": rows,
        "summary": {
            "total": total,
            "normal": risk_counts.get("normal", 0),
            "watch": risk_counts.get("watch", 0),
            "key": risk_counts.get("key", 0),
            "high": risk_counts.get("high", 0),
        },
        "classes": classes,
    }


def build_student_template_bytes() -> bytes:
    """生成标准学生基本信息导入模板（含文本防科学计数法格式与填写说明页）。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "学生基本信息模板"
    headers = [label for _, label in EXCEL_COLUMNS]
    _style_sheet_header(ws, headers)

    # 写入两条虚构示例数据，方便辅导员对照格式
    examples = [
        [
            "2023010101", "张明远", "男", "2023级", "汉语言文学", "23级汉语言1班",
            "东区3栋402", "13800001111", "江苏南京", "共青团员", "张建国", "13900002222",
            "阅读、羽毛球", "公文写作、演讲", "正常", "", "班长，学习成绩优异（示例行，可直接覆盖或删除）",
        ],
        [
            "2023010102", "林清欢", "女", "2023级", "汉语言文学", "23级汉语言1班",
            "西区5栋218", "13800003333", "浙江杭州", "共青团员", "林女士", "13900004444",
            "绘画、音乐", "海报设计、新媒体排版", "关注", "经济困难", "建议关注期中压力与助学金进展（示例行）",
        ],
    ]
    for row in examples:
        ws.append(row)

    # 预设学号(A)、本人电话(H)、家长联系方式(L)为文本格式，防止 Excel 自动转科学计数法
    for col_letter in ("A", "H", "L"):
        for r_idx in range(2, 302):
            ws[f"{col_letter}{r_idx}"].number_format = "@"
    ws.freeze_panes = "A2"

    # 附带「填写说明」工作表
    ws_guide = wb.create_sheet("填写说明")
    _style_sheet_header(ws_guide, ["字段 / 规则", "填写说明"])
    ws_guide.column_dimensions["A"].width = 24
    ws_guide.column_dimensions["B"].width = 72
    guides = [
        ("必填列", "「学号」和「姓名」为必填项，缺少学号或姓名的行会自动跳过。"),
        ("重复学号规则", "若系统中已存在相同学号，导入时会自动更新该生信息，不会产生重复档案。"),
        ("关注等级可选值", "仅限填写：正常、关注、重点、高危（留空默认按「正常」处理）。"),
        ("特殊标记", "多个标签可用中文或英文逗号分隔，如：心理关注,经济困难。"),
        ("防乱码提示", "学号、本人电话、家长联系方式已预设为文本格式，请直接在「学生基本信息模板」页录入。"),
        ("跨端通用", "本模板可直接用于电脑端工作台一键导入，也可发到手机端「韩老师工作台 App」一键导入。"),
    ]
    for g in guides:
        ws_guide.append(list(g))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/template/download")
def download_template():
    data = build_student_template_bytes()
    filename = quote("学生信息导入模板.xlsx")
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.get("/export")
def export_students():
    wb = Workbook()
    ws = wb.active
    ws.title = "学生信息台账"
    headers = [label for _, label in EXCEL_COLUMNS]
    _style_sheet_header(ws, headers)

    with db_session() as conn:
        rows = conn.execute("SELECT * FROM students ORDER BY class_name, student_no").fetchall()

    for r in rows:
        item = dict(r)
        line = []
        for field, _ in EXCEL_COLUMNS:
            val = item.get(field, "")
            if field == "risk_level":
                val = RISK_LABELS.get(val, "正常")
            line.append(val)
        ws.append(line)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = quote("学生信息台账导出.xlsx")
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


def _read_spreadsheet_rows(filename: str, content: bytes):
    lower = (filename or "").lower()
    if lower.endswith(".csv"):
        text = None
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise HTTPException(status_code=400, detail="无法识别 CSV 编码，请保存为 UTF-8 或 Excel(.xlsx) 后重试")
        return list(csv.reader(io.StringIO(text)))

    if not lower.endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 或 .csv 格式的表格文件")
    try:
        wb = load_workbook(io.BytesIO(content), data_only=True)
        ws = wb.active
        return list(ws.iter_rows(values_only=True))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"无法解析 Excel 文件：{e}")


@router.post("/import")
async def import_students(file: UploadFile = File(...)):
    content = await file.read()
    rows = _read_spreadsheet_rows(file.filename or "", content)
    if len(rows) < 2:
        raise HTTPException(status_code=400, detail="表格中没有可导入的数据行")

    header_row = [
        re.sub(r"[\*\s（(]*必填[）)]*|\*$", "", str(c).strip()) if c is not None else ""
        for c in rows[0]
    ]
    label_to_field = {label: field for field, label in EXCEL_COLUMNS}
    # 兼容常见别名
    label_to_field.update({
        "联系电话": "phone",
        "手机号": "phone",
        "手机": "phone",
        "电话": "phone",
        "学生电话": "phone",
        "宿舍号": "dorm",
        "寝室": "dorm",
        "寝室号": "dorm",
        "家长电话": "parent_phone",
        "家长手机": "parent_phone",
        "风险等级": "risk_level",
        "爱好": "hobbies",
        "个人特长": "specialties",
    })

    col_map = {}
    for idx, h in enumerate(header_row):
        if h in label_to_field:
            col_map[idx] = label_to_field[h]

    if "student_no" not in col_map.values() or "name" not in col_map.values():
        raise HTTPException(status_code=400, detail="表头必须至少包含「学号」和「姓名」两列")

    inserted = 0
    updated = 0
    skipped = 0

    with db_session() as conn:
        for row in rows[1:]:
            record = {field: "" for field, _ in EXCEL_COLUMNS}
            record["risk_level"] = "normal"
            for idx, field in col_map.items():
                val = row[idx] if idx < len(row) else None
                text = _cell_to_str(val)
                if field == "risk_level":
                    record[field] = RISK_REVERSE.get(text, text if text in RISK_LABELS else "normal")
                else:
                    record[field] = text

            if not record["student_no"] or not record["name"]:
                skipped += 1
                continue

            clear_tombstone(conn, "student", record["student_no"])
            existing = conn.execute(
                "SELECT id FROM students WHERE student_no = ?", (record["student_no"],)
            ).fetchone()
            if existing:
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
                        record["name"], record["gender"], record["grade"], record["major"],
                        record["class_name"], record["dorm"], record["phone"], record["hometown"],
                        record["political_status"], record["parent_name"], record["parent_phone"],
                        record["hobbies"], record["specialties"], record["risk_level"],
                        record["special_tags"], record["notes"], record["student_no"],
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
                        record["student_no"], record["name"], record["gender"], record["grade"],
                        record["major"], record["class_name"], record["dorm"], record["phone"],
                        record["hometown"], record["political_status"], record["parent_name"],
                        record["parent_phone"], record["hobbies"], record["specialties"],
                        record["risk_level"], record["special_tags"], record["notes"],
                    ),
                )
                inserted += 1

    return {"ok": True, "inserted": inserted, "updated": updated, "skipped": skipped}


@router.get("/{student_id}")
def get_student_detail(student_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="学生不存在")
        talks = [
            dict(t)
            for t in conn.execute(
                "SELECT * FROM talks WHERE student_id = ? ORDER BY talk_date DESC, id DESC",
                (student_id,),
            ).fetchall()
        ]
    return {"student": dict(row), "talks": talks}


@router.post("")
def create_student(payload: StudentPayload):
    if not payload.student_no.strip() or not payload.name.strip():
        raise HTTPException(status_code=400, detail="学号和姓名不能为空")
    with db_session() as conn:
        exists = conn.execute(
            "SELECT id FROM students WHERE student_no = ?", (payload.student_no.strip(),)
        ).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="该学号已存在")
        clear_tombstone(conn, "student", payload.student_no.strip())
        cur = conn.execute(
            """
            INSERT INTO students (
                student_no, name, gender, grade, major, class_name, dorm, phone,
                hometown, political_status, parent_name, parent_phone,
                hobbies, specialties, risk_level, special_tags, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.student_no.strip(), payload.name.strip(), payload.gender, payload.grade,
                payload.major, payload.class_name, payload.dorm, payload.phone,
                payload.hometown, payload.political_status, payload.parent_name,
                payload.parent_phone, payload.hobbies, payload.specialties,
                payload.risk_level, payload.special_tags, payload.notes,
            ),
        )
        new_id = cur.lastrowid
    return {"ok": True, "id": new_id}


@router.put("/{student_id}")
def update_student(student_id: int, payload: StudentPayload):
    if not payload.student_no.strip() or not payload.name.strip():
        raise HTTPException(status_code=400, detail="学号和姓名不能为空")
    new_no = payload.student_no.strip()
    with db_session() as conn:
        exists = conn.execute("SELECT id, student_no FROM students WHERE id = ?", (student_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="学生不存在")
        old_no = exists["student_no"]
        dup = conn.execute(
            "SELECT id FROM students WHERE student_no = ? AND id != ?",
            (new_no, student_id),
        ).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail="该学号已被其他学生使用")
        if old_no and old_no != new_no:
            record_tombstone(conn, "student", old_no)
        clear_tombstone(conn, "student", new_no)
        conn.execute(
            """
            UPDATE students SET
                student_no=?, name=?, gender=?, grade=?, major=?, class_name=?, dorm=?, phone=?,
                hometown=?, political_status=?, parent_name=?, parent_phone=?,
                hobbies=?, specialties=?, risk_level=?, special_tags=?, notes=?,
                updated_at=datetime('now', 'localtime')
            WHERE id=?
            """,
            (
                new_no, payload.name.strip(), payload.gender, payload.grade,
                payload.major, payload.class_name, payload.dorm, payload.phone,
                payload.hometown, payload.political_status, payload.parent_name,
                payload.parent_phone, payload.hobbies, payload.specialties,
                payload.risk_level, payload.special_tags, payload.notes, student_id,
            ),
        )
    return {"ok": True}


@router.post("/batch-delete")
def batch_delete_students(payload: BatchDeletePayload):
    ids = [int(i) for i in payload.ids if isinstance(i, int) or str(i).isdigit()]
    if not ids:
        raise HTTPException(status_code=400, detail="请先勾选需要删除的学生")
    deleted = 0
    with db_session() as conn:
        placeholders = ",".join("?" for _ in ids)
        rows = conn.execute(
            f"SELECT id, student_no FROM students WHERE id IN ({placeholders})",
            ids,
        ).fetchall()
        talk_rows = conn.execute(
            f"SELECT sync_uid FROM talks WHERE student_id IN ({placeholders})",
            ids,
        ).fetchall()
        for r in rows:
            record_tombstone(conn, "student", r["student_no"])
        for t in talk_rows:
            if t["sync_uid"]:
                record_tombstone(conn, "talk", t["sync_uid"])
        cur = conn.execute(f"DELETE FROM students WHERE id IN ({placeholders})", ids)
        deleted = cur.rowcount
    return {"ok": True, "deleted": deleted}


@router.delete("/{student_id}")
def delete_student(student_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT student_no FROM students WHERE id = ?", (student_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="学生不存在")
        talk_rows = conn.execute(
            "SELECT sync_uid FROM talks WHERE student_id = ?", (student_id,)
        ).fetchall()
        record_tombstone(conn, "student", row["student_no"])
        for t in talk_rows:
            if t["sync_uid"]:
                record_tombstone(conn, "talk", t["sync_uid"])
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
    return {"ok": True}
