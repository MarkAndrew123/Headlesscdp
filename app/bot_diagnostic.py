import sys
import time
import logging
import os
from playwright.sync_api import sync_playwright

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("MeetBot")

REJECTION_REASONS = {
    "cant_join_this_call": {
        "text": ["You can't join this video call", "can't join this call"],
        "title": "Hard Rejected — reCAPTCHA/Bot Detection",
        "explanation": "Google's bot detection flagged this browser. (Hopefully Firefox bypassed this!)"
    },
    "not_allowed_to_join": {
        "text": ["not allowed", "not permitted"],
        "title": "Policy Rejection — Meeting Access Denied",
        "explanation": "The Google Workspace admin restricted external/guest access."
    },
}

LOBBY_INDICATORS = {
    "asking_to_join": ["asking to join", "ask to join"],
    "waiting_admit": ["waiting", "admit"],
    "waiting_host": ["waiting for", "host"]
}

SUCCESS_INDICATORS = {
    "meeting_controls": "div[data-call-ended='false']",
    "leave_button": "button[aria-label='Leave call']"
}

def check_join_result(page):
    result = {
        "status": "unknown",
        "title": "Unknown outcome",
        "explanation": "Check screenshots.",
    }
    
    # Check rejections
    for key, data in REJECTION_REASONS.items():
        for t in data["text"]:
            if page.get_by_text(t).is_visible():
                result["status"] = "rejected"
                result["title"] = data["title"]
                result["explanation"] = data["explanation"]
                return result
                
    # Check lobby
    for key, text_list in LOBBY_INDICATORS.items():
        for t in text_list:
            if page.get_by_text(t, exact=False).is_visible():
                result["status"] = "lobby"
                result["title"] = "Waiting in Lobby"
                result["explanation"] = "Bot reached the waiting room. Host must admit it."
                return result
                
    # Check success
    for key, sel in SUCCESS_INDICATORS.items():
        if page.locator(sel).is_visible():
            result["status"] = "joined"
            result["title"] = "Successfully Joined"
            result["explanation"] = "Bot is in the meeting."
            return result
            
    return result

def log_diagnosis(result):
    sep = "=" * 60
    logger.info(sep)
    logger.info("DIAGNOSIS")
    logger.info(sep)
    logger.info(f"  Status  : {result['status'].upper()}")
    logger.info(f"  Reason  : {result['title']}")
    logger.info(f"  Explanation: {result['explanation']}")
    logger.info(sep)

