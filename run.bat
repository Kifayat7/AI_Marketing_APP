@echo off
cd /d "%~dp0"
if not exist .venv (
    echo Creating environment (first time only)...
    python -m venv .venv
)
call .venv\Scripts\activate
if not exist .env copy .env.example .env >nul
echo Installing packages...
pip install -q -r requirements.txt
echo Starting AI Marketing Hub at http://localhost:8501
python -m streamlit run app.py
pause
