import os
import sys
import tempfile
import shutil
import pytest
import asyncio
from unittest.mock import MagicMock, patch

# Configure database to use a temporary SQLite file for the duration of tests
test_db_path = os.path.join(tempfile.gettempdir(), "test_leads_crm.db")
os.environ["DATABASE_URL"] = f"sqlite:///{test_db_path}"
os.environ["TESTING"] = "true"

# Ensure root directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.session import SessionLocal, init_db, Base, engine
from db.models import Lead, AppSettings, DeadLetterQueue, User
from processing.triage import calculate_triage_score, calculate_case_value, process_and_store_lead
from processing.router import trigger_outbound_routing, get_settings, format_sms_body, send_callrail_sms
from processing.cron_jobs import process_dead_letter_queue
from ingestion.pdf_parser import parse_pdf, extract_phone_numbers, SPOOL_DIR
from ingestion.download_queue import process_download_queue, download_pdf

@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Initializes the database schema once for the test module."""
    if os.path.exists(test_db_path):
        try: os.unlink(test_db_path)
        except Exception as e: print(f"Unable to delete test db: {e}")
    init_db()
    yield
    # Clean up DB file after module finish
    SessionLocal().close()
    if os.path.exists(test_db_path):
        try: os.unlink(test_db_path)
        except Exception as e: print(f"Unable to delete test db: {e}")

@pytest.fixture(autouse=True)
def clean_tables():
    """Clears all table rows before each test run to ensure isolation."""
    db = SessionLocal()
    try:
        db.query(DeadLetterQueue).delete()
        db.query(Lead).delete()
        db.query(AppSettings).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()

# --- Triage Logic Tests ---

def test_calculate_triage_score():
    # Phone present (+50), Insured (+30), Injury A (+20) -> 100
    data_100 = {
        "phone_numbers": ["6145551234"],
        "unit_1_insured": True,
        "injury_severity": "A"
    }
    assert calculate_triage_score(data_100) == 100

    # No Phone (0), Insured (+30), Injury C (0) -> 30
    data_30 = {
        "phone_numbers": [],
        "unit_2_insured": True,
        "injury_severity": "C"
    }
    assert calculate_triage_score(data_30) == 30

    # No Phone (0), Uninsured (0), Injury B (+20) -> 20
    data_20 = {
        "phone_numbers": [],
        "injury_severity": "B"
    }
    assert calculate_triage_score(data_20) == 20

def test_calculate_case_value():
    # Commercial vehicle -> High Value (2)
    assert calculate_case_value({"commercial_vehicle": True}) == 2

    # Injury A + Unit 1 Insured -> High Value (2)
    assert calculate_case_value({"injury_severity": "A", "unit_1_insured": True}) == 2

    # Injury B + Unit 1 Insured -> Med Value (1)
    assert calculate_case_value({"injury_severity": "B", "unit_1_insured": True}) == 1

    # Injury A + Unit 1 Uninsured -> Med Value (1)
    assert calculate_case_value({"injury_severity": "A", "unit_1_insured": False}) == 1

    # Low Value (0) otherwise
    assert calculate_case_value({"injury_severity": "C", "unit_1_insured": True}) == 0

# --- Lead Database Ingestion Tests ---

def test_process_and_store_lead():
    data = {
        "report_id": "OH-TEST-0001",
        "unit_1_insured": True,
        "unit_2_insured": False,
        "injury_severity": "A",
        "phone_numbers": ["6145551234"],
        "county": "Franklin",
        "crash_date": "2026-06-01",
        "commercial_vehicle": False,
        "unit_1_name": "Jonathan Miller",
        "unit_2_name": "Sarah Jenkins"
    }
    
    # Successful Insertion
    lead = process_and_store_lead(data)
    assert lead is not None
    assert lead.report_id == "OH-TEST-0001"
    assert lead.triage_score == 100
    assert lead.case_value_estimate == 2
    assert lead.county == "Franklin"
    assert lead.crash_date == "2026-06-01"
    assert lead.pipeline_stage == "New Lead"
    assert lead.unit_1_name == "Jonathan Miller"
    assert lead.unit_2_name == "Sarah Jenkins"
    assert lead.osint_checklist == {}

    # Deduplication check: duplicate insertion should return None
    duplicate = process_and_store_lead(data)
    assert duplicate is None

# --- Configuration Settings Tests ---

def test_app_settings():
    db = SessionLocal()
    try:
        # Initial retrieval creates defaults
        settings = get_settings(db)
        assert settings is not None
        assert settings.id == 1
        assert "reaching out" in settings.sms_template
        
        # Modify and Save
        settings.callrail_account_id = "ACCOUNT_123"
        db.commit()
        
        # Verify persistence
        verify = db.query(AppSettings).filter(AppSettings.id == 1).first()
        assert verify.callrail_account_id == "ACCOUNT_123"
    finally:
        db.close()

# --- PDF Downloader & Spool Tests ---

def test_download_queue_demo_bypass():
    # Creating spool directory if it doesn't exist
    if not os.path.exists(SPOOL_DIR):
        os.makedirs(SPOOL_DIR)
        
    # Test that a mock report (ends in 9000s) downloads a dummy PDF instantly
    report_id = "OH-2026-90001"
    save_path = os.path.join(SPOOL_DIR, f"{report_id}.pdf")
    if os.path.exists(save_path):
        os.remove(save_path)
        
    loop = asyncio.new_event_loop()
    try:
        async def run():
            semaphore = asyncio.Semaphore(1)
            # Pass None for session since it should bypass and write locally instantly
            return await download_pdf(None, semaphore, report_id)
        res = loop.run_until_complete(run())
        assert res == save_path
        assert os.path.exists(save_path)
        
        # Cleanup
        os.remove(save_path)
    finally:
        loop.close()

# --- PDF Parser Tests ---

def test_pdf_parser_demo_reports():
    # Test mock parser handles 9000-series reports without loading pdfplumber
    res = parse_pdf("dummy_path/OH-2026-90001.pdf")
    assert res["report_id"] == "OH-2026-90001"
    assert res["unit_1_insured"] is True
    assert res["injury_severity"] == "A"
    assert res["commercial_vehicle"] is True
    assert "6145551111" in res["phone_numbers"]

def test_extract_phone_numbers():
    text = "Driver info: cell is (614) 555-1234, work is 216.555.5678, primary 5135559999"
    phones = extract_phone_numbers(text)
    assert "6145551234" in phones
    assert "2165555678" in phones
    assert "5135559999" in phones

# --- CallRail SMS Router & DLQ Tests ---

@patch("processing.router.requests.post")
def test_trigger_outbound_routing_success(mock_post):
    # Mock successful CallRail V3 response
    mock_response = MagicMock()
    mock_response.status_code = 201
    mock_post.return_value = mock_response

    db = SessionLocal()
    try:
        # Seed settings
        settings = get_settings(db)
        settings.callrail_account_id = "ACC_1"
        settings.callrail_api_key = "KEY_1"
        settings.callrail_tracking_number = "+16145550000"
        
        # Create a lead with score >= 80 and a phone number
        lead = Lead(
            report_id="OH-ROUTE-001",
            unit_1_insured=True,
            phone_numbers=["6145558888"],
            triage_score=85,
            callrail_status="Pending"
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)
        
        # Trigger routing
        trigger_outbound_routing(lead.id)
        
        # Verify status updated
        db.refresh(lead)
        assert lead.callrail_status == "SMS Sent"
    finally:
        db.close()

@patch("processing.router.requests.post")
def test_trigger_outbound_routing_failed_to_dlq(mock_post):
    # Mock CallRail V3 failure (500)
    mock_response = MagicMock()
    mock_response.status_code = 500
    mock_response.text = "Internal Server Error"
    mock_post.return_value = mock_response

    db = SessionLocal()
    try:
        get_settings(db)
        
        lead = Lead(
            report_id="OH-ROUTE-002",
            unit_1_insured=True,
            phone_numbers=["6145558888"],
            triage_score=85,
            callrail_status="Pending"
        )
        db.add(lead)
        db.commit()
        
        trigger_outbound_routing(lead.id)
        
        # Verify status is Failed (DLQ) and DLQ entry exists
        db.refresh(lead)
        assert lead.callrail_status == "Failed (DLQ)"
        
        dlq_entry = db.query(DeadLetterQueue).filter(DeadLetterQueue.lead_id == lead.id).first()
        assert dlq_entry is not None
        assert dlq_entry.status == "Failed"
        assert dlq_entry.retry_count == 0
    finally:
        db.close()

# --- DLQ Retry Cron Tests ---

@patch("processing.cron_jobs.send_callrail_sms")
def test_dlq_retries(mock_send_sms):
    db = SessionLocal()
    try:
        # Create a lead
        lead = Lead(
            report_id="OH-DLQ-001",
            unit_1_insured=True,
            phone_numbers=["6145558888"],
            triage_score=85,
            callrail_status="Failed (DLQ)"
        )
        db.add(lead)
        db.commit()
        
        # Create a DLQ entry
        dlq = DeadLetterQueue(
            lead_id=lead.id,
            payload={"phone": "6145558888", "body": "Hello"},
            error_message="Fail",
            status="Failed",
            retry_count=0
        )
        db.add(dlq)
        db.commit()
        
        # First retry: Mock SMS failure
        mock_send_sms.return_value = False
        process_dead_letter_queue()
        
        db.refresh(dlq)
        assert dlq.retry_count == 1
        assert dlq.status == "Failed"
        
        # Second retry: Mock SMS success
        mock_send_sms.return_value = True
        process_dead_letter_queue()
        
        db.refresh(dlq)
        assert dlq.retry_count == 2
        assert dlq.status == "Resolved"
        
        # Lead status updated
        db.refresh(lead)
        assert lead.callrail_status == "SMS Sent (Recovered)"
    finally:
        db.close()

def test_osint_checklist_and_helpers():
    db = SessionLocal()
    try:
        lead = Lead(
            report_id="OH-OSINT-TEST-1",
            county="Franklin",
            crash_date="2026-06-01",
            unit_1_name="John Doe",
            unit_2_name="Jane Smith",
            osint_checklist={
                "court": True,
                "social": False,
                "employer": True,
                "vin": False,
                "weather": True,
                "news": True,
                "carrier": False,
                "license": False
            },
            notes=[]
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)

        assert lead.osint_checklist.get("court") is True
        assert lead.osint_checklist.get("social") is False
        assert lead.osint_checklist.get("weather") is True
        assert lead.osint_checklist.get("news") is True
    finally:
        db.close()

def test_user_auth_and_seeding():
    from db.auth import seed_default_admin, hash_password, verify_password
    from db.models import User
    
    db = SessionLocal()
    try:
        # Clear existing users for clean test run
        db.query(User).delete()
        db.commit()
        
        # Test seeding
        seed_default_admin(db)
        
        # Verify Erika is seeded
        erika = db.query(User).filter(User.username == "erika").first()
        assert erika is not None
        assert erika.role == "Admin"
        assert erika.active is True
        
        # Verify password validation works
        assert verify_password("1234", erika.password_hash, erika.salt) is True
        assert verify_password("wrongpassword", erika.password_hash, erika.salt) is False
        
        # Test CRUD operations
        pw_hash, salt = hash_password("operatorpwd")
        new_op = User(
            username="test_op",
            email="op@test.com",
            role="Operator",
            password_hash=pw_hash,
            salt=salt,
            active=True
        )
        db.add(new_op)
        db.commit()
        
        fetched = db.query(User).filter(User.username == "test_op").first()
        assert fetched is not None
        assert fetched.role == "Operator"
        assert verify_password("operatorpwd", fetched.password_hash, fetched.salt) is True
    finally:
        db.close()

def test_legal_knowledge_and_analysis():
    from db.legal_knowledge import get_legal_analysis, OHIO_STATUTES, OHIO_PRECEDENTS
    
    # ACDA / Rear-end case
    analysis_acda = get_legal_analysis("Franklin", is_commercial=True, injury_severity="A")
    assert any("ACDA" in code["title"] for code in analysis_acda["applicable_codes"])
    assert any("Pond v. Leslein" in prec["case"] for prec in analysis_acda["court_precedents"])
    assert any("Smiddy v. The Wedding Party" in prec["case"] for prec in analysis_acda["court_precedents"])
    assert "negligence per se" in analysis_acda["fault_reasoning"]["unit_1"]
    
    # Intersection / Non-commercial case
    analysis_yield = get_legal_analysis("Cuyahoga", is_commercial=False, injury_severity="C")
    assert any("Right-of-Way" in code["title"] for code in analysis_yield["applicable_codes"])
    assert any("State v. Connor" in prec["case"] for prec in analysis_yield["court_precedents"])
    assert not any("Smiddy v. The Wedding Party" in prec["case"] for prec in analysis_yield["court_precedents"])
    assert "failed to yield" in analysis_yield["fault_reasoning"]["unit_1"]

def test_parallel_legal_workflow():
    from processing.legal_workflow import run_parallel_multi_state_workflow
    
    demo_batch = [
        {"id": "L-TEST-OH", "state": "OH", "county": "Franklin", "crash_type": "rear_end"},
        {"id": "L-TEST-PA", "state": "PA", "county": "Allegheny", "crash_type": "intersection"}
    ]
    
    results = run_parallel_multi_state_workflow(demo_batch)
    assert len(results) == 2
    
    oh_result = next(r for r in results if r["state"] == "OH")
    assert "ACDA" in oh_result["applicable_statute"]
    assert oh_result["status"] == "COMPLETED"
    
    pa_result = next(r for r in results if r["state"] == "PA")
    assert "75 Pa. C.S. 3323" in pa_result["applicable_statute"]
    assert pa_result["status"] == "COMPLETED"

