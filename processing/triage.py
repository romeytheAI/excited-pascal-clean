from typing import Dict, Any, Optional
from db.models import Lead
from db.session import SessionLocal
from db.legal_knowledge import get_legal_analysis

def calculate_triage_score(data: Dict[str, Any]) -> int:
    """
    Calculate the triage score based on specific criteria:
    - Phones present (>0): +50 pts
    - Either unit is insured: +30 pts
    - Injury severity is A or B: +20 pts
    """
    score = 0
    
    if len(data.get("phone_numbers", [])) > 0:
        score += 50
        
    if data.get("unit_1_insured") or data.get("unit_2_insured"):
        score += 30
        
    if data.get("injury_severity") in ["A", "B"]:
        score += 20
        
    return score

def calculate_case_value(data: Dict[str, Any]) -> int:
    """
    Determine the Case Value Estimate tier:
    - 2 (High Value): Commercial vehicle involved OR (Injury severity 'A' + Unit 1 Insured).
    - 1 (Medium Value): (Injury severity 'B' + Unit 1 Insured) OR (Injury severity 'A' + Unit 1 Uninsured).
    - 0 (Standard Value): Everything else.
    """
    if data.get("commercial_vehicle", False):
        return 2
        
    injury = data.get("injury_severity")
    u1_insured = data.get("unit_1_insured", False)
    
    if injury == "A":
        if u1_insured:
            return 2
        else:
            return 1
            
    if injury == "B":
        if u1_insured:
            return 1
            
    return 0

def process_and_store_lead(data: Dict[str, Any]) -> Optional[Lead]:
    """
    Deduplicate by report_id. If new, calculate score/value and insert into the database.
    Returns the new Lead object, or None if it was a duplicate.
    """
    db = SessionLocal()
    try:
        report_id = data.get("report_id")
        
        # Deduplication check
        existing = db.query(Lead).filter(Lead.report_id == report_id).first()
        if existing:
            print(f"[{report_id}] Duplicate found in database. Skipping insertion.")
            return None
            
        score = calculate_triage_score(data)
        val_tier = calculate_case_value(data)
        
        # Calculate dynamic legal fault reasoning, applicable traffic codes, and regional stats
        legal_info = get_legal_analysis(
            data.get("county"), 
            data.get("commercial_vehicle", False), 
            data.get("injury_severity")
        )
        
        new_lead = Lead(
            report_id=report_id,
            unit_1_insured=data.get("unit_1_insured", False),
            unit_2_insured=data.get("unit_2_insured", False),
            injury_severity=data.get("injury_severity"),
            phone_numbers=data.get("phone_numbers", []),
            triage_score=score,
            callrail_status="Pending" if score >= 80 else "Skipped",
            county=data.get("county"),
            crash_date=data.get("crash_date"),
            pipeline_stage="New Lead",
            notes=[],
            commercial_vehicle=data.get("commercial_vehicle", False),
            case_value_estimate=val_tier,
            unit_1_name=data.get("unit_1_name"),
            unit_2_name=data.get("unit_2_name"),
            osint_checklist={},
            legal_analysis=legal_info
        )
        
        db.add(new_lead)
        db.commit()
        db.refresh(new_lead)
        
        print(f"[{report_id}] Successfully ingested with Triage Score: {score}, Case Value Tier: {val_tier}")
        return new_lead
        
    except Exception as e:
        db.rollback()
        print(f"[{data.get('report_id')}] Failed to process lead: {e}")
        return None
    finally:
        db.close()
