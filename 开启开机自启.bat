@echo off
chcp 65001 >nul
set "TARGET=%~dp0静默启动工作台.vbs"
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\辅导员个人工作台.lnk"

powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('%STARTUP%'); $s.TargetPath = 'wscript.exe'; $s.Arguments = '\"%TARGET%\"'; $s.WorkingDirectory = '%~dp0'; $s.Save()"

echo.
echo [已完成] 已开启「辅导员个人工作台」开机自启（后台静默运行）。
echo 开机后直接打开浏览器访问 http://127.0.0.1:8765 即可使用。
echo 如需关闭，请双击「取消开机自启.bat」。
echo.
pause
