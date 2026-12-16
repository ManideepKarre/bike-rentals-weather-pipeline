import os, duckdb

con = duckdb.connect()
con.execute("INSTALL postgres; LOAD postgres;")
con.execute(f"""ATTACH 'host={os.environ['PG_HOST']} user=postgres
    password={os.environ['PG_PASSWORD']} dbname=bikes sslmode=require' AS pg (TYPE postgres)""")

# Source system: raw Citi Bike trips, typed as in the CSVs
con.execute("""
    CREATE OR REPLACE TABLE pg.public.trips AS
    SELECT * FROM read_csv_auto('data/trips/*/JC-*.csv', union_by_name=true)

""")
print(con.execute("SELECT count(*) FROM pg.public.trips").fetchone()[0], "trips loaded into Cloud SQL")