@echo off
rem Puts a shortcut with the app's icon on the desktop, or in the folder given.
rem Run it again if you move the app's folder.
set "APP_DIR=%~dp0"
set "LINK_DIR=%~1"
powershell -NoProfile -Command "$ErrorActionPreference = 'Stop'; $dir = $env:LINK_DIR; if (-not $dir) { $dir = [Environment]::GetFolderPath('Desktop') }; $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $dir 'Speedway Program Generator.lnk')); $link.TargetPath = (Get-Command pythonw).Source; $link.Arguments = [char]34 + $env:APP_DIR + 'main.py' + [char]34; $link.WorkingDirectory = $env:APP_DIR; $link.IconLocation = $env:APP_DIR + 'data\logos\icon.ico'; $link.Save()"
rem The window closes by itself, unless there is an error to read.
if errorlevel 1 (
    echo The shortcut could not be created.
    pause
)
