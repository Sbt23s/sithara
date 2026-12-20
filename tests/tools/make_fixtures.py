"""Create the sample hospital bill (image + scanned PDF) used by the demo: total Rs. 21,525, invoice INV-20481."""
import os
from PIL import Image, ImageDraw, ImageFont
out = os.path.join(os.path.dirname(__file__), "..", "fixtures")
try: f = ImageFont.truetype("arial.ttf", 30); fb = ImageFont.truetype("arialbd.ttf", 36)
except OSError: f = fb = ImageFont.load_default()
img = Image.new("RGB", (1100, 900), "white"); d = ImageDraw.Draw(img)
lines = [("CITY CARE HOSPITAL", fb), ("Invoice No: INV-20481", f), ("Patient: Ravi Kumar", f), ("Date: 12/11/2026", f), ("Room charges        Rs. 12,000", f), ("Medicines           Rs. 5,525", f),
         ("Doctor fees         Rs. 4,000", f), ("Total Amount: Rs. 21,525", fb)]
y = 60
for t, ft in lines: d.text((60, y), t, fill="black", font=ft); y += 90
img.save(os.path.join(out, "bill_img.png")); img.convert("RGB").save(os.path.join(out, "bill_scan.pdf"), "PDF", resolution=100)
# text PDF (searchable), fake PDF, oversize PDF, text note
from reportlab.pdfgen import canvas
c = canvas.Canvas(os.path.join(out, "bill_text.pdf")); c.drawString(72, 760, "CITY CARE HOSPITAL  Invoice No: INV-20481"); c.drawString(72, 740, "Patient: Ravi Kumar   Date: 12/11/2026"); c.drawString(72, 720, "Total Amount: Rs. 21,525"); c.save()
import shutil; shutil.copy(os.path.join(out, "bill_text.pdf"), os.path.join(out, "bill.pdf"))
open(os.path.join(out, "fake.pdf"), "wb").write(b"this is not a pdf at all")
open(os.path.join(out, "big.pdf"), "wb").write(b"%PDF-1.4\n" + b"0" * 6_000_000)
open(os.path.join(out, "note.txt"), "w").write("hello")
print("fixtures ok")
