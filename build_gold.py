import os, duckdb

BUCKET = os.environ.get("LAKE", "gs://mani-bike-rentals")
con = duckdb.connect()
if BUCKET.startswith("gs://"):
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(f"CREATE SECRET gcs (TYPE gcs, KEY_ID '{os.environ['GCS_KEY_ID']}', SECRET '{os.environ['GCS_SECRET']}')")

con.execute(f"CREATE VIEW trips   AS SELECT * FROM '{BUCKET}/silver/trips.parquet'")
con.execute(f"CREATE VIEW weather AS SELECT * FROM '{BUCKET}/silver/weather.parquet'")

# ---------- DIMENSIONS (describe the facts) ----------
con.execute("""
CREATE TABLE dim_date AS
SELECT CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key, CAST(d AS DATE) AS date,
       year(d) AS year, month(d) AS month, strftime(d, '%b') AS month_name,
       isodow(d) AS weekday_no, strftime(d, '%a') AS weekday_name,
       isodow(d) >= 6 AS is_weekend,
       CASE WHEN month(d) IN (12, 1, 2) THEN 'Winter' WHEN month(d) IN (3, 4, 5) THEN 'Spring'
            WHEN month(d) IN (6, 7, 8) THEN 'Summer' ELSE 'Autumn' END AS season
FROM range(DATE '2024-12-01', DATE '2025-12-01', INTERVAL 1 DAY) t(d)
""")
con.execute("""
CREATE TABLE dim_hour AS
SELECT h AS hour, lpad(h::VARCHAR, 2, '0') || ':00' AS hour_label,
       CASE WHEN h BETWEEN 7 AND 9 THEN 'Morning peak' WHEN h BETWEEN 10 AND 15 THEN 'Midday'
            WHEN h BETWEEN 16 AND 19 THEN 'Evening peak' WHEN h BETWEEN 20 AND 23 THEN 'Evening'
            ELSE 'Night' END AS time_band
FROM range(24) t(h)
""")
con.execute("""
CREATE TABLE dim_weather AS
SELECT CAST(strftime(weather_hour, '%Y%m%d') AS INTEGER) * 100 + hour(weather_hour) AS weather_key,
       weather_hour, temp_c, precipitation_mm, rain_mm, snowfall_cm, wind_kmh, weather_code,
       precipitation_mm >= 0.1 AS is_wet,
       CASE WHEN precipitation_mm >= 0.1 THEN 'Wet' ELSE 'Dry' END AS wet_or_dry,
       CASE WHEN temp_c < 0 THEN '< 0°C' WHEN temp_c < 10 THEN '0-10°C' WHEN temp_c < 20 THEN '10-20°C'
            WHEN temp_c < 30 THEN '20-30°C' ELSE '30°C +' END AS temp_band
FROM weather
""")
con.execute("""
CREATE TABLE dim_station AS
SELECT start_station_id AS station_id,
       mode(start_station_name) AS station_name,   -- most common spelling
       round(avg(start_lat), 5) AS lat, round(avg(start_lng), 5) AS lng
FROM trips GROUP BY start_station_id
""")

# ---------- FACT (one row per trip; keys point to the dimensions) ----------
con.execute("""
CREATE TABLE fact_trips AS
SELECT ride_id,
       CAST(strftime(started_at, '%Y%m%d') AS INTEGER)                        AS date_key,
       hour(started_at)                                                       AS hour,
       CAST(strftime(started_at, '%Y%m%d') AS INTEGER) * 100 + hour(started_at) AS weather_key,
       start_station_id AS station_id,
       bike_type, rider_type, duration_min, end_station_missing
FROM trips
""")

# ---------- CHECKS: every fact row must find its dimension rows ----------
for dim, key in [("dim_date", "date_key"), ("dim_hour", "hour"), ("dim_weather", "weather_key"), ("dim_station", "station_id")]:
    orphans = con.execute(f"SELECT count(*) FROM fact_trips f ANTI JOIN {dim} d USING ({key})").fetchone()[0]
    print(f"fact_trips -> {dim:<12} orphans: {orphans}")

TABLES = ["dim_date", "dim_hour", "dim_weather", "dim_station", "fact_trips"]
for t in TABLES:   # gold layer in the lakehouse
    con.execute(f"COPY {t} TO '{BUCKET}/gold/{t}.parquet' (FORMAT parquet)")

# ---------- SERVE: publish gold to Cloud SQL so Power BI can query it ----------
if "PG_HOST" in os.environ:
    con.execute("INSTALL postgres; LOAD postgres;")
    con.execute(f"""ATTACH 'host={os.environ['PG_HOST']} user=postgres password={os.environ['PG_PASSWORD']}
        dbname=bikes sslmode=require' AS pg (TYPE postgres)""")
    con.execute("CREATE SCHEMA IF NOT EXISTS pg.gold")
    for t in TABLES:
        con.execute(f"CREATE OR REPLACE TABLE pg.gold.{t} AS SELECT * FROM {t}")

for t in TABLES:
    print(f"gold.{t:<12} {con.execute(f'SELECT count(*) FROM {t}').fetchone()[0]:>10,} rows")