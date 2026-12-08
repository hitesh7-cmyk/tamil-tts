@echo off
cd /d "%~dp0"
python -m pip install -q edge-tts
start "" http://localhost:8080
python server.py
pause
