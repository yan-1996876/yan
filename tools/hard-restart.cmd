@echo off
ping -n 15 127.0.0.1 > nul
taskkill /IM "DeepSeek Harness.exe" /F > nul 2>&1
ping -n 6 127.0.0.1 > nul
start "" "C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe"
