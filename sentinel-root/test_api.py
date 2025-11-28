import requests
import json

try:
    response = requests.get("http://localhost:8000/forecast")
    if response.status_code == 200:
        print("✅ API Success!")
        print(json.dumps(response.json(), indent=2))
    else:
        print(f"❌ API Error: {response.status_code}")
        print(response.text)
except Exception as e:
    print(f"❌ Connection Error: {e}")
