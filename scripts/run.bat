@echo off
echo ================================================
echo   Decision Workflow System - Starting Server
echo ================================================
echo.
cd /d %~dp0\..
pip install -r requirements.txt >nul 2>&1
echo Starting server on http://localhost:8000
echo API docs at http://localhost:8000/docs
echo.
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
