import os, duckdb
BUCKET = "gs://mani-bike-rentals"
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs;")
con.execute(f"CREATE SECRET gcs (TYPE gcs, KEY_ID '{os.environ['GCS_KEY_ID']}', SECRET '{os.environ['GCS_SECRET']}')")
con.execute(f"COPY (SELECT 42 AS answer) TO '{BUCKET}/test/hello.parquet' (FORMAT parquet)")
print(con.execute(f"SELECT * FROM '{BUCKET}/test/hello.parquet'").fetchall())