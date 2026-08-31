@echo off
setlocal
echo ===================================================
echo   VeriShield - Push to Remote GitHub Repository
echo ===================================================
echo.

:: Check if repository URL was supplied as argument
if "%~1"=="" (
    set /p REPO_URL="Enter your GitHub Repository URL (e.g. https://github.com/yourusername/verishield.git): "
) else (
    set REPO_URL=%~1
)

if "%REPO_URL%"=="" (
    echo [ERROR] No GitHub repository URL provided. Aborting.
    pause
    exit /b 1
)

echo.
echo [1/4] Staging all files...
git add .

echo [2/4] Committing changes...
git commit -m "VeriShield: AI-Based Fake Identity & Document Screening System (Production Prototype)"

echo [3/4] Ensuring main branch...
git branch -M main

echo [4/4] Setting remote origin and pushing...
git remote remove origin 2>nul
git remote add origin %REPO_URL%
git push -u origin main

echo.
echo ===================================================
echo   Push process complete!
echo ===================================================
pause
