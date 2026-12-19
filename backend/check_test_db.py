import psycopg2

conn = psycopg2.connect(
    host="localhost",
    port=5432,
    user="postgres",
    password="Password@123",
    database="empireae_crm_test",
)
cur = conn.cursor()
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
tables = cur.fetchall()
print("Tables in empireae_crm_test:")
for t in tables:
    print(f"  {t[0]}")
cur.close()
conn.close()
