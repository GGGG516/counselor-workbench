@echo off
powershell -NoProfile -Command "$dir = [Environment]::GetFolderPath('Startup'); foreach ($n in @('韩老师的辅导员工作台.lnk','辅导员个人工作台.lnk')) { $p = Join-Path $dir $n; if (Test-Path $p) { Remove-Item -Force $p; Write-Host ('已移除: ' + $p) } }"
echo.
echo [已完成] 已取消开机自启。
echo.
pause
