import uuid
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.database import db_session, record_tombstone
from app.services.ai_client import chat_completion, has_ai_key

router = APIRouter(prefix="/api/media", tags=["media"])


class MediaPayload(BaseModel):
    platform: str = "xiaohongshu"  # xiaohongshu | wechat
    title: str
    topic_tag: str = ""
    status: str = "idea"  # idea | draft | scheduled | published
    publish_date: str = ""
    content_md: str = ""
    views: int = 0
    likes: int = 0
    collects: int = 0
    comments: int = 0
    fans_gained: int = 0
    notes: str = ""


class AIAssistPayload(BaseModel):
    platform: str = "xiaohongshu"
    task: str = "titles"  # titles | draft | polish | ideas
    topic: str
    content: str = ""


@router.get("")
def list_media(
    platform: str = Query(default=""),
    status: str = Query(default=""),
    q: str = Query(default=""),
):
    with db_session() as conn:
        sql = "SELECT * FROM media_contents WHERE 1=1"
        params = []
        if platform.strip():
            sql += " AND platform = ?"
            params.append(platform.strip())
        if status.strip():
            sql += " AND status = ?"
            params.append(status.strip())
        if q.strip():
            like = f"%{q.strip()}%"
            sql += " AND (title LIKE ? OR topic_tag LIKE ? OR content_md LIKE ?)"
            params.extend([like] * 3)
        sql += " ORDER BY updated_at DESC, id DESC"
        items = [dict(r) for r in conn.execute(sql, params).fetchall()]
    return {"items": items, "has_ai_key": has_ai_key()}


@router.get("/stats")
def media_stats():
    with db_session() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM media_contents ORDER BY publish_date ASC, id ASC").fetchall()]

    totals = {
        "count": len(rows),
        "published": sum(1 for r in rows if r["status"] == "published"),
        "views": sum(r["views"] or 0 for r in rows),
        "likes": sum(r["likes"] or 0 for r in rows),
        "collects": sum(r["collects"] or 0 for r in rows),
        "fans_gained": sum(r["fans_gained"] or 0 for r in rows),
    }

    by_platform = {"xiaohongshu": 0, "wechat": 0}
    for r in rows:
        p = r["platform"] or "xiaohongshu"
        by_platform[p] = by_platform.get(p, 0) + 1

    trend = [
        {
            "label": (r["publish_date"] or r["created_at"][:10]) + " " + r["title"][:8],
            "views": r["views"] or 0,
            "likes": r["likes"] or 0,
            "collects": r["collects"] or 0,
            "fans_gained": r["fans_gained"] or 0,
        }
        for r in rows
        if r["status"] == "published" or (r["views"] or 0) > 0
    ][-12:]

    return {"totals": totals, "by_platform": by_platform, "trend": trend}


@router.post("")
def create_media(payload: MediaPayload):
    if not payload.title.strip():
        raise HTTPException(status_code=400, detail="标题不能为空")
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO media_contents (
                platform, title, topic_tag, status, publish_date, content_md,
                views, likes, collects, comments, fans_gained, notes, sync_uid
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.platform, payload.title.strip(), payload.topic_tag, payload.status,
                payload.publish_date, payload.content_md, payload.views, payload.likes,
                payload.collects, payload.comments, payload.fans_gained, payload.notes,
                uuid.uuid4().hex,
            ),
        )
        new_id = cur.lastrowid
    return {"ok": True, "id": new_id}


@router.put("/{item_id}")
def update_media(item_id: int, payload: MediaPayload):
    with db_session() as conn:
        cur = conn.execute(
            """
            UPDATE media_contents SET
                platform=?, title=?, topic_tag=?, status=?, publish_date=?, content_md=?,
                views=?, likes=?, collects=?, comments=?, fans_gained=?, notes=?,
                updated_at=datetime('now', 'localtime')
            WHERE id=?
            """,
            (
                payload.platform, payload.title.strip(), payload.topic_tag, payload.status,
                payload.publish_date, payload.content_md, payload.views, payload.likes,
                payload.collects, payload.comments, payload.fans_gained, payload.notes, item_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="内容不存在")
    return {"ok": True}


@router.delete("/{item_id}")
def delete_media(item_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT sync_uid FROM media_contents WHERE id = ?", (item_id,)).fetchone()
        if row and row["sync_uid"]:
            record_tombstone(conn, "media", row["sync_uid"])
        conn.execute("DELETE FROM media_contents WHERE id = ?", (item_id,))
    return {"ok": True}


@router.post("/ai-assist")
def ai_assist(payload: AIAssistPayload):
    """AI 自媒体创作辅助：仅基于用户主动输入的公开主题，严格不包含任何学生隐私。"""
    if not payload.topic.strip() and not payload.content.strip():
        raise HTTPException(status_code=400, detail="请输入主题或正文内容")

    platform_name = "小红书图文笔记" if payload.platform == "xiaohongshu" else "微信公众号文章"
    task_map = {
        "ideas": f"请围绕「{payload.topic}」方向，为一名高校辅导员博主策划 6 个既专业合规又有高互动潜力的{platform_name}选题，每个选题附带 1 句话切入角度（严禁涉及真实学生隐私）。",
        "titles": f"请为主题「{payload.topic}」生成 8 个适合{platform_name}的吸睛且符合高校教师正面形象的备选标题，按风格分类。",
        "draft": f"请围绕主题「{payload.topic}」撰写一篇{platform_name}初稿。要求：真诚干货、结构清晰、有小标题与结尾互动提问；如为小红书请附带 5 个推荐话题标签。注意完全脱敏、不涉及具体学生信息。",
        "polish": f"请帮我润色以下{platform_name}草稿，使其更有可读性与传播力，同时保持高校辅导员专业得体的语态：\n\n{payload.content or payload.topic}",
    }
    user_prompt = task_map.get(payload.task, task_map["draft"])

    try:
        result = chat_completion(
            [
                {
                    "role": "system",
                    "content": "你是懂高校教育与新媒体运营的内容顾问，擅长帮助辅导员创作积极向上、专业实用的职场与成长内容，严格遵守隐私脱敏与正向引导原则。",
                },
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.8,
            max_tokens=2200,
        )
        return {"ok": True, "result": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
