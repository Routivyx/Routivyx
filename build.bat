@echo off
setlocal
REM Routivyx v3.1.0 — Windows release build script
REM Usage:
REM   build.bat                  -> outputs to dist\Routivyx\Routivyx.exe
REM   build.bat D:\RoutivyxBuild  -> outputs to custom folder (recommended if project drive is low on space)

set "OUT_ROOT=%~1"
if "%OUT_ROOT%"=="" set "OUT_ROOT=%CD%"

echo [1/3] Checking Python and PyInstaller...
where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python was not found in PATH.
    goto :error
)
python -c "import PyInstaller, PyQt6, psutil, requests, keyboard" >nul 2>nul
if errorlevel 1 (
    echo Installing requirements...
    python -m pip install -r requirements.txt
    if errorlevel 1 goto :error
)

echo [2/3] Checking offline network and UI workflows...
set "PYTHONPATH=%~dp0src;%PYTHONPATH%"
python -m unittest discover -s tests -q
if errorlevel 1 goto :error
python src/main.py --self-test --lang=fa
if errorlevel 1 goto :error
python src/main.py --self-test --lang=en
if errorlevel 1 goto :error

echo [3/3] Building Routivyx with PyInstaller...
python -m PyInstaller --noconfirm --clean --workpath "%OUT_ROOT%\build" --distpath "%OUT_ROOT%\dist" Routivyx.spec
if errorlevel 1 goto :error

echo.
python -c "import subprocess,sys; sys.exit(subprocess.run([sys.argv[1], '--self-test', '--lang=fa'], timeout=120).returncode)" "%OUT_ROOT%\dist\Routivyx\Routivyx.exe"
if errorlevel 1 goto :error
python -c "import subprocess,sys; sys.exit(subprocess.run([sys.argv[1], '--self-test', '--lang=en'], timeout=120).returncode)" "%OUT_ROOT%\dist\Routivyx\Routivyx.exe"
if errorlevel 1 goto :error
echo Build succeeded: "%OUT_ROOT%\dist\Routivyx\Routivyx.exe"
exit /b 0

:error
echo.
echo Build FAILED — see the message above.
exit /b 1
