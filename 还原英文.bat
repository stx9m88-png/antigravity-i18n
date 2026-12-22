@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul

where python >nul 2>nul
if %errorlevel%==0 (
  python "%~dp0scripts\patcher.py" restore
  goto :done
)
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 "%~dp0scripts\patcher.py" restore
  goto :done
)
echo [ERROR] Python 3 not found.
:done
echo.
pause
