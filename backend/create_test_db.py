import psycopg2
import sys

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    user="postgres",
    password="Password@123",
    database="postgres",
)
conn.autocommit = True
cur = conn.cursor()

cur.execute("SELECT 1 FROM pg_database WHERE datname='empireae_crm_test'")
exists = cur.fetchone()
if exists:
    print("Database empireae_crm_test already exists")
else:
    cur.execute("CREATE DATABASE empireae_crm_test")
    print("Database empireae_crm_test created")

cur.close()
conn.close()
