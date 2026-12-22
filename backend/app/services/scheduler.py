import threading
from datetime import date

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.database import db_session
from app.services.content_generator import generate_daily_news, generate_daily_quiz

_scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
_JOB_ID = "daily_counselor_push"


def _run_daily_push():
    today = date.today().strftime("%Y-%m-%d")
    try:
        generate_daily_news(today, force=False)
    except Exception:
        pass
    try:
        generate_daily_quiz(today, force=False)
    except Exception:
        pass


def _parse_push_time() -> tuple[int, int]:
    try:
        with db_session() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = 'daily_push_time'"
            ).fetchone()
        val = row["value"] if row else "08:00"
        h, m = val.split(":")
        return max(0, min(23, int(h))), max(0, min(59, int(m)))
    except Exception:
        return 8, 0


def reschedule_daily_job():
    hour, minute = _parse_push_time()
    if _scheduler.get_job(_JOB_ID):
        _scheduler.remove_job(_JOB_ID)
    _scheduler.add_job(
        _run_daily_push,
        trigger=CronTrigger(hour=hour, minute=minute),
        id=_JOB_ID,
        replace_existing=True,
    )


def start_scheduler():
    if not _scheduler.running:
        reschedule_daily_job()
        _scheduler.start()
        # 启动补推：如果今天尚未生成热点/题库，后台异步补推（不阻塞启动）
        t = threading.Thread(target=_run_daily_push, daemon=True)
        t.start()


def stop_scheduler():
    if _scheduler.running:
        _scheduler.shutdown(wait=False)
