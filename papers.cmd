@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo Public query only: Crossref, OpenAlex, Semantic Scholar, arXiv
"%PY%" research.py find --source all --open
if errorlevel 1 pause
popd
