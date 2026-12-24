import io
import re
import uuid
from collections import Counter, defaultdict
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import BaseModel

from app.database import db_session, record_tombstone

router = APIRouter(prefix="/api/employment", tags=["employment"])

EMPLOYED_STATUSES = {"已签约", "升学考研", "出国出境", "考公考编", "自由职业", "自主创业"}

EMP_COLUMNS = [
    ("student_no", "学号"),
    ("name", "姓名"),
    ("class_name", "班级"),
    ("major", "专业"),
    ("status", "就业去向"),
    ("employer", "就业单位/院校"),
    ("industry", "行业类别"),
    ("city", "就业地区"),
    ("salary", "月薪(元)"),
    ("contact", "联系方式"),
    ("notes", "备注"),
]


class EmploymentPayload(BaseModel):
    student_no: str = ""
    name: str
    class_name: str = ""
    major: str = ""
    status: str = "待就业"
    employer: str = ""
    industry: str = ""
    city: str = ""
    salary: float = 0
    contact: str = ""
    notes: str = ""


def _cell_to_str(val) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val).strip()


def _style_header(ws, headers):
    fill = PatternFill(start_color="25578A", end_color="25578A", fill_type="solid")
    font = Font(color="FFFFFF", bold=True, size=11)
    for idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=idx, value=title)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[cell.column_letter].width = max(14, len(title) * 2 + 4)
    ws.row_dimensions[1].height = 26


@router.get("")
def list_employment(
    q: str = Query(default=""),
    status: str = Query(default=""),
    class_name: str = Query(default=""),
):
    with db_session() as conn:
        sql = "SELECT * FROM employment WHERE 1=1"
        params = []
        if q.strip():
            like = f"%{q.strip()}%"
            sql += " AND (name LIKE ? OR student_no LIKE ? OR employer LIKE ? OR industry LIKE ? OR city LIKE ?)"
            params.extend([like] * 5)
        if status.strip():
            sql += " AND status = ?"
            params.append(status.strip())
        if class_name.strip():
            sql += " AND class_name = ?"
            params.append(class_name.strip())
        sql += " ORDER BY class_name, student_no, id DESC"
        items = [dict(r) for r in conn.execute(sql, params).fetchall()]
        classes = [
            r["class_name"]
            for r in conn.execute(
                "SELECT DISTINCT class_name FROM employment WHERE class_name != '' ORDER BY class_name"
            ).fetchall()
        ]
    return {"items": items, "classes": classes}


@router.get("/stats")
def get_employment_stats():
    with db_session() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM employment").fetchall()]

    total = len(rows)
    employed = sum(1 for r in rows if r["status"] in EMPLOYED_STATUSES)
    unemployed = total - employed
    rate = round((employed / total) * 100, 1) if total > 0 else 0.0

    status_counter = Counter(r["status"] or "待就业" for r in rows)
    industry_counter = Counter(r["industry"] for r in rows if r["industry"])
    city_counter = Counter(r["city"] for r in rows if r["city"])

    class_map = defaultdict(lambda: {"total": 0, "employed": 0})
    salaries = []
    for r in rows:
        cls = r["class_name"] or "未分班"
        class_map[cls]["total"] += 1
        if r["status"] in EMPLOYED_STATUSES:
            class_map[cls]["employed"] += 1
        if r["salary"] and r["salary"] > 0:
            salaries.append(float(r["salary"]))

    class_rates = []
    for cls, d in sorted(class_map.items()):
        class_rates.append({
            "class_name": cls,
            "total": d["total"],
            "employed": d["employed"],
            "rate": round((d["employed"] / d["total"]) * 100, 1) if d["total"] else 0.0,
        })

    avg_salary = round(sum(salaries) / len(salaries), 0) if salaries else 0

    return {
        "total": total,
        "employed": employed,
        "unemployed": unemployed,
        "rate": rate,
        "avg_salary": avg_salary,
        "by_status": [{"name": k, "value": v} for k, v in status_counter.most_common()],
        "by_industry": [{"name": k, "value": v} for k, v in industry_counter.most_common(10)],
        "by_city": [{"name": k, "value": v} for k, v in city_counter.most_common(10)],
        "by_class": class_rates,
    }


