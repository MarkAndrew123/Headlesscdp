import undetected_chromedriver as uc
import os
import time

print("==================================================")
print("              MANUAL GOOGLE LOGIN                 ")
print("==================================================")
print("This script will open a persistent Chrome profile.")
print("Please log into a Google account (use a burner/dummy account if you prefer).")
print("Once logged in, simply close the browser window.")
print("==================================================")

# Use the exact same profile directory as bot_diagnostic.py
profile_path = os.path.abspath(os.path.join(os.getcwd(), "ChromeProfile"))
print(f"Using profile at: {profile_path}")

options = uc.ChromeOptions()
options.user_data_dir = profile_path

driver = uc.Chrome(options=options)

print("Navigating to Google Login...")
driver.get("https://accounts.google.com")

print("Waiting for you to log in. Please close the browser window when you are done.")

try:
    while len(driver.window_handles) > 0:
        time.sleep(1)
except Exception:
    pass

print("Browser closed! Your Google login cookies are now saved locally.")
print("The bot will now use this logged-in profile to bypass Google's 403 bot detection.")
