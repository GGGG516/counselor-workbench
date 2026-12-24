Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
BaseDir = fso.GetParentFolderName(WScript.ScriptFullName)
PyExe = BaseDir & "\backend\.venv\Scripts\pythonw.exe"
Script = BaseDir & "\backend\launcher.py"
WshShell.Run Chr(34) & PyExe & Chr(34) & " " & Chr(34) & Script & Chr(34) & " --silent", 0, False
