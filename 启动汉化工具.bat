@echo off
setlocal
cd /d "%~dp0"

where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw "%~dp0gui_app.py"
  exit /b 0
)

where pyw >nul 2>nul
if %errorlevel%==0 (
  start "" pyw -3 "%~dp0gui_app.py"
  exit /b 0
)

where python >nul 2>nul
if %errorlevel%==0 (
  python "%~dp0gui_app.py"
  exit /b %errorlevel%
)

echo [ERROR] Python 3 not found. Please install Python 3.
pause
exit /b 1
