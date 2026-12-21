"""Draws the black-window pictures used in manual chapter 17 from REAL program output
(setup_log.txt of a clean-install test) plus the exact prompts printed by the scripts."""
import os, re, sys
from PIL import Image, ImageDraw, ImageFont
IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manual_img")
FONT = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 17)
TITLE = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 15)
def term(name, title, lines, width=980):
    lh = 22; pad = 14; top = 34
    h = top + pad * 2 + lh * len(lines)
    im = Image.new("RGB", (width, h), (12, 12, 12)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, width, top - 4], fill=(32, 32, 32))
    d.text((12, 6), title, font=TITLE, fill=(230, 230, 230))
    for i, c in enumerate(("—", "☐", "✕")):
        d.text((width - 130 + i * 40, 6), c, font=TITLE, fill=(230, 230, 230))
    y = top + pad
    for ln in lines:
        col = (204, 204, 204)
        if isinstance(ln, tuple): ln, col = ln
        d.text((pad, y), ln[:112], font=FONT, fill=col); y += lh
    im.convert("RGB").save(os.path.join(IMG, name + ".jpg"), quality=92)
G = (97, 214, 214); Y = (249, 241, 165); W = (242, 242, 242); GR = (59, 200, 90)
term("t_setup1", "ClaimGuard one-time setup (run once)", [
    ("==============================================", W), ("  ClaimGuard one-time setup (run once)", W), ("==============================================", W), "",
    ("[1/7] Python environment...", G), ("[2/7] Installing Python packages (5-15 minutes, please wait)...", G),
    "   ---------------------------------------- 17.7/17.7 MB 5.0 MB/s  0:00:03",
    "   ---------------------------------------- 48.0/48.0 MB 6.2 MB/s  0:00:07",
    "Installing collected packages: flatbuffers, urllib3, typing-extensions, threadpoolctl, six ...",
    ("Successfully installed PyJWT-2.15.1 bcrypt-5.1.0 fastapi-0.168.3 scikit-learn-1.10.0 ...", GR), "",
    ("[3/7] Settings file (.env)...", G), "Enter the MySQL details. Press Enter to accept the value in [brackets].",
    "MySQL host [localhost]: ", "MySQL port [3306]: ", "MySQL user [root]: ", "MySQL password (typing is hidden): ",
    ("   (nothing appears while you type the password: this is normal)", Y), (".env created.", GR)])
term("t_setup2", "ClaimGuard one-time setup (run once)", [
    ("[4/7] Creating the database...", G), "Database 'insurance_ai' is ready.", "",
    ("[5/7] Creating database tables...", G),
    "Done: ..\\database\\schema.sql  (applied 8, already done 0)", "Done: ..\\database\\phase5_1.sql  (applied 2, already done 0)",
    "Done: ..\\database\\phase5_3.sql  (applied 1, already done 0)", "Done: ..\\database\\phase6_1.sql  (applied 11, already done 0)",
    "Done: ..\\database\\phase6_1b.sql  (applied 1, already done 0)", "Done: ..\\database\\phase6_2.sql  (applied 4, already done 0)",
    "Done: ..\\database\\phase7_chatbot.sql  (applied 5, already done 0)", "Done: ..\\database\\phase8_insights.sql  (applied 6, already done 0)", "",
    ("[6/7] Administrator account.", G), "Create an admin / reviewer account now? (Y/N): Y",
    "Role (admin / reviewer): admin", "Full name: Your Name", "Email: you@example.com", "Mobile (10 digits): 9876543210",
    "Password (min 10 characters, letters and numbers): ", ("   (hidden while typing)", Y)])
term("t_setup3", "ClaimGuard one-time setup (run once)", [
    ("[7/7] Web pages (npm install, 3-5 minutes)...", G), "",
    "added 90 packages, and audited 91 packages in 21s", ("   (warnings about 'vulnerabilities' or 'new npm version' are harmless: ignore them)", Y), "",
    ("==============================================", GR), ("  Setup finished. Now double-click start.bat", GR), ("==============================================", GR),
    "Press any key to continue . . ."])
term("t_start", "ClaimGuard Backend - venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8000", [
    "INFO:     Started server process [12008]", "INFO:     Waiting for application startup.",
    ("INFO:     Application startup complete.", GR), "INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)"])
term("t_start2", "ClaimGuard Frontend - npm run dev", [
    "", ("  VITE v5.4.21  ready in 4446 ms", GR), "", "  ->  Local:   http://localhost:5178/", "  ->  Network: use --host to expose"])
term("t_versions", "Command Prompt", [
    "C:\\Users\\You> python --version", "Python 3.12.7", "", "C:\\Users\\You> node --version", "v22.11.0", "",
    "C:\\Users\\You> git --version", "git version 2.47.1.windows.1"])
print("images ok")
