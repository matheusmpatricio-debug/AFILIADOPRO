@echo off
rem start_afiliadopro.bat - inicia o AfiliadoPro via PowerShell (portatil)
rem Cria ele pra funcionar tambem com clique duplo no Explorer.
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_afiliadopro.ps1"
endlocal
