@echo off
title AI-TaskPilot Launcher
color 0A
echo.
echo  ╔══════════════════════════════════════════╗
echo  ║       AI-TaskPilot - Starting Up         ║
echo  ║  Multi-Agent AI Task Management System   ║
echo  ╚══════════════════════════════════════════╝
echo.

:: Check .env exists
if not exist ".env" (
    echo  [!] .env file not found! Copying from .env.example...
    copy .env.example .env
    echo  [!] Please edit .env and add your GEMINI_API_KEY, then re-run this script.
    pause
    exit /b
)

echo  [1/2] Starting Backend API on http://localhost:8000 ...
start "AI-TaskPilot Backend" cmd /k "cd /d %~dp0 && python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload"

:: Wait for backend to start
timeout /t 3 /nobreak > nul

echo  [2/2] Starting Frontend Dashboard on http://localhost:5173 ...
start "AI-TaskPilot Frontend" cmd /k "cd /d %~dp0\frontend && npm run dev"

:: Wait a moment then open browser
timeout /t 5 /nobreak > nul

echo.
echo  ╔══════════════════════════════════════════╗
echo  ║           AI-TaskPilot is LIVE!          ║
echo  ╠══════════════════════════════════════════╣
echo  ║  Dashboard   → http://localhost:5173     ║
echo  ║  Backend API → http://localhost:8000     ║
echo  ║  API Docs    → http://localhost:8000/docs║
echo  ╚══════════════════════════════════════════╝
echo.

:: Open browser
start http://localhost:5173

echo  Press any key to close this launcher (servers keep running)...
pause > nul
