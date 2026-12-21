"""Makes ClaimGuard_Client.zip: the project WITHOUT venv, node_modules, .env, uploads and tests.
Give this ZIP to a client: they unzip it, double-click setup.bat once, then start.bat.
Run:  python make_zip.py   (writes the ZIP next to the project folder)"""
import os, zipfile
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(ROOT), "ClaimGuard_Client.zip")
SKIP_DIRS = {"venv", "node_modules", "dist", "__pycache__", ".git", ".playwright-mcp", "tests", "manual_img", "uploads", "backups"}
SKIP_FILES = {".env", "ml_rows.json", "build_manual.py", "api_run.log"}
SKIP_EXT = {".pyc", ".log"}
n = 0
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rel_base = os.path.relpath(base, ROOT)
        for f in files:
            if f in SKIP_FILES or os.path.splitext(f)[1] in SKIP_EXT or f == "make_zip.py":
                continue
            rel = os.path.normpath(os.path.join(rel_base, f))
            if rel.replace("\\", "/") == "backend/ml/models/v2_synthetic.joblib":
                continue
            z.write(os.path.join(base, f), os.path.join("sithara", rel)); n += 1
    z.writestr("sithara/backend/uploads/.gitkeep", "")
print(f"{n} files -> {OUT} ({os.path.getsize(OUT)/1024/1024:.1f} MB)")
