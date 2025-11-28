import os
import time
import json
import logging
from dotenv import load_dotenv
from supabase import create_client, Client
import google.generativeai as genai

# 1. Setup & Config
load_dotenv()

# Setup Logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger("SentinelBrain")

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

if not all([SUPABASE_URL, SUPABASE_KEY, GEMINI_KEY]):
    logger.error("❌ Missing Environment Variables. Check .env")
    exit(1)

# 2. Initialize Clients
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
genai.configure(api_key=GEMINI_KEY)

# Use Gemini 2.5 Flash as requested (1.5 is deprecated)
model = genai.GenerativeModel('gemini-2.5-flash')

def scan_grid():
    """
    Scans the reports table, aggregates by ward, and triggers Gemini analysis
    if a ward has 2 or more reports.
    """
    logger.info("📡 Scanning Grid for outbreaks...")
    
    try:
        # 1. Fetch all reports
        # In a real app, you would filter by 'created_at' or 'status'
        response = supabase.table("reports").select("*").execute()
        reports = response.data
        
        if not reports:
            logger.info("... No reports found.")
            return

        # 2. Aggregate reports by ward_id
        ward_counts = {}
        
        for report in reports:
            ward_id = report.get("ward_id")
            if not ward_id:
                continue
                
            ward_counts[ward_id] = ward_counts.get(ward_id, 0) + 1

        # 3. Check for outbreaks
        for ward_id, count in ward_counts.items():
            # TRIGGER CONDITION: 2 or more reports
            if count >= 2:
                logger.warning(f"⚠️ OUTBREAK CANDIDATE: Ward {ward_id} has {count} reports.")
                process_outbreak(ward_id, count)
            else:
                logger.info(f"Ward {ward_id} stable ({count} reports).")

    except Exception as e:
        logger.error(f"Scan Cycle Error: {e}")

def process_outbreak(ward_id, count):
    """
    Uses Gemini to analyze the outbreak and saves the alert to Supabase.
    """
    try:
        # 1. Get Ward Name for context (Optional but good for AI)
        try:
            w_res = supabase.table('wards').select('name').eq('id', ward_id).execute()
            ward_name = w_res.data[0]['name'] if w_res.data else f"Zone-{ward_id}"
        except:
            ward_name = f"Zone-{ward_id}"

        # 2. AI Reasoning
        prompt = f"""
        You are the Mumbai Health Commissioner.
        Ward: {ward_name} (ID: {ward_id})
        Current Status: {count} critical citizen reports of civic risks (Garbage/Stagnant Water).
        
        Analyze the risk. Return STRICT JSON:
        {{
            "alert_level": "HIGH" or "CRITICAL",
            "advisory_header": "Short Urgent Title (Max 5 words)",
            "public_message": "One sentence warning for citizens.",
            "action_items": ["Specific Action 1", "Specific Action 2"]
        }}
        """
        
        response = model.generate_content(prompt)
        
        # Clean JSON
        text = response.text.replace('```json', '').replace('```', '').strip()
        plan = json.loads(text)
        
        # 3. Save Alert to DB
        # IMPORTANT: We map the AI's JSON structure to our DB Schema
        # Schema: ward_id, severity, message, action_plan (jsonb)
        alert_payload = {
            "ward_id": ward_id,
            "severity": plan.get('alert_level', 'HIGH'),
            "message": plan.get('advisory_header', 'Outbreak Alert'),
            # We store the FULL details in the JSONB column for the dashboard to read
            "action_plan": plan 
        }
        
        # Insert
        supabase.table('alerts').insert(alert_payload).execute()
        logger.info(f"✅ ALERT PUBLISHED for {ward_name}: {plan.get('advisory_header')}")

    except json.JSONDecodeError:
        logger.error(f"❌ Error parsing JSON from Gemini for Ward {ward_id}")
    except Exception as e:
        logger.error(f"❌ AI/DB Error for Ward {ward_id}: {e}")

if __name__ == "__main__":
    logger.info("🧠 Sentinel Brain Service Started...")
    logger.info("   Press Ctrl+C to stop.")
    
    while True:
        scan_grid()
        time.sleep(30) # Scan every 30 seconds