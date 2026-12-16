"""Source 2: hourly weather from the Open-Meteo archive API into MongoDB Atlas.

The API returns JSON, so we keep it as documents: one document per day,
with that day's 24 hourly readings nested inside (collection bikes.weather).
"""
import os, requests
from collections import defaultdict
from pymongo import MongoClient

params = {
    "latitude": 40.7178, "longitude": -74.0431,          # Jersey City
    "start_date": "2024-12-01", "end_date": "2025-11-30",
    "hourly": "temperature_2m,precipitation,rain,snowfall,wind_speed_10m,weather_code",
    "timezone": "America/New_York",
}
data = requests.get("https://archive-api.open-meteo.com/v1/archive", params=params, timeout=60).json()
hourly = data["hourly"]

days = defaultdict(list)
for i, t in enumerate(hourly["time"]):
    days[t[:10]].append({k: hourly[k][i] for k in hourly})   # every field of that hour, incl. "time"

docs = [{"date": d, "location": "Jersey City", "hours": hours} for d, hours in sorted(days.items())]

col = MongoClient(os.environ["MONGO_URI"])["bikes"]["weather"]
col.delete_many({})                                          # re-runnable
col.insert_many(docs)
print(f"{col.count_documents({})} daily weather documents in MongoDB Atlas")
