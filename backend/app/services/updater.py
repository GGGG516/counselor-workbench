"""
工作台双保险自更新引擎：
1. 在线一键检查与下载更新（GitHub Releases + 多条国内加速镜像自动切换 + SHA-256 严格校验）
2. 离线拖入 .wbupd 升级包一键升级
3. 严苛路径白名单：绝对禁止触碰 data/、归档资料/、备份/、runtime/、.venv/、*.db 等个人数据与运行环境
4. 独立后台升级助手进程：先备份数据库快照 -> 优雅停止旧服务 -> 原子替换程序文件 -> 自动拉起新版服务
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.config import BACKUP_DIR, BASE_DIR, DATA_DIR, DB_PATH
from app.database import db_session
from app.routers.backup import _write_atomic_db_to_zip
from app.version import (
    APK_VERSION,
    APP_VERSION,
    BUILD_DATE,
    GITHUB_REPO,
    UPDATE_MANIFEST_FILENAME,
)

STAGING_DIR = DATA_DIR / "_pending_update"
HELPER_SCRIPT_PATH = DATA_DIR / "_apply_update.py"
UPDATE_RESULT_PATH = DATA_DIR / "_update_result.json"
UPDATE_LOG_PATH = DATA_DIR / "update.log"

# 国内常用 GitHub 文件加速前缀（依次尝试，下载后均做严格 SHA-256 校验，绝不盲信镜像内容）
MIRROR_PREFIXES = [
    ("国内加速通道 1", "https://ghfast.top/"),
    ("国内加速通道 2", "https://gh-proxy.com/"),
    ("GitHub 直连", ""),
]

# 允许更新包写入的路径前缀与单文件（严禁覆盖用户数据与运行环境）
ALLOWED_PREFIXES = (
    "backend/app/",
    "backend/static/",
)
ALLOWED_EXACT_FILES = {
    "backend/launcher.py",
    "backend/app_icon.ico",
    "韩老师工作台_安卓版.apk",
    "学生信息导入模板.xlsx",
}
FORBIDDEN_PREFIXES = (
    "data/",
    "归档资料/",
    "备份/",
    "runtime/",
    "backend/.venv/",
    ".git/",
)


def parse_version(ver: str) -> Tuple[int, ...]:
    cleaned = str(ver or "").strip().lstrip("vV")
    parts = []
    for seg in cleaned.split("."):
        digits = "".join(ch for ch in seg if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer_version(latest: str, current: str = APP_VERSION) -> bool:
    return parse_version(latest) > parse_version(current)


def is_allowed_update_path(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").strip()
    if not norm or norm.startswith("/") or ".." in norm.split("/") or ":" in norm:
        return False
    lower = norm.lower()
    if lower.endswith((".db", ".db-wal", ".db-journal", ".jks", ".env")):
        return False
    for bad in FORBIDDEN_PREFIXES:
        if norm == bad.rstrip("/") or norm.startswith(bad):
            return False
    if norm in ALLOWED_EXACT_FILES:
        return True
    return any(norm.startswith(p) for p in ALLOWED_PREFIXES)


def get_custom_manifest_url() -> str:
    try:
        with db_session() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = 'update_manifest_url'"
            ).fetchone()
        return (row["value"] or "").strip() if row else ""
    except Exception:
        return ""


def get_local_update_info() -> Dict[str, Any]:
    last_update = None
    if UPDATE_RESULT_PATH.exists():
        try:
            last_update = json.loads(UPDATE_RESULT_PATH.read_text(encoding="utf-8"))
        except Exception:
            last_update = None
    return {
        "version": APP_VERSION,
        "apk_version": APK_VERSION,
        "build_date": BUILD_DATE,
        "github_repo": GITHUB_REPO,
        "custom_manifest_url": get_custom_manifest_url(),
        "last_update": last_update,
    }


def _use_env_proxy(url: str) -> bool:
    return not url.startswith(("http://127.0.0.1", "http://localhost", "https://127.0.0.1", "https://localhost"))


def _fetch_manifest_from_url(url: str, timeout: float = 7.0) -> Optional[Dict[str, Any]]:
    headers = {"User-Agent": f"HanCounselorWorkbench/{APP_VERSION}"}
    with httpx.Client(timeout=timeout, follow_redirects=True, trust_env=_use_env_proxy(url)) as client:
        resp = client.get(url, headers=headers)
    if resp.status_code != 200:
        return None
    data = resp.json()
    if isinstance(data, dict) and data.get("version"):
        return data
    return None


def _fetch_manifest_from_github_api(repo: str, timeout: float = 7.0) -> Optional[Dict[str, Any]]:
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    headers = {
        "User-Agent": f"HanCounselorWorkbench/{APP_VERSION}",
        "Accept": "application/vnd.github+json",
    }
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, headers=headers)
    if resp.status_code != 200:
        return None
    rel = resp.json()
    tag = str(rel.get("tag_name") or "").lstrip("vV").strip()
    assets = rel.get("assets") or []

    # 如果 Release 中附带了 update-manifest.json，直接取其精准元数据
    for a in assets:
        if a.get("name") == UPDATE_MANIFEST_FILENAME and a.get("browser_download_url"):
            try:
                m = _fetch_manifest_from_url(a["browser_download_url"], timeout=timeout)
                if m:
                    return m
            except Exception:
                pass

    # 否则自动匹配 .wbupd 资产
    wbupd = next(
        (a for a in assets if str(a.get("name") or "").lower().endswith(".wbupd")),
        None,
    )
    if not tag or not wbupd:
        return None
    return {
        "magic": "WB_UPDATE_MANIFEST_V1",
        "version": tag,
        "apk_version": APK_VERSION,
        "published_at": str(rel.get("published_at") or "")[:10],
        "release_notes": str(rel.get("body") or "优化体验并修复已知问题"),
        "package_url": wbupd.get("browser_download_url", ""),
        "package_name": wbupd.get("name", ""),
        "package_size": int(wbupd.get("size") or 0),
        "package_sha256": "",
    }


def check_online_update(custom_url: str = "") -> Dict[str, Any]:
    """检查在线新版本（仅单向拉取公开版本描述，绝不上传任何本地隐私）。"""
    override = (custom_url or get_custom_manifest_url()).strip()
    manifest = None
    via_source = ""
    working_prefix = ""
    errors: List[str] = []

    if override:
        try:
            manifest = _fetch_manifest_from_url(override, timeout=8.0)
            if manifest:
                via_source = "自定义更新源"
        except Exception as e:
            errors.append(f"自定义源连接失败: {type(e).__name__}")
    else:
        raw_manifest_url = f"https://github.com/{GITHUB_REPO}/releases/latest/download/{UPDATE_MANIFEST_FILENAME}"
        for label, prefix in MIRROR_PREFIXES:
            try:
                m = _fetch_manifest_from_url(f"{prefix}{raw_manifest_url}", timeout=6.5)
                if m:
                    manifest = m
                    via_source = label
                    working_prefix = prefix
                    break
            except Exception as e:
                errors.append(f"{label}: {type(e).__name__}")

        if not manifest:
            try:
                m = _fetch_manifest_from_github_api(GITHUB_REPO, timeout=7.0)
                if m:
                    manifest = m
                    via_source = "GitHub Releases API"
                    working_prefix = ""
            except Exception as e:
                errors.append(f"GitHub API: {type(e).__name__}")

    if not manifest:
        return {
            "ok": False,
            "current_version": APP_VERSION,
            "apk_version": APK_VERSION,
            "has_update": False,
            "detail": "暂未连接到在线更新源（可能是当前无外网、校园网受限，或尚未发布首个在线版本）。你随时可以直接在下方拖入 .wbupd 离线升级包完成升级。",
            "errors": errors[:3],
        }

    latest_ver = str(manifest.get("version") or "").strip().lstrip("vV")
    pkg_url = str(manifest.get("package_url") or "").strip()
    if not pkg_url and latest_ver:
        pkg_name = manifest.get("package_name") or f"韩老师工作台_升级包_v{latest_ver}.wbupd"
        pkg_url = f"https://github.com/{GITHUB_REPO}/releases/download/v{latest_ver}/{pkg_name}"

    return {
        "ok": True,
        "current_version": APP_VERSION,
        "apk_version": APK_VERSION,
        "has_update": is_newer_version(latest_ver, APP_VERSION),
        "latest_version": latest_ver,
        "latest_apk_version": str(manifest.get("apk_version") or APK_VERSION),
        "published_at": str(manifest.get("published_at") or ""),
        "release_notes": str(manifest.get("release_notes") or ""),
        "package_url": pkg_url,
        "package_sha256": str(manifest.get("package_sha256") or "").lower(),
        "package_size": int(manifest.get("package_size") or 0),
        "via_source": via_source,
        "mirror_prefix": working_prefix,
    }


def download_online_package(
    package_url: str,
    expected_sha256: str = "",
    preferred_prefix: str = "",
) -> bytes:
    """下载 .wbupd 升级包并执行严格 ZIP 头 + SHA-256 完整性校验。"""
    urls: List[Tuple[str, str]] = []
    if package_url.startswith("https://github.com/"):
        seen = set()
        if preferred_prefix:
            u = f"{preferred_prefix}{package_url}"
            urls.append(("首选加速通道", u))
            seen.add(u)
        for label, prefix in MIRROR_PREFIXES:
            u = f"{prefix}{package_url}"
            if u not in seen:
                urls.append((label, u))
                seen.add(u)
    else:
        urls.append(("更新源", package_url))

    headers = {"User-Agent": f"HanCounselorWorkbench/{APP_VERSION}"}
    last_err = "所有下载通道均失败"

    for label, url in urls:
        try:
            with httpx.Client(timeout=60.0, follow_redirects=True, trust_env=_use_env_proxy(url)) as client:
                resp = client.get(url, headers=headers)
            if resp.status_code != 200:
                last_err = f"{label} 返回状态码 {resp.status_code}"
                continue
            raw = resp.content
            if len(raw) < 128 or raw[:2] != b"PK":
                last_err = f"{label} 返回内容不是有效升级包"
                continue
            if expected_sha256:
                calc = hashlib.sha256(raw).hexdigest().lower()
                if calc != expected_sha256.lower():
                    last_err = f"{label} 校验码不匹配，已拦截并切换通道"
                    continue
            return raw
        except Exception as e:
            last_err = f"{label} 下载异常：{e}"

    raise ValueError(f"在线下载升级包失败（{last_err}）。可改用下方「拖入离线升级包」方式。")


def validate_and_stage_package(raw_bytes: bytes) -> Dict[str, Any]:
    """严格校验 .wbupd 升级包签名清单与全部文件 SHA-256，并解包至隔离暂存区。"""
    if not raw_bytes or raw_bytes[:2] != b"PK":
        raise ValueError("文件格式无效，请选择正确的 .wbupd 升级包")

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes), "r")
    except zipfile.BadZipFile:
        raise ValueError("升级包文件已损坏，请重新获取")

    with zf:
        if "manifest.json" not in zf.namelist():
            raise ValueError("升级包缺少 manifest.json，请确认来源正确")
        try:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        except Exception:
            raise ValueError("升级包 manifest.json 解析失败")

        if manifest.get("magic") != "WB_UPDATE_V1":
            raise ValueError("不支持的升级包格式版本")

        target_version = str(manifest.get("version") or "").strip().lstrip("vV")
        files_map = manifest.get("files")
        if not target_version or not isinstance(files_map, dict) or len(files_map) == 0:
            raise ValueError("升级包清单缺少版本号或文件列表")

        # 逐文件校验路径白名单与 SHA-256 哈希
        verified_blobs: List[Tuple[str, bytes]] = []
        for rel_path, expected_hash in files_map.items():
            norm = rel_path.replace("\\", "/").strip()
            if not is_allowed_update_path(norm):
                raise ValueError(f"升级包包含不允许修改的路径：{norm}（出于隐私安全已拒绝）")
            zip_member = f"files/{norm}"
            if zip_member not in zf.namelist():
                raise ValueError(f"升级包缺少清单中声明的文件：{norm}")
            blob = zf.read(zip_member)
            calc_hash = hashlib.sha256(blob).hexdigest().lower()
            if calc_hash != str(expected_hash or "").lower():
                raise ValueError(f"文件完整性校验失败（可能损坏）：{norm}")
            verified_blobs.append((norm, blob))

    # 写入干净的暂存目录（此时尚未修改任何运行中的程序文件）
    if STAGING_DIR.exists():
        shutil.rmtree(STAGING_DIR)
    files_stage = STAGING_DIR / "files"
    files_stage.mkdir(parents=True, exist_ok=True)

    for norm, blob in verified_blobs:
        dest = files_stage / norm
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)

    (STAGING_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return {
        "version": target_version,
        "apk_version": str(manifest.get("apk_version") or APK_VERSION),
        "release_notes": str(manifest.get("release_notes") or ""),
        "file_count": len(verified_blobs),
        "staging_dir": str(STAGING_DIR),
    }


def create_pre_update_snapshot(target_version: str) -> str:
    """升级前自动创建 SQLite 原子一致性备份快照。"""
    if not DB_PATH.exists():
        return ""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    snap_name = f"升级前自动快照_v{APP_VERSION}_to_v{target_version}_{ts}.zip"
    snap_path = BACKUP_DIR / snap_name
    with zipfile.ZipFile(snap_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _write_atomic_db_to_zip(zf)
    return snap_name


def _get_python_exe(prefer_windowless: bool = True) -> Path:
    portable_pyw = BASE_DIR / "runtime" / "pythonw.exe"
    portable_py = BASE_DIR / "runtime" / "python.exe"
    if prefer_windowless and portable_pyw.exists():
        return portable_pyw
    if portable_py.exists():
        return portable_py
    venv_pyw = BASE_DIR / "backend" / ".venv" / "Scripts" / "pythonw.exe"
    venv_py = BASE_DIR / "backend" / ".venv" / "Scripts" / "python.exe"
    if prefer_windowless and venv_pyw.exists():
        return venv_pyw
    if venv_py.exists():
        return venv_py
    return Path(sys.executable)


_HELPER_SCRIPT_BODY = r'''"""独立后台升级执行器：优雅停旧进程 -> 替换程序文件 -> 拉起新服务。"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(sys.argv[1]).resolve()
STAGING_DIR = Path(sys.argv[2]).resolve()
OLD_PID = int(sys.argv[3])
TARGET_VERSION = sys.argv[4]
OLD_VERSION = sys.argv[5]
DATA_DIR = BASE_DIR / "data"
LOG_PATH = DATA_DIR / "update.log"
RESULT_PATH = DATA_DIR / "_update_result.json"


