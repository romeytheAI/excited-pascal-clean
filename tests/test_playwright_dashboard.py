import os
import time
import socket
import subprocess
import pytest
from playwright.sync_api import sync_playwright

# Configure browser path to local bundled browsers
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = r"C:\Users\vibe\Documents\antigravity\excited-pascal\playwright_browsers"

PORT = 8502
URL = f"http://localhost:{PORT}"

def is_port_open(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.connect(("localhost", port))
            return True
        except socket.error:
            return False

@pytest.fixture(scope="module", autouse=True)
def ensure_server():
    server_proc = None
    if not is_port_open(PORT):
        print(f"[Playwright Test] Starting Streamlit server on port {PORT}...")
        python_exe = os.path.join(".venv", "Scripts", "python.exe")
        if not os.path.exists(python_exe):
            python_exe = "python"
        
        server_proc = subprocess.Popen(
            [python_exe, "-m", "streamlit", "run", "dashboard/app.py", "--server.port", str(PORT), "--server.headless", "true"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        # Wait for port to open
        for _ in range(30):
            if is_port_open(PORT):
                break
            time.sleep(1)
        else:
            raise RuntimeError("Streamlit server failed to start on time.")
            
    yield
    
    if server_proc:
        print("[Playwright Test] Terminating local Streamlit server subprocess...")
        server_proc.terminate()
        server_proc.wait()

def test_dashboard_roles_and_crm():
    with sync_playwright() as p:
        # Launch browser using local bundled binaries
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        
        # 1. Navigate to page
        print(f"[Playwright] Navigating to {URL}...")
        page.goto(URL, wait_until="networkidle")
        
        # 2. Wait for login inputs to render
        print("[Playwright] Waiting for login form inputs...")
        page.wait_for_selector("input[aria-label='Username']", timeout=15000)
        
        # 3. Log in as Erika (Admin)
        print("[Playwright] Logging in as Admin (erika)...")
        page.fill("input[aria-label='Username']", "erika")
        page.fill("input[aria-label='Password']", "1234")
        page.press("input[aria-label='Password']", "Enter")
        
        # 4. Wait for dashboard tabs to render
        print("[Playwright] Waiting for main dashboard to render...")
        page.wait_for_selector("button:has-text('📇 Attorney Leads & CRM')", timeout=15000)
        
        # 5. Check that all tabs are visible for Admin
        print("[Playwright] Verifying all tabs are present for Admin...")
        tabs = ["📇 Attorney Leads & CRM", "🚀 Ingestion & Spool", "🔧 App Settings", "📊 Litigation Analytics", "🛠️ Administration"]
        for tab in tabs:
            assert page.locator(f"button:has-text('{tab}')").is_visible(), f"Tab {tab} is missing for Admin!"
            
        # 6. Navigate to Administration Tab
        print("[Playwright] Navigating to Administration tab...")
        admin_tab_button = page.locator("button:has-text('🛠️ Administration')")
        admin_tab_button.click()
        
        # Wait a moment for page to update
        page.wait_for_timeout(3000)
        
        # Write debug body text to a file
        with open("playwright_debug_output.txt", "w", encoding="utf-8") as f:
            f.write(page.locator("body").inner_text())
        
        # Wait for user management subtab/registry header to appear (using a looser selector / case-insensitive)
        print("[Playwright] Checking for User Accounts Registry...")
        page.wait_for_selector("text=User Accounts Registry", timeout=10000)
        
        # 7. Create a new Operator user
        unique_username = f"pw_op_{int(time.time())}"
        print(f"[Playwright] Creating new Operator account: {unique_username}...")
        
        page.fill("input[aria-label='Username']", unique_username)
        page.fill("input[aria-label='Email']", "pw_op@test.com")
        page.fill("input[aria-label='Password']", "pw_op_pass123")
        
        create_btn = page.locator("button:has-text('Create User Account')")
        create_btn.click()
        
        # Wait for a second for Streamlit rerun to complete
        time.sleep(2)
        
        # 8. Close session and log in as the new Operator user
        print("[Playwright] Closing Admin session and logging in as new Operator...")
        context.clear_cookies()
        
        page.goto(URL, wait_until="networkidle")
        page.wait_for_selector("input[aria-label='Username']", timeout=10000)
        
        page.fill("input[aria-label='Username']", unique_username)
        page.fill("input[aria-label='Password']", "pw_op_pass123")
        page.press("input[aria-label='Password']", "Enter")
        
        # 9. Verify restricted tabs
        print("[Playwright] Verifying restricted tabs for Operator...")
        page.wait_for_selector("button:has-text('📇 Attorney Leads & CRM')", timeout=15000)
        
        assert page.locator("button:has-text('📇 Attorney Leads & CRM')").is_visible()
        
        restricted_tabs = ["🚀 Ingestion & Spool", "🔧 App Settings", "📊 Litigation Analytics", "🛠️ Administration"]
        for tab in restricted_tabs:
            assert not page.locator(f"button:has-text('{tab}')").is_visible(), f"Tab {tab} should be hidden for Operator!"
            
        print("[Playwright] Test completed successfully!")
        browser.close()
