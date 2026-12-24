@echo off
cd /d "%~dp0"

if not exist "backend\.venv\Scripts\pythonw.exe" (
    echo [首次运行] 正在初始化 Python 环境并安装依赖，请稍候...
    python -m venv backend\.venv
    if errorlevel 1 (
        echo [错误] 未检测到 Python，请先安装 Python 3.10 或更高版本。
        pause
        exit /b 1
    )
    backend\.venv\Scripts\pip install -r backend\requirements.txt
)

start "" "%~dp0backend\.venv\Scripts\pythonw.exe" "%~dp0backend\launcher.py"
