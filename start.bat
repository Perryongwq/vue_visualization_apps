@echo off
title CT600 AI Visualization

:: Kill any existing process on port 8000
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo Killing existing process on port 8000 (PID: %%a)
    taskkill /F /PID %%a >nul 2>&1
)

:: Start backend
echo Starting backend...
cd /d "%~dp0backend"
start "Backend - FastAPI" cmd /k "python app.py"

:: Start frontend
echo Starting frontend...
cd /d "%~dp0frontend"
start "Frontend - Vite" cmd /k "npm run dev"

echo.
echo Both servers are starting:
echo   Backend  : http://localhost:8000
echo   Frontend : http://localhost:5173
echo.
