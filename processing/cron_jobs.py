import time
from db.session import SessionLocal
from db.models import DeadLetterQueue, Lead
from processing.router import send_callrail_sms, get_settings

def process_dead_letter_queue():
    """
    Cron job function intended to run every 15 minutes.
    Retries failed CallRail messages up to 3 times.
    """
    db = SessionLocal()
    try:
        settings = get_settings(db)
        
        # Fetch up to 50 failed entries
        failed_entries = db.query(DeadLetterQueue).filter(
            DeadLetterQueue.status == "Failed",
            DeadLetterQueue.retry_count < 3
        ).limit(50).all()
        
        print(f"Processing DLQ: Found {len(failed_entries)} entries to retry.")
        
        for entry in failed_entries:
            entry.status = "Retrying"
            db.commit()
            
            payload = entry.payload
            phone = payload.get("phone")
            body = payload.get("body")
            
            print(f"[DLQ] Retrying SMS for Lead {entry.lead_id} -> {phone}")
            
            success = send_callrail_sms(
                phone_number=phone,
                body=body,
                account_id=settings.callrail_account_id,
                api_key=settings.callrail_api_key,
                tracking_number=settings.callrail_tracking_number
            )
            
            entry.retry_count += 1
            if success:
                entry.status = "Resolved"
                
                # Update the Lead status
                lead = db.query(Lead).filter(Lead.id == entry.lead_id).first()
                if lead:
                    lead.callrail_status = "SMS Sent (Recovered)"
            else:
                entry.status = "Failed"
                
            db.commit()
            
    finally:
        db.close()

if __name__ == "__main__":
    process_dead_letter_queue()
