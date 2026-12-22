@echo off
setlocal
set "VS_ROOT=%~dp0"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $desktop=[Environment]::GetFolderPath('Desktop'); $link=Join-Path $desktop 'VeriShield 2.6.lnk'; if(Test-Path -LiteralPath $link){throw 'Shortcut already exists. Remove it before creating a replacement.'}; $w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut($link); $s.TargetPath=Join-Path $env:VS_ROOT 'Start-VeriShield.bat'; $s.WorkingDirectory=$env:VS_ROOT; $s.Description='Open VeriShield private profiles'; $s.Save()"
if errorlevel 1 pause
