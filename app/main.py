import os
import subprocess
import time
import logging
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("MeetAPI")

os.makedirs("screenshots", exist_ok=True)

app = FastAPI(title="Google Meet Bot API")
app.mount("/screenshots", StaticFiles(directory="screenshots"), name="screenshots")

class JoinRequest(BaseModel):
    meet_link: str
    bot_name: str

def run_bot_in_background(meet_link: str, bot_name: str):
    """
    Spawns the Selenium bot as a separate subprocess.
    This prevents the FastAPI event loop from blocking and allows
    each bot run to have its own clean environment.
    """
    logger.info(f"Starting bot subprocess for {meet_link} with name '{bot_name}'")
    try:
        import os
        import sys
        import platform
        
        if platform.system() == "Windows":
            python_exe = os.path.join(os.getcwd(), "venv", "Scripts", "python.exe")
        else:
            python_exe = sys.executable  # Use the same Python running the server
        
        process = subprocess.Popen(
            [python_exe, "-m", "app.bot_diagnostic", meet_link, bot_name]
        )
        
        # We don't wait for it here so the API can return immediately
        logger.info(f"Bot subprocess spawned with PID {process.pid}")
        
    except Exception as e:
        logger.error(f"Failed to spawn bot subprocess: {e}")

@app.post("/api/v1/join")
async def join_meet(request: JoinRequest, background_tasks: BackgroundTasks):
    if not request.meet_link.startswith("https://meet.google.com/"):
        raise HTTPException(status_code=400, detail="Invalid Google Meet link")
        
    # Queue the bot run in the background
    background_tasks.add_task(run_bot_in_background, request.meet_link, request.bot_name)
    
    return {"status": "success", "message": f"Bot '{request.bot_name}' is attempting to join the meeting."}

@app.get("/health")
async def health_check():
    return {"status": "ok"}