@router.get("/template/download")
def download_employment_template():
    wb = Workbook()
    ws = wb.active
    ws.title = "毕业班就业数据模板"
    _style_header(ws, [label for _, label in EMP_COLUMNS])

    ws.append([
        "2022010101", "陈思远", "22级汉语言1班", "汉语言文学", "已签约",
        "某省出版社集团", "文化传媒", "南京", 8500, "13800005555", "三方已签",
    ])
    ws.append([
        "2022010102", "周语嫣", "22级汉语言1班", "汉语言文学", "升学考研",
        "南京大学文学院", "高等教育", "南京", 0, "13800006666", "已拟录取",
    ])
    ws.append([
        "2022010103", "吴浩然", "22级汉语言2班", "汉语言文学", "待就业",
        "", "", "", 0, "13800007777", "准备秋招二批，需简历指导",
    ])

    # 预设学号(A)、联系方式(J)为文本格式，防止 Excel 自动转科学计数法
    for col_letter in ("A", "J"):
        for r_idx in range(2, 302):
            ws[f"{col_letter}{r_idx}"].number_format = "@"
    ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = quote("毕业班就业数据导入模板.xlsx")
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.post("/import")
async def import_employment(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式文件")
    content = await file.read()
    try:
        wb = load_workbook(io.BytesIO(content), data_only=True)
        ws = wb.active
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"解析失败：{e}")

    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        raise HTTPException(status_code=400, detail="没有可导入的数据行")

    header_row = [str(c).strip() if c is not None else "" for c in rows[0]]
    label_to_field = {label: field for field, label in EMP_COLUMNS}
    label_to_field.update({
        "就业单位": "employer",
        "去向": "status",
        "行业": "industry",
        "地区": "city",
        "城市": "city",
        "薪资": "salary",
        "月薪": "salary",
        "电话": "contact",
    })
    col_map = {idx: label_to_field[h] for idx, h in enumerate(header_row) if h in label_to_field}
    if "name" not in col_map.values():
        raise HTTPException(status_code=400, detail="表头至少需要包含「姓名」列")

    inserted = 0
    updated = 0
    with db_session() as conn:
        for row in rows[1:]:
            rec = {field: "" for field, _ in EMP_COLUMNS}
            rec["status"] = "待就业"
            rec["salary"] = 0.0
            for idx, field in col_map.items():
                val = row[idx] if idx < len(row) else None
                if field == "salary":
                    try:
                        if val in (None, ""):
                            rec["salary"] = 0.0
                        elif isinstance(val, (int, float)):
                            rec["salary"] = float(val)
                        else:
                            cleaned = re.sub(r"[^\d.]", "", str(val).replace(",", ""))
                            rec["salary"] = float(cleaned) if cleaned else 0.0
                    except (ValueError, TypeError):
                        rec["salary"] = 0.0
                else:
                    rec[field] = _cell_to_str(val)

            if not rec["name"]:
                continue
            if not rec["status"]:
                rec["status"] = "待就业"

            existing = None
            if rec["student_no"]:
                existing = conn.execute(
                    "SELECT id FROM employment WHERE student_no = ?", (rec["student_no"],)
                ).fetchone()

            if existing:
                conn.execute(
                    """
                    UPDATE employment SET
                        name=?, class_name=?, major=?, status=?, employer=?, industry=?,
                        city=?, salary=?, contact=?, notes=?, updated_at=datetime('now', 'localtime')
                    WHERE id=?
                    """,
                    (
                        rec["name"], rec["class_name"], rec["major"], rec["status"],
                        rec["employer"], rec["industry"], rec["city"], rec["salary"],
                        rec["contact"], rec["notes"], existing["id"],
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
                        rec["student_no"], rec["name"], rec["class_name"], rec["major"],
                        rec["status"], rec["employer"], rec["industry"], rec["city"],
                        rec["salary"], rec["contact"], rec["notes"], uuid.uuid4().hex,
                    ),
                )
                inserted += 1

    return {"ok": True, "inserted": inserted, "updated": updated}


@router.get("/export")
def export_employment():
    wb = Workbook()
    ws = wb.active
    ws.title = "毕业就业明细"
    _style_header(ws, [label for _, label in EMP_COLUMNS])

    with db_session() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM employment ORDER BY class_name, student_no").fetchall()]

    for r in rows:
        ws.append([r.get(field, "") for field, _ in EMP_COLUMNS])

    # 汇总 sheet
    ws2 = wb.create_sheet("去向汇总统计")
    _style_header(ws2, ["就业去向", "人数", "占比"])
    total = len(rows)
    for k, v in Counter(r["status"] or "待就业" for r in rows).most_common():
        pct = f"{(v / total * 100):.1f}%" if total else "0%"
        ws2.append([k, v, pct])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = quote("毕业班就业统计报表.xlsx")
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.post("")
def create_employment(payload: EmploymentPayload):
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="姓名不能为空")
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO employment (
                student_no, name, class_name, major, status, employer,
                industry, city, salary, contact, notes, sync_uid
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.student_no.strip(), payload.name.strip(), payload.class_name,
                payload.major, payload.status, payload.employer, payload.industry,
                payload.city, payload.salary, payload.contact, payload.notes, uuid.uuid4().hex,
            ),
        )
        new_id = cur.lastrowid
    return {"ok": True, "id": new_id}


@router.put("/{emp_id}")
def update_employment(emp_id: int, payload: EmploymentPayload):
    with db_session() as conn:
        cur = conn.execute(
            """
            UPDATE employment SET
                student_no=?, name=?, class_name=?, major=?, status=?, employer=?,
                industry=?, city=?, salary=?, contact=?, notes=?,
                updated_at=datetime('now', 'localtime')
            WHERE id=?
            """,
            (
                payload.student_no.strip(), payload.name.strip(), payload.class_name,
                payload.major, payload.status, payload.employer, payload.industry,
                payload.city, payload.salary, payload.contact, payload.notes, emp_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="记录不存在")
    return {"ok": True}


@router.delete("/{emp_id}")
def delete_employment(emp_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT sync_uid FROM employment WHERE id = ?", (emp_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="记录不存在")
        if row["sync_uid"]:
            record_tombstone(conn, "employment", row["sync_uid"])
        conn.execute("DELETE FROM employment WHERE id = ?", (emp_id,))
    return {"ok": True}
