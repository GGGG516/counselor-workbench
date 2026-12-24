import io
import uuid
from datetime import date, datetime, timedelta
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import BaseModel

from app.database import db_session, record_tombstone

router = APIRouter(prefix="/api/talks", tags=["talks"])

RISK_LABELS = {
    "normal": "正常",
    "watch": "关注",
    "key": "重点",
    "high": "高危",
}


class TalkPayload(BaseModel):
    student_id: int
    talk_date: str
    method: str = "面谈"
    topic: str
    content: str = ""
    follow_up: str = ""
    risk_level: str = "normal"
    next_talk_date: Optional[str] = ""


def _get_risk_days(conn) -> dict:
    rows = conn.execute(
        "SELECT key, value FROM settings WHERE key IN ('risk_days_high', 'risk_days_key', 'risk_days_watch')"
    ).fetchall()
    cfg = {r["key"]: int(r["value"]) for r in rows if str(r["value"]).isdigit()}
    return {
        "high": cfg.get("risk_days_high", 7),
        "key": cfg.get("risk_days_key", 14),
        "watch": cfg.get("risk_days_watch", 30),
    }


def _calc_next_date(talk_date_str: str, risk_level: str, risk_days: dict) -> str:
    if risk_level not in risk_days:
        return ""
    try:
        dt = datetime.strptime(talk_date_str, "%Y-%m-%d").date()
    except ValueError:
        dt = date.today()
    return (dt + timedelta(days=risk_days[risk_level])).strftime("%Y-%m-%d")


def _sync_student_risk(conn, student_id: int):
    """根据该生最新一次谈话记录同步 students.risk_level，避免修改/删除历史记录误改当前状态。"""
    latest = conn.execute(
        "SELECT risk_level FROM talks WHERE student_id = ? ORDER BY talk_date DESC, id DESC LIMIT 1",
        (student_id,),
    ).fetchone()
    if latest:
        conn.execute(
            "UPDATE students SET risk_level = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
            (latest["risk_level"], student_id),
        )


@router.get("")
def list_talks(
    q: str = Query(default=""),
    risk_level: str = Query(default=""),
    student_id: Optional[int] = Query(default=None),
):
    with db_session() as conn:
        sql = """
            SELECT t.*, s.name AS student_name, s.student_no, s.class_name, s.dorm
            FROM talks t
            JOIN students s ON s.id = t.student_id
            WHERE 1=1
        """
        params = []
        if q.strip():
            like = f"%{q.strip()}%"
            sql += " AND (s.name LIKE ? OR s.student_no LIKE ? OR t.topic LIKE ? OR t.content LIKE ?)"
            params.extend([like] * 4)
        if risk_level.strip():
            sql += " AND t.risk_level = ?"
            params.append(risk_level.strip())
        if student_id is not None:
            sql += " AND t.student_id = ?"
            params.append(student_id)

        sql += " ORDER BY t.talk_date DESC, t.id DESC"
        items = [dict(r) for r in conn.execute(sql, params).fetchall()]

        month_prefix = date.today().strftime("%Y-%m")
        month_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM talks WHERE talk_date LIKE ?", (f"{month_prefix}%",)
        ).fetchone()["cnt"]
        total_count = conn.execute("SELECT COUNT(*) AS cnt FROM talks").fetchone()["cnt"]

    return {
        "items": items,
        "summary": {
            "total": total_count,
            "this_month": month_count,
        },
    }


@router.get("/reminders")
def get_talk_reminders():
    """返回所有关注/重点/高危学生的复谈提醒状态，按紧迫度排序。"""
    today = date.today()
    with db_session() as conn:
        risk_days = _get_risk_days(conn)
        students = conn.execute(
            """
            SELECT s.id, s.student_no, s.name, s.class_name, s.dorm, s.risk_level, s.special_tags, s.notes,
                   (SELECT talk_date FROM talks t WHERE t.student_id = s.id ORDER BY talk_date DESC, id DESC LIMIT 1) AS last_talk_date,
                   (SELECT next_talk_date FROM talks t WHERE t.student_id = s.id ORDER BY talk_date DESC, id DESC LIMIT 1) AS next_talk_date,
                   (SELECT topic FROM talks t WHERE t.student_id = s.id ORDER BY talk_date DESC, id DESC LIMIT 1) AS last_topic
            FROM students s
            WHERE s.risk_level IN ('high', 'key', 'watch')
            """
        ).fetchall()

    reminders = []
    for row in students:
        item = dict(row)
        next_str = item.get("next_talk_date") or ""
        if not next_str and item.get("last_talk_date"):
            next_str = _calc_next_date(item["last_talk_date"], item["risk_level"], risk_days)

        if next_str:
            try:
                due_dt = datetime.strptime(next_str, "%Y-%m-%d").date()
                days_left = (due_dt - today).days
            except ValueError:
                days_left = 0
        else:
            # 标记了风险等级但从未谈过话，立即可复谈
            next_str = today.strftime("%Y-%m-%d")
            days_left = 0

        item["next_talk_date"] = next_str
        item["days_left"] = days_left
        item["overdue"] = days_left < 0
        item["due_soon"] = 0 <= days_left <= 3
        item["cycle_days"] = risk_days.get(item["risk_level"], 30)
        reminders.append(item)

    reminders.sort(key=lambda x: (x["days_left"], {"high": 1, "key": 2, "watch": 3}.get(x["risk_level"], 4)))
    return {"items": reminders, "risk_days": risk_days}


