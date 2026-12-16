# Portfolio talk: architecture to decision, with code pointers

Follows the professor’s order: raw data → where it is kept and why → each layer with its technology and reason → business insight and decision → Power BI → repository. Each step lists **what to show** and **where it is in code**, so you can answer “where is this in the repository?” in one click.

Repo: https://github.com/ManideepKarre/bike-rentals-weather-pipeline

**Screen setup before you start:** Miro board, Power BI, the GitHub repo, and VS Code with the 5 scripts, each in its own window. Switch with Alt+Tab.

## 0. Opening (20 seconds, Miro on screen)

> “My question: how many bikes and staff should Citi Bike’s operations team put out each hour? I answer it with one year of Citi Bike trips joined to hourly weather. Let me walk you through the pipeline from left to right.”

## 1. Raw data: what it looks like, where from, how obtained

**Point at:** the two input boxes on the far left of the Miro board.

**Source 1: Citi Bike trips (CSV)**

- **From:** Citi Bike’s public trip data (s3.amazonaws.com/tripdata), Jersey City files JC-202412 to JC-202511: 12 monthly CSVs.
- **How:** downloaded the monthly zip files, unzipped into `data/trips/`.
- **Looks like:** one row per ride: `ride_id, rideable_type, started_at, ended_at, start_station_name, start_station_id, end_station_name, end_station_id, start_lat, start_lng, end_lat, end_lng, member_casual`.
- **Size:** 1,009,063 rides.

**Source 2: Open-Meteo weather (REST API, JSON)**

- **From:** the Open-Meteo historical archive API, for Jersey City’s coordinates (40.7178, -74.0431), 1 Dec 2024 to 30 Nov 2025, New York time zone.
- **How:** one HTTP request from Python.
- **Looks like:** JSON with hourly arrays: `temperature_2m, precipitation, rain, snowfall, wind_speed_10m, weather_code`. 8,760 hours.

**How it was consolidated:** weather is reshaped into **one document per day with its 24 hours nested inside** (365 documents). Trips stay one row per ride. Both are later joined on the **date + hour** the ride started.

**Where in code**

- `load_mongo.py` lines 4–10: the API call.
- `load_mongo.py` lines 12–17: reshaping into one document per day.
- `load_postgres.py` line 11: `read_csv_auto(... union_by_name=true)` reads all 12 CSVs at once, even if their column order differs.

## 2. Where the raw data is kept, and why

**Point at:** the Cloud SQL and MongoDB Atlas cylinders.

| Store | Holds | Why this store |
| --- | --- | --- |
| **Cloud SQL (PostgreSQL)**, Google Cloud | Trips, table `trips` | Fixed columns, one row per ride: relational data belongs in a relational database. SQL-ready, and it also serves gold to Power BI later. |
| **MongoDB Atlas** (Frankfurt) | Weather, collection `weather` | The API returns nested JSON. A document store keeps that shape with no forced schema. |

Say: **“This is polyglot persistence: each data type sits in the store that fits it. Both are cloud services, so nothing depends on my laptop.”**

**Where in code**

- `load_postgres.py` lines 5–13: connect to Cloud SQL, create `trips` from the CSVs.
- `load_mongo.py` lines 19–22: `delete_many` then `insert_many` into Atlas (re-runnable).

## 3. Bronze: raw copy into the lake

**Point at:** the Bronze column, under “Google Cloud Storage · gs://mani-bike-rentals”.

- **What:** both sources copied **unchanged** to Parquet files in Google Cloud Storage, plus two audit columns: `_ingested_at` (when) and `_source` (from where).
- **Weather stays raw JSON text**: its structure is only read in silver.
- **Why Parquet in Cloud Storage:** cheap, scalable storage. Parquet is columnar and compressed, so queries read only the columns they need.
- **Why ELT, not ETL:** “I load first and transform afterwards, inside the lake. The raw copy is never lost, I can re-run any later step without calling the sources again, and the JSON keeps its shape until I decide how to read it: schema on read.”
- **Why DuckDB:** one SQL engine that reads PostgreSQL, Parquet and JSON, and writes straight to Cloud Storage. No cluster needed for a million rows.

**Where in code**

- `ingest_bronze.py` line 7: DuckDB’s credentials for Cloud Storage, read from environment variables.
- `ingest_bronze.py` lines 11–13: trips from Cloud SQL → `bronze/trips.parquet` with audit columns.
- `ingest_bronze.py` lines 15–20: weather documents from Atlas → `bronze/weather.parquet` as raw JSON.

## 4. Silver: clean, validate, quarantine

**Point at:** clean\_trips, clean\_weather, quarantine, quality report.

