from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.database import db_session

router = APIRouter(prefix="/api/reminders", tags=["reminders"])


class ReminderPayload(BaseModel):
    title: str
    content: str = ""
    remind_at: str  # YYYY-MM-DD HH:MM
    repeat_type: str = "once"  # once | daily | weekly | monthly
    priority: str = "normal"  # low | normal | high


def _advance_time(remind_at: str, repeat_type: str) -> str:
    try:
        dt = datetime.strptime(remind_at, "%Y-%m-%d %H:%M")
    except ValueError:
        return remind_at
    if repeat_type == "daily":
        dt = dt + timedelta(days=1)
    elif repeat_type == "weekly":
        dt = dt + timedelta(days=7)
    elif repeat_type == "monthly":
        month = dt.month + 1
        year = dt.year
        if month > 12:
            month = 1
            year += 1
        day = min(dt.day, 28)
        dt = dt.replace(year=year, month=month, day=day)
    return dt.strftime("%Y-%m-%d %H:%M")


@router.get("")
def list_reminders(status: str = Query(default="all")):
    with db_session() as conn:
        sql = "SELECT * FROM reminders"
        if status == "pending":
            sql += " WHERE is_done = 0"
        elif status == "done":
            sql += " WHERE is_done = 1"
        sql += " ORDER BY is_done ASC, remind_at ASC, id DESC"
        items = [dict(r) for r in conn.execute(sql).fetchall()]
    return {"items": items}


@router.get("/due")
def get_due_reminders():
    """返回已到提醒时间、未完成且尚未在当前时间点弹过窗的提醒。"""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    with db_session() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT * FROM reminders
                WHERE is_done = 0
                  AND remind_at <= ?
                  AND (last_notified_at = '' OR last_notified_at < remind_at)
                ORDER BY remind_at ASC
                """,
                (now_str,),
            ).fetchall()
        ]
        for r in rows:
            conn.execute(
                "UPDATE reminders SET last_notified_at = ? WHERE id = ?",
                (now_str, r["id"]),
            )
    return {"items": rows, "now": now_str}


@router.post("")
def create_reminder(payload: ReminderPayload):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="提醒标题不能为空")
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO reminders (title, content, remind_at, repeat_type, priority)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.title.strip(),
                payload.content,
                payload.remind_at.strip(),
                payload.repeat_type,
                payload.priority,
            ),
        )
        new_id = cur.lastrowid
    return {"ok": True, "id": new_id}


@router.put("/{reminder_id}")
def update_reminder(reminder_id: int, payload: ReminderPayload):
    with db_session() as conn:
        cur = conn.execute(
            """
            UPDATE reminders
            SET title=?, content=?, remind_at=?, repeat_type=?, priority=?
            WHERE id=?
            """,
            (
                payload.title.strip(),
                payload.content,
                payload.remind_at.strip(),
                payload.repeat_type,
                payload.priority,
                reminder_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="提醒不存在")
    return {"ok": True}


@router.post("/{reminder_id}/toggle")
def toggle_reminder(reminder_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="提醒不存在")
        row = dict(row)
        if row["is_done"] == 0 and row["repeat_type"] in ("daily", "weekly", "monthly"):
            # 周期性提醒勾选完成时，自动顺延到下一个周期，保持未完成状态
            next_time = _advance_time(row["remind_at"], row["repeat_type"])
            conn.execute(
                "UPDATE reminders SET remind_at = ?, last_notified_at = '' WHERE id = ?",
                (next_time, reminder_id),
            )
            return {"ok": True, "advanced_to": next_time, "is_done": 0}
        new_state = 0 if row["is_done"] else 1
        conn.execute("UPDATE reminders SET is_done = ? WHERE id = ?", (new_state, reminder_id))
    return {"ok": True, "is_done": new_state}


@router.delete("/{reminder_id}")
def delete_reminder(reminder_id: int):
    with db_session() as conn:
        cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="提醒不存在")
    return {"ok": True}
