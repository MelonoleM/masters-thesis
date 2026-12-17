@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" research.py build
if errorlevel 1 (
  pause
  popd
  exit /b 1
)
start "" "index.html"
popd
