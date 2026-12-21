"""Creates the (empty) MySQL database named in backend/.env if it does not exist yet. Used by setup.bat.
run_sql.py needs the database to exist because it takes the name from .env."""
import os
import re
import sys
import mysql.connector
from mysql.connector import Error
from app import config

name = os.getenv("DB_NAME", "insurance_ai")
if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", name):
    raise SystemExit(f"[ERROR] DB_NAME '{name}' in .env is not valid (letters, numbers, _ only).")
try:
    conn = mysql.connector.connect(host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "3306")),
                                   user=os.getenv("DB_USER", "root"), password=os.getenv("DB_PASSWORD", ""))
except Error as e:
    if e.errno == 1045:
        raise SystemExit("[ERROR] MySQL refused the user name or password. Open backend\\.env in Notepad, correct DB_USER / DB_PASSWORD, save, and run setup.bat again.")
    raise SystemExit(f"[ERROR] Cannot connect to MySQL ({e}). Is the MySQL service running? (Windows + R, services.msc, MySQL80, Start)")
cur = conn.cursor()
cur.execute(f"CREATE DATABASE IF NOT EXISTS `{name}`")
conn.close()
print(f"Database '{name}' is ready.")
