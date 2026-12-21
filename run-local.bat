@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto :error
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
start "RevenueIQ API" ".venv\Scripts\python.exe" -m uvicorn api:app --host 127.0.0.1 --port 8000
".venv\Scripts\python.exe" -m streamlit run streamlit_app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
exit /b
:error
echo Setup failed. Check Python 3.12 and internet access. The offline dashboard still works.
pause
exit /b 1
