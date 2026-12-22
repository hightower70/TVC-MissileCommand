@echo off
rem Build: assemble with SjASMPlus and wrap into a TVC .CAS file.
setlocal
cd /d "%~dp0"
if not exist build mkdir build

bin\sjasmplus.exe --raw=build\main.bin --nologo --sym=build\main.sym --lst=build\main.lst build\master.asm
if errorlevel 1 goto :fail

python tools\mkcas.py build\main.bin build\missile.cas
if errorlevel 1 goto :fail

echo.
echo OK -^> build\missile.cas
goto :eof

:fail
echo.
echo BUILD FAILED
exit /b 1
