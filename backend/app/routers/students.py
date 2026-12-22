import io
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import BaseModel

from app.database import db_session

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


@router.get("/template/download")
def download_template():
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
            "阅读、羽毛球", "公文写作、演讲", "正常", "", "班长，学习成绩优异",
        ],
        [
            "2023010102", "林清欢", "女", "2023级", "汉语言文学", "23级汉语言1班",
            "西区5栋218", "13800003333", "浙江杭州", "共青团员", "林女士", "13900004444",
            "绘画、音乐", "海报设计、新媒体排版", "关注", "经济困难", "建议关注期中压力与助学金进展",
        ],
    ]
    for row in examples:
        ws.append(row)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = quote("学生基本信息导入模板.xlsx")
    return StreamingResponse(
        buf,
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


@router.post("/import")
async def import_students(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式的 Excel 文件")
    content = await file.read()
    try:
        wb = load_workbook(io.BytesIO(content), data_only=True)
        ws = wb.active
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"无法解析 Excel 文件：{e}")

    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        raise HTTPException(status_code=400, detail="表格中没有可导入的数据行")

    header_row = [str(c).strip() if c is not None else "" for c in rows[0]]
    label_to_field = {label: field for field, label in EXCEL_COLUMNS}
    # 兼容常见别名
    label_to_field.update({
        "联系电话": "phone",
        "手机号": "phone",
        "电话": "phone",
        "宿舍号": "dorm",
        "寝室": "dorm",
        "家长电话": "parent_phone",
        "风险等级": "risk_level",
        "爱好": "hobbies",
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
    with db_session() as conn:
        exists = conn.execute("SELECT id FROM students WHERE id = ?", (student_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="学生不存在")
        dup = conn.execute(
            "SELECT id FROM students WHERE student_no = ? AND id != ?",
            (payload.student_no.strip(), student_id),
        ).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail="该学号已被其他学生使用")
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
                payload.student_no.strip(), payload.name.strip(), payload.gender, payload.grade,
                payload.major, payload.class_name, payload.dorm, payload.phone,
                payload.hometown, payload.political_status, payload.parent_name,
                payload.parent_phone, payload.hobbies, payload.specialties,
                payload.risk_level, payload.special_tags, payload.notes, student_id,
            ),
        )
    return {"ok": True}


@router.delete("/{student_id}")
def delete_student(student_id: int):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="学生不存在")
    return {"ok": True}
