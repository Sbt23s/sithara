"""Run a .sql file using the project's DB settings.
Safe to run again: if a change was already applied (column / index / table exists),
that statement is skipped instead of crashing.
Usage (from backend folder):  python run_sql.py ../database/phase5_3.sql"""
import re
import sys
from mysql.connector import Error
from app.db import pool

# MySQL error numbers that simply mean "this was already done"
ALREADY_DONE = {
    1050: "table already exists",
    1060: "column already exists",
    1061: "index already exists",
    1826: "foreign key already exists",
}

sql = open(sys.argv[1], encoding="utf-8").read()
sql = re.sub(r"(?im)^\s*(create database.*|use .*);\s*$", "", sql)   # DB is chosen by .env
conn = pool.get_connection()
cur = conn.cursor()
applied = skipped = 0
for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
    try:
        cur.execute(stmt)
        applied += 1
    except Error as e:
        if e.errno in ALREADY_DONE:
            skipped += 1
            print(f"  skipped ({ALREADY_DONE[e.errno]}): {stmt.splitlines()[0][:70]}")
        else:
            conn.close()
            raise
conn.commit()
conn.close()
print(f"Done: {sys.argv[1]}  (applied {applied}, already done {skipped})")
