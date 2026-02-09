import os
from dotenv import load_dotenv
import psycopg2

load_dotenv()

try:
    conn = psycopg2.connect(
        host=os.getenv("NEON_DB_HOST"),
        port=os.getenv("NEON_DB_PORT"),
        dbname=os.getenv("NEON_DB_NAME"),
        user=os.getenv("NEON_DB_USER"),
        password=os.getenv("NEON_DB_PASSWORD"),
    )
    print("SUCCESS: Connected to Neon DB!")
    cur = conn.cursor()
    cur.execute("SELECT NOW();")
    print("DB Time:", cur.fetchone())
    cur.close()
    conn.close()
except Exception as e:
    print("FAILED:", e)
