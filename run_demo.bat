@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if exist ".venv\Scripts\python.exe" (
  echo [DEMO ONLY] Fake data, no capture. For real game use run_live.bat
  ".venv\Scripts\python.exe" -X utf8 main.py --demo
) else (
  echo No .venv found. Run: python -m venv .venv
  pause
)
