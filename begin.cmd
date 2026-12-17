@echo off
setlocal
pushd "%~dp0" || exit /b 1
python work.py start
set "RESULT=%errorlevel%"
if "%RESULT%"=="0" start "" "index.html"
popd
pause
exit /b %RESULT%
