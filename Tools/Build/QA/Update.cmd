@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0QAUpdater\Apply-Patch.ps1"
set "status=%errorlevel%"
if not "%status%"=="0" echo Update stopped. Keep this window for support.
pause
exit /b %status%
