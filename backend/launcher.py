import ctypes
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
DATA_DIR = BASE_DIR / "data"
PID_FILE = DATA_DIR / "server.pid"
LOG_FILE = DATA_DIR / "server.log"
URL = "http://127.0.0.1:8765"


def _read_app_version() -> str:
    try:
        vfile = BACKEND_DIR / "app" / "version.py"
        if vfile.exists():
            for line in vfile.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("APP_VERSION"):
                    return line.split("=", 1)[1].strip().strip("\"'")
    except Exception:
        pass
    return "1.5.0"


OPEN_URL = f"{URL}/?v={_read_app_version()}"
HEALTH_URL = f"{URL}/api/health"


def show_message(title: str, text: str, error: bool = False):
    try:
        flag = 0x10 if error else 0x40
        ctypes.windll.user32.MessageBoxW(0, text, title, flag)
    except Exception:
        print(f"[{title}] {text}")


def is_server_ready(timeout: float = 1.2) -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                return data.get("status") == "ok"
    except Exception:
        return False
    return False


def get_python_executable(prefer_windowless: bool = True) -> Path:
    portable_pyw = BASE_DIR / "runtime" / "pythonw.exe"
    portable_py = BASE_DIR / "runtime" / "python.exe"
    if prefer_windowless and portable_pyw.exists():
        return portable_pyw
    if portable_py.exists():
        return portable_py
    venv_pyw = BACKEND_DIR / ".venv" / "Scripts" / "pythonw.exe"
    venv_py = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"
    if prefer_windowless and venv_pyw.exists():
        return venv_pyw
    if venv_py.exists():
        return venv_py
    return Path(sys.executable)


def start_backend():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    py_exe = get_python_executable(prefer_windowless=True)

    creationflags = 0
    if os.name == "nt":
        creationflags = (
            subprocess.CREATE_NO_WINDOW
            | subprocess.DETACHED_PROCESS
            | subprocess.CREATE_NEW_PROCESS_GROUP
        )

    log_f = open(LOG_FILE, "a", encoding="utf-8", errors="replace")
    log_f.write(f"\n=== 启动工作台 {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
    log_f.flush()

    proc = subprocess.Popen(
        [
            str(py_exe),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8765",
        ],
        cwd=str(BACKEND_DIR),
        stdout=log_f,
        stderr=log_f,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
        close_fds=True,
    )
    try:
        PID_FILE.write_text(str(proc.pid), encoding="utf-8")
    except Exception:
        pass
    return proc


def stop_backend():
    killed = False
    # 1. 按 PID 文件停止
    if PID_FILE.exists():
        try:
            pid = int(PID_FILE.read_text(encoding="utf-8").strip())
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            killed = True
        except Exception:
            pass
        try:
            PID_FILE.unlink()
        except Exception:
            pass

    # 2. 若仍有监听 8765 的残留进程，一并清理
    if is_server_ready(timeout=0.8):
        try:
            out = subprocess.check_output(
                ["netstat", "-ano"],
                text=True,
                encoding="gbk",
                errors="ignore",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            for line in out.splitlines():
                if ":8765 " in line and "LISTENING" in line:
                    parts = line.split()
                    if parts and parts[-1].isdigit():
                        subprocess.run(
                            ["taskkill", "/F", "/T", "/PID", parts[-1]],
                            capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                        )
                        killed = True
        except Exception:
            pass

    return killed


def reset_privacy_password():
    """忘记密码时由本机管理员通过命令行重置密码锁（不删任何业务数据）。"""
    import sqlite3

    db_path = DATA_DIR / "workbench.db"
    if not db_path.exists():
        show_message("重置隐私密码", "未找到本地数据库，当前未设置隐私密码。")
        return
    conn = sqlite3.connect(str(db_path))
    try:
        for k, v in {
            "privacy_lock_enabled": "0",
            "privacy_password_hash": "",
            "privacy_password_salt": "",
            "privacy_password_hint": "",
        }.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )
        conn.commit()
    finally:
        conn.close()
    show_message("重置成功", "已清除隐私密码锁（你的学生信息、谈心谈话与归档文件均完好保留）。\n刷新浏览器即可进入工作台。")


def main():
    args = set(sys.argv[1:])

    if "--reset-password" in args:
        reset_privacy_password()
        return

    if "--stop" in args:
        stop_backend()
        if "--quiet" not in args:
            show_message("韩老师的辅导员工作台", "工作台后台服务已停止。")
        return

    silent = "--silent" in args

    if is_server_ready():
        if not silent:
            webbrowser.open(OPEN_URL)
        return

    try:
        start_backend()
    except Exception as e:
        if not silent:
            show_message("启动失败", f"无法启动本地工作台服务：\n{e}\n\n日志：{LOG_FILE}", error=True)
        sys.exit(1)

    # 等待服务就绪（最多 20 秒）
    for _ in range(80):
        if is_server_ready(timeout=0.5):
            if not silent:
                webbrowser.open(OPEN_URL)
            return
        time.sleep(0.25)

    if not silent:
        show_message(
            "启动超时",
            f"工作台服务启动耗时过长或失败，请查看日志文件：\n{LOG_FILE}",
            error=True,
        )
    sys.exit(1)


if __name__ == "__main__":
    main()
