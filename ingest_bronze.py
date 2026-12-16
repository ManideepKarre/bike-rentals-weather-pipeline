"""BRONZE: copy both sources, unchanged, into Google Cloud Storage as Parquet (ELT: load first).

Each row gets two audit columns: when it was ingested and where it came from.
Weather stays as raw JSON text; its structure is only read in silver (schema on read).
"""
import os, json, duckdb
from pymongo import MongoClient

BUCKET = os.environ.get("LAKE", "gs://mani-bike-rentals")
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL postgres; LOAD postgres;")
con.execute(f"CREATE SECRET gcs (TYPE gcs, KEY_ID '{os.environ['GCS_KEY_ID']}', SECRET '{os.environ['GCS_SECRET']}')")
con.execute(f"""ATTACH 'host={os.environ['PG_HOST']} user=postgres password={os.environ['PG_PASSWORD']}
    dbname=bikes sslmode=require' AS pg (TYPE postgres, READ_ONLY)""")

# ---------- trips: Cloud SQL -> bronze ----------
con.execute(f"""COPY (
    SELECT *, current_timestamp AS _ingested_at, 'cloudsql.bikes.public.trips' AS _source
    FROM pg.public.trips
) TO '{BUCKET}/bronze/trips.parquet' (FORMAT parquet)""")

# ---------- weather: MongoDB Atlas -> bronze (raw JSON kept as-is) ----------
docs = MongoClient(os.environ["MONGO_URI"])["bikes"]["weather"].find({}, {"_id": 0})
con.execute("CREATE TABLE weather_docs (date VARCHAR, raw_json JSON)")
con.executemany("INSERT INTO weather_docs VALUES (?, ?)", [(d["date"], json.dumps(d)) for d in docs])
con.execute(f"""COPY (
    SELECT *, current_timestamp AS _ingested_at, 'atlas.bikes.weather' AS _source FROM weather_docs
) TO '{BUCKET}/bronze/weather.parquet' (FORMAT parquet)""")

for t in ["trips", "weather"]:
    n = con.execute(f"SELECT count(*) FROM '{BUCKET}/bronze/{t}.parquet'").fetchone()[0]
    print(f"bronze/{t}.parquet: {n:,} rows")
