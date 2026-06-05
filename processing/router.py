import os
import requests
import json
from db.session import SessionLocal
from db.models import Lead, DeadLetterQueue, AppSettings
from dotenv import load_dotenv

load_dotenv()

def get_settings(db) -> AppSettings:
    """Retrieve singleton AppSettings. If not present, create a default one from environment."""
    settings = db.query(AppSettings).first()
    if not settings:
        settings = AppSettings(
            id=1,
            callrail_account_id=os.getenv("CALLRAIL_ACCOUNT_ID", ""),
            callrail_api_key=os.getenv("CALLRAIL_API_KEY", ""),
            callrail_tracking_number=os.getenv("CALLRAIL_TRACKING_NUMBER", ""),
            sms_template="Hello, reaching out regarding your recent accident in {{county}} on {{crash_date}} (Report: {{report_id}}). We may be able to help. Please reply or call us.",
            twocaptcha_api_key=os.getenv("2CAPTCHA_API_KEY", ""),
            proxy_url=os.getenv("PROXY_URL", "")
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings

def format_sms_body(template: str, lead: Lead) -> str:
    """Replace placeholders like {{report_id}}, {{crash_date}}, {{county}}, {{injury_code}} in template."""
    body = template or ""
    body = body.replace("{{report_id}}", lead.report_id or "")
    body = body.replace("{{crash_date}}", lead.crash_date or "recently")
    body = body.replace("{{county}}", lead.county or "Ohio")
    body = body.replace("{{injury_code}}", lead.injury_severity or "N/A")
    return body

def send_callrail_sms(phone_number: str, body: str, account_id: str, api_key: str, tracking_number: str) -> bool:
    """Send dynamic SMS via CallRail API V3."""
    if not account_id or not api_key:
        print("CallRail credentials missing.")
        return False
        
    url = f"https://api.callrail.com/v3/a/{account_id}/text_messages.json"
    headers = {
        "Authorization": f"Token token=\"{api_key}\"",
        "Content-Type": "application/json"
    }
    
    payload = {
        "to": phone_number,
        "from": tracking_number,
        "body": body
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        if response.status_code in [200, 201]:
            print(f"SMS sent successfully to {phone_number}.")
            return True
        else:
            print(f"CallRail API error: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"Network error sending SMS: {e}")
        return False

def trigger_outbound_routing(lead_id: str, phone_number: str = None):
    """
    Check if lead meets criteria (score >= 80) and has phone numbers.
    If so, attempt to send SMS. If it fails, add to DLQ.
    """
    db = SessionLocal()
    try:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if not lead:
            print(f"Lead {lead_id} not found.")
            return
            
        if lead.triage_score >= 80 and lead.phone_numbers:
            settings = get_settings(db)
            target_phone = phone_number or lead.phone_numbers[0]
            
            sms_body = format_sms_body(settings.sms_template, lead)
            
            success = send_callrail_sms(
                phone_number=target_phone,
                body=sms_body,
                account_id=settings.callrail_account_id,
                api_key=settings.callrail_api_key,
                tracking_number=settings.callrail_tracking_number
            )
            
            if success:
                lead.callrail_status = "SMS Sent"
                db.commit()
            else:
                lead.callrail_status = "Failed (DLQ)"
                # Check if it's already in the DLQ to prevent duplicate insertions
                existing_dlq = db.query(DeadLetterQueue).filter(DeadLetterQueue.lead_id == lead.id).first()
                if not existing_dlq:
                    dlq_entry = DeadLetterQueue(
                        lead_id=lead.id,
                        payload={"phone": target_phone, "body": sms_body},
                        error_message="CallRail API request failed or timed out",
                        status="Failed",
                        retry_count=0
                    )
                    db.add(dlq_entry)
                else:
                    existing_dlq.status = "Failed" # Reset status for retry
                db.commit()
    finally:
        db.close()