- **7 quality rules**, each tagged with a quality dimension: times present, end after start, ride at most 24 h, start station known, inside the study year, known rider type, known bike type. Plus duplicate ride\_id.
- **Bad rows are quarantined with the reason, never deleted.** 337 rows: 323 longer than 24 h (lost or broken bikes), 7 end before start, 4 outside the year, 3 no start station.
- **Flag, don’t drop:** 3,646 rides with no end station are real rides, so they’re flagged and kept.
- **Weather, schema on read:** the JSON is unnested into 8,760 hourly rows. One duplicate hour from the daylight-saving change is removed.
- **Reconciliation:** the script stops if passed + quarantined ≠ rows in. Result: 1,008,726 passed (99.97%).

**Where in code** (`transform_silver.py`)

- Lines 10–18: the rules list. **Show this one if asked for code: it’s the most readable.**
- Lines 19–27: every row is checked against every rule, and failures are collected in `failed_rules`.
- Lines 29–31: quarantine.
- Lines 33–43: clean trips, plus `duration_min` and the `end_station_missing` flag.
- Lines 45–58: weather JSON → hourly rows.
- Lines 60–76: quality report saved to `silver/quality_report.csv`.
- Line 80: the reconciliation `assert`.

## 5. Gold: star schema

**Point at:** fact\_trips and the 4 dims.

- **Kimball star schema.** `fact_trips` has one row per ride (1,008,726). Dimensions: `dim_date` (365, with season and weekend), `dim_hour` (24, with time band), `dim_weather` (8,760, with wet/dry and temperature band), `dim_station` (97).
- **The join key that makes the project work:** `weather_key = date × 100 + hour`, so every ride meets the weather of the hour it started.
- **Why a star:** BI tools filter dimensions and aggregate facts. Simple joins, fast, easy to explain.
- **Integrity check:** anti-join from the fact to each dimension: **0 orphans**.
- **Served from Cloud SQL:** gold is written to Cloud Storage *and* to Cloud SQL schema `gold`, because Power BI connects to a database.

**Where in code** (`build_gold.py`)

- Lines 12–47: the four dimensions (wet/dry rule and temperature bands at 32–40).
- Lines 49–59: the fact table and its keys.
- Lines 61–64: orphan checks.
- Lines 66–68: gold to Cloud Storage.
- Lines 70–77: gold to Cloud SQL for Power BI.

## 6. Serve: the Power BI semantic layer

**Switch to Power BI.** Open **Model view** first, for 10 seconds.

- Import from Cloud SQL `gold`: **4 one-to-many relationships**, a true star.
- **6 DAX measures**: Total Rides, Avg Rides per Day, Avg Duration, Member Share %, Weather Hours, Rides per Hour.
- **Key measure:** `Rides per Hour = Total Rides ÷ Weather Hours`. “I normalise, because a year has far more dry hours than wet ones.”

## 7. Business insight and decision

**Report view.** Point at each chart as you say its line.

1. “Demand peaks at **08:00** and **17:00–18:00**, and 78% of riders are members: commuters.”
2. “Wet hours: **95 vs 119** rides per hour, **20% fewer**.”
3. “Freezing hours: **56 vs 196** above 30°C, **3.5× fewer**.”
4. “The daily line shows the seasons, which is why I compare per hour.”

**Decision (say it slowly):** “Plan staff and bikes from the weather forecast. Bikes in place before 08:00 and 17:00, about 20% fewer rides planned in rainy hours, and reduced shifts in freezing weather.”

Live touch: click **Winter**, then **Summer** in the season slicer. The pattern holds.

## 8. Repository (last)

Open the repo homepage: the README shows the dashboard, the architecture, the scripts in run order, the results and how to run them. Then open **`transform_silver.py`** and scroll to the rules (lines 10–18).

Say: “Credentials are never in the code. Every script reads them from environment variables, and `setenv.example.bat` shows the template.”

## Quick answers: “where is this in code?”

| They ask about | Open |
| --- | --- |
| API call | `load_mongo.py` 4–10 |
| JSON shaping | `load_mongo.py` 12–17 |
| CSV loading | `load_postgres.py` 11 |
| Bronze / audit columns | `ingest_bronze.py` 11–20 |
| Quality rules | `transform_silver.py` 10–18 |
| Quarantine | `transform_silver.py` 29–31 |
| Schema on read (JSON) | `transform_silver.py` 45–58 |
| Reconciliation | `transform_silver.py` 80 |
| Star schema | `build_gold.py` 12–59 |
| Weather join key | `build_gold.py` 33 and 55 |
| Orphan check | `build_gold.py` 61–64 |
| Publish to Cloud SQL | `build_gold.py` 70–77 |
| Cloud Storage connection | `test_gcs.py`, or line 7 of any script |

## If you’re asked “why this sequence?”

“Each layer has one job and can be re-run on its own. Bronze protects the raw data, silver guarantees quality, and gold is shaped for questions. If a quality rule changes, I re-run silver and gold without touching the sources.”
