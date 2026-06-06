import os
import sys
import time
import socket
import tempfile
import subprocess
import pytest
from playwright.sync_api import sync_playwright

# Set up test database path BEFORE importing db/app modules
test_db_path = os.path.join(tempfile.gettempdir(), "test_playwright_leads_crm.db")
os.environ["DATABASE_URL"] = f"sqlite:///{test_db_path}"
os.environ["TESTING"] = "true"
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = r"C:\Users\vibe\Documents\antigravity\excited-pascal\playwright_browsers"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.session import init_db, SessionLocal
from db.models import User, Lead, AppSettings
from db.auth import hash_password
from db.legal_knowledge import get_legal_analysis

PORT = 8502
URL = f"http://localhost:{PORT}"

def is_port_open(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.connect(("localhost", port))
            return True
        except socket.error:
            return False

def init_test_db():
    from sqlalchemy import create_engine
    from db.session import Base
    engine = create_engine(f"sqlite:///{test_db_path}", echo=False)
    Base.metadata.create_all(bind=engine)

def get_test_session():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    engine = create_engine(f"sqlite:///{test_db_path}", echo=False)
    SessionLocalTest = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return SessionLocalTest()

def seed_test_data():
    """Seed clean, controlled data for audit and visual validation."""
    db = get_test_session()
    try:
        # Clear existing tables
        db.query(User).delete()
        db.query(Lead).delete()
        db.query(AppSettings).delete()
        db.commit()

        # Seed Admin: erika / 1234
        admin_hash, admin_salt = hash_password("1234")
        admin = User(
            username="erika",
            email="admin@test.com",
            role="Admin",
            password_hash=admin_hash,
            salt=admin_salt,
            active=True,
            created_at=time.strftime("%Y-%m-%d %H:%M:%S")
        )
        db.add(admin)

        # Seed Attorney: attorney_user / attorney123
        attorney_hash, attorney_salt = hash_password("attorney123")
        attorney = User(
            username="attorney_user",
            email="attorney@test.com",
            role="Attorney",
            password_hash=attorney_hash,
            salt=attorney_salt,
            active=True,
            created_at=time.strftime("%Y-%m-%d %H:%M:%S")
        )
        db.add(attorney)

        # Seed Operator: operator_user / operator123
        operator_hash, operator_salt = hash_password("operator123")
        operator = User(
            username="operator_user",
            email="operator@test.com",
            role="Operator",
            password_hash=operator_hash,
            salt=operator_salt,
            active=True,
            created_at=time.strftime("%Y-%m-%d %H:%M:%S")
        )
        db.add(operator)

        # Seed default settings
        settings = AppSettings(
            id=1,
            callrail_account_id="1111",
            callrail_tracking_number="222-222-2222",
            sms_template="Report {{report_id}} in {{county}} County crash date {{crash_date}}",
            twocaptcha_api_key="3333",
            proxy_url="http://proxy.test.com"
        )
        db.add(settings)

        # Seed lead with complete legal analysis
        analysis = get_legal_analysis("Franklin", True, "A")
        lead = Lead(
            report_id="OH-2026-90001",
            unit_1_insured=True,
            unit_2_insured=True,
            injury_severity="A",
            phone_numbers=["6145551111"],
            triage_score=85,
            county="Franklin",
            crash_date="2026-05-15",
            pipeline_stage="New Lead",
            commercial_vehicle=True,
            case_value_estimate=2,
            settlement_estimate=120000,
            unit_1_name="John Doe",
            unit_2_name="Jane Smith",
            legal_analysis=analysis
        )
        db.add(lead)

        db.commit()
    finally:
        db.close()

@pytest.fixture(scope="module", autouse=True)
def ensure_server():
    """Set up DB schema, seed test users and starts Streamlit in a subprocess."""
    if os.path.exists(test_db_path):
        try: os.unlink(test_db_path)
        except Exception: pass
        
    init_test_db()
    seed_test_data()

    server_proc = None
    if not is_port_open(PORT):
        print(f"[Playwright Test] Starting Streamlit server on port {PORT}...")
        python_exe = os.path.join(".venv", "Scripts", "python.exe")
        if not os.path.exists(python_exe):
            python_exe = "python"
        
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{test_db_path}"
        env["TESTING"] = "true"
        
        server_proc = subprocess.Popen(
            [python_exe, "-m", "streamlit", "run", "dashboard/app.py", "--server.port", str(PORT), "--server.headless", "true"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env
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

    # Cleanup DB file
    if os.path.exists(test_db_path):
        try: os.unlink(test_db_path)
        except Exception: pass

def select_from_selectbox(page, label_text, option_text):
    """Helper to click and select an option from a Streamlit selectbox."""
    selectbox = page.locator(f"div[data-testid='stSelectbox']:has(label:has-text('{label_text}'))")
    selectbox.click()
    page.wait_for_timeout(500)
    page.locator(f"li:has-text('{option_text}')").click()
    page.wait_for_timeout(1000)

def test_complete_visual_audit():
    # Make sure screenshots folder exists
    os.makedirs("reports/screenshots", exist_ok=True)

    with sync_playwright() as p:
        # Launch headless browser with high-resolution viewport
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        
        # ----------------- SCENARIO 1: Login UI Scenarios -----------------
        print("[Playwright] Navigating to dashboard...")
        page.goto(URL, wait_until="networkidle")
        page.wait_for_selector("input[aria-label='Username']", timeout=15000)
        page.wait_for_timeout(1000)
        
        # Capture initial login page
        print("[Playwright] Capturing initial login view...")
        page.screenshot(path="reports/screenshots/login_initial.png")
        
        # Try wrong credentials
        print("[Playwright] Attempting wrong login...")
        page.fill("input[aria-label='Username']", "erika")
        page.fill("input[aria-label='Password']", "wrong_pass")
        page.press("input[aria-label='Password']", "Enter")
        page.wait_for_selector("text=User not known", timeout=10000)
        page.wait_for_timeout(500)
        
        # Capture error login page
        page.screenshot(path="reports/screenshots/login_error.png")
        
        # Successful Admin login
        print("[Playwright] Logging in as Admin (erika)...")
        page.fill("input[aria-label='Username']", "erika")
        page.fill("input[aria-label='Password']", "1234")
        page.press("input[aria-label='Password']", "Enter")
        
        # Wait for CRM tab to appear
        page.wait_for_selector("button:has-text('📇 Attorney Leads & CRM')", timeout=15000)
        page.wait_for_timeout(2000) # Let page finish animations/rendering
        
        # ----------------- SCENARIO 2: Admin Dashboard Views -----------------
        print("[Playwright] Verifying all tabs visible for Admin...")
        admin_tabs = ["📇 Attorney Leads & CRM", "🚀 Ingestion & Spool", "🔧 App Settings", "📊 Litigation Analytics", "🛠️ Administration"]
        for tab in admin_tabs:
            assert page.locator(f"button:has-text('{tab}')").is_visible(), f"Tab {tab} is missing for Admin!"

        # Screenshot Admin CRM tab
        page.screenshot(path="reports/screenshots/admin_crm.png")

        # Click Expander to view Fault Reasoning & Precedent Report
        print("[Playwright] Expanding case details to view Fault Reasoning & Precedent Report...")
        expander = page.locator("summary:has-text('Show Case Details')").first
        expander.scroll_into_view_if_needed()
        expander.click()
        page.wait_for_timeout(1000)
        
        # Verify expanded card details are present
        page.locator("text=Fault Reasoning & Precedent Report").first.scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        page.screenshot(path="reports/screenshots/expanded_lead_report.png")

        # Ingestion & Spool Tab
        print("[Playwright] Navigating to Ingestion & Spool tab...")
        page.locator("button:has-text('🚀 Ingestion & Spool')").click()
        page.wait_for_timeout(1500)
        page.screenshot(path="reports/screenshots/admin_ingestion.png")

        # App Settings Tab
        print("[Playwright] Navigating to App Settings tab...")
        page.locator("button:has-text('🔧 App Settings')").click()
        page.wait_for_timeout(1500)
        page.screenshot(path="reports/screenshots/admin_settings.png")
        
        # Update settings to verify persistence
        page.fill("input[aria-label='CallRail Account ID']", "8888")
        page.locator("button:has-text('Save Configuration')").click()
        page.wait_for_timeout(1000)
        
        # Litigation Analytics Tab
        print("[Playwright] Navigating to Litigation Analytics tab...")
        page.locator("button:has-text('📊 Litigation Analytics')").click()
        page.wait_for_timeout(2000)
        page.screenshot(path="reports/screenshots/admin_analytics.png")

        # Administration Tab
        print("[Playwright] Navigating to Administration tab...")
        page.locator("button:has-text('🛠️ Administration')").click()
        page.wait_for_timeout(1500)
        
        # Subtab 1: User Management
        print("[Playwright] Verifying Administration -> User Management...")
        page.locator("button:has-text('👥 User Management')").click()
        page.wait_for_timeout(1000)
        page.screenshot(path="reports/screenshots/admin_admin.png")

        # Subtab 2: Database & Maintenance
        print("[Playwright] Verifying Administration -> Database & Maintenance...")
        page.locator("button:has-text('🗄️ Database & Maintenance')").click()
        page.wait_for_timeout(1000)
        page.screenshot(path="reports/screenshots/admin_db_maintenance.png")
        
        # Trigger database backup
        page.locator("button:has-text('Trigger Database Backup')").click()
        page.wait_for_timeout(1500)
        page.locator("text=Backup created").scroll_into_view_if_needed()
        page.wait_for_timeout(500)
        page.screenshot(path="reports/screenshots/db_backup_success.png")

        # Subtab 3: System Logs
        print("[Playwright] Verifying Administration -> System Logs...")
        page.locator("button:has-text('📄 System Logs')").click()
        page.wait_for_timeout(1500)
        page.screenshot(path="reports/screenshots/admin_system_logs.png")

        # Close Admin context
        context.close()

        # ----------------- SCENARIO 3: Attorney Dashboard Views -----------------
        print("[Playwright] Logging in as Attorney user...")
        context_attorney = browser.new_context(viewport={"width": 1440, "height": 900})
        page_attorney = context_attorney.new_page()
        page_attorney.goto(URL, wait_until="networkidle")
        page_attorney.wait_for_selector("input[aria-label='Username']", timeout=10000)
        
        page_attorney.fill("input[aria-label='Username']", "attorney_user")
        page_attorney.fill("input[aria-label='Password']", "attorney123")
        page_attorney.press("input[aria-label='Password']", "Enter")
        
        try:
            page_attorney.wait_for_selector("button:has-text('📇 Attorney Leads & CRM')", timeout=15000)
        except Exception as e:
            page_attorney.screenshot(path="reports/screenshots/debug_attorney_login_failed.png")
            print(f"[DEBUG] Attorney login failed: {e}")
            print(f"[DEBUG] Body text:\n{page_attorney.locator('body').inner_text()}")
            raise e
        page_attorney.wait_for_timeout(2000)
        
        # Verify Attorney sees restricted tabs
        attorney_tabs = ["📇 Attorney Leads & CRM", "📊 Litigation Analytics", "🛠️ Administration"]
        for tab in attorney_tabs:
            assert page_attorney.locator(f"button:has-text('{tab}')").is_visible(), f"Tab {tab} is missing for Attorney!"
            
        assert not page_attorney.locator("button:has-text('🚀 Ingestion & Spool')").is_visible(), "Ingestion tab should be hidden for Attorney!"
        assert not page_attorney.locator("button:has-text('🔧 App Settings')").is_visible(), "Settings tab should be hidden for Attorney!"

        # Screenshots of Attorney tabs
        page_attorney.screenshot(path="reports/screenshots/attorney_crm.png")
        
        page_attorney.locator("button:has-text('📊 Litigation Analytics')").click()
        page_attorney.wait_for_timeout(1500)
        page_attorney.screenshot(path="reports/screenshots/attorney_analytics.png")

        page_attorney.locator("button:has-text('🛠️ Administration')").click()
        page_attorney.wait_for_timeout(1500)
        page_attorney.screenshot(path="reports/screenshots/attorney_admin.png")
        
        # Verify Attorney only has 👥 User Management subtab under Admin
        assert page_attorney.locator("button:has-text('👥 User Management')").is_visible(), "User management subtab should be visible for Attorney!"
        assert not page_attorney.locator("button:has-text('🗄️ Database & Maintenance')").is_visible(), "DB Maintenance should be hidden for Attorney!"
        assert not page_attorney.locator("button:has-text('📄 System Logs')").is_visible(), "System logs should be hidden for Attorney!"
        
        context_attorney.close()

        # ----------------- SCENARIO 4: Operator Dashboard Views -----------------
        print("[Playwright] Logging in as Operator user...")
        context_operator = browser.new_context(viewport={"width": 1440, "height": 900})
        page_operator = context_operator.new_page()
        page_operator.goto(URL, wait_until="networkidle")
        page_operator.wait_for_selector("input[aria-label='Username']", timeout=10000)
        
        page_operator.fill("input[aria-label='Username']", "operator_user")
        page_operator.fill("input[aria-label='Password']", "operator123")
        page_operator.press("input[aria-label='Password']", "Enter")
        
        try:
            page_operator.wait_for_selector("button:has-text('📇 Attorney Leads & CRM')", timeout=15000)
        except Exception as e:
            page_operator.screenshot(path="reports/screenshots/debug_operator_login_failed.png")
            print(f"[DEBUG] Operator login failed: {e}")
            print(f"[DEBUG] Body text:\n{page_operator.locator('body').inner_text()}")
            raise e
        page_operator.wait_for_timeout(2000)

        # Verify only CRM tab is present
        assert page_operator.locator("button:has-text('📇 Attorney Leads & CRM')").is_visible(), "CRM tab should be visible for Operator!"
        
        operator_restricted_tabs = ["🚀 Ingestion & Spool", "🔧 App Settings", "📊 Litigation Analytics", "🛠️ Administration"]
        for tab in operator_restricted_tabs:
            assert not page_operator.locator(f"button:has-text('{tab}')").is_visible(), f"Tab {tab} should be hidden for Operator!"

        # Screenshot Operator view
        page_operator.screenshot(path="reports/screenshots/operator_crm.png")

        context_operator.close()
        browser.close()

    print("[Playwright] Complete Visual Audit Test Suite Passed and screenshots successfully captured!")
