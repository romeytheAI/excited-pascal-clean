import streamlit as st
import sys
import os
import time
import threading
import pandas as pd
import pydeck as pdk

# Ensure the root directory is in sys.path so we can import from db, processing, and ingestion
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.session import SessionLocal, init_db
from db.models import Lead, AppSettings, DeadLetterQueue
from processing.triage import process_and_store_lead
from processing.router import trigger_outbound_routing, get_settings, format_sms_body
from processing.cron_jobs import process_dead_letter_queue
from ingestion.scraper import scrape_ohio_dps
from ingestion.download_queue import process_download_queue
from ingestion.pdf_parser import parse_pdf, SPOOL_DIR

# --- Major Ohio Counties Coordinates Mapping ---
COUNTY_COORDS = {
    "Franklin": (39.9612, -82.9988),
    "Cuyahoga": (41.4993, -81.6944),
    "Hamilton": (39.1031, -84.5120),
    "Lucas": (41.6528, -83.5379),
    "Montgomery": (39.7589, -84.1916),
    "Summit": (41.0814, -81.5190),
    "Stark": (40.7989, -81.3784),
    "Mahoning": (41.0998, -80.6496),
    "Butler": (39.4445, -84.5097),
    "Lorain": (41.3857, -82.1554),
    "Warren": (39.4298, -84.1681),
    "Lake": (41.6912, -81.2589),
    "Delaware": (40.2798, -82.9961),
    "Clermont": (39.0435, -84.1506),
    "Medina": (41.1158, -81.8841),
}

# --- Unified Background Daemon Thread ---
class BackgroundDaemon:
    def __init__(self):
        self.status = "Idle"
        self.running = False
        self.records_found = 0
        self.last_run = None
        self.thread = None
        self._lock = threading.Lock()
        
    def start(self):
        with self._lock:
            if self.running:
                return
            self.running = True
            self.thread = threading.Thread(target=self._run_loop, daemon=True)
            self.thread.start()
            
    def stop(self):
        with self._lock:
            self.running = False
            
    def _run_loop(self):
        print("[Daemon] Background worker loop started.")
        while self.running:
            try:
                self.status = "Scraping"
                self.last_run = time.strftime("%Y-%m-%d %H:%M:%S")
                print("[Daemon] Running background ingestion...")
                
                # Setup session and settings
                db = SessionLocal()
                settings = get_settings(db)
                db.close()
                
                scraped_records = []
                import asyncio
                loop = asyncio.new_event_loop()
                
                async def run_pipeline():
                    records = []
                    async for r in scrape_ohio_dps():
                        records.append(r)
                    
                    if records:
                        await process_download_queue(records)
                    return records
                    
                try:
                    scraped_records = loop.run_until_complete(run_pipeline())
                finally:
                    loop.close()
                
                # Process and store leads
                db_leads = []
                for r in scraped_records:
                    report_id = r["report_id"]
                    pdf_path = os.path.join(SPOOL_DIR, f"{report_id}.pdf")
                    if os.path.exists(pdf_path):
                        parsed = parse_pdf(pdf_path)
                        if not parsed.get("crash_date"):
                            parsed["crash_date"] = r.get("crash_date")
                        if not parsed.get("county"):
                            parsed["county"] = r.get("county")
                        lead = process_and_store_lead(parsed)
                        if lead:
                            db_leads.append(lead)
                            
                # Auto-route high-scoring leads (Triage Score >= 80)
                for lead in db_leads:
                    if lead.triage_score >= 80:
                        trigger_outbound_routing(lead.id)
                
                # Retry DLQ failues
                process_dead_letter_queue()
                
                self.records_found += len(scraped_records)
                self.status = "Idle"
                
            except Exception as e:
                print(f"[Daemon] Error in background loop: {e}")
                self.status = f"Error: {str(e)[:50]}"
                
            # Sleep for 15 minutes
            for _ in range(900):
                if not self.running:
                    break
                time.sleep(1)

@st.cache_resource
def get_background_daemon():
    daemon = BackgroundDaemon()
    daemon.start()
    return daemon

# --- Basic Authentication ---
def check_password():
    """Returns `True` if the user had the correct password."""
    from db.auth import verify_password
    from db.models import User
    from db.session import SessionLocal

    def password_entered():
        u = st.session_state["username"].strip().lower()
        p = st.session_state["password"]
        
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.username == u).first()
            if user and user.active and verify_password(p, user.password_hash, user.salt):
                st.session_state["password_correct"] = True
                st.session_state["user_role"] = user.role
                st.session_state["user_id"] = user.id
                st.session_state["user_name"] = user.username
                del st.session_state["password"]  # don't store password
            else:
                st.session_state["password_correct"] = False
        finally:
            db.close()

    if "password_correct" not in st.session_state:
        st.text_input("Username", key="username")
        st.text_input("Password", type="password", on_change=password_entered, key="password")
        return False
    elif not st.session_state["password_correct"]:
        st.text_input("Username", key="username")
        st.text_input("Password", type="password", on_change=password_entered, key="password")
        st.error("😕 User not known, inactive, or password incorrect")
        return False
    else:
        return True

def fetch_leads():
    db = SessionLocal()
    leads = db.query(Lead).order_by(Lead.triage_score.desc()).all()
    db.close()
    return leads

def get_dlq_stats():
    db = SessionLocal()
    total = db.query(DeadLetterQueue).count()
    failed = db.query(DeadLetterQueue).filter(DeadLetterQueue.status == "Failed").count()
    db.close()
    return total, failed

def get_custom_stages(db) -> list:
    return ["New Lead", "Contacted", "Consultation Scheduled", "Retained", "Closed"]

