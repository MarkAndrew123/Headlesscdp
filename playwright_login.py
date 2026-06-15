import os
import time
from playwright.sync_api import sync_playwright

def manual_login():
    profile_dir = os.path.abspath(os.path.join(os.getcwd(), "BotProfile"))
    
    print("==================================================")
    print("              PLAYWRIGHT GOOGLE LOGIN             ")
    print("==================================================")
    print(f"Profile will be saved to: {profile_dir}")
    print("1. A Firefox window will open.")
    print("2. Log into your DUMMY Google account.")
    print("3. Once you are logged in and looking at the Google dashboard, CLOSE the browser window.")
    print("==================================================")
    
    with sync_playwright() as p:
        context = p.firefox.launch_persistent_context(
            user_data_dir=profile_dir,
            headless=False,
            args=['--width=1280', '--height=800']
        )
        
        page = context.pages[0] if context.pages else context.new_page()
        page.goto("https://accounts.google.com")
        
        print("\nWaiting for you to log in and close the window...")
        
        # Wait until the user closes the context
        try:
            while context.pages:
                page.wait_for_timeout(1000)
        except Exception:
            pass
            
    print("\n[SUCCESS] Profile saved! You can now start the FastAPI server.")

if __name__ == "__main__":
    manual_login()
