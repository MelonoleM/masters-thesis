@echo off
setlocal
pushd "%~dp0" || exit /b 1
python work.py finish
set "RESULT=%errorlevel%"
popd
pause
exit /b %RESULT%
