@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
".venv\Scripts\python.exe" manage.py configure
echo Set DB_SERVER and connection settings in .env. Save and close Notepad.
start /wait notepad .env
".venv\Scripts\python.exe" manage.py bootstrap-local
if errorlevel 1 goto error
echo Ready. Admin credentials are in .env. Start using START.cmd.
pause
exit /b 0
:error
echo Setup failed. Check Python, ODBC Driver and SQL Server.
pause
exit /b 1
