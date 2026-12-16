import os, duckdb

BUCKET = os.environ.get("LAKE", "gs://mani-bike-rentals")
con = duckdb.connect()
if BUCKET.startswith("gs://"):
    con.execute("INSTALL httpfs; LOAD httpfs;")
    con.execute(f"CREATE SECRET gcs (TYPE gcs, KEY_ID '{os.environ['GCS_KEY_ID']}', SECRET '{os.environ['GCS_SECRET']}')")

# ---------- TRIPS: validate every bronze row against data quality rules ----------
RULES = [  # (rule name, quality dimension, condition a GOOD row must meet)
    ("times_present",      "completeness", "started_at IS NOT NULL AND ended_at IS NOT NULL"),
    ("end_after_start",    "validity",     "ended_at > started_at"),
    ("duration_max_24h",   "accuracy",     "ended_at <= started_at + INTERVAL 24 HOURS"),
    ("start_station_known","completeness", "start_station_id IS NOT NULL"),
    ("in_study_period",    "timeliness",   "started_at >= '2024-12-01' AND started_at < '2025-12-01'"),
    ("known_rider_type",   "validity",     "member_casual IN ('member', 'casual')"),
    ("known_bike_type",    "validity",     "rideable_type IN ('classic_bike', 'electric_bike')"),
]
checks = ",\n        ".join(f"CASE WHEN NOT coalesce({cond}, false) THEN '{name}' END" for name, _, cond in RULES)
con.execute(f"""
CREATE TABLE validated AS
SELECT *,
       list_filter([{checks},
            CASE WHEN dup_rank > 1 THEN 'duplicate_ride_id' END], lambda x: x IS NOT NULL) AS failed_rules
FROM (SELECT *, row_number() OVER (PARTITION BY ride_id ORDER BY started_at) AS dup_rank
      FROM '{BUCKET}/bronze/trips.parquet')
""")

# Bad rows go to quarantine WITH the reason, never silently deleted
con.execute(f"""COPY (SELECT * EXCLUDE (dup_rank) FROM validated WHERE len(failed_rules) > 0)
    TO '{BUCKET}/quarantine/trips.parquet' (FORMAT parquet)""")

# Good rows: typed, renamed, with derived columns
con.execute(f"""COPY (
    SELECT ride_id, rideable_type AS bike_type, member_casual AS rider_type,
           started_at, ended_at,
           round(date_diff('second', started_at, ended_at) / 60.0, 1) AS duration_min,
           CAST(start_station_id AS VARCHAR) AS start_station_id, start_station_name,
           CAST(end_station_id AS VARCHAR)   AS end_station_id,   end_station_name,
           end_station_id IS NULL AS end_station_missing,   -- flagged, not removed
           start_lat, start_lng
    FROM validated WHERE len(failed_rules) = 0
) TO '{BUCKET}/silver/trips.parquet' (FORMAT parquet)""")

# ---------- WEATHER: schema on read - unpack the raw JSON documents ----------
con.execute(f"""COPY (
    SELECT CAST(h->>'time' AS TIMESTAMP)            AS weather_hour,
           CAST(h->>'temperature_2m' AS DOUBLE)     AS temp_c,
           CAST(h->>'precipitation' AS DOUBLE)      AS precipitation_mm,
           CAST(h->>'rain' AS DOUBLE)               AS rain_mm,
           CAST(h->>'snowfall' AS DOUBLE)           AS snowfall_cm,
           CAST(h->>'wind_speed_10m' AS DOUBLE)     AS wind_kmh,
           CAST(h->>'weather_code' AS INTEGER)      AS weather_code
    FROM (SELECT unnest(from_json(raw_json->'hours', '["JSON"]')) AS h
          FROM '{BUCKET}/bronze/weather.parquet')
    WHERE h->>'temperature_2m' IS NOT NULL
    QUALIFY row_number() OVER (PARTITION BY weather_hour) = 1   -- one row per hour (daylight-saving repeats)
) TO '{BUCKET}/silver/weather.parquet' (FORMAT parquet)""")

# ---------- QUALITY REPORT ----------
n_in = con.execute("SELECT count(*) FROM validated").fetchone()[0]
report = con.execute(f"""
    SELECT 'rows in (bronze)' AS metric, {n_in} AS rows
    UNION ALL SELECT 'rows passed (silver)', count(*) FROM validated WHERE len(failed_rules) = 0
    UNION ALL SELECT 'rows quarantined', count(*) FROM validated WHERE len(failed_rules) > 0
    UNION ALL SELECT * FROM (SELECT '  failed: ' || rule, count(*) FROM (SELECT unnest(failed_rules) AS rule FROM validated)
                             GROUP BY rule ORDER BY 2 DESC)
    UNION ALL SELECT 'flag: end station missing (kept)', count(*) FROM validated
              WHERE len(failed_rules) = 0 AND end_station_id IS NULL
    UNION ALL SELECT 'weather hours (silver)', count(*) FROM '{BUCKET}/silver/weather.parquet'
""").df()
report["% of bronze"] = (100 * report["rows"] / n_in).round(2)
report.loc[report.metric == "weather hours (silver)", "% of bronze"] = None
print(report.to_string(index=False))
con.register("report_df", report)
con.execute(f"COPY report_df TO '{BUCKET}/silver/quality_report.csv' (HEADER)")

passed = report.loc[report.metric == "rows passed (silver)", "rows"].item()
quarantined = report.loc[report.metric == "rows quarantined", "rows"].item()
assert passed + quarantined == n_in, "reconciliation failed: rows were lost!"
print("Reconciliation OK: passed + quarantined = rows in")