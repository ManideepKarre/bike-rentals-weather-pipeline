import os, json, duckdb
from pymongo import MongoClient

BUCKET = "gs://mani-bike-rentals"
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL postgres; LOAD postgres;")
con.execute(f"CREATE SECRET gcs (TYPE gcs, KEY_ID '{os.environ['GCS_KEY_ID']}', SECRET '{os.environ['GCS_SECRET']}')")
con.execute(f"""ATTACH 'host={os.environ['PG_HOST']} user=postgres password={os.environ['PG_PASSWORD']}
    dbname=bikes sslmode=require' AS pg (TYPE postgres, READ_ONLY)""")

# 1. Trips: Cloud SQL -> bronze (exact copy + where/when it came from)
con.execute(f"""COPY (SELECT *, now() AS _ingested_at, 'cloudsql.trips' AS _source FROM pg.public.trips)
    TO '{BUCKET}/bronze/trips.parquet' (FORMAT parquet)""")

# 2. Weather: MongoDB -> bronze (each document kept as raw JSON = schema on read)
docs = MongoClient(os.environ["MONGO_URI"])["bikes"]["weather"].find({}, {"_id": 0})
con.execute("CREATE TABLE weather_docs (day VARCHAR, raw_json VARCHAR)")
con.executemany("INSERT INTO weather_docs VALUES (?, ?)", [(d["date"], json.dumps(d)) for d in docs])
con.execute(f"""COPY (SELECT *, now() AS _ingested_at, 'atlas.weather' AS _source FROM weather_docs)
    TO '{BUCKET}/bronze/weather.parquet' (FORMAT parquet)""")

for t in ["trips", "weather"]:
    n = con.execute(f"SELECT count(*) FROM '{BUCKET}/bronze/{t}.parquet'").fetchone()[0]
    print(f"bronze/{t}.parquet: {n:,} rows")