"""Small helper to build clean, branded PDF reports with reportlab."""
import io
from datetime import datetime
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#1e3a8a")
GREY = colors.HexColor("#64748b")
ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Heading1"], textColor=NAVY, fontSize=18, spaceAfter=2)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=12, spaceAfter=4)
P = ParagraphStyle("p", parent=ss["BodyText"], fontSize=9.5, leading=13)
SMALL = ParagraphStyle("s", parent=P, fontSize=8.5, textColor=GREY)
CELL = ParagraphStyle("c", parent=P, fontSize=8.3, leading=10.5)
HEAD = ParagraphStyle("hd", parent=CELL, textColor=colors.white, fontName="Helvetica-Bold")


def money(v):
    try:
        return f"Rs. {float(v):,.0f}"
    except (TypeError, ValueError):
        return "-"


def dt(v):
    if v is None:
        return "-"
    return v.strftime("%d %b %Y") if hasattr(v, "strftime") else str(v)[:10]


class Report:
    def __init__(self, title, subtitle="", wide=False):
        self.title, self.wide, self.items = title, wide, []
        self.items += [Paragraph("ClaimGuard", ParagraphStyle("b", parent=SMALL, textColor=NAVY, fontName="Helvetica-Bold", fontSize=10)),
                       Paragraph(escape(title), H1)]
        sub = escape(subtitle) + (" · " if subtitle else "") + "Generated " + datetime.now().strftime("%d %b %Y, %H:%M")
        self.items += [Paragraph(sub, SMALL), Spacer(1, 8)]
        self.width = (257 if wide else 170) * mm

    def h2(self, t): self.items.append(Paragraph(escape(t), H2))
    def p(self, t): self.items.append(Paragraph(escape(t), P))
    def note(self, t): self.items.append(Paragraph(escape(t), SMALL))
    def space(self, h=6): self.items.append(Spacer(1, h))

    def kv(self, pairs):
        self.table([[k, v] for k, v in pairs], widths=[0.3, 0.7], head=False)

    def table(self, rows, widths=None, head=True):
        data = [[Paragraph(escape(str(c)), HEAD if (head and i == 0) else CELL) for c in r] for i, r in enumerate(rows)]
        ws = [w * self.width for w in widths] if widths else None
        t = Table(data, colWidths=ws, repeatRows=1 if head else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
        if head:
            style.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
        for i in range(2 if head else 1, len(rows), 2):
            style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f1f5f9")))
        t.setStyle(TableStyle(style))
        self.items += [t, Spacer(1, 6)]

    def build(self) -> bytes:
        buf = io.BytesIO()
        size = landscape(A4) if self.wide else A4

        def footer(c, d):
            c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
            c.drawString(15 * mm, 8 * mm, "ClaimGuard · confidential report")
            c.drawRightString(size[0] - 15 * mm, 8 * mm, f"Page {d.page}")
            c.restoreState()
        SimpleDocTemplate(buf, pagesize=size, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                          bottomMargin=16 * mm, title=self.title, author="ClaimGuard").build(self.items, onFirstPage=footer, onLaterPages=footer)
        return buf.getvalue()
