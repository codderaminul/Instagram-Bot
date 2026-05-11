@echo off
REM === এই ব্যাচ ফাইল যেখানে আছে, সেখানেই cd করে নাও ===
cd /d "%~dp0"

echo Activating virtual environment...
call venv\Scripts\activate

echo Running Instagram Bot...
python main.py

echo.
echo ==========================================
echo Program exited.
pause
