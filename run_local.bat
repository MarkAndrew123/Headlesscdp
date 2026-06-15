@echo off
echo === Google Meet Bot Local Native Runner (Windows) ===

echo [1/3] Setting up Python virtual environment...
python -m venv venv
call venv\Scripts\activate

echo [2/3] Installing requirements...
python -m pip install --upgrade pip
pip install -r requirements.txt

echo [3/3] Starting FastAPI server on port 8000...
echo ========================================================
echo ✅ Bot is now running natively on Windows!
echo 👉 Swagger UI / API: http://localhost:8000/docs
echo 🖼️ Screenshots: http://localhost:8000/screenshots/latest.png
echo ========================================================
echo Press Ctrl+C to stop the server.
echo.

uvicorn app.main:app --host 0.0.0.0 --port 8000
