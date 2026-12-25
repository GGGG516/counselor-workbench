from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.database import clear_tombstone, db_session, record_tombstone

router = APIRouter(prefix="/api/links", tags=["links"])


class LinkPayload(BaseModel):
    category: str = "常用工具"
    title: str
    url: str
    description: str = ""
    icon: str = "Link"
    sort_order: int = 100


@router.get("")
def list_links():
    with db_session() as conn:
        items = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM quick_links ORDER BY sort_order ASC, id ASC"
            ).fetchall()
        ]
    categories = []
    seen = set()
    for item in items:
        c = item["category"] or "常用工具"
        if c not in seen:
            seen.add(c)
            categories.append(c)
    return {"items": items, "categories": categories}


@router.post("")
def create_link(payload: LinkPayload):
    if not payload.title.strip() or not payload.url.strip():
        raise HTTPException(status_code=400, detail="名称和链接地址不能为空")
    url = payload.url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    with db_session() as conn:
        clear_tombstone(conn, "link", url)
        cur = conn.execute(
            """
            INSERT INTO quick_links (category, title, url, description, icon, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload.category.strip() or "常用工具",
                payload.title.strip(),
                url,
                payload.description.strip(),
                payload.icon or "Link",
                payload.sort_order,
            ),
        )
        new_id = cur.lastrowid
    return {"ok": True, "id": new_id}


@router.put("/{link_id}")
def update_link(link_id: int, payload: LinkPayload):
    url = payload.url.strip()
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    with db_session() as conn:
        cur = conn.execute(
            """
            UPDATE quick_links
            SET category=?, title=?, url=?, description=?, icon=?, sort_order=?
            WHERE id=?
            """,
            (
                payload.category.strip() or "常用工具",
                payload.title.strip(),
                url,
                payload.description.strip(),
                payload.icon or "Link",
                payload.sort_order,
                link_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="链接不存在")
    return {"ok": True}


@router.delete("/{link_id}")
def delete_link(link_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT url FROM quick_links WHERE id = ?", (link_id,)).fetchone()
        if row and row["url"]:
            record_tombstone(conn, "link", row["url"])
        cur = conn.execute("DELETE FROM quick_links WHERE id = ?", (link_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="链接不存在")
    return {"ok": True}
