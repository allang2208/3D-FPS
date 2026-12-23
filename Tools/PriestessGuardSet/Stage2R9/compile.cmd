@echo off
setlocal
set "batch=%~dp0..\..\..\Work\PriestessGuardSet20261222\Stage2R9"
if not exist "%batch%" mkdir "%batch%"
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "vs=%%i"
if not defined vs set "vs=%ProgramFiles%\Microsoft Visual Studio\2022\Community"
call "%vs%\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
pushd "%batch%"
cl.exe /nologo /std:c++17 /EHsc /O2 /MT /LD "%~dp0shell_reduce.cpp" /Fe:pg_reduce.dll
set "result=%errorlevel%"
popd
exit /b %result%
