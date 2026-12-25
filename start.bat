@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv
  if errorlevel 1 (
    echo Install Python 3.12 first: https://www.python.org/downloads/
    pause
    exit /b 1
  )
)
.venv\Scripts\python.exe -c "import fastapi, uvicorn, sklearn, numpy, pypdf, docx, multipart, httpx" >nul 2>&1
if errorlevel 1 (
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
echo.
echo Open http://localhost:8001 - keep this window running.
echo.
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
pause
