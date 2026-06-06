import pytest
from db.models import Lead, DeadLetterQueue, AppSettings, User
from db.session import Base, engine, SessionLocal, init_db

def test_models_exist():
    # Verify metadata contains the table definitions
    assert "leads" in Base.metadata.tables
    assert "dead_letter_queue" in Base.metadata.tables
    assert "settings" in Base.metadata.tables
    assert "users" in Base.metadata.tables

def test_create_and_query_models():
    # Setup test DB
    init_db()
    db = SessionLocal()
    try:
        # Create an AppSettings record
        settings = AppSettings(
            id=1,
            callrail_account_id="acc123",
            callrail_api_key="key123",
            callrail_tracking_number="track123",
            sms_template="Hello {{county}}"
        )
        db.add(settings)
        
        # Create a Lead record
        lead = Lead(
            report_id="OH-2026-TEST",
            unit_1_insured=True,
            unit_2_insured=False,
            injury_severity="A",
            phone_numbers=["123-456-7890"],
            county="Franklin",
            pipeline_stage="New Lead",
            notes=[{"timestamp": "2026-06-05T12:00:00Z", "content": "Test note", "author": "system"}]
        )
        db.add(lead)
        
        # Create a DeadLetterQueue record
        dlq = DeadLetterQueue(
            lead_id="some-id",
            payload={"test": "payload"},
            error_message="Test error",
            status="Failed"
        )
        db.add(dlq)
        
        # Create a User record
        user = User(
            username="test_user",
            email="test@example.com",
            role="Operator",
            password_hash="fake_hash",
            salt="fake_salt",
            active=True
        )
        db.add(user)
        
        db.commit()
        
        # Query and verify
        db_settings = db.query(AppSettings).filter(AppSettings.id == 1).first()
        assert db_settings.callrail_account_id == "acc123"
        
        db_lead = db.query(Lead).filter(Lead.report_id == "OH-2026-TEST").first()
        assert db_lead.county == "Franklin"
        assert len(db_lead.notes) == 1
        assert db_lead.notes[0]["content"] == "Test note"
        
        db_dlq = db.query(DeadLetterQueue).filter(DeadLetterQueue.lead_id == "some-id").first()
        assert db_dlq.error_message == "Test error"
        
        db_user = db.query(User).filter(User.username == "test_user").first()
        assert db_user.email == "test@example.com"
        assert db_user.active is True
        
        # Cleanup
        db.delete(db_settings)
        db.delete(db_lead)
        db.delete(db_dlq)
        db.delete(db_user)
        db.commit()
    finally:
        db.close()
