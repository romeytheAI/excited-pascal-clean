import uuid
from sqlalchemy import Column, String, Boolean, Integer, JSON
from db.session import Base

class Lead(Base):
    __tablename__ = "leads"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    report_id = Column(String, unique=True, index=True, nullable=False)
    unit_1_insured = Column(Boolean, default=False)
    unit_2_insured = Column(Boolean, default=False)
    injury_severity = Column(String, nullable=True) # 'A', 'B', 'C', or null
    phone_numbers = Column(JSON, default=list)      # Use JSON for SQLite instead of PostgreSQL ARRAY
    triage_score = Column(Integer, default=0)
    callrail_status = Column(String, default="Pending")
    
    # New scaled fields for CRM
    county = Column(String, nullable=True)
    crash_date = Column(String, nullable=True)
    pipeline_stage = Column(String, default="New Lead", nullable=False)
    notes = Column(JSON, default=list, nullable=False) # List of dicts: [{"timestamp": "...", "content": "...", "author": "..."}]
    commercial_vehicle = Column(Boolean, default=False)
    case_value_estimate = Column(Integer, default=0) # 0=Low, 1=Medium, 2=High
    
    # Attorney Specific Case Settlement estimate override
    settlement_estimate = Column(Integer, default=0, nullable=False) # 0 means use default weights
    
    # Party names for OSINT searches
    unit_1_name = Column(String, nullable=True) # At-fault driver
    unit_2_name = Column(String, nullable=True) # Innocent driver/party
    
    # OSINT discovery checklist state
    osint_checklist = Column(JSON, default=dict, nullable=False) # {"court": bool, "social": bool, "employer": bool, "vin": bool}
    
    # Legal Fault Reasoning and Case Precedents
    legal_analysis = Column(JSON, default=dict, nullable=False) # Stores structured legal analysis JSON

class DeadLetterQueue(Base):
    __tablename__ = "dead_letter_queue"

    id = Column(Integer, primary_key=True, autoincrement=True)
    lead_id = Column(String, index=True)
    payload = Column(JSON)
    error_message = Column(String)
    retry_count = Column(Integer, default=0)
    status = Column(String, default="Failed") # Failed, Retrying, Resolved

class AppSettings(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, default=1)
    callrail_account_id = Column(String, nullable=True)
    callrail_api_key = Column(String, nullable=True)
    callrail_tracking_number = Column(String, nullable=True)
    sms_template = Column(String, nullable=True)
    twocaptcha_api_key = Column(String, nullable=True)
    proxy_url = Column(String, nullable=True)

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, nullable=True)
    role = Column(String, default="Operator", nullable=False) # Admin, Attorney, Operator
    password_hash = Column(String, nullable=False)
    salt = Column(String, nullable=False)
    active = Column(Boolean, default=True, nullable=False)
    created_at = Column(String, nullable=True)
