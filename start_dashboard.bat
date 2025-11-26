@echo off
echo ========================================
echo ICU Dashboard Startup Helper
echo ========================================
echo.

REM Check if GOOGLE_API_KEY is set
if "%GOOGLE_API_KEY%"=="" (
    echo ERROR: GOOGLE_API_KEY environment variable is not set!
    echo.
    echo Please set your Google API key first:
    echo    set GOOGLE_API_KEY=YOUR_API_KEY_HERE
    echo.
    pause
    exit /b 1
)

echo Step 1: Starting Kafka services...
cd src
start "Kafka Services" cmd /k "docker-compose up"
echo Waiting for Kafka to initialize (30 seconds)...
timeout /t 30 /nobreak
cd ..

echo.
echo Step 2: Starting Data Producer...
start "Data Producer" cmd /k "cd src\data_pl && python dynamic_patient_producer.py"

timeout /t 3 /nobreak

echo.
echo Step 3: Starting Processing Consumer...
start "Processing Consumer" cmd /k "cd src\data_pl && python processing_consumer.py"

timeout /t 3 /nobreak

echo.
echo Step 4: Starting ML Consumer...
start "ML Consumer" cmd /k "cd src\data_pl && python ml_consumer.py"

timeout /t 5 /nobreak

echo.
echo Step 5: Starting Agent Consumer...
start "Agent Consumer" cmd /k "cd src\data_pl && set GOOGLE_API_KEY=%GOOGLE_API_KEY% && python agent_consumer.py"

timeout /t 3 /nobreak

echo.
echo Step 6: Starting Dashboard Server...
start "Dashboard Server" cmd /k "cd src\dashboard && python dashboard_server.py"

echo.
echo ========================================
echo All services started!
echo ========================================
echo.
echo Dashboard will be available at: http://localhost:8081
echo.
echo Wait 10-15 seconds for all services to connect, then open:
echo    http://localhost:8081
echo.
echo Press any key to exit this window (services will continue running)...
pause > nul

