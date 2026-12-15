$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot\.."
$python = ".venv\Scripts\python.exe"
if (!(Test-Path frontend/dist/index.html)) { throw "Build frontend first" }
& $python -m PyInstaller --noconfirm --onefile --windowed --name Haru --icon "$PWD/apps/haru.ico" --paths . --specpath .temp --workpath .temp/pyi --distpath release --add-data "$PWD/frontend/dist;frontend/dist" --add-data "$PWD/backend/bank;backend/bank" --add-data "$PWD/backend/audio;backend/audio" --collect-data tzdata --collect-all sudachipy --collect-all sudachidict_small --hidden-import uvicorn.lifespan.on --hidden-import uvicorn.protocols.http.h11_impl --hidden-import uvicorn.loops.asyncio apps/desktop.py
if ($LASTEXITCODE) {throw 'Windows packaging failed'}
