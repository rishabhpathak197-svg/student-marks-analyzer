@echo off
cd /d "%~dp0"
if not exist app.py goto notextracted
if not exist venv\Scripts\python.exe python -m venv venv
if not exist venv\Scripts\python.exe py -m venv venv
if not exist venv\Scripts\python.exe goto failed
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
if not exist marks.db venv\Scripts\python.exe seed_demo.py
venv\Scripts\python.exe -m streamlit run app.py --server.showEmailPrompt=false
pause
exit /b
:notextracted
echo Extract the zip first: right-click it and choose Extract All.
pause
exit /b 1
:failed
echo Setup failed. Take a screenshot of this window.
pause
exit /b 1