def run_bot(meet_link: str, bot_name: str):
    import subprocess
    import shutil
    import platform
    
    logger.info("Launching REAL Chrome as a normal process (zero automation flags)...")
    
    # Detect Chrome path based on OS
    if platform.system() == "Windows":
        chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    else:
        # Linux / Docker
        chrome_path = "/usr/bin/google-chrome-stable"
    
    debug_port = 9222
    
    # Create a clean temporary profile so it doesn't conflict with your real Chrome
    temp_profile = os.path.join(os.getcwd(), "ChromeBotProfile")
    os.makedirs(temp_profile, exist_ok=True)
    
    # Build Chrome arguments
    chrome_args = [
        chrome_path,
        f'--remote-debugging-port={debug_port}',
        f'--user-data-dir={temp_profile}',
        '--window-size=1280,720',
        '--no-first-run',
        '--no-default-browser-check',
        '--disable-default-apps',
        '--use-fake-ui-for-media-stream',
        '--disable-infobars',
        '--disable-notifications',
    ]
    
    # Add Docker/Linux-specific flags
    if platform.system() != "Windows":
        chrome_args.extend([
            '--no-sandbox',
            '--disable-dev-shm-usage',
        ])
    
    chrome_args.append(meet_link)
    
    # Launch Chrome exactly like a human would
    chrome_process = subprocess.Popen(chrome_args)
    
    logger.info(f"Chrome launched with PID {chrome_process.pid}, waiting for it to initialize...")
    time.sleep(5)
    
    logger.info("Connecting Playwright to Chrome via CDP...")
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{debug_port}")
        
        context = browser.contexts[0]
        page = context.pages[0] if context.pages else context.new_page()
        
        logger.info(f"Navigating to {meet_link}")
        page.goto(meet_link, wait_until='networkidle')
        
        # =====================================================
        # HUMAN BEHAVIOR SIMULATION
        # BotGuard collects mouse/keyboard telemetry the entire
        # time the page is open. We must look human.
        # =====================================================
        import random
        
        def random_sleep(min_s=0.5, max_s=2.0):
            """Sleep for a random duration to simulate human hesitation."""
            time.sleep(random.uniform(min_s, max_s))
        
        def human_mouse_jiggle(page):
            """Move the mouse around randomly like a real person."""
            for _ in range(random.randint(3, 7)):
                x = random.randint(100, 900)
                y = random.randint(100, 600)
                page.mouse.move(x, y, steps=random.randint(10, 30))
                time.sleep(random.uniform(0.1, 0.4))
        
        def human_type(page, text):
            """Type text character by character with random delays."""
            for char in text:
                page.keyboard.type(char, delay=random.randint(80, 250))
                time.sleep(random.uniform(0.02, 0.15))
        
        def human_click(page, locator):
            """Move mouse to element's position, pause, then click."""
            box = locator.bounding_box()
            if box:
                # Move to a slightly random point within the element
                x = box['x'] + box['width'] * random.uniform(0.3, 0.7)
                y = box['y'] + box['height'] * random.uniform(0.3, 0.7)
                page.mouse.move(x, y, steps=random.randint(15, 40))
                random_sleep(0.3, 0.8)
                page.mouse.click(x, y)
            else:
                locator.click()
        
        logger.info("Waiting 8 seconds for page to fully settle (letting BotGuard JS run)...")
        time.sleep(8)
        
        # =====================================================
        # DISMISS ALL OVERLAYS (Sign In, Got It, Allow, etc.)
        # =====================================================
        logger.info("Dismissing any blocking overlays...")
        
        # Try pressing Escape a couple times to close any modal dialogs
        for _ in range(3):
            page.keyboard.press("Escape")
            time.sleep(0.5)
        
        # Dismiss common overlay buttons
        dismiss_selectors = [
            "button:has-text('Got it')",
            "button:has-text('Dismiss')",
            "button:has-text('No thanks')",
            "button:has-text('Not now')",
            "button:has-text('Close')",
            "button:has-text('Skip')",
            "button[aria-label='Close']",
            "button[aria-label='Dismiss']",
        ]
        
        for selector in dismiss_selectors:
            try:
                btn = page.locator(selector).first
                if btn.is_visible(timeout=500):
                    logger.info(f"Found overlay button: {selector} — clicking to dismiss.")
                    btn.click()
                    time.sleep(0.5)
            except Exception:
                pass
        
        # Simulate a human looking around the page
        logger.info("Simulating human mouse movement...")
        human_mouse_jiggle(page)
        random_sleep(1.0, 3.0)
        
        # Wait for Name Input
        logger.info("Waiting for name input field...")
        name_input = page.locator("input[placeholder='Your name'], input[aria-label='Your name'], input[type='text']").first
        
        try:
            name_input.wait_for(state="visible", timeout=15000)
            
            # More natural mouse movement before interacting
            human_mouse_jiggle(page)
            random_sleep(1.0, 2.0)
            
            logger.info("Muting microphone and camera...")
            page.keyboard.press("Control+d")
            random_sleep(0.8, 1.5)
            page.keyboard.press("Control+e")
            random_sleep(1.0, 2.0)
            
            # More idle mouse movement
            human_mouse_jiggle(page)
            random_sleep(0.5, 1.5)
            
            logger.info("Clicking the name input field...")
            human_click(page, name_input)
            random_sleep(0.5, 1.0)
            
            # Clear any existing text
            page.keyboard.press("Control+a")
            random_sleep(0.2, 0.5)
            
            logger.info(f"Typing bot name: '{bot_name}' (human speed)...")
            human_type(page, bot_name)
            random_sleep(1.5, 3.0)
            
            # One more jiggle before the big click
            human_mouse_jiggle(page)
            random_sleep(1.0, 2.0)
            
            logger.info("Looking for join button...")
            join_button = page.locator("button:has-text('Ask to join'), button:has-text('Join now')").first
            join_button.wait_for(state="visible", timeout=5000)
            
            random_sleep(0.5, 1.5)
            logger.info("Clicking join button (human-style)...")
            human_click(page, join_button)
            logger.info("Clicked join button.")
            
        except Exception as e:
            logger.warning(f"Could not find input or join button: {e}")
            
        logger.info("Waiting for join result (10 seconds)...")
        time.sleep(10)
        
        os.makedirs("screenshots", exist_ok=True)
        page.screenshot(path="screenshots/latest.png")
        logger.info("Screenshot saved at screenshots/latest.png")
        
        result = check_join_result(page)
        log_diagnosis(result)
        
        if result["status"] == "joined":
            logger.info("Bot is in the meeting. Holding for 60 seconds...")
            time.sleep(60)
        elif result["status"] == "lobby":
            logger.info("Bot is in lobby. Waiting up to 2 minutes to be admitted...")
            for _ in range(24):
                time.sleep(5)
                r = check_join_result(page)
                if r["status"] == "joined":
                    logger.info("Bot was admitted!")
                    log_diagnosis(r)
                    time.sleep(60)
                    break
        else:
            time.sleep(5)
            
        logger.info("Keeping browser open indefinitely for manual inspection.")
        while True:
            time.sleep(60)

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python bot_diagnostic.py <meet_link> <bot_name>")
        sys.exit(1)
    run_bot(sys.argv[1], sys.argv[2])