# --- Main App ---
def main():
    # Defensively scope lead variable to prevent UnboundLocalError
    lead = None
    st.set_page_config(page_title="Ohio DPS Triage CRM", layout="wide")
    
    # Initialize SQLite database
    init_db()
    
    # Seed default administrator if empty
    from db.auth import seed_default_admin
    from db.session import SessionLocal
    db = SessionLocal()
    try:
        seed_default_admin(db)
    finally:
        db.close()
    
    # Trigger background daemon immediately
    daemon = get_background_daemon()
    
    if not check_password():
        st.stop()

    # --- Custom CSS Styling (Dark Theme & Gold Accents) ---
    st.markdown(
        """
        <style>
        /* Fade-in & Slide-up Keyframe Animations */
        @keyframes fadeIn {
            from { opacity: 0; }
            to { opacity: 1; }
        }
        @keyframes slideUp {
            from { transform: translateY(15px); opacity: 0; }
            to { transform: translateY(0); opacity: 1; }
        }
        @keyframes pulseGlow {
            0% { box-shadow: 0 0 5px rgba(220, 53, 69, 0.4); }
            50% { box-shadow: 0 0 15px rgba(220, 53, 69, 0.8); }
            100% { box-shadow: 0 0 5px rgba(220, 53, 69, 0.4); }
        }
        
        /* Apply entry animations to main elements */
        .reportview-container {
            background-color: #0d0d0d;
        }
        h1, h2, h3 {
            color: #d4a017 !important;
            font-family: 'Outfit', 'Inter', sans-serif;
            animation: fadeIn 0.8s ease-out;
        }
        
        /* Glassmorphism Frosted Cards */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: rgba(26, 26, 26, 0.65) !important;
            backdrop-filter: blur(8px) !important;
            border: 1px solid rgba(212, 160, 23, 0.15) !important;
            border-radius: 10px !important;
            padding: 18px !important;
            margin-bottom: 15px !important;
            box-shadow: 0 4px 30px rgba(0, 0, 0, 0.5) !important;
            transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1) !important;
            animation: slideUp 0.6s ease-out;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {
            border: 1px solid rgba(212, 160, 23, 0.4) !important;
            box-shadow: 0 8px 32px rgba(212, 160, 23, 0.15) !important;
            transform: translateY(-2px);
        }
        
        /* Premium Buttons with transitions */
        .stButton>button {
            background-color: #2a2a2a !important;
            color: #e8e8e8 !important;
            border: 1px solid #d4a017 !important;
            border-radius: 6px;
            font-weight: bold;
            padding: 8px 16px !important;
            transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
        }
        .stButton>button:hover {
            background-color: #d4a017 !important;
            color: #0d0d0d !important;
            box-shadow: 0 0 15px rgba(212, 160, 23, 0.5) !important;
            transform: translateY(-1px);
        }
        .stButton>button:active {
            transform: translateY(1px);
        }
        
        .metric-card {
            background: rgba(42, 42, 42, 0.5);
            border: 1px solid rgba(212, 160, 23, 0.2);
            border-radius: 8px;
            padding: 15px;
            text-align: center;
            backdrop-filter: blur(4px);
            transition: border-color 0.3s;
        }
        .metric-card:hover {
            border-color: rgba(212, 160, 23, 0.5);
        }
        
        .alert-box {
            background-color: rgba(220, 53, 69, 0.12);
            border: 1px solid #dc3545;
            border-radius: 8px;
            padding: 12px;
            margin-bottom: 15px;
            color: #ff6b6b;
            animation: pulseGlow 3s infinite alternate;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    # --- Header Panel ---
    st.title("⚖️ Ohio DPS Triage CRM")
    
    # Dynamic Auto-Refresh Control
    st.sidebar.markdown("### ⚙️ Operator Controls")
    refresh_rate = st.sidebar.selectbox("Dashboard Auto-Refresh", ["Manual Only", "10 seconds", "30 seconds", "1 minute"])
    
    if refresh_rate == "10 seconds":
        st.write("<script>setTimeout(function(){window.location.reload();}, 10000);</script>", unsafe_allow_html=True)
    elif refresh_rate == "30 seconds":
        st.write("<script>setTimeout(function(){window.location.reload();}, 30000);</script>", unsafe_allow_html=True)
    elif refresh_rate == "1 minute":
        st.write("<script>setTimeout(function(){window.location.reload();}, 60000);</script>", unsafe_allow_html=True)

    # Trigger DLQ status
    dlq_total, dlq_failed = get_dlq_stats()
    if dlq_failed > 0:
        st.sidebar.warning(f"⚠️ {dlq_failed} failed SMS in DLQ! Retrying automatically.")

    # Multi-tab layout
    # Multi-tab layout
    user_role = st.session_state.get("user_role", "Operator")
    if user_role == "Admin":
        tab_list = ["📇 Attorney Leads & CRM", "🚀 Ingestion & Spool", "🔧 App Settings", "📊 Litigation Analytics", "🛠️ Administration"]
    elif user_role == "Attorney":
        tab_list = ["📇 Attorney Leads & CRM", "📊 Litigation Analytics", "🛠️ Administration"]
    else:  # Operator / Paralegal (Minimum Access)
        tab_list = ["📇 Attorney Leads & CRM"]
        
    tabs = st.tabs(tab_list)
    tab_map = {title: tab_obj for title, tab_obj in zip(tab_list, tabs)}
    has_admin = user_role in ["Admin", "Attorney"]
    # --- TAB 1: Leads & CRM ---
    with tab_map["📇 Attorney Leads & CRM"]:
        leads = fetch_leads()
        
        # Priority Alert
        critical_new_leads = [l for l in leads if l.triage_score >= 80 and l.pipeline_stage == "New Lead"]
        if critical_new_leads:
            col_alert1, col_alert2 = st.columns([3, 1])
            with col_alert1:
                st.markdown(
                    f"""
                    <div class="alert-box">
                        <b>🚨 Urgent Alert:</b> {len(critical_new_leads)} critical new leads are waiting for immediate outreach! (Triage Score &ge; 80)
                    </div>
                    """, 
                    unsafe_allow_html=True
                )
            with col_alert2:
                st.write("") # Spacer
                if "filter_critical_only" not in st.session_state:
                    st.session_state["filter_critical_only"] = False
                
                if st.session_state["filter_critical_only"]:
                    if st.button("📋 Show All Leads", use_container_width=True):
                        st.session_state["filter_critical_only"] = False
                        st.rerun()
                else:
                    if st.button("🔍 Filter Actions", use_container_width=True):
                        st.session_state["filter_critical_only"] = True
                        st.rerun()

        if st.session_state.get("filter_critical_only", False):
            leads = critical_new_leads
            st.info("Filtering leads by: **Critical Triage Score & New Lead Pipeline Stage**")

        st.markdown("### Real-time Case Pipeline")
        
        if not leads:
            st.info("No leads match current filter criteria.")
        else:
            # Filter bar
            cols_filter = st.columns(5)
            with cols_filter[0]:
                filter_tier = st.selectbox("Triage Tier", ["All", "Tier 1 Critical", "Tier 2 Hot", "Tier 3 Warm", "Tier 4 Cold"])
            with cols_filter[1]:
                filter_val = st.selectbox("Valuation Tier", ["All", "💎 High-Value ($100k+)", "🚗 Medium-Value ($25k-$100k)", "📞 Standard-Value (<$25k)"])
            with cols_filter[2]:
                filter_stage = st.selectbox("Pipeline Stage", ["All", "New Lead", "Contacted", "Consultation Scheduled", "Retained", "Closed"])
            with cols_filter[3]:
                all_counties = list(set([l.county for l in leads if l.county]))
                filter_county = st.selectbox("County", ["All"] + all_counties)
            with cols_filter[4]:
                sort_by = st.selectbox("Sort Leads By", ["Triage Score (Desc)", "Case Value (Desc)", "Crash Date (Newest)", "County Name"])

            # Filter logic
            filtered_leads = []
            for lead in leads:
                # Tier check
                tier = 4
                if lead.triage_score >= 80:
                    tier = 1 if (lead.unit_1_insured or lead.unit_2_insured) and lead.injury_severity == "A" else 2
                elif lead.phone_numbers or lead.unit_1_insured or lead.unit_2_insured:
                    tier = 3
                
                if filter_tier != "All":
                    if filter_tier == "Tier 1 Critical" and tier != 1: continue
                    if filter_tier == "Tier 2 Hot" and tier != 2: continue
                    if filter_tier == "Tier 3 Warm" and tier != 3: continue
                    if filter_tier == "Tier 4 Cold" and tier != 4: continue

                # Valuation check
                if filter_val != "All":
                    if filter_val.startswith("💎") and lead.case_value_estimate != 2: continue
                    if filter_val.startswith("🚗") and lead.case_value_estimate != 1: continue
                    if filter_val.startswith("📞") and lead.case_value_estimate != 0: continue

                # Stage check
                if filter_stage != "All" and lead.pipeline_stage != filter_stage:
                    continue

                # County check
                if filter_county != "All" and lead.county != filter_county:
                    continue

                filtered_leads.append(lead)

            # Sort logic
            if sort_by == "Triage Score (Desc)":
                filtered_leads.sort(key=lambda x: x.triage_score, reverse=True)
            elif sort_by == "Case Value (Desc)":
                val_weights = {2: 100000, 1: 35000, 0: 10000}
                filtered_leads.sort(key=lambda x: x.settlement_estimate if x.settlement_estimate > 0 else val_weights.get(x.case_value_estimate, 10000), reverse=True)
            elif sort_by == "Crash Date (Newest)":
                filtered_leads.sort(key=lambda x: x.crash_date or "", reverse=True)
            elif sort_by == "County Name":
                filtered_leads.sort(key=lambda x: x.county or "")

            # Display leads
            for lead in filtered_leads:
                tier_num = 4
                if lead.triage_score >= 80:
                    tier_num = 1 if (lead.unit_1_insured or lead.unit_2_insured) and lead.injury_severity == "A" else 2
                elif lead.phone_numbers or lead.unit_1_insured or lead.unit_2_insured:
                    tier_num = 3
                
                tier_colors = {1: "#dc3545", 2: "#d4a017", 3: "#ffc107", 4: "#6c757d"}
                tier_badge = f"<span style='background-color:{tier_colors[tier_num]}; color:black; padding:3px 6px; border-radius:4px; font-weight:bold; font-size:11px;'>Tier {tier_num}</span>"
                
                val_badges = {
                    2: "<span style='background-color:#5c35ff; color:white; padding:3px 6px; border-radius:4px; font-weight:bold; font-size:11px;'>💎 HIGH VALUE</span>",
                    1: "<span style='background-color:#d4a017; color:black; padding:3px 6px; border-radius:4px; font-weight:bold; font-size:11px;'>🚗 MED VALUE</span>",
                    0: "<span style='background-color:#6c757d; color:white; padding:3px 6px; border-radius:4px; font-weight:bold; font-size:11px;'>📞 STANDARD VALUE</span>"
                }
                val_badge = val_badges.get(lead.case_value_estimate, val_badges[0])

                # Litigation flags
                flags_html = []
                if lead.commercial_vehicle:
                    flags_html.append("<span style='background-color:#2a2a2a; border:1px solid #d4a017; color:#d4a017; padding:2px 6px; border-radius:4px; font-size:10px; margin-right:5px;'>%s Commercial Vehicle</span>" % "🚛")
                if lead.unit_1_insured and len(lead.phone_numbers) > 0:
                    flags_html.append("<span style='background-color:#2a2a2a; border:1px solid #28a745; color:#28a745; padding:2px 6px; border-radius:4px; font-size:10px; margin-right:5px;'>%s Passenger Recovery</span>" % "⚖️")
                if lead.county in ["Franklin", "Cuyahoga", "Hamilton", "Lucas"]:
                    flags_html.append("<span style='background-color:#2a2a2a; border:1px solid #dc3545; color:#dc3545; padding:2px 6px; border-radius:4px; font-size:10px; margin-right:5px;'>%s High Verdict County</span>" % "🏛️")
                flags_str = " ".join(flags_html)

                # Valuation display
                val_amount = lead.settlement_estimate if lead.settlement_estimate > 0 else ({2: 100000, 1: 35000, 0: 10000}.get(lead.case_value_estimate, 10000))
                card_title = f"Report: {lead.report_id} | {lead.county or 'Ohio'} County | Est. Case Value: ${val_amount:,}"
                
                with st.container(border=True):
                    st.markdown(f"{val_badge} {tier_badge} {flags_str}", unsafe_allow_html=True)
                    st.markdown(f"#### {card_title}")
                    
                    # Clickable Timeline Progress Bar
                    stages_list = ["New Lead", "Contacted", "Consultation Scheduled", "Retained", "Closed"]
                    try:
                        current_stage_idx = stages_list.index(lead.pipeline_stage)
                    except ValueError:
                        current_stage_idx = 0
                    
                    cols_timeline = st.columns(len(stages_list))
                    for idx, stage_name in enumerate(stages_list):
                        if idx == current_stage_idx:
                            btn_label = f"🟡 {stage_name}"
                        elif idx < current_stage_idx:
                            btn_label = f"✅ {stage_name}"
                        else:
                            btn_label = f"⚪ {stage_name}"
                        
                        if cols_timeline[idx].button(btn_label, key=f"time_{lead.id}_{stage_name}", use_container_width=True):
                            db_session = SessionLocal()
                            db_lead = db_session.query(Lead).filter(Lead.id == lead.id).first()
                            db_lead.pipeline_stage = stage_name
                            db_session.commit()
                            db_session.close()
                            st.toast(f"Pipeline updated to: {stage_name}!", icon="📈")
                            st.rerun()
                    
                    st.write("") # Spacer

                    # Details Expander
                    with st.expander("🔍 Show Case Details, Clickable Phone Tools & Notes"):
                        cols_details = st.columns(3)
                        with cols_details[0]:
                            st.markdown("**Vehicle Cargo/Carrier Details**")
                            st.write(f"- Commercial Carrier: {'Yes' if lead.commercial_vehicle else 'No'}")
                            st.write(f"- At-Fault (Unit 1) Insured: {'Yes' if lead.unit_1_insured else 'No'}")
                            st.write(f"- Innocent (Unit 2) Insured: {'Yes' if lead.unit_2_insured else 'No'}")
                            st.write(f"- Crash Date: `{lead.crash_date or 'N/A'}`")
                        with cols_details[1]:
                            st.markdown("**Damages & Severity**")
                            st.write(f"- Injury Code: `{lead.injury_severity or 'None'}`")
                            st.write(f"- Triage Score: `{lead.triage_score} pts`")
                            st.write(f"- CallRail SMS status: `{lead.callrail_status}`")
                        with cols_details[2]:
                            st.markdown("**Smart Phone Integrations** (Click for actions)")
                            if lead.phone_numbers:
                                for ph in lead.phone_numbers:
                                    with st.popover(f"📞 {ph}", use_container_width=True):
                                        st.markdown(f"### Actions for `{ph}`")
                                        st.markdown(f"📞 **[Click to Dial number](tel:{ph})**")
                                        
                                        if st.button("💬 Send CallRail SMS to this number", key=f"pop_sms_{lead.id}_{ph}"):
                                            trigger_outbound_routing(lead.id, phone_number=ph)
                                            st.toast(f"SMS dispatched to {ph}!", icon="📩")
                                            st.rerun()
                                            
                                        st.code(ph, language="text")
                                        st.caption("Click box above to copy number")
                            else:
                                st.write("No phones extracted from PDF.")

                        # Fault Reasoning & Precedent Report
                        st.markdown("---")
                        st.markdown("#### ⚖️ Fault Reasoning & Precedent Report")
                        
                        legal_analysis = lead.legal_analysis or {}
                        if not legal_analysis:
                            from db.legal_knowledge import get_legal_analysis
                            legal_analysis = get_legal_analysis(lead.county, lead.commercial_vehicle, lead.injury_severity)
                        
                        cols_legal = st.columns(2)
                        with cols_legal[0]:
                            st.markdown("**At-Fault Party (Unit 1) Negligence Reasoning**")
                            st.write(legal_analysis.get("fault_reasoning", {}).get("unit_1", "N/A"))
                            
                            st.markdown("**Applicable Traffic Codes**")
                            for code in legal_analysis.get("applicable_codes", []):
                                st.markdown(f"- **[{code['code']}]({code['url']})**: {code['title']} - *{code['description']}*")
                                
                        with cols_legal[1]:
                            st.markdown("**Innocent Party (Unit 2) Contributory Negligence Reasoning**")
                            st.write(legal_analysis.get("fault_reasoning", {}).get("unit_2", "N/A"))
                            
                            st.markdown("**Judicial Precedents**")
                            for prec in legal_analysis.get("court_precedents", []):
                                st.markdown(f"- **[{prec['case']} ({prec['citation']})]({prec['url']})**: *{prec['summary']}*")
                                
                        # ruling stats
                        stats = legal_analysis.get("ruling_statistics", [])
                        if stats:
                            st.markdown("**📊 Regional Jury Verdict Statistics (Ohio MVA Cases by Year)**")
                            df_stats = pd.DataFrame(stats)
                            df_stats["Average Payout"] = df_stats["average_payout"].apply(lambda x: f"${x:,}")
                            df_stats = df_stats.drop(columns=["average_payout"])
                            df_stats.columns = ["Year", "Plaintiff Verdicts %", "Defense Verdicts %", "Avg Settlement"]
                            
                            # Custom markdown table to bypass pyarrow requirement
                            md_lines = [
                                "| Year | Plaintiff Verdicts % | Defense Verdicts % | Avg Settlement |",
                                "| :--- | :---: | :---: | :--- |"
                            ]
                            for _, row in df_stats.iterrows():
                                md_lines.append(f"| {row['Year']} | {row['Plaintiff Verdicts %']}% | {row['Defense Verdicts %']}% | {row['Avg Settlement']} |")
                            st.markdown("\n".join(md_lines))

                        # OSINT Public Records & Social Discovery
                        st.markdown("---")
                        st.markdown("#### 🌐 OSINT Public Records & Party History Discovery")
                        
                        col_names = st.columns(2)
                        with col_names[0]:
                            u1_name_val = st.text_input("At-Fault Driver (Unit 1)", value=lead.unit_1_name or "", key=f"u1_name_{lead.id}")
                        with col_names[1]:
                            u2_name_val = st.text_input("Innocent Driver/Party (Unit 2)", value=lead.unit_2_name or "", key=f"u2_name_{lead.id}")
                            
                        # Save name updates
                        if u1_name_val != lead.unit_1_name or u2_name_val != lead.unit_2_name:
                            db_session = SessionLocal()
                            db_lead = db_session.query(Lead).filter(Lead.id == lead.id).first()
                            db_lead.unit_1_name = u1_name_val
                            db_lead.unit_2_name = u2_name_val
                            db_session.commit()
                            db_session.close()
                            st.toast("Party names updated!", icon="📝")
                            st.rerun()

                        # Dynamic Discovery Links
                        import urllib.parse
                        
                        def make_google_link(name, suffix=""):
                            q = urllib.parse.quote(f'"{name}" {suffix}')
                            return f"https://www.google.com/search?q={q}"
                            
                        def make_fb_link(name):
                            q = urllib.parse.quote(name)
                            return f"https://www.facebook.com/search/top/?q={q}"
                            
                        def make_li_link(name):
                            q = urllib.parse.quote(name)
                            return f"https://www.linkedin.com/search/results/all/?keywords={q}"
                            
                        def make_court_link(name, county):
                            co = (county or "").strip().capitalize()
                            if co == "Franklin":
                                return "https://clerk.franklincountyohio.gov/esearch/"
                            elif co == "Cuyahoga":
                                return "https://cp.cuyahogacounty.us/court-records/search/"
                            elif co == "Hamilton":
                                return "https://www.courtclerk.org/case-lookup/"
                            elif co == "Summit":
                                return "https://www.summitcpcourt.net/case-search/"
                            elif co == "Montgomery":
                                return "https://pro.mcohio.org/"
                            elif co == "Lucas":
                                return "https://www.lucascountyclerk.org/"
                            else:
                                q = urllib.parse.quote(f'"{name}" "{co} County" court docket Ohio')
                                return f"https://www.google.com/search?q={q}"

                        def make_maps_link(county):
                            q = urllib.parse.quote(f"{county} County, Ohio")
                            return f"https://www.google.com/maps/search/?api=1&query={q}"

                        def make_weather_link(county, date_str):
                            if not date_str:
                                date_str = "today"
                            q = urllib.parse.quote(f"weather in {county} County Ohio on {date_str}")
                            return f"https://www.wolframalpha.com/input?i={q}"

                        def make_news_link(county, date_str):
                            if date_str:
                                term = f'site:news OR "crash" OR "accident" OR "wreck" "{county} County" "{date_str}"'
                            else:
                                term = f'site:news OR "crash" OR "accident" OR "wreck" "{county} County" Ohio'
                            q = urllib.parse.quote(term)
                            return f"https://www.google.com/search?q={q}"

                        def make_fmcsa_link(name):
                            q = urllib.parse.quote(f'site:safer.fmcsa.dot.gov OR "DOT number" OR "carrier safety check" "{name}"')
                            return f"https://www.google.com/search?q={q}"

                        def make_sos_link(name):
                            q = urllib.parse.quote(f'site:businesssearch.ohiosos.gov OR "Secretary of State" Ohio "{name}"')
                            return f"https://www.google.com/search?q={q}"

                        def make_elicense_link(name):
                            q = urllib.parse.quote(f'site:elicense.ohio.gov "{name}"')
                            return f"https://www.google.com/search?q={q}"

                        def make_npi_link(name):
                            q = urllib.parse.quote(f'site:npiregistry.cms.hhs.gov "{name}"')
                            return f"https://www.google.com/search?q={q}"

                        def make_avvo_link(name):
                            q = urllib.parse.quote(f'site:avvo.com "{name}"')
                            return f"https://www.google.com/search?q={q}"
                            
                        # Layout OSINT Links
                        st.markdown("<h5 style='color:#d4a017;'>📊 OSINT Discovery Links</h5>", unsafe_allow_html=True)
                        
                        col_osint1, col_osint2 = st.columns(2)
                        
                        with col_osint1:
                            st.markdown("🚀 **Crash Scene & News Discovery**")
                            county_name = lead.county or "Franklin"
                            crash_dt = lead.crash_date or ""
                            st.markdown(f"- 🗺️ [Google Maps Scene Lookup]({make_maps_link(county_name)})")
                            st.markdown(f"- 🌦️ [Historical Weather Search (WolframAlpha)]({make_weather_link(county_name, crash_dt)})")
                            st.markdown(f"- 📰 [Local Crash News Search]({make_news_link(county_name, crash_dt)})")
                            st.markdown(f"- 🏛️ [Ohio DPS Crash Portal](https://publicsafety.ohio.gov/)")
                            
                            if lead.commercial_vehicle:
                                st.markdown("⚠️ **Commercial Vehicle Carrier OSINT**")
                                if lead.unit_1_name:
                                    st.markdown(f"- 🚛 [FMCSA SAFER Carrier Record for U1]({make_fmcsa_link(lead.unit_1_name)})")
                                if lead.unit_2_name:
                                    st.markdown(f"- 🚛 [FMCSA SAFER Carrier Record for U2]({make_fmcsa_link(lead.unit_2_name)})")
                                    
                        with col_osint2:
                            st.markdown("👥 **Party Background & History Check**")
                            if lead.unit_1_name or lead.unit_2_name:
                                if lead.unit_1_name:
                                    st.markdown(f"**Unit 1 (At-Fault): {lead.unit_1_name}**")
                                    st.markdown(f"- 🏛️ [County Court Dockets (Ohio)]({make_court_link(lead.unit_1_name, lead.county)})")
                                    st.markdown(f"- 🏢 [Secretary of State Business Check]({make_sos_link(lead.unit_1_name)})")
                                    st.markdown(f"- 🪪 [Professional eLicense Search]({make_elicense_link(lead.unit_1_name)})")
                                    st.markdown(f"- 🔎 [Social Media Audit]({make_fb_link(lead.unit_1_name)}) | [LinkedIn Check]({make_li_link(lead.unit_1_name)})")
                                    st.markdown(f"- 🩺 [Medical NPI Directory Check]({make_npi_link(lead.unit_1_name)}) | [Avvo Directory Check]({make_avvo_link(lead.unit_1_name)})")
                                if lead.unit_2_name:
                                    st.markdown(f"**Unit 2 (Innocent): {lead.unit_2_name}**")
                                    st.markdown(f"- 🏛️ [County Court Dockets (Ohio)]({make_court_link(lead.unit_2_name, lead.county)})")
                                    st.markdown(f"- 🏢 [Secretary of State Business Check]({make_sos_link(lead.unit_2_name)})")
                                    st.markdown(f"- 🪪 [Professional eLicense Search]({make_elicense_link(lead.unit_2_name)})")
                                    st.markdown(f"- 🔎 [Social Media Audit]({make_fb_link(lead.unit_2_name)}) | [LinkedIn Check]({make_li_link(lead.unit_2_name)})")
                                    st.markdown(f"- 🩺 [Medical NPI Directory Check]({make_npi_link(lead.unit_2_name)}) | [Avvo Directory Check]({make_avvo_link(lead.unit_2_name)})")
                            else:
                                st.caption("Enter party names above to unlock OSINT background lookup links.")
                                
                        # OSINT Checklist Checkboxes
                        st.markdown("<br>", unsafe_allow_html=True)
                        st.markdown("**OSINT Verification Checklist:**")
                        chk = lead.osint_checklist or {}
                        
                        cols_chk1 = st.columns(4)
                        cols_chk2 = st.columns(4)
                        
                        c_court = cols_chk1[0].checkbox("Court Dockets Searched", value=chk.get("court", False), key=f"chk_court_{lead.id}")
                        c_social = cols_chk1[1].checkbox("Social Media Checked", value=chk.get("social", False), key=f"chk_social_{lead.id}")
                        c_emp = cols_chk1[2].checkbox("Employment Verified", value=chk.get("employer", False), key=f"chk_emp_{lead.id}")
                        c_vin = cols_chk1[3].checkbox("VIN/Vehicle Inspected", value=chk.get("vin", False), key=f"chk_vin_{lead.id}")
                        
                        c_weather = cols_chk2[0].checkbox("Weather/Road Audit", value=chk.get("weather", False), key=f"chk_weather_{lead.id}")
                        c_news = cols_chk2[1].checkbox("News Media Searched", value=chk.get("news", False), key=f"chk_news_{lead.id}")
                        c_carrier = cols_chk2[2].checkbox("FMCSA Carrier Search", value=chk.get("carrier", False), key=f"chk_carrier_{lead.id}")
                        c_license = cols_chk2[3].checkbox("License Verify Checked", value=chk.get("license", False), key=f"chk_license_{lead.id}")
                        
                        if (c_court != chk.get("court", False) or 
                            c_social != chk.get("social", False) or 
                            c_emp != chk.get("employer", False) or 
                            c_vin != chk.get("vin", False) or
                            c_weather != chk.get("weather", False) or
                            c_news != chk.get("news", False) or
                            c_carrier != chk.get("carrier", False) or
                            c_license != chk.get("license", False)):
                            
                            new_chk = {
                                "court": c_court,
                                "social": c_social,
                                "employer": c_emp,
                                "vin": c_vin,
                                "weather": c_weather,
                                "news": c_news,
                                "carrier": c_carrier,
                                "license": c_license
                            }
                            
                            db_session = SessionLocal()
                            db_lead = db_session.query(Lead).filter(Lead.id == lead.id).first()
                            db_lead.osint_checklist = new_chk
                            
                            notes_list = list(db_lead.notes or [])
                            
                            # Log what changed
                            changed_items = []
                            if c_court != chk.get("court", False) and c_court: changed_items.append("court records search")
                            if c_social != chk.get("social", False) and c_social: changed_items.append("social media audit")
                            if c_emp != chk.get("employer", False) and c_emp: changed_items.append("employment verification check")
                            if c_vin != chk.get("vin", False) and c_vin: changed_items.append("VIN and cargo vehicle analysis")
                            if c_weather != chk.get("weather", False) and c_weather: changed_items.append("weather and road conditions audit")
                            if c_news != chk.get("news", False) and c_news: changed_items.append("local news report search")
                            if c_carrier != chk.get("carrier", False) and c_carrier: changed_items.append("FMCSA commercial carrier safety check")
                            if c_license != chk.get("license", False) and c_license: changed_items.append("Ohio eLicense professional check")
                            
                            if changed_items:
                                notes_list.append({
                                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                                    "content": f"Completed OSINT verification step: {', '.join(changed_items)}.",
                                    "author": "Erika"
                                })
                            db_lead.notes = notes_list
                            db_session.commit()
                            db_session.close()
                            st.toast("OSINT checklist saved!", icon="⚖️")
                            st.rerun()

                        # Interactive Settlement Estimation override slider
                        st.markdown("---")
                        st.markdown("**Settlement Value Calculator**")
                        slider_val = lead.settlement_estimate if lead.settlement_estimate > 0 else 0
                        is_disabled = user_role not in ["Admin", "Attorney"]
                        new_settle_est = st.slider("Manual Settlement Estimate Override ($)", min_value=0, max_value=500000, step=5000, value=slider_val, disabled=is_disabled, key=f"slider_{lead.id}")
                        if new_settle_est != lead.settlement_estimate:
                            db_session = SessionLocal()
                            db_lead = db_session.query(Lead).filter(Lead.id == lead.id).first()
                            db_lead.settlement_estimate = new_settle_est
                            db_session.commit()
                            db_session.close()
                            st.toast(f"Updated settlement override to ${new_settle_est:,}!", icon="💰")
                            st.rerun()

                        # Case Notes as Conversational Chat Bubbles
                        st.markdown("---")
                        st.markdown("**Conversational Case Timeline**")
                        
                        cols_shortcuts = st.columns(4)
                        shortcuts = [("📞 Left VM", "Left voicemail"), ("❌ Bad Phone", "Wrong number/disconnected"), 
                                     ("💬 Spoke Client", "Spoke to client, follow up scheduled"), ("💼 Retained", "Client retained case")]
                        
                        for idx, (lbl, text) in enumerate(shortcuts):
                            if cols_shortcuts[idx].button(lbl, key=f"sc_{lead.id}_{idx}"):
                                db_session = SessionLocal()
                                db_lead = db_session.query(Lead).filter(Lead.id == lead.id).first()
                                notes_list = list(db_lead.notes or [])
                                notes_list.append({
                                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                                    "content": text,
                                    "author": "Erika"
                                })
                                db_lead.notes = notes_list
                                db_session.commit()
                                db_session.close()
                                st.toast("Note appended!", icon="📝")
                                st.rerun()

                        with st.form(key=f"note_form_{lead.id}"):
                            note_text = st.text_input("Append custom comment")
                            submit_note = st.form_submit_button("Add Custom Note")
                            if submit_note and note_text:
                                db_session = SessionLocal()
                                db_lead = db_session.query(Lead).filter(Lead.id == lead.id).first()
                                notes_list = list(db_lead.notes or [])
                                notes_list.append({
                                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                                    "content": note_text,
                                    "author": "Erika"
                                })
                                db_lead.notes = notes_list
                                db_session.commit()
                                db_session.close()
                                st.toast("Note added!", icon="📝")
                                st.rerun()

                        # Render Chat Messages
                        if "SMS Sent" in lead.callrail_status or "SMS Sent (Recovered)" in lead.callrail_status:
                            with st.chat_message("assistant"):
                                st.markdown("**CallRail Outbound Router**")
                                st.write(f"💬 Auto-dispatched CallRail V3 text to primary phone number.")
                        
                        if lead.notes:
                            for note in reversed(lead.notes):
                                with st.chat_message("user"):
                                    st.markdown(f"**Operator: {note['author']}**")
                                    st.write(note['content'])
                                    st.caption(note['timestamp'])
                        else:
                            st.caption("No operator notes logged.")

    # --- TAB 2: Ingestion & Spool ---
    if "🚀 Ingestion & Spool" in tab_map:
        with tab_map["🚀 Ingestion & Spool"]:
            st.markdown("### Scraper & Ingestion Console")
            
            # Toggle Pipeline Run Mode in GUI
            current_testing = os.environ.get("TESTING") == "true"
            run_mode = st.radio(
                "Pipeline Ingestion Mode",
                options=["🟢 Live Production Ingestion", "🟡 Offline Demo Simulation"],
                index=1 if current_testing else 0,
                horizontal=True,
                help="Switch between scraping real live traffic data and running local mock records."
            )
            if run_mode == "🟡 Offline Demo Simulation":
                os.environ["TESTING"] = "true"
            else:
                os.environ["TESTING"] = "false"
                
            status_colors = {"Idle": "#28a745", "Scraping": "#d4a017"}
            color = status_colors.get(daemon.status, "#dc3545")
            
            st.markdown(
                f"""
                <div style='background-color:#1a1a1a; border: 1px solid {color}; border-radius:6px; padding:12px; margin-bottom:20px;'>
                    <b>Background Daemon Status:</b> <span style='color:{color}; font-weight:bold;'>{daemon.status}</span><br/>
                    <b>Last Run:</b> {daemon.last_run or 'Never'}<br/>
                    <b>Total Scraped Records:</b> {daemon.records_found}
                </div>
                """, 
                unsafe_allow_html=True
            )
    
            cols_triggers = st.columns(2)
            with cols_triggers[0]:
                if st.button("🚀 Trigger Manual Scrape Loop", use_container_width=True):
                    with st.spinner("Executing Playwright scraper, PDF downloader, and zone parser..."):
                        scraped_records = []
                        import asyncio
                        loop = asyncio.new_event_loop()
                        async def run_now():
                            async for record in scrape_ohio_dps():
                                scraped_records.append(record)
                            if scraped_records:
                                await process_download_queue(scraped_records)
                            return scraped_records
                        try:
                            loop.run_until_complete(run_now())
                        finally:
                            loop.close()
    
                        stored_count = 0
                        for r in scraped_records:
                            report_id = r["report_id"]
                            pdf_path = os.path.join(SPOOL_DIR, f"{report_id}.pdf")
                            if os.path.exists(pdf_path):
                                parsed = parse_pdf(pdf_path)
                                if not parsed.get("crash_date"):
                                    parsed["crash_date"] = r.get("crash_date")
                                if not parsed.get("county"):
                                    parsed["county"] = r.get("county")
                                lead = process_and_store_lead(parsed)
                                if lead:
                                    stored_count += 1
                                    if lead.triage_score >= 80:
                                        trigger_outbound_routing(lead.id)
    
                        process_dead_letter_queue()
                        
                        st.success(f"Completed! Scraped {len(scraped_records)} reports. Stored {stored_count} new leads.")
                        time.sleep(2)
                        st.rerun()
    
            with cols_triggers[1]:
                if st.button("🧹 Clear Spool & Database", use_container_width=True):
                    db = SessionLocal()
                    try:
                        db.query(Lead).delete()
                        db.query(DeadLetterQueue).delete()
                        db.commit()
                    finally:
                        db.close()
                    
                    if os.path.exists(SPOOL_DIR):
                        for file in os.listdir(SPOOL_DIR):
                            if file.endswith(".pdf"):
                                try: os.remove(os.path.join(SPOOL_DIR, file))
                                except Exception as e: print(f"[Cleanup] Failed to remove spool file {file}: {e}")
                    st.success("Successfully wiped database and spool directory!")
                    time.sleep(2)
                    st.rerun()
    
            st.markdown("### Spool Directory Files")
            if os.path.exists(SPOOL_DIR):
                files = [f for f in os.listdir(SPOOL_DIR) if f.endswith(".pdf")]
                if files:
                    for f in files:
                        st.write(f"- {f}")
                else:
                    st.write("Spool is empty.")
            else:
                st.write("Spool directory does not exist yet.")
    
    # --- TAB 3: App Settings ---
    if "🔧 App Settings" in tab_map:
        with tab_map["🔧 App Settings"]:
            st.markdown("### Application Settings")
            
            db = SessionLocal()
            settings = get_settings(db)
            
            # SMS Live Preview helper inside settings tab
            st.markdown("#### SMS Template Live Preview")
            leads_list = db.query(Lead).all()
            if leads_list:
                preview_lead_id = st.selectbox("Select Lead to Preview SMS Formatting", [l.report_id for l in leads_list])
                preview_lead = db.query(Lead).filter(Lead.report_id == preview_lead_id).first()
                if preview_lead:
                    formatted_body = format_sms_body(settings.sms_template, preview_lead)
                    st.info(f"**SMS Body Preview:**\n\n\"{formatted_body}\"")
            else:
                st.caption("No leads in database to show live merge previews.")
                
            with st.form("settings_form"):
                st.markdown("#### CallRail V3 Configuration")
                account_id = st.text_input("CallRail Account ID", value=settings.callrail_account_id or "")
                api_key = st.text_input("CallRail API Key (masked)", value="****" if settings.callrail_api_key else "", type="password")
                tracking_num = st.text_input("CallRail Tracking Number", value=settings.callrail_tracking_number or "")
                
                st.markdown("#### SMS Template")
                sms_temp = st.text_area("SMS Body Template", value=settings.sms_template or "", help="Use {{report_id}}, {{crash_date}}, {{county}}, {{injury_code}} as merge fields.")
                
                st.markdown("#### Anti-Bot Controls")
                twocaptcha = st.text_input("2Captcha API Key (masked)", value="****" if settings.twocaptcha_api_key else "", type="password")
                proxy = st.text_input("Proxy URL", value=settings.proxy_url or "")
                
                save_btn = st.form_submit_button("Save Configuration")
                if save_btn:
                    settings.callrail_account_id = account_id
                    settings.callrail_tracking_number = tracking_num
                    settings.sms_template = sms_temp
                    settings.proxy_url = proxy
                    
                    if api_key != "****":
                        settings.callrail_api_key = api_key
                    if twocaptcha != "****":
                        settings.twocaptcha_api_key = twocaptcha
                        
                    db.commit()
                    st.toast("Settings updated successfully!", icon="🔧")
                    st.rerun()
                    
            db.close()
    
    # --- TAB 4: Case Analytics Dashboard ---
    if "📊 Litigation Analytics" in tab_map:
        with tab_map["📊 Litigation Analytics"]:
            st.markdown("### 📊 Litigation Analytics")
            
            leads = fetch_leads()
            if not leads:
                st.info("Gather lead data to populate charts.")
            else:
                # Metrics
                # Case Value Weights: High=100k, Med=35k, Standard=10k
                val_weights = {2: 100000, 1: 35000, 0: 10000}
                total_pipeline_val = sum([l.settlement_estimate if l.settlement_estimate > 0 else val_weights.get(l.case_value_estimate, 10000) for l in leads])
                high_val_count = sum([1 for l in leads if l.case_value_estimate == 2 or l.settlement_estimate >= 100000])
                crit_triage_count = sum([1 for l in leads if l.triage_score >= 80])
                
                # SMS Success Rate
                sms_sent = sum([1 for l in leads if "SMS Sent" in l.callrail_status])
                sms_total = sum([1 for l in leads if l.callrail_status != "Skipped" and l.callrail_status != "Pending"])
                sms_rate = (sms_sent / sms_total * 100) if sms_total > 0 else 100.0
    
                cols_metrics = st.columns(4)
                cols_metrics[0].metric("Total Potential Value", f"${total_pipeline_val:,}")
                cols_metrics[1].metric("💎 High-Value Cases", f"{high_val_count}")
                cols_metrics[2].metric("🔥 High-Triage Cases", f"{crit_triage_count}")
                cols_metrics[3].metric("📩 SMS Routing Success", f"{sms_rate:.1f}%")
    
                st.markdown("---")
                
                # 3D Pydeck County Payout Map
                st.markdown("#### 🗺️ 3D Ohio County Litigation Payout Heatmap")
                
                counties_data = {}
                for l in leads:
                    c = l.county or "Unknown"
                    counties_data[c] = counties_data.get(c, 0) + 1
                
                map_data = []
                for c, count in counties_data.items():
                    if c in COUNTY_COORDS:
                        lat, lon = COUNTY_COORDS[c]
                        # Calculate total value of leads in this county
                        county_leads = [l for l in leads if l.county == c]
                        total_val = sum([l.settlement_estimate if l.settlement_estimate > 0 else val_weights.get(l.case_value_estimate, 10000) for l in county_leads])
                        map_data.append({
                            "county": c,
                            "latitude": lat,
                            "longitude": lon,
                            "leads_count": count,
                            "total_value": total_val,
                            "elevation": total_val / 50.0  # Scale elevation visual
                        })
                
                if map_data:
                    df_map = pd.DataFrame(map_data)
                    view_state = pdk.ViewState(latitude=40.4173, longitude=-82.9071, zoom=6.5, pitch=50)
                    layer = pdk.Layer(
                        "ColumnLayer",
                        data=df_map,
                        get_position="[longitude, latitude]",
                        get_elevation="elevation",
                        elevation_scale=1,
                        radius=12000,
                        get_fill_color="[212, 160, 23, 200]",  # Gold color matches tokens!
                        pickable=True,
                        auto_highlight=True,
                    )
                    try:
                        st.pydeck_chart(pdk.Deck(
                            layers=[layer],
                            initial_view_state=view_state,
                            tooltip={"text": "County: {county}\nLeads: {leads_count}\nPipeline Value: ${total_value:,}"}
                        ))
                    except Exception:
                        # Fallback for systems without pyarrow (like Windows ARM64)
                        st.info("🗺️ County Lead Value Metrics:")
                        md_map = [
                            "| County | Leads Count | Total Pipeline Value |",
                            "| :--- | :---: | :--- |"
                        ]
                        for item in map_data:
                            md_map.append(f"| {item['county']} | {item['leads_count']} | ${item['total_value']:,} |")
                        st.markdown("\n".join(md_map))
                else:
                    st.caption("No coordinates mapped for counties in database.")
    
                st.markdown("---")
                cols_charts = st.columns(2)
                
                # Chart 1: Case Value Distribution
                val_labels = ["Low/Standard (<$25k)", "Medium ($25k-$100k)", "High ($100k+)"]
                
                low_count, med_count, high_count = 0, 0, 0
                for l in leads:
                    val = l.settlement_estimate if l.settlement_estimate > 0 else val_weights.get(l.case_value_estimate, 10000)
                    if val >= 100000:
                        high_count += 1
                    elif val >= 25000:
                        med_count += 1
                    else:
                        low_count += 1
                
                val_counts = [low_count, med_count, high_count]
                val_df = pd.DataFrame({"Valuation Tier": val_labels, "Leads Count": val_counts})
                with cols_charts[0]:
                    st.markdown("#### Case Valuation Tier Distribution")
                    try:
                        st.bar_chart(val_df.set_index("Valuation Tier"))
                    except Exception:
                        # Fallback for systems without pyarrow
                        total_leads = sum(val_counts)
                        for label, count in zip(val_labels, val_counts):
                            st.write(f"**{label}**: {count} leads")
                            st.progress(count / total_leads if total_leads > 0 else 0)
    
                # Chart 2: Pipeline Conversion Funnel
                funnel_stages = ["New Lead", "Contacted", "Consultation Scheduled", "Retained", "Closed"]
                funnel_counts = [sum([1 for l in leads if l.pipeline_stage == stage]) for stage in funnel_stages]
                funnel_df = pd.DataFrame({"Pipeline Stage": funnel_stages, "Leads Count": funnel_counts})
                with cols_charts[1]:
                    st.markdown("#### Conversion Funnel Stage Distribution")
                    try:
                        st.bar_chart(funnel_df.set_index("Pipeline Stage"))
                    except Exception:
                        # Fallback for systems without pyarrow
                        total_leads = sum(funnel_counts)
                        for stage, count in zip(funnel_stages, funnel_counts):
                            st.write(f"**{stage}**: {count} leads")
                            st.progress(count / total_leads if total_leads > 0 else 0)
    
    # --- TAB 5: Administration (Admin Only) ---
    if "🛠️ Administration" in tab_map:
        with tab_map["🛠️ Administration"]:
            st.markdown("### 🛠️ Administration & Maintenance")
            
            if user_role == "Admin":
                admin_subtabs = st.tabs(["👥 User Management", "🗄️ Database & Maintenance", "📄 System Logs"])
            else: # Attorney
                admin_subtabs = st.tabs(["👥 User Management"])
            
            # --- Subtab 1: User Management ---
            with admin_subtabs[0]:
                st.markdown("#### User Accounts Registry")
                
                db = SessionLocal()
                try:
                    from db.models import User
                    from db.auth import hash_password
                    
                    if user_role == "Admin":
                        users = db.query(User).order_by(User.created_at.desc()).all()
                    else: # Attorney
                        users = db.query(User).filter(User.role == "Operator").order_by(User.created_at.desc()).all()
                    
                    # Display Users Table
                    user_data = []
                    for u in users:
                        user_data.append({
                            "ID": u.id,
                            "Username": u.username,
                            "Email": u.email,
                            "Role": u.role,
                            "Active": "✅ Yes" if u.active else "❌ No",
                            "Created At": u.created_at or "Unknown"
                        })
                    
                    if user_data:
                        # Custom markdown table to bypass pyarrow requirement
                        md_lines = [
                            "| Username | Email | Role | Active | Created At |",
                            "| :--- | :--- | :--- | :---: | :--- |"
                        ]
                        for item in user_data:
                            md_lines.append(f"| {item['Username']} | {item['Email']} | {item['Role']} | {item['Active']} | {item['Created At']} |")
                        st.markdown("\n".join(md_lines))
                    else:
                        st.info("No user accounts found.")
                    
                    st.markdown("---")
                    col_user_actions = st.columns(2)
                    
                    # Action 1: Create User
                    with col_user_actions[0]:
                        st.markdown("##### ➕ Create New User Account")
                        with st.form("create_user_form", clear_on_submit=True):
                            new_username = st.text_input("Username").strip().lower()
                            new_email = st.text_input("Email").strip()
                            new_password = st.text_input("Password", type="password")
                            if user_role == "Admin":
                                new_role = st.selectbox("Role", ["Operator", "Attorney", "Admin"])
                            else: # Attorney
                                new_role = "Operator"
                                st.info("Attorneys can only create Operator/Paralegal accounts.")
                            submit_user = st.form_submit_button("Create User Account")
                            
                            if submit_user:
                                if not new_username or not new_password:
                                    st.error("Username and password are required.")
                                else:
                                    existing_user = db.query(User).filter(User.username == new_username).first()
                                    if existing_user:
                                        st.error(f"Username '{new_username}' already exists.")
                                    else:
                                        pw_hash, salt = hash_password(new_password)
                                        user = User(
                                            username=new_username,
                                            email=new_email,
                                            role=new_role,
                                            password_hash=pw_hash,
                                            salt=salt,
                                            active=True,
                                            created_at=time.strftime("%Y-%m-%d %H:%M:%S")
                                        )
                                        db.add(user)
                                        db.commit()
                                        st.toast(f"Created user '{new_username}' successfully!", icon="👥")
                                        st.rerun()
                                        
                    # Action 2: Update/Manage User
                    with col_user_actions[1]:
                        st.markdown("##### ⚙️ Manage Existing Account")
                        user_options = [u.username for u in users]
                        if user_options:
                            selected_user_name = st.selectbox("Select User", user_options)
                            selected_user = db.query(User).filter(User.username == selected_user_name).first()
                            
                            if selected_user:
                                col_act = st.columns(2)
                                with col_act[0]:
                                    if user_role == "Admin":
                                        new_role_sel = st.selectbox("Update Role", ["Operator", "Attorney", "Admin"], index=["Operator", "Attorney", "Admin"].index(selected_user.role))
                                    else: # Attorney
                                        new_role_sel = "Operator"
                                        st.caption("Attorneys can only manage Operator role.")
                                    if st.button("💾 Save Role Update", use_container_width=True):
                                        selected_user.role = new_role_sel
                                        db.commit()
                                        st.toast(f"Updated {selected_user.username} to {new_role_sel}!", icon="🛡️")
                                        st.rerun()
                                        
                                with col_act[1]:
                                    active_status = "Deactivate Account" if selected_user.active else "Activate Account"
                                    if st.button(active_status, use_container_width=True):
                                        if selected_user.username == st.session_state.get("user_name"):
                                            st.error("You cannot deactivate your own active session account!")
                                        else:
                                            selected_user.active = not selected_user.active
                                            db.commit()
                                            st.toast(f"Toggled active state for {selected_user.username}!", icon="🔒")
                                            st.rerun()
                                
                                st.markdown("##### 🔑 Change Password / Delete Account")
                                chg_pass = st.text_input("New Password", type="password", key="chg_pass_input")
                                cols_pwd = st.columns(2)
                                with cols_pwd[0]:
                                    if st.button("🔄 Reset Password", use_container_width=True):
                                        if not chg_pass:
                                            st.error("Please enter a new password.")
                                        else:
                                            pw_hash, salt = hash_password(chg_pass)
                                            selected_user.password_hash = pw_hash
                                            selected_user.salt = salt
                                            db.commit()
                                            st.toast(f"Reset password for {selected_user.username} successfully!", icon="🔑")
                                            st.rerun()
                                with cols_pwd[1]:
                                    if st.button("🗑️ Delete Account", use_container_width=True):
                                        if selected_user.username == st.session_state.get("user_name"):
                                            st.error("You cannot delete your own logged-in account!")
                                        else:
                                            db.delete(selected_user)
                                            db.commit()
                                            st.toast(f"Deleted user account '{selected_user.username}'!", icon="🗑️")
                                            st.rerun()
                finally:
                    db.close()
            
            # --- Subtab 2: Database & Maintenance ---
            if user_role == "Admin":
                with admin_subtabs[1]:
                    st.markdown("#### Database Administration & Backup Services")
                    
                    db = SessionLocal()
                    try:
                        leads_count = db.query(Lead).count()
                        dlq_count = db.query(DeadLetterQueue).count()
                    finally:
                        db.close()
                    
                    db_path = "leads_crm.db"
                    db_size_kb = 0
                    if os.path.exists(db_path):
                        db_size_kb = os.path.getsize(db_path) / 1024
                        
                    st.write(f"- 📁 **Database Path**: `{os.path.abspath(db_path)}`")
                    st.write(f"- 📊 **Database File Size**: `{db_size_kb:.2f} KB`")
                    st.write(f"- 📇 **Total Ingested Leads**: `{leads_count}`")
                    st.write(f"- ⚠️ **Failed SMS in DLQ**: `{dlq_count}`")
                    
                    st.markdown("---")
                    
                    st.markdown("##### Administrative Tasks")
                    col_db_cmds = st.columns(3)
                    
                    with col_db_cmds[0]:
                        if st.button("💾 Trigger Database Backup", use_container_width=True):
                            try:
                                import shutil
                                os.makedirs("backups", exist_ok=True)
                                backup_filename = f"backups/backup_{time.strftime('%Y-%m-%d_%H%M%S')}.db.bak"
                                shutil.copyfile(db_path, backup_filename)
                                st.success(f"Backup created: `{backup_filename}`")
                                st.toast("Backup successfully created!", icon="💾")
                            except Exception as backup_err:
                                st.error(f"Backup failed: {backup_err}")
                                
                    with col_db_cmds[1]:
                        if st.button("🧹 Optimize (VACUUM)", use_container_width=True):
                            try:
                                from sqlalchemy import text
                                db_session = SessionLocal()
                                db_session.execute(text("VACUUM"))
                                db_session.close()
                                st.success("Database vacuumed and index defragmented successfully!")
                                st.toast("SQLite Vacuum complete!", icon="🧹")
                            except Exception as vac_err:
                                st.error(f"Vacuum execution failed: {vac_err}")
                                    
                    with col_db_cmds[2]:
                        confirm_purge = st.checkbox("Confirm Leads Database Purge")
                        if st.button("🗑️ Purge All Leads Data", use_container_width=True, disabled=not confirm_purge):
                            db_session = SessionLocal()
                            try:
                                db_session.query(DeadLetterQueue).delete()
                                db_session.query(Lead).delete()
                                db_session.commit()
                                st.success("Successfully purged all database leads and DLQ queue entries!")
                                st.toast("Database purged!", icon="🗑️")
                                st.rerun()
                            except Exception as purge_err:
                                db_session.rollback()
                                st.error(f"Purge failed: {purge_err}")
                            finally:
                                db_session.close()
            
            # --- Subtab 3: System Logs ---
            if user_role == "Admin":
                with admin_subtabs[2]:
                    st.markdown("#### System Activity Logs")
                    
                    # Render background daemon status info
                    st.write(f"- 🟢 **Daemon Status**: `{daemon.status}`")
                    st.write(f"- ⏰ **Last Activity sweep**: `{daemon.last_run}`")
                    st.write(f"- 📬 **Leads Scraped by Daemon**: `{daemon.records_found}`")
                    
                    # Check for log files in local tasks folder
                    st.markdown("##### Background Task Log Output")
                    
                    # We can also dynamically scan and show the console outputs or display notes audits
                    db_session = SessionLocal()
                    try:
                        all_leads = db_session.query(Lead).order_by(Lead.crash_date.desc()).all()
                        
                        audit_logs = []
                        for l in all_leads:
                            for n in (l.notes or []):
                                if "OSINT" in n.get("content", "") or "SMS" in n.get("content", "") or "triage" in n.get("content", ""):
                                    audit_logs.append({
                                        "Lead ID": l.report_id,
                                        "Timestamp": n.get("timestamp"),
                                        "Operator": n.get("author", "System"),
                                        "Event": n.get("content")
                                    })
                                    
                        if audit_logs:
                            audit_logs_sorted = sorted(audit_logs, key=lambda x: x["Timestamp"], reverse=True)
                            # Custom markdown table to bypass pyarrow requirement
                            md_lines = [
                                "| Lead ID | Timestamp | Operator | Event |",
                                "| :--- | :--- | :--- | :--- |"
                            ]
                            for item in audit_logs_sorted:
                                md_lines.append(f"| {item['Lead ID']} | {item['Timestamp']} | {item['Operator']} | {item['Event']} |")
                            st.markdown("\n".join(md_lines))
                        else:
                            st.info("No system activity event logs recorded in notes registry.")
                    finally:
                        db_session.close()

if __name__ == "__main__":
    main()
