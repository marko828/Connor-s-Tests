@echo off
REM Guardian App - Beacon Ring Test Launcher
REM Double-click this file to run the test

title Guardian App - Beacon Ring Test

echo ============================================================
echo Guardian App - Beacon Ring Test
echo ============================================================
echo.
echo This script will ring beacon BC57291D4887
echo.
echo Checking Python installation...
python --version
if %errorlevel% neq 0 (
    echo.
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation
    echo.
    pause
    exit /b 1
)

echo.
echo Checking paho-mqtt package...
python -c "import paho.mqtt.client" 2>nul
if %errorlevel% neq 0 (
    echo.
    echo Package paho-mqtt not found. Installing...
    python -m pip install paho-mqtt
    if %errorlevel% neq 0 (
        echo.
        echo ERROR: Failed to install paho-mqtt
        echo Please run: pip install paho-mqtt
        echo.
        pause
        exit /b 1
    )
)

echo.
echo All requirements satisfied!
echo.
echo ============================================================
echo Starting beacon ring test...
echo ============================================================
echo.

REM Run the test script
python test_guardian_beacon.py

echo.
echo ============================================================
echo Test completed
echo ============================================================
echo.
pause
