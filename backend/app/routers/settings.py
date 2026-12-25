from typing import Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.database import db_session
from app.services.ai_client import (
    AI_PRESETS,
    VISION_PRESETS,
    chat_completion,
    get_ai_config,
    get_vision_config,
)
from app.services.scheduler import reschedule_daily_job

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsUpdate(BaseModel):
    values: Dict[str, str]


class TestAIPayload(BaseModel):
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
    target: Optional[str] = "main"


PROTECTED_KEYS = {
    "privacy_lock_enabled",
    "privacy_password_hash",
    "privacy_password_salt",
}


@router.get("")
def get_settings():
    with db_session() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    data = {row["key"]: row["value"] for row in rows if row["key"] not in PROTECTED_KEYS}
    key = data.get("ai_api_key", "")
    data["ai_api_key_masked"] = (
        f"{key[:4]}****{key[-4:]}" if len(key) > 8 else ("****" if key else "")
    )
    data["has_ai_key"] = bool(key.strip())
    # 不明文回传完整 API Key
    data["ai_api_key"] = ""
    vkey = data.get("ai_vision_api_key", "")
    data["ai_vision_api_key_masked"] = (
        f"{vkey[:4]}****{vkey[-4:]}" if len(vkey) > 8 else ("****" if vkey else "")
    )
    data["has_vision_key"] = bool(vkey.strip())
    data["ai_vision_api_key"] = ""
    return {"data": data, "presets": AI_PRESETS, "vision_presets": VISION_PRESETS}


@router.put("")
def update_settings(payload: SettingsUpdate):
    need_reschedule = False
    with db_session() as conn:
        for k, v in payload.values.items():
            if k in PROTECTED_KEYS:
                continue
            # 如果前端传回 __KEEP__，保持原 API Key 不变
            if k in ("ai_api_key", "ai_vision_api_key") and v == "__KEEP__":
                continue
            if k == "daily_push_time":
                need_reschedule = True
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, str(v)),
            )
    if need_reschedule:
        try:
            reschedule_daily_job()
        except Exception:
            pass
    return {"ok": True}


@router.post("/test-ai")
def test_ai_connection(payload: TestAIPayload):
    override = None
    is_vision = (payload.target or "main") == "vision"
    if is_vision or payload.api_key or payload.base_url or payload.model:
        saved = get_vision_config() if is_vision else get_ai_config()
        override = {
            "base_url": (payload.base_url or "").strip() or saved["base_url"],
            "api_key": (payload.api_key or "").strip() or saved["api_key"],
            "model": (payload.model or "").strip() or saved["model"],
        }
    try:
        reply = chat_completion(
            [{"role": "user", "content": "请回复“连接成功”四个字。"}],
            temperature=0.1,
            max_tokens=30,
            timeout=25.0,
            override_cfg=override,
        )
        return {"ok": True, "reply": reply}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
