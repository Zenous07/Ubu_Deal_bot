@echo off
REM DealBot — Runner script for Windows
cd /d "%~dp0\.."
if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
)
python -m app.main
pause
