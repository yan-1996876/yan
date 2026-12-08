@echo off
timeout /t 12 /nobreak >nul
taskkill /IM "DeepSeek Harness.exe" /F >nul 2>&1
timeout /t 4 /nobreak >nul
start "" "C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe"
