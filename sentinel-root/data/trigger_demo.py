import os
import time
from dotenv import load_dotenv
from supabase import create_client, Client

# 1. Setup
load_dotenv()
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not all([SUPABASE_URL, SUPABASE_KEY]):
    print("❌ Missing Environment Variables. Check .env")
    exit(1)

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def inject_outbreak_data():
    print("💉 Injecting simulated outbreak data into Ward 1 (Dadar)...")
    
    # 2. Define Sample Data
    # We explicitly set ward_id=1 to target Dadar
    reports = [
        {
            "description": "DEMO: Severe garbage pileup near station",
            "severity": 9,
            "ward_id": 1, 
            "image_url": "https://placehold.co/600x400/red/white?text=Garbage+Pile",
            # Hardcoded location in Dadar (approx)
            "location": "POINT(72.8407 19.0178)" 
        },
        {
            "description": "DEMO: Stagnant water breeding mosquitoes",
            "severity": 8,
            "ward_id": 1,
            "image_url": "https://placehold.co/600x400/blue/white?text=Stagnant+Water",
            "location": "POINT(72.8420 19.0185)"
        }
    ]

    # 3. Insert Data
    try:
        data, count = supabase.table('reports').insert(reports).execute()
        print("✅ Successfully inserted 2 Critical Reports.")
        print("⏳ The 'Sentinel Brain' should trigger an ALERT within 30 seconds.")
    except Exception as e:
        print(f"❌ Error injecting data: {e}")

if __name__ == "__main__":
    inject_outbreak_data()