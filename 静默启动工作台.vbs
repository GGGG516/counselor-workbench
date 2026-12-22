Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
BaseDir = fso.GetParentFolderName(WScript.ScriptFullName)
Cmd = "cmd /c cd /d """ & BaseDir & "\backend"" && .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8765"
WshShell.Run Cmd, 0, False
