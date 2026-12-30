@echo off
chcp 65001 >nul
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto run

echo Creating virtual environment...
set "PYEXE="
where py >nul 2>nul && set "PYEXE=py -3"
if not defined PYEXE (
    where python >nul 2>nul && set "PYEXE=python"
)
if not defined PYEXE (
    if exist "%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" (
        set "PYEXE=%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
    )
)
if not defined PYEXE (
    echo Python not found. Install Python 3.8+ or set PYEXE manually.
    pause
    exit /b 1
)
%PYEXE% -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt

:run
echo Starting server at http://localhost:5000
start "" cmd /c "timeout /t 3 >nul & start http://localhost:5000"
.venv\Scripts\python.exe app.py
pause
