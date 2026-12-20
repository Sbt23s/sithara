"""Create / drop a TEST database. Run from backend/: python ../tests/tools/mkdb.py insurance_ai_test make|drop"""
import sys, mysql.connector
from dotenv import dotenv_values
v = dotenv_values(".env")
assert sys.argv[1] != v["DB_NAME"], "refusing to touch the real database"
c = mysql.connector.connect(host=v["DB_HOST"], port=int(v.get("DB_PORT") or 3306), user=v["DB_USER"], password=v["DB_PASSWORD"])
cur = c.cursor(); cur.execute(f"DROP DATABASE IF EXISTS {sys.argv[1]}")
if sys.argv[2] == "make": cur.execute(f"CREATE DATABASE {sys.argv[1]}")
c.close(); print(sys.argv[2], "ok")
