import hashlib
import hmac
import secrets
import time
from typing import Dict, Set

from app.database import db_session

# 每次进程启动生成独立会话集合：重启服务后自动重新锁屏，防止他人重启电脑直接进入
_ACTIVE_SESSIONS: Set[str] = set()
_FAILED_ATTEMPTS = 0
_LOCKOUT_UNTIL = 0.0

COOKIE_NAME = "wb_privacy_session"


def _hash_password(password: str, salt_hex: str) -> str:
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        200_000,
    )
    return dk.hex()


def get_lock_config() -> Dict[str, str]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT key, value FROM settings
            WHERE key IN (
                'privacy_lock_enabled', 'privacy_password_hash', 'privacy_password_salt',
                'privacy_password_hint', 'privacy_auto_lock_minutes', 'teacher_name', 'theme'
            )
            """
        ).fetchall()
    return {r["key"]: r["value"] for r in rows}


def is_lock_enabled() -> bool:
    cfg = get_lock_config()
    return cfg.get("privacy_lock_enabled") == "1" and bool(cfg.get("privacy_password_hash"))


def verify_password(password: str) -> bool:
    cfg = get_lock_config()
    stored_hash = cfg.get("privacy_password_hash", "")
    salt_hex = cfg.get("privacy_password_salt", "")
    if not stored_hash or not salt_hex:
        return False
    calc = _hash_password(password, salt_hex)
    return hmac.compare_digest(calc, stored_hash)


def set_password(new_password: str, hint: str = "", auto_lock_minutes: int = 15):
    salt_hex = secrets.token_hex(16)
    pwd_hash = _hash_password(new_password, salt_hex)
    with db_session() as conn:
        pairs = {
            "privacy_lock_enabled": "1",
            "privacy_password_hash": pwd_hash,
            "privacy_password_salt": salt_hex,
            "privacy_password_hint": hint.strip(),
            "privacy_auto_lock_minutes": str(max(0, int(auto_lock_minutes))),
        }
        for k, v in pairs.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )


def disable_lock():
    _ACTIVE_SESSIONS.clear()
    with db_session() as conn:
        pairs = {
            "privacy_lock_enabled": "0",
            "privacy_password_hash": "",
            "privacy_password_salt": "",
            "privacy_password_hint": "",
        }
        for k, v in pairs.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )


def update_lock_prefs(hint: str, auto_lock_minutes: int):
    with db_session() as conn:
        for k, v in {
            "privacy_password_hint": hint.strip(),
            "privacy_auto_lock_minutes": str(max(0, int(auto_lock_minutes))),
        }.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )


def issue_session() -> str:
    token = secrets.token_urlsafe(32)
    _ACTIVE_SESSIONS.add(token)
    return token


def revoke_session(token: str):
    if token:
        _ACTIVE_SESSIONS.discard(token)


def revoke_all_sessions():
    _ACTIVE_SESSIONS.clear()


def is_session_valid(token: str) -> bool:
    return bool(token) and token in _ACTIVE_SESSIONS


def check_lockout() -> int:
    """若处于错误过多冷却期，返回剩余秒数，否则返回 0。"""
    now = time.time()
    if _LOCKOUT_UNTIL > now:
        return int(_LOCKOUT_UNTIL - now) + 1
    return 0


def record_failed_attempt() -> int:
    global _FAILED_ATTEMPTS, _LOCKOUT_UNTIL
    _FAILED_ATTEMPTS += 1
    if _FAILED_ATTEMPTS >= 5:
        _LOCKOUT_UNTIL = time.time() + 30
        _FAILED_ATTEMPTS = 0
        return 30
    return 0


def reset_failed_attempts():
    global _FAILED_ATTEMPTS, _LOCKOUT_UNTIL
    _FAILED_ATTEMPTS = 0
    _LOCKOUT_UNTIL = 0.0
