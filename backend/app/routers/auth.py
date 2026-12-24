from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from app.services import auth as auth_svc

router = APIRouter(prefix="/api/auth", tags=["auth"])


class UnlockPayload(BaseModel):
    password: str


class SetupLockPayload(BaseModel):
    current_password: str = ""
    new_password: str
    hint: str = ""
    auto_lock_minutes: int = 15


class DisableLockPayload(BaseModel):
    current_password: str


class PrefsPayload(BaseModel):
    hint: str = ""
    auto_lock_minutes: int = 15


@router.get("/status")
def get_auth_status(request: Request):
    cfg = auth_svc.get_lock_config()
    enabled = auth_svc.is_lock_enabled()
    token = request.cookies.get(auth_svc.COOKIE_NAME, "")
    unlocked = (not enabled) or auth_svc.is_session_valid(token)
    return {
        "enabled": enabled,
        "unlocked": unlocked,
        "hint": cfg.get("privacy_password_hint", "") if enabled else "",
        "auto_lock_minutes": int(cfg.get("privacy_auto_lock_minutes") or 15),
        "teacher_name": cfg.get("teacher_name", "韩老师"),
        "theme": cfg.get("theme", "academic-blue"),
    }


@router.post("/unlock")
def unlock(payload: UnlockPayload, response: Response):
    if not auth_svc.is_lock_enabled():
        return {"ok": True}

    remain = auth_svc.check_lockout()
    if remain > 0:
        raise HTTPException(status_code=429, detail=f"密码连续输错次数过多，请 {remain} 秒后再试")

    if not auth_svc.verify_password(payload.password):
        wait_sec = auth_svc.record_failed_attempt()
        if wait_sec > 0:
            raise HTTPException(status_code=429, detail=f"密码错误次数过多，已暂时锁定 {wait_sec} 秒")
        raise HTTPException(status_code=401, detail="密码不正确，请重试")

    auth_svc.reset_failed_attempts()
    token = auth_svc.issue_session()
    response.set_cookie(
        key=auth_svc.COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return {"ok": True}


@router.post("/lock")
def lock(request: Request, response: Response):
    token = request.cookies.get(auth_svc.COOKIE_NAME, "")
    auth_svc.revoke_session(token)
    response.delete_cookie(key=auth_svc.COOKIE_NAME, path="/")
    return {"ok": True}


@router.post("/setup")
def setup_or_change_password(payload: SetupLockPayload, response: Response):
    pwd = payload.new_password.strip()
    if len(pwd) < 4:
        raise HTTPException(status_code=400, detail="隐私密码长度至少为 4 位")
    if len(pwd) > 64:
        raise HTTPException(status_code=400, detail="隐私密码长度不能超过 64 位")

    if auth_svc.is_lock_enabled():
        if not auth_svc.verify_password(payload.current_password):
            raise HTTPException(status_code=403, detail="当前原密码验证失败")

    auth_svc.revoke_all_sessions()
    auth_svc.set_password(pwd, hint=payload.hint, auto_lock_minutes=payload.auto_lock_minutes)
    # 设置完成后自动为当前浏览器签发会话，避免自己刚改完马上被踢出
    token = auth_svc.issue_session()
    response.set_cookie(
        key=auth_svc.COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return {"ok": True}


@router.post("/prefs")
def update_prefs(payload: PrefsPayload):
    if not auth_svc.is_lock_enabled():
        raise HTTPException(status_code=400, detail="请先开启隐私密码锁")
    auth_svc.update_lock_prefs(payload.hint, payload.auto_lock_minutes)
    return {"ok": True}


@router.post("/disable")
def disable_password(payload: DisableLockPayload, response: Response):
    if not auth_svc.is_lock_enabled():
        return {"ok": True}
    if not auth_svc.verify_password(payload.current_password):
        raise HTTPException(status_code=403, detail="当前密码不正确，无法关闭密码锁")
    auth_svc.disable_lock()
    response.delete_cookie(key=auth_svc.COOKIE_NAME, path="/")
    return {"ok": True}
