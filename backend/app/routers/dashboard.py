from datetime import date
from fastapi import APIRouter

from app.database import db_session
from app.routers.archive import recent_files, _count_files
from app.routers.talks import get_talk_reminders
from app.routers.employment import EMPLOYED_STATUSES
from app.config import ARCHIVE_DIR

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def get_dashboard():
    today = date.today().strftime("%Y-%m-%d")
    with db_session() as conn:
        student_total = conn.execute("SELECT COUNT(*) AS cnt FROM students").fetchone()["cnt"]
        risk_rows = conn.execute(
            "SELECT risk_level, COUNT(*) AS cnt FROM students GROUP BY risk_level"
        ).fetchall()
        risk_map = {r["risk_level"]: r["cnt"] for r in risk_rows}
        talk_total = conn.execute("SELECT COUNT(*) AS cnt FROM talks").fetchone()["cnt"]

        emp_rows = conn.execute("SELECT status FROM employment").fetchall()
        emp_total = len(emp_rows)
        emp_done = sum(1 for r in emp_rows if r["status"] in EMPLOYED_STATUSES)
        emp_rate = round((emp_done / emp_total) * 100, 1) if emp_total else 0.0

        pending_reminders_total = conn.execute(
            "SELECT COUNT(*) AS cnt FROM reminders WHERE is_done = 0"
        ).fetchone()["cnt"]

        reminders = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM reminders WHERE is_done = 0 ORDER BY remind_at ASC LIMIT 6"
            ).fetchall()
        ]

        hotspots = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM daily_news WHERE push_date = ? AND news_type = 'hotspot' ORDER BY id ASC LIMIT 4",
                (today,),
            ).fetchall()
        ]
        ideologies = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM daily_news WHERE push_date = ? AND news_type = 'ideology' ORDER BY id ASC LIMIT 2",
                (today,),
            ).fetchall()
        ]
        news = hotspots + ideologies
        if not news:
            # 展示最近一次推送（按分类均衡）
            latest_row = conn.execute(
                "SELECT push_date FROM daily_news ORDER BY push_date DESC LIMIT 1"
            ).fetchone()
            if latest_row:
                ld = latest_row["push_date"]
                hotspots = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM daily_news WHERE push_date = ? AND news_type = 'hotspot' ORDER BY id ASC LIMIT 4",
                        (ld,),
                    ).fetchall()
                ]
                ideologies = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM daily_news WHERE push_date = ? AND news_type = 'ideology' ORDER BY id ASC LIMIT 2",
                        (ld,),
                    ).fetchall()
                ]
                news = hotspots + ideologies

        quiz_row = conn.execute(
            "SELECT quiz_date, title, score, submitted_at, source_mode FROM daily_quizzes WHERE quiz_date = ?",
            (today,),
        ).fetchone()

        quick_links = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM quick_links ORDER BY sort_order ASC, id ASC LIMIT 8"
            ).fetchall()
        ]

    all_talk_reminders = get_talk_reminders()["items"]
    overdue_talk_count = sum(1 for r in all_talk_reminders if r.get("overdue"))
    talk_reminders = all_talk_reminders[:6]
    recent = recent_files(limit=6)["items"]
    archive_files = _count_files(ARCHIVE_DIR)

    return {
        "today": today,
        "stats": {
            "student_total": student_total,
            "risk_high": risk_map.get("high", 0),
            "risk_key": risk_map.get("key", 0),
            "risk_watch": risk_map.get("watch", 0),
            "risk_normal": risk_map.get("normal", 0),
            "talk_total": talk_total,
            "due_talk_count": len(all_talk_reminders),
            "overdue_talk_count": overdue_talk_count,
            "emp_total": emp_total,
            "emp_done": emp_done,
            "emp_rate": emp_rate,
            "archive_files": archive_files,
            "pending_reminders": pending_reminders_total,
        },
        "talk_reminders": talk_reminders,
        "reminders": reminders,
        "news": news,
        "today_quiz": dict(quiz_row) if quiz_row else None,
        "recent_files": recent,
        "quick_links": quick_links,
    }
