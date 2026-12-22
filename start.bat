@echo off
title HR Connect AI - Local Demo Launcher
color 0B
echo.
echo  =========================================================
echo   HR Connect AI - Zero-Setup Local Demo Launcher
echo  =========================================================
echo.

cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    pause
    exit /b 1
)

echo [1/3] Checking backend dependencies...
python -c "import fastapi, uvicorn, sqlalchemy, reportlab, docx" >nul 2>nul
if %errorlevel% neq 0 (
    echo Installing Python dependencies...
    python -m pip install -r backend\requirements.txt
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to install backend dependencies.
        pause
        exit /b 1
    )
)

if not exist "frontend\dist\index.html" (
    echo [2/3] Prebuilt frontend missing. Building React app...
    where npm >nul 2>nul
    if %errorlevel% neq 0 (
        echo [ERROR] Node.js / npm is required to build the frontend.
        pause
        exit /b 1
    )
    pushd frontend
    call npm install --no-audit --no-fund
    call npm run build
    popd
) else (
    echo [2/3] Prebuilt frontend found (frontend\dist).
)

echo [3/3] Starting HR Connect AI at http://localhost:8000 ...
echo.
echo  Demo HR Login:
echo    Email:    hr@hrconnect.ai
echo    Password: HRConnect@2026
echo.
echo  Press Ctrl+C to stop the server.
echo.

start "" "http://localhost:8000"
pushd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
popd
pause
