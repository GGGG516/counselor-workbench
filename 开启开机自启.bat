@echo off
cd /d "%~dp0"
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $lnk = Join-Path ([Environment]::GetFolderPath('Startup')) '韩老师的辅导员工作台.lnk'; $s = $ws.CreateShortcut($lnk); $s.TargetPath = (Join-Path '%~dp0' 'backend\.venv\Scripts\pythonw.exe'); $s.Arguments = '"' + (Join-Path '%~dp0' 'backend\launcher.py') + '" --silent'; $s.WorkingDirectory = '%~dp0'; $s.IconLocation = (Join-Path '%~dp0' 'backend\app_icon.ico'); $s.Save()"
echo.
echo [已完成] 已开启开机自启（后台静默运行，无黑框）。
echo 开机后直接点击桌面快捷方式或访问 http://127.0.0.1:8765 即可使用。
echo.
pause
