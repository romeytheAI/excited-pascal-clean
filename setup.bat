@echo off
title Ohio DPS CRM - Setup Utility (x86/x64)
color 0B
echo ===================================================
echo   ⚖️ Ohio DPS Triage CRM - Installer & Setup
echo ===================================================
echo.
echo This script will check for Python and bootstrap the 
echo local virtual environment and dependencies.
echo.

:: Check for Python
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python was not found in your system PATH.
    echo Please install Python 3.12 or newer (32-bit or 64-bit) from python.org.
    echo Make sure to check the option "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo [+] Python found on system.
python --version
echo.

:: Create Virtual Environment
if not exist .venv (
    echo [+] Creating virtual environment (.venv)...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [+] Virtual environment (.venv) already exists.
)

:: Install requirements
echo [+] Upgrading pip...
.\.venv\Scripts\python.exe -m pip install --upgrade pip

echo [+] Installing dependencies from requirements.txt...
.\.venv\Scripts\pip.exe install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install requirements.
    pause
    exit /b 1
)

:: Install Playwright Chromium
echo [+] Installing Playwright Chromium browser...
.\.venv\Scripts\playwright.exe install chromium
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install Playwright browser.
    pause
    exit /b 1
)

echo.
echo ===================================================
echo   🎉 Installation Successful!
echo ===================================================
echo You can now run the Ohio DPS CRM Dashboard by
echo double-clicking launcher.exe or running launcher_x86.exe.
echo.
pause
