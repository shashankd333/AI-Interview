@echo off
REM Quick Start Script for AI Interview Application

echo.
echo ========================================
echo   AI Interview - Quick Start
echo ========================================
echo.

REM Check if Docker Desktop is running
docker info >nul 2>&1
if errorlevel 1 (
    echo Docker Desktop is not running
    echo.
    echo Please start Docker Desktop and run this script again
    pause
    exit /b 1
)

echo Docker Desktop is running
echo.

echo Starting application...
docker-compose up -d

if errorlevel 1 (
    echo.
    echo Failed to start application
    echo Check logs with: docker-compose logs
    pause
    exit /b 1
)

echo.
echo ========================================
echo   Application Started Successfully!
echo ========================================
echo.
echo Services running:
docker-compose ps
echo.
echo View logs:
echo   docker-compose logs -f backend
echo.
echo Check database tables:
echo   docker-compose exec backend python -m app.db.db_manager tables
echo.
echo Access API documentation:
echo   http://localhost/docs
echo.
echo ========================================
echo.
pause

