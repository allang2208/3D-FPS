@echo off
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" > nul
cd /d "%~dp0..\..\Work\DE50XViewStudy_R2_20261216"
cl /EHsc /nologo /O2 /arch:AVX2 /fp:fast /openmp /std:c++17 "%~dp0appearance.cpp" /Fe:appearance.exe
if errorlevel 1 exit /b 1
appearance.exe
