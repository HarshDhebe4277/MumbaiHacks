import os
import requests
import json
import google.generativeai as genai
from duckduckgo_search import DDGS
from dotenv import load_dotenv

# 1. Setup
load_dotenv()
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_KEY:
    print("❌ Missing GEMINI_API_KEY in .env")
    exit(1)

genai.configure(api_key=GEMINI_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')

def get_weather_forecast():
    """
    Fetches 7-day forecast for Mumbai from Open-Meteo.
    Returns: (Max Temp, Total Rain)
    """
    print("🌦️ Fetching Weather Data...")
    url = "https://api.open-meteo.com/v1/forecast?latitude=19.0760&longitude=72.8777&daily=temperature_2m_max,precipitation_sum&timezone=Asia%2FKolkata"
    
    try:
        response = requests.get(url)
        data = response.json()
        
        # Extract next 7 days data
        daily = data.get("daily", {})
        max_temps = daily.get("temperature_2m_max", [])[:7]
        rain_sums = daily.get("precipitation_sum", [])[:7]
        
        avg_max_temp = sum(max_temps) / len(max_temps) if max_temps else 0
        total_rain = sum(rain_sums) if rain_sums else 0
        
        return round(avg_max_temp, 1), round(total_rain, 1)
    except Exception as e:
        print(f"❌ Weather Fetch Error: {e}")
        return 30.0, 0.0 # Fallback

def get_health_news():
    """
    Searches DuckDuckGo for recent Mumbai health news.
    Returns: List of headlines
    """
    print("📰 Scouting Health News...")
    query = "Mumbai Dengue Malaria Outbreak News"
    headlines = []
    
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))
            for r in results:
                headlines.append(f"- {r['title']}: {r['body'][:100]}...")
    except Exception as e:
        print(f"❌ News Search Error: {e}")
        headlines.append("- No recent news found.")
        
    return headlines

def predict_outbreak():
    """
    Combines Weather + News -> Gemini -> Prediction
    """
    # 1. Gather Intel
    temp, rain = get_weather_forecast()
    news = get_health_news()
    
    print(f"\n--- INTEL REPORT ---")
    print(f"🌡️ Avg Temp (7d): {temp}°C")
    print(f"🌧️ Total Rain (7d): {rain}mm")
    print(f"📢 Top News:\n" + "\n".join(news))
    print("--------------------\n")
    
    # 2. Consult The Oracle
    print("🔮 Oracle is thinking...")
    
    prompt = f"""
    You are an expert Epidemiologist for Mumbai.
    
    DATA:
    - Weather Forecast (Next 7 Days): Avg Temp {temp}°C, Total Rain {rain}mm.
    - Recent News Headlines:
    {json.dumps(news, indent=2)}
    
    TASK:
    Predict the disease risk (Dengue/Malaria/Leptospirosis) for Mumbai for the next 15 days.
    
    OUTPUT FORMAT:
    Return a short, punchy summary (max 3 sentences). 
    Start with "RISK LEVEL: [LOW/MEDIUM/HIGH/CRITICAL]".
    Then explain why based on the rain and news.
    Then give one specific recommendation.
    """
    
    try:
        response = model.generate_content(prompt)
        print(f"\n{response.text}\n")
        return response.text
    except Exception as e:
        print(f"❌ Oracle Malfunction: {e}")
        return f"Oracle Malfunction: {e}"

if __name__ == "__main__":
    predict_outbreak()
