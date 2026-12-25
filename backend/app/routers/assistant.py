import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.database import _ensure_ai_tables, db_session
from app.services.ai_client import get_ai_config, get_vision_config, is_text_only_model
from app.services.assistant_service import (
    confirm_and_execute_action,
    process_chat_turn,
    save_uploaded_file,
)
from app.services.file_parser import TARGET_SCHEMAS, infer_table_mapping

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


class ChatPayload(BaseModel):
    session_id: Optional[int] = None
    message: str = ""
    images: List[str] = []
    file_ids: List[str] = []


class ConfirmActionPayload(BaseModel):
    message_id: Optional[int] = None
    action_id: str = ""
    action_type: str
    data: Dict[str, Any]


class DismissActionPayload(BaseModel):
    message_id: int
    action_id: str


@router.get("/status")
def assistant_status():
    cfg = get_ai_config()
    vcfg = get_vision_config()
    can_vision = bool(vcfg["api_key"] or vcfg["base_url"].startswith(("http://127.0.0.1", "http://localhost"))) and (
        vcfg["separate"] or not is_text_only_model(vcfg["model"])
    )
    return {
        "has_ai_key": bool(cfg["api_key"] or cfg["base_url"].startswith(("http://127.0.0.1", "http://localhost"))),
        "model": cfg["model"],
        "provider": cfg["provider"],
        "can_vision": can_vision,
        "vision_model": vcfg["model"],
        "privacy_mask": cfg["privacy_mask"],
    }


@router.get("/schemas")
def assistant_schemas():
    return {"schemas": TARGET_SCHEMAS}


@router.post("/files/upload")
async def upload_assistant_file(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        return save_uploaded_file(file.filename or "未命名文件", raw)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件解析失败：{e}")


class RematchPayload(BaseModel):
    target_table: str


@router.post("/files/{file_id}/rematch")
def rematch_uploaded_file(file_id: str, payload: RematchPayload):
    if payload.target_table not in TARGET_SCHEMAS:
        raise HTTPException(status_code=400, detail="不支持的目标模块")
    with db_session() as conn:
        _ensure_ai_tables(conn)
        row = conn.execute(
            "SELECT filename, headers_json, rows_json FROM ai_uploaded_files WHERE file_id = ?",
            (file_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="文件记录不存在")
    headers = json.loads(row["headers_json"] or "[]")
    rows = json.loads(row["rows_json"] or "[]")
    return infer_table_mapping(row["filename"], headers, rows, preferred_target=payload.target_table)


@router.get("/sessions")
def list_sessions():
    with db_session() as conn:
        _ensure_ai_tables(conn)
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT id, title, created_at, updated_at FROM ai_sessions ORDER BY updated_at DESC, id DESC LIMIT 30"
            ).fetchall()
        ]
    return {"items": rows}


@router.get("/sessions/{session_id}/messages")
def get_session_messages(session_id: int):
    with db_session() as conn:
        _ensure_ai_tables(conn)
        rows = conn.execute(
            "SELECT * FROM ai_messages WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "role": r["role"],
            "content": r["content"],
            "images": json.loads(r["images_json"] or "[]"),
            "files": json.loads(r["files_json"] or "[]") if "files_json" in r.keys() else [],
            "actions": json.loads(r["actions_json"] or "[]"),
            "masked_notice": r["masked_notice"] or "",
            "created_at": r["created_at"],
        })
    return {"items": items}


@router.delete("/sessions/{session_id}")
def delete_session(session_id: int):
    with db_session() as conn:
        _ensure_ai_tables(conn)
        conn.execute("DELETE FROM ai_sessions WHERE id = ?", (session_id,))
    return {"ok": True}


@router.post("/chat")
def send_chat(payload: ChatPayload):
    try:
        return process_chat_turn(
            session_id=payload.session_id,
            user_text=payload.message,
            images=payload.images,
            file_ids=payload.file_ids,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI 助手处理异常：{e}")


@router.post("/actions/confirm")
def confirm_action(payload: ConfirmActionPayload):
    try:
        return confirm_and_execute_action(
            message_id=payload.message_id,
            action_id=payload.action_id,
            action_type=payload.action_type,
            data=payload.data,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/actions/dismiss")
def dismiss_action(payload: DismissActionPayload):
    with db_session() as conn:
        _ensure_ai_tables(conn)
        row = conn.execute("SELECT actions_json FROM ai_messages WHERE id = ?", (payload.message_id,)).fetchone()
        if row:
            acts = json.loads(row["actions_json"] or "[]")
            for a in acts:
                if a.get("action_id") == payload.action_id:
                    a["status"] = "dismissed"
            conn.execute(
                "UPDATE ai_messages SET actions_json = ? WHERE id = ?",
                (json.dumps(acts, ensure_ascii=False), payload.message_id),
            )
    return {"ok": True}
