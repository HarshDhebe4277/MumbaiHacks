import os
import sys
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
from supabase import create_client, Client
from telegram import Bot, constants
import google.generativeai as genai

# --- 1. Imports from Modules (Robust Path Handling) ---
# Add parent directory to path to allow imports from sibling modules
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

# Attempt imports with fallback logic
scan_grid = None
predict_outbreak = None

try:
    from backend.brain import scan_grid
except ImportError:
    try:
        from brain import scan_grid
    except ImportError:
        print("⚠️ Warning: Could not import 'scan_grid' from brain.py. Simulation triggers will skip AI analysis.")

try:
    from backend.oracle import predict_outbreak
except ImportError:
    try:
        from oracle import predict_outbreak
    except ImportError:
        print("⚠️ Warning: Could not import 'predict_outbreak' from oracle.py. /forecast endpoint will fail.")

# --- 2. Setup & Config ---
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

if not all([SUPABASE_URL, SUPABASE_KEY, TELEGRAM_TOKEN, GEMINI_KEY]):
    print("❌ Missing Credentials in .env")
    # We don't exit here to allow the server to start for debugging, 
    # but actual requests will likely fail.

# Clients
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
genai.configure(api_key=GEMINI_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')
bot = Bot(token=TELEGRAM_TOKEN) 

app = FastAPI(title="Sentinel Control API")

# --- 3. Data Models ---
class SimulationRequest(BaseModel):
    ward_id: int
    severity: int = 9

class BroadcastRequest(BaseModel):
    ward_id: int
    disease: str = "Dengue"

# --- 4. Endpoints ---

@app.get("/")
def health_check():
    return {
        "status": "online", 
        "system": "SentinelHealthCast",
        "modules": {
            "brain": "active" if scan_grid else "inactive",
            "oracle": "active" if predict_outbreak else "inactive"
        }
    }

# === FEATURE 1: SIMULATION (Red Button) ===
@app.post("/simulate-outbreak")
async def simulate_outbreak(request: SimulationRequest):
    """Injects fake reports and triggers Brain immediately."""
    print(f"💉 Simulating outbreak in Ward {request.ward_id}...")
    
    reports = [
        {
            "description": "SIMULATION: Critical garbage pileup",
            "severity": request.severity,
            "ward_id": request.ward_id,
            "image_url": "https://placehold.co/600x400/red/white?text=SIM_RISK",
            "location": "POINT(72.8407 19.0178)" 
        },
        {
            "description": "SIMULATION: Vector breeding ground",
            "severity": request.severity,
            "ward_id": request.ward_id,
            "image_url": "https://placehold.co/600x400/red/white?text=SIM_RISK_2",
            "location": "POINT(72.8420 19.0185)"
        }
    ]
    
    try:
        supabase.table('reports').insert(reports).execute()
        
        # Trigger the Brain Loop Immediately if available
        if scan_grid:
            print("🧠 Triggering Brain...")
            scan_grid()
            brain_status = "triggered"
        else:
            print("⚠️ Brain module missing, waiting for loop...")
            brain_status = "skipped (module missing)"
            
        return {
            "status": "success", 
            "message": "Outbreak injected", 
            "brain_action": brain_status
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# === FEATURE 2: ORACLE (15-Day Forecast) ===
@app.get("/forecast")
async def get_forecast():
    """Returns AI Prediction based on Weather + News."""
    if not predict_outbreak:
        raise HTTPException(status_code=503, detail="Oracle module missing")
    
    try:
        # Uses the logic from backend/oracle.py
        prediction = predict_outbreak()
        return {
            "status": "success",
            "forecast": prediction,
            "source": "Gemini 2.5 + Open-Meteo + DuckDuckGo"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# === FEATURE 3: BROADCAST (Mass Alert) ===
@app.post("/broadcast")
async def send_broadcast(payload: BroadcastRequest):
    """
    1. Generates Health Alert via Gemini.
    2. Finds all users in the Ward.
    3. Sends Telegram messages.
    """
    print(f"📢 Starting Broadcast for Ward {payload.ward_id} ({payload.disease})...")
    
    try:
        # A. Agentic Content Generation
        prompt = f"""
        Write a URGENT public health alert for {payload.disease} outbreak in Mumbai.
        Audience: Citizens in affected ward.
        Format: Telegram Message (Use Emojis).
        Content:
        1. 3 Key Symptoms to watch.
        2. 3 Immediate Precautions.
        Tone: Authoritative but calm. Max 100 words.
        Do not include markdown blocks like ```json or ```.
        """
        ai_res = model.generate_content(prompt)
        alert_text = ai_res.text.replace('```', '').strip() # Clean output

        # B. Target Audience Discovery
        # Fetch distinct chat_ids from reports in this ward
        res = supabase.table('reports').select('chat_id').eq('ward_id', payload.ward_id).execute()
        
        if not res.data:
            return {"status": "warning", "message": "No citizens found in this ward."}
            
        # Filter valid chat_ids (set comprehension to deduplicate)
        # Ensure chat_id is not None
        citizen_ids = {r['chat_id'] for r in res.data if r.get('chat_id')}
        
        if not citizen_ids:
             return {"status": "warning", "message": "Reports found, but no Chat IDs linked."}

        # C. Broadcast Execution
        sent_count = 0
        failed_count = 0
        
        print(f"📨 Sending to {len(citizen_ids)} citizens...")
        
        for chat_id in citizen_ids:
            try:
                # Using parse_mode=Markdown is risky if AI generates bad syntax. 
                # Attempting plain text fallback if needed, or safer MarkdownV2 escaping.
                # For hackathon, we try basic Markdown, if fail, send plain.
                try:
                    await bot.send_message(
                        chat_id=chat_id, 
                        text=f"🚨 **OFFICIAL HEALTH ALERT**\n\n{alert_text}", 
                        parse_mode=constants.ParseMode.MARKDOWN
                    )
                except Exception as md_err:
                    print(f"Markdown failed for {chat_id}, sending plain text. Error: {md_err}")
                    await bot.send_message(
                        chat_id=chat_id, 
                        text=f"🚨 OFFICIAL HEALTH ALERT\n\n{alert_text}"
                    )
                sent_count += 1
            except Exception as e:
                print(f"Failed to send to {chat_id}: {e}")
                failed_count += 1
                
        return {
            "status": "success",
            "sent": sent_count,
            "failed": failed_count,
            "sample_message": alert_text[:50] + "..."
        }

    except Exception as e:
        print(f"Broadcast Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    print("🚀 Sentinel API Gateway running on port 8000...")
    uvicorn.run(app, host="0.0.0.0", port=8000)