import os
from supabase import create_client, Client

# Initialize Supabase Client
# Ensure these environment variables are set or replace with your actual keys for the script
url: str = os.environ.get("SUPABASE_URL")
key: str = os.environ.get("SUPABASE_KEY")

if not url or not key:
    print("Error: SUPABASE_URL and SUPABASE_KEY environment variables must be set.")
    exit(1)

supabase: Client = create_client(url, key)

# Hardcoded Ward Data (Approximate Polygons)
# Format: POLYGON((lon lat, lon lat, ...)) - Closed loop (first point = last point)
wards_data = [
    {
        "name": "Dadar",
        "geometry": "POLYGON((72.83 19.01, 72.85 19.01, 72.85 19.03, 72.83 19.03, 72.83 19.01))",
        "risk_level": "LOW"
    },
    {
        "name": "Bandra West",
        "geometry": "POLYGON((72.82 19.05, 72.84 19.05, 72.84 19.07, 72.82 19.07, 72.82 19.05))",
        "risk_level": "MEDIUM"
    },
    {
        "name": "Andheri East",
        "geometry": "POLYGON((72.85 19.10, 72.88 19.10, 72.88 19.13, 72.85 19.13, 72.85 19.10))",
        "risk_level": "HIGH"
    }
]

def seed_wards():
    print("Seeding wards...")
    for ward in wards_data:
        try:
            # Using raw SQL for geometry insertion might be easier if the client doesn't auto-handle WKT well,
            # but supabase-py should handle it if passed as a string to a geometry column often.
            # However, for PostGIS, it's safer to let PostGIS parse the WKT.
            # Let's try direct insertion first.
            
            data, count = supabase.table("wards").insert(ward).execute()
            print(f"Inserted {ward['name']}")
        except Exception as e:
            print(f"Error inserting {ward['name']}: {e}")

if __name__ == "__main__":
    seed_wards()
