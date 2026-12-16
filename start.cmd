@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv || python -m venv .venv || goto fail
)
if exist ".venv\haru-installed" (
  .venv\Scripts\python.exe -c "import sudachipy, sudachidict_small" >nul 2>&1 && goto frontend
)
(
  .venv\Scripts\python.exe -m pip --version >nul 2>&1 || .venv\Scripts\python.exe -m ensurepip || goto fail
  .venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt || goto fail
  type nul > .venv\haru-installed
)
:frontend
if not exist frontend\public\voice\engine.js .venv\Scripts\python.exe apps\prepare_voice.py || goto fail
pushd frontend
if not exist node_modules\.bin\vite.cmd call npm.cmd ci --no-audit --no-fund
if not exist dist\index.html call npm.cmd run build -- --config vite.windows.ts
if not exist dist\index.html goto fail
popd
.venv\Scripts\python.exe -m backend.db || goto fail
echo Haru: http://127.0.0.1:8030
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8030
exit /b %errorlevel%
:fail
echo Setup failed. Check Python 3.12, Node.js 22.12+ and network connectivity.
pause
exit /b 1