@router.post("")
def create_talk(payload: TalkPayload):
    if not payload.topic.strip():
        raise HTTPException(status_code=400, detail="谈话主题不能为空")
    with db_session() as conn:
        stu = conn.execute("SELECT id FROM students WHERE id = ?", (payload.student_id,)).fetchone()
        if not stu:
            raise HTTPException(status_code=404, detail="关联学生不存在")

        risk_days = _get_risk_days(conn)
        next_date = (payload.next_talk_date or "").strip()
        if not next_date and payload.risk_level in risk_days:
            next_date = _calc_next_date(payload.talk_date, payload.risk_level, risk_days)

        cur = conn.execute(
            """
            INSERT INTO talks (
                student_id, talk_date, method, topic, content, follow_up, risk_level, next_talk_date, sync_uid, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
            """,
            (
                payload.student_id, payload.talk_date, payload.method, payload.topic.strip(),
                payload.content, payload.follow_up, payload.risk_level, next_date, uuid.uuid4().hex,
            ),
        )
        # 按最新一次谈话同步该生当前关注/风险等级
        _sync_student_risk(conn, payload.student_id)
        new_id = cur.lastrowid
    return {"ok": True, "id": new_id, "next_talk_date": next_date}


@router.put("/{talk_id}")
def update_talk(talk_id: int, payload: TalkPayload):
    with db_session() as conn:
        existing = conn.execute(
            "SELECT id, student_id, talk_date, risk_level, next_talk_date FROM talks WHERE id = ?",
            (talk_id,),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="谈话记录不存在")
        old_student_id = existing["student_id"]
        old_next = (existing["next_talk_date"] or "").strip()

        risk_days = _get_risk_days(conn)
        next_date = (payload.next_talk_date or "").strip()
        risk_or_date_changed = (
            payload.risk_level != existing["risk_level"]
            or payload.talk_date != existing["talk_date"]
        )
        if payload.risk_level not in risk_days:
            # 风险等级调整为正常时，除非用户手动指定了新的复谈日期，否则清空旧复谈日期
            if not next_date or next_date == old_next:
                next_date = ""
        else:
            if not next_date or (risk_or_date_changed and next_date == old_next):
                next_date = _calc_next_date(payload.talk_date, payload.risk_level, risk_days)

        conn.execute(
            """
            UPDATE talks SET
                student_id=?, talk_date=?, method=?, topic=?, content=?, follow_up=?, risk_level=?, next_talk_date=?,
                updated_at=datetime('now', 'localtime')
            WHERE id=?
            """,
            (
                payload.student_id, payload.talk_date, payload.method, payload.topic.strip(),
                payload.content, payload.follow_up, payload.risk_level, next_date, talk_id,
            ),
        )
        _sync_student_risk(conn, payload.student_id)
        if old_student_id != payload.student_id:
            _sync_student_risk(conn, old_student_id)
    return {"ok": True, "next_talk_date": next_date}


@router.delete("/{talk_id}")
def delete_talk(talk_id: int):
    with db_session() as conn:
        existing = conn.execute("SELECT student_id, sync_uid FROM talks WHERE id = ?", (talk_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="记录不存在")
        student_id = existing["student_id"]
        if existing["sync_uid"]:
            record_tombstone(conn, "talk", existing["sync_uid"])
        conn.execute("DELETE FROM talks WHERE id = ?", (talk_id,))
        _sync_student_risk(conn, student_id)
    return {"ok": True}


@router.get("/export")
def export_talks():
    wb = Workbook()
    ws = wb.active
    ws.title = "谈心谈话台账"
    headers = ["谈话日期", "学号", "姓名", "班级", "方式", "主题", "谈话内容", "后续跟进", "风险等级", "建议下次复谈"]
    header_fill = PatternFill(start_color="25578A", end_color="25578A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    for idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=idx, value=title)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions[cell.column_letter].width = 18 if idx not in (7, 8) else 36

    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT t.*, s.student_no, s.name AS student_name, s.class_name
            FROM talks t JOIN students s ON s.id = t.student_id
            ORDER BY t.talk_date DESC, t.id DESC
            """
        ).fetchall()

    for r in rows:
        ws.append([
            r["talk_date"], r["student_no"], r["student_name"], r["class_name"],
            r["method"], r["topic"], r["content"], r["follow_up"],
            RISK_LABELS.get(r["risk_level"], "正常"), r["next_talk_date"],
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = quote("谈心谈话记录台账.xlsx")
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
