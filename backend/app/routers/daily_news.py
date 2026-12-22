from datetime import date
from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.database import db_session
from app.services.ai_client import has_ai_key
from app.services.content_generator import generate_daily_news

router = APIRouter(prefix="/api/daily-news", tags=["daily-news"])


class RefreshPayload(BaseModel):
    push_date: str = ""
    force: bool = True


@router.get("")
def list_daily_news(push_date: str = Query(default="")):
    target = push_date or date.today().strftime("%Y-%m-%d")
    with db_session() as conn:
        items = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM daily_news WHERE push_date = ? ORDER BY news_type ASC, id ASC",
                (target,),
            ).fetchall()
        ]
        dates = [
            r["push_date"]
            for r in conn.execute(
                "SELECT DISTINCT push_date FROM daily_news ORDER BY push_date DESC LIMIT 30"
            ).fetchall()
        ]
    hotspots = [x for x in items if x["news_type"] == "hotspot"]
    ideology = [x for x in items if x["news_type"] == "ideology"]
    return {
        "push_date": target,
        "dates": dates,
        "hotspots": hotspots,
        "ideology": ideology,
        "has_ai_key": has_ai_key(),
    }


@router.post("/refresh")
def refresh_daily_news(payload: RefreshPayload):
    target = payload.push_date or date.today().strftime("%Y-%m-%d")
    return generate_daily_news(target, force=payload.force)


@router.post("/{news_id}/read")
def mark_read(news_id: int):
    with db_session() as conn:
        conn.execute("UPDATE daily_news SET is_read = 1 WHERE id = ?", (news_id,))
    return {"ok": True}