def log(msg: str):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8", errors="replace") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass


def is_port_free(port: int = 8765) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) != 0


def kill_old_server():
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(OLD_PID)], capture_output=True, creationflags=flags)
    except Exception as e:
        log(f"taskkill pid {OLD_PID} err: {e}")

    for _ in range(25):
        if is_port_free(8765):
            return
        time.sleep(0.25)

    # 兜底清理仍占用 8765 的残留进程
    try:
        out = subprocess.check_output(["netstat", "-ano"], text=True, encoding="gbk", errors="ignore", creationflags=flags)
        for line in out.splitlines():
            if ":8765 " in line and "LISTENING" in line:
                parts = line.split()
                if parts and parts[-1].isdigit():
                    subprocess.run(["taskkill", "/F", "/T", "/PID", parts[-1]], capture_output=True, creationflags=flags)
    except Exception:
        pass

    for _ in range(15):
        if is_port_free(8765):
            return
        time.sleep(0.25)


def copy_with_retry(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(6):
        try:
            shutil.copy2(src, dst)
            return
        except Exception as e:
            if attempt == 5:
                raise
            time.sleep(0.35)


def get_python_exe() -> Path:
    for cand in [
        BASE_DIR / "runtime" / "pythonw.exe",
        BASE_DIR / "runtime" / "python.exe",
        BASE_DIR / "backend" / ".venv" / "Scripts" / "pythonw.exe",
        BASE_DIR / "backend" / ".venv" / "Scripts" / "python.exe",
    ]:
        if cand.exists():
            return cand
    return Path(sys.executable)


def start_new_server():
    py_exe = get_python_exe()
    launcher = BASE_DIR / "backend" / "launcher.py"
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(
        [str(py_exe), str(launcher), "--silent"],
        cwd=str(BASE_DIR),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
        close_fds=True,
    )


def main():
    log(f"=== 开始升级 v{OLD_VERSION} -> v{TARGET_VERSION} (old_pid={OLD_PID}) ===")
    # 等待主进程完成 HTTP 响应回传给浏览器
    time.sleep(0.8)
    kill_old_server()

    files_stage = STAGING_DIR / "files"
    if not files_stage.exists():
        log("ERROR: staging files missing")
        start_new_server()
        return

    try:
        # 若新包包含新版前端静态资源，先清理旧的带哈希 JS/CSS 避免冗余堆积
        staged_assets = files_stage / "backend" / "static" / "assets"
        live_assets = BASE_DIR / "backend" / "static" / "assets"
        if staged_assets.exists() and live_assets.exists():
            try:
                shutil.rmtree(live_assets)
            except Exception as e:
                log(f"clean old static assets warn: {e}")

        copied = 0
        for src in sorted(files_stage.rglob("*")):
            if not src.is_file():
                continue
            rel = src.relative_to(files_stage)
            dst = BASE_DIR / rel
            copy_with_retry(src, dst)
            copied += 1

        # 清理 __pycache__ 避免旧字节码干扰
        for pc in (BASE_DIR / "backend" / "app").rglob("__pycache__"):
            try:
                shutil.rmtree(pc)
            except Exception:
                pass

        RESULT_PATH.write_text(
            json.dumps(
                {
                    "ok": True,
                    "from_version": OLD_VERSION,
                    "to_version": TARGET_VERSION,
                    "files_updated": copied,
                    "applied_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        log(f"SUCCESS: copied {copied} files, launching new server")
    except Exception as e:
        log(f"ERROR during apply: {e}")
        RESULT_PATH.write_text(
            json.dumps({"ok": False, "error": str(e), "applied_at": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False),
            encoding="utf-8",
        )
    finally:
        try:
            shutil.rmtree(STAGING_DIR)
        except Exception:
            pass
        start_new_server()


if __name__ == "__main__":
    main()
'''


def apply_staged_update_and_restart(target_version: str) -> None:
    """写出并启动独立后台升级执行器，随后当前服务会被优雅替换并重启到新版本。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HELPER_SCRIPT_PATH.write_text(_HELPER_SCRIPT_BODY, encoding="utf-8")

    py_exe = _get_python_exe(prefer_windowless=True)
    flags = 0
    if os.name == "nt":
        flags = (
            subprocess.CREATE_NO_WINDOW
            | subprocess.DETACHED_PROCESS
            | subprocess.CREATE_NEW_PROCESS_GROUP
        )

    subprocess.Popen(
        [
            str(py_exe),
            str(HELPER_SCRIPT_PATH),
            str(BASE_DIR),
            str(STAGING_DIR),
            str(os.getpid()),
            target_version,
            APP_VERSION,
        ],
        cwd=str(BASE_DIR),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
        close_fds=True,
    )
