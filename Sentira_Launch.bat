@echo off
setlocal
cd /d "%~dp0"
title Sentira - Local Research Workspace
if not exist ".venv\Scripts\python.exe" (
  echo ERROR: Existing Python environment not found. Keep the original .venv folder.
  pause
  exit /b 1
)
where ollama >nul 2>&1
if errorlevel 1 goto missing
ollama list | findstr /i /c:"qwen2.5:1.5b" >nul
if errorlevel 1 goto missing
if not exist "models\whisper\base\config.json" goto whispermissing
if not exist "models\whisper\adapter\adapter_config.json" goto whispermissing
if not exist "models\whisper\adapter\adapter_model.safetensors" goto whispermissing
set "HF_HUB_OFFLINE=1"
set "TRANSFORMERS_OFFLINE=1"
set "PYTHONUNBUFFERED=1"
set "SENTIRA_ENABLE_EXPERIMENTAL_CHAT=1"
echo SENTIRA - Qwen via Ollama and fine-tuned Whisper Base
echo For supervisor-approved non-personal research demonstrations only.
echo Open http://127.0.0.1:8765/#live after server starts.
echo Stop with Ctrl+C. Close other Sentira servers first.
".venv\Scripts\python.exe" -m uvicorn app:app --app-dir backend --host 127.0.0.1 --port 8765 --log-level info
if errorlevel 1 echo Server failed. Check the error above, including port conflicts.
pause
exit /b
:missing
echo ERROR: Start Ollama and ensure qwen2.5:1.5b is installed. No automatic download.
pause
exit /b 1
:whispermissing
echo ERROR: Whisper base or adapter missing. Keep models\whisper\base and models\whisper\adapter.
pause
exit /b 1
