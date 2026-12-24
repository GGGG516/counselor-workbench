@echo off
cd /d "%~dp0"
if exist "backend\.venv\Scripts\pythonw.exe" (
    "%~dp0backend\.venv\Scripts\pythonw.exe" "%~dp0backend\launcher.py" --stop
) else (
    python "%~dp0backend\launcher.py" --stop
)
