@echo off
echo ===================================================
echo   VeriShield - Git Initialization & Setup Script
echo ===================================================
echo.

:: Initialize Git repository
git init

:: Add all project files
git add .

:: Initial commit
git commit -m "Initial commit: VeriShield AI-Based Document Screening System"

:: Rename branch to main
git branch -M main

echo.
echo ===================================================
echo   Git repository initialized successfully!
echo   Next Step: Run push_to_github.bat to push.
echo ===================================================
pause
