@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Run setup.bat first.
    popd
    exit /b 1
)
".venv\Scripts\python.exe" -m PyInstaller --noconfirm LocalAssistant.spec
set "RC=%ERRORLEVEL%"
if "%RC%"=="0" echo Development build: dist\LocalAssistant.exe
popd
exit /b %RC%
