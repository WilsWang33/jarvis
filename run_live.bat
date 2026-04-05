@echo off
REM 实盘：截图识别 Dota 自走棋窗口（不要带 --demo）
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo No .venv - create with: python -m venv .venv
  pause & exit /b 1
)
".venv\Scripts\python.exe" -X utf8 main.py
