@echo off
rem Double-clic : installe Assistant IA et ce dont il a besoin.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer.ps1" %*
pause
