@echo off
setlocal
cd /d "%~dp0"
where ollama >nul 2>&1
if errorlevel 1 (
  echo Install Ollama from https://ollama.com/download/windows and reopen this file.
  pause
  exit /b 1
)
ollama list >nul 2>&1
if errorlevel 1 (
  echo Start the Ollama Windows application, then reopen this file.
  pause
  exit /b 1
)
set "LLM_MODEL=llama3.2:3b"
ollama show %LLM_MODEL% >nul 2>&1
if errorlevel 1 (
  echo Downloading the local language model - approximately 2 GB.
  ollama pull %LLM_MODEL%
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
set "LLM_BASE_URL=http://127.0.0.1:11434/v1"
set "LLM_API_KEY=ollama"
set "LLM_TIMEOUT_SECONDS=120"
echo Starting FinBase with the local Llama 3.2 LLM.
call start.bat
