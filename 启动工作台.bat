@echo off
chcp 65001 >nul
title 辅导员个人工作台
cd /d "%~dp0"

echo ============================================
echo        正在启动 辅导员个人工作台
echo ============================================
echo.

:: 检测 8765 端口是否已经在运行（例如已开启开机自启），若在运行直接打开浏览器
netstat -ano | findstr ":8765 " | findstr "LISTENING" >nul
if %errorlevel%==0 (
    echo [提示] 工作台服务已在后台运行，正在为你打开浏览器...
    start "" "http://127.0.0.1:8765"
    timeout /t 2 /nobreak >nul
    exit /b 0
)

if not exist "backend\.venv\Scripts\python.exe" (
    echo [首次启动] 正在创建 Python 虚拟环境并安装依赖，请稍候...
    python -m venv backend\.venv
    backend\.venv\Scripts\pip install -r backend\requirements.txt
)

echo [启动中] 本地服务运行在 http://127.0.0.1:8765
echo [提示] 关闭本窗口将停止工作台服务；如已设置开机自启则无需保持本窗口。
echo.

:: 延迟 2 秒等待后端完全就绪后再自动打开浏览器，避免首次访问白屏
start /b cmd /c "timeout /t 2 /nobreak >nul & start \"\" \"http://127.0.0.1:8765\""

cd backend
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
pause
