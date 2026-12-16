# Rain or shine? Bike rentals and weather

**Business question:** How many bikes and staff should Citi Bike's operations team put out each hour?
We measure rentals by hour, weekday, season, temperature and rain, using one year of Citi Bike trips (Jersey City, Dec 2024 to Nov 2025) and hourly weather from the Open-Meteo API.

**Decision enabled:** plan staff and bikes from the weather forecast. Wet hours have 20% fewer rides per hour, freezing hours about 3.5x fewer than hot hours, and demand peaks at 08:00 and 17:00 to 18:00.

## Dashboard

![Power BI dashboard](docs/dashboard.png)

## Architecture

![Architecture diagram](docs/architecture.png)

```
Citi Bike CSV ──► Cloud SQL (PostgreSQL) ─┐
                                          ├─► BRONZE ──► SILVER ──► GOLD ──► Cloud SQL (schema gold) ──► Power BI
Open-Meteo API ─► MongoDB Atlas (JSON) ───┘    raw        clean      star
                                               Parquet in Google Cloud Storage (gs://.../bronze, silver, gold)
```

| Layer | Where | What happens |
|---|---|---|
| Sources | Cloud SQL (PostgreSQL), MongoDB Atlas | Trips are structured rows; weather is nested JSON (one document per day, 24 hours inside) |
| Bronze | Google Cloud Storage, Parquet | Raw copy plus audit columns `_ingested_at`, `_source`; weather kept as raw JSON |
| Silver | Google Cloud Storage, Parquet | 7 quality rules plus dedupe; failed rows go to `quarantine/` with a reason; weather JSON unnested to 8,760 hours |
| Gold | Google Cloud Storage + Cloud SQL schema `gold` | Kimball star schema: `fact_trips` + `dim_date`, `dim_hour`, `dim_weather`, `dim_station` |
| Serve | Power BI | Semantic model: 4 one-to-many relationships, 6 DAX measures, dashboard |

**Why ELT, not ETL:** raw data is loaded first and transformed inside the lake, so the raw copy is never lost, every step can be re-run, and the weather JSON keeps its shape until silver (schema on read).

**Why three stores (polyglot persistence):** PostgreSQL for fixed-column trip rows and for serving gold to BI; MongoDB for nested API JSON; Cloud Storage as a cheap, columnar Parquet lake. DuckDB reads all three, so one SQL engine connects the pipeline.

## Scripts (run in order)

| Script | Does |
|---|---|
| `load_postgres.py` | Loads the monthly trip CSVs into Cloud SQL table `trips` |
| `load_mongo.py` | Calls the Open-Meteo archive API, stores one document per day in MongoDB Atlas |
| `ingest_bronze.py` | Copies both sources raw into `bronze/` in Google Cloud Storage |
| `transform_silver.py` | Quality rules, quarantine, quality report, reconciliation check |
| `build_gold.py` | Builds the star schema, checks orphan keys, publishes gold to Cloud SQL |
| `bike_dashboard.pbix` | Power BI dashboard on the gold schema |

Tools: Python, DuckDB (httpfs, postgres and JSON extensions), pymongo, requests, Power BI Desktop.

## Results

| Step | Rows |
|---|---|
| Trips loaded | 1,009,063 |
| Passed into silver | 1,008,726 (99.97%) |
| Quarantined | 337 (323 longer than 24 h, 7 end before start, 4 outside study period, 3 no start station) |
| Flagged and kept | 3,646 missing end station |
| Weather hours | 8,760 |
| Gold | fact_trips 1,008,726 · dim_date 365 · dim_hour 24 · dim_weather 8,760 · dim_station 97 · 0 orphans |

| Finding | Value |
|---|---|
| Rides per hour, dry vs wet | 119 vs 95 (−20%) |
| Rides per hour by temperature | <0°C 56 · 0–10 85 · 10–20 113 · 20–30 171 · 30+ 196 |
| Peaks | 08:00 and 17:00–18:00 |
| Member share | 78% |

**Limits:** rain and cold cluster in winter, so season is a confounder (next step: compare the same hour and month, or fit a regression). For the demo, Power BI connects without SSL from an allow-listed IP; in production use the Cloud SQL Auth Proxy.

## Repository structure

```
├── test_gcs.py           # connectivity check: DuckDB write/read to Google Cloud Storage
├── load_postgres.py       # source 1: trip CSVs -> Cloud SQL
├── load_mongo.py          # source 2: Open-Meteo API -> MongoDB Atlas
├── ingest_bronze.py       # bronze: raw copy of both sources -> GCS
├── transform_silver.py    # silver: quality rules, quarantine, report
├── build_gold.py          # gold: star schema -> GCS + Cloud SQL
├── bike_dashboard.pbix    # Power BI dashboard
├── requirements.txt
├── bike_theme.json        # Power BI colour theme (View → Themes → Browse for themes)
├── setenv.example.bat     # template for credentials (real setenv.bat is git-ignored)
└── docs/                  # dashboard + architecture images, presentation guide, dashboard walkthrough
```

## How to run

1. `python -m pip install -r requirements.txt`
2. Copy `setenv.example.bat` to `setenv.bat`, fill in `GCS_KEY_ID`, `GCS_SECRET`, `PG_HOST`, `PG_PASSWORD`, `MONGO_URI`, and run `setenv` in Command Prompt. Credentials live only in environment variables, never in code.
3. Download the Citi Bike Jersey City monthly files (Dec 2024 to Nov 2025) into `data/trips/`.
4. Run in order: `python load_postgres.py`, `python load_mongo.py`, `python ingest_bronze.py`, `python transform_silver.py`, `python build_gold.py`.
5. Open `bike_dashboard.pbix` in Power BI Desktop and refresh (Cloud SQL must allow your IP).

Data: [Citi Bike trip data](https://citibikenyc.com/system-data) · [Open-Meteo historical weather API](https://open-meteo.com/).
