@echo off
chcp 65001 >nul
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\辅导员个人工作台.lnk"
if exist "%STARTUP%" (
    del /f /q "%STARTUP%"
    echo [已完成] 已取消开机自启。
) else (
    echo [提示] 当前未设置开机自启。
)
echo.
pause
