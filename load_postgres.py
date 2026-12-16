"""Source 1: load the Citi Bike trip CSVs into Cloud SQL (PostgreSQL), table public.trips.

Trips are structured, fixed-column rows, so a relational database is the natural home.
Expects the monthly files unzipped under data/trips/<folder>/JC-YYYYMM-citibike-tripdata.csv
(download from https://s3.amazonaws.com/tripdata/).
"""
import os, duckdb

con = duckdb.connect()
con.execute("INSTALL postgres; LOAD postgres;")
con.execute(f"""ATTACH 'host={os.environ['PG_HOST']} user=postgres password={os.environ['PG_PASSWORD']}
    dbname=bikes sslmode=require' AS pg (TYPE postgres)""")

# union_by_name: the monthly files can differ slightly in column order
con.execute("""
    CREATE OR REPLACE TABLE pg.public.trips AS
    SELECT * FROM read_csv_auto('data/trips/*/JC-*.csv', union_by_name=true)
""")
n = con.execute("SELECT count(*) FROM pg.public.trips").fetchone()[0]
print(f"{n} trips loaded into Cloud SQL")
