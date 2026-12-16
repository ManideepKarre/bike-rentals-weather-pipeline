import os, requests
from pymongo import MongoClient

# 1. Extract: hourly weather for Jersey City from the Open-Meteo REST API (JSON)
url = ("https://archive-api.open-meteo.com/v1/archive?latitude=40.7178&longitude=-74.0431"
       "&start_date=2024-12-01&end_date=2025-11-30"
       "&hourly=temperature_2m,precipitation,rain,snowfall,wind_speed_10m,weather_code"
       "&timezone=America/New_York")
data = requests.get(url, timeout=60).json()
h = data["hourly"]

# 2. Shape: one document per day, with its 24 hours nested inside
days = {}
for i, t in enumerate(h["time"]):
    day = t[:10]
    days.setdefault(day, {"date": day, "city": "Jersey City", "hours": []})
    days[day]["hours"].append({k: h[k][i] for k in h})

# 3. Load into MongoDB Atlas
col = MongoClient(os.environ["MONGO_URI"])["bikes"]["weather"]
col.delete_many({})
col.insert_many(list(days.values()))
print(col.count_documents({}), "daily weather documents in MongoDB Atlas")