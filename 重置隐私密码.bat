@echo off
cd /d "%~dp0"
echo ============================================================
echo   [隐私密码重置工具]（不会删除你的学生数据或归档资料）
echo ============================================================
echo.
set /p confirm=确认要清除当前隐私密码锁吗？输入 Y 并回车确认：
if /i not "%confirm%"=="Y" (
    echo 已取消操作。
    pause
    exit /b 0
)
"%~dp0backend\.venv\Scripts\pythonw.exe" "%~dp0backend\launcher.py" --reset-password
