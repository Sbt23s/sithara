"""Backup: database dump + uploaded bills into one ZIP in the 'backups' folder (keeps the newest 7).
Usage (from the backend folder):  python backup.py [extra_folder_to_copy_to]
Reads the database settings from backend/.env. Needs the mysqldump program that comes with MySQL."""
import glob
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, ".env"))
KEEP = 7
OUT_DIR = os.path.join(os.path.dirname(HERE), "backups")


def find_mysqldump():
    found = shutil.which("mysqldump")
    if found:
        return found
    for pattern in (r"C:\Program Files\MySQL\MySQL Server *\bin\mysqldump.exe", r"C:\Program Files (x86)\MySQL\MySQL Server *\bin\mysqldump.exe"):
        hits = sorted(glob.glob(pattern))
        if hits:
            return hits[-1]
    return None


def main():
    exe = find_mysqldump()
    if not exe:
        raise SystemExit("[ERROR] mysqldump was not found. It is installed together with MySQL Server (folder: C:\\Program Files\\MySQL\\MySQL Server 8.x\\bin).")
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    dump = os.path.join(OUT_DIR, f"db_{stamp}.sql")
    env = dict(os.environ, MYSQL_PWD=os.getenv("DB_PASSWORD", ""))
    cmd = [exe, "-h", os.getenv("DB_HOST", "localhost"), "-P", os.getenv("DB_PORT", "3306"), "-u", os.getenv("DB_USER", "root"),
           "--single-transaction", "--routines", "--default-character-set=utf8mb4", "--result-file=" + dump, os.getenv("DB_NAME", "insurance_ai")]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if r.returncode != 0:
        if os.path.exists(dump):
            os.remove(dump)
        raise SystemExit("[ERROR] Database backup failed: " + (r.stderr.strip() or "unknown error"))
    target = os.path.join(OUT_DIR, f"claimguard_backup_{stamp}.zip")
    uploads = os.path.join(HERE, "uploads")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(dump, "database.sql")
        if os.path.isdir(uploads):
            for base, _, files in os.walk(uploads):
                for f in files:
                    full = os.path.join(base, f)
                    z.write(full, os.path.join("uploads", os.path.relpath(full, uploads)))
    os.remove(dump)
    old = sorted(glob.glob(os.path.join(OUT_DIR, "claimguard_backup_*.zip")))[:-KEEP]
    for f in old:
        os.remove(f)
    print(f"Backup saved: {target} ({os.path.getsize(target) / 1024 / 1024:.1f} MB). Kept the newest {KEEP}.")
    if len(sys.argv) > 1:
        extra = sys.argv[1]
        os.makedirs(extra, exist_ok=True)
        shutil.copy2(target, extra)
        print("Copy saved in:", extra)


main()
