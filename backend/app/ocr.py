"""OCR package: reads claim documents (bills / reports) and extracts key fields.

Engines (all local, no cloud, no external binaries):
  * PDF with a text layer  -> pypdf (instant, exact)
  * Scanned PDF / photo    -> RapidOCR (ONNX neural OCR); PDF pages are rendered with pypdfium2
Extracted: total amount (+ all candidates), dates, policy number match, name match, bill number.
The result is used to (1) pre-fill the claim form and (2) cross-check the claim for fraud signals."""
import io
import os
import re
import threading
from datetime import date

_engine = None
_lock = threading.Lock()
MAX_PAGES = 4

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _get_engine():
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _engine = RapidOCR()
    return _engine


def _ocr_image(img) -> str:
    """img: PIL image. Returns the text in reading order (top to bottom, left to right)."""
    import numpy as np
    with _lock:                                                    # the ONNX session is not thread-safe
        result, _ = _get_engine()(np.array(img.convert("RGB")))
    if not result:
        return ""
    rows = sorted(result, key=lambda r: (round(r[0][0][1] / 14), r[0][0][0]))
    lines, last_y, cur = [], None, []
    for box, text, conf in rows:
        y = round(box[0][1] / 14)
        if last_y is not None and y != last_y:
            lines.append("  ".join(cur)); cur = []
        cur.append(text); last_y = y
    if cur:
        lines.append("  ".join(cur))
    return "\n".join(lines)


def extract_text(path: str):
    """Returns (text, engine_name). Never raises: on failure returns ("", reason)."""
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(path)
            text = "\n".join((pg.extract_text() or "") for pg in reader.pages[:MAX_PAGES])
            if len(re.sub(r"\s", "", text)) >= 25:
                return text, "pdf-text"
            import pypdfium2 as pdfium
            pdf = pdfium.PdfDocument(path)
            parts = []
            for i in range(min(len(pdf), MAX_PAGES)):
                parts.append(_ocr_image(pdf[i].render(scale=2.2).to_pil()))
            return "\n".join(parts), "pdf-ocr"
        from PIL import Image, ImageOps
        img = ImageOps.exif_transpose(Image.open(path))
        if max(img.size) > 2600:
            img.thumbnail((2600, 2600))
        return _ocr_image(img), "image-ocr"
    except Exception as e:
        return "", f"failed: {type(e).__name__}"


# ------------------------------------------------------------------ field parsing
_NUM = r"(\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
_CUR = r"(?:rs\.?|inr|₹|rupees)"
_TOTAL_WORDS = r"(?:grand\s*total|net\s*(?:amount|payable)|total\s*(?:amount|payable|bill|due)?|amount\s*(?:payable|due|paid)|balance\s*due|bill\s*amount|final\s*bill)"


def _to_float(s):
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def _parse_date(m):
    try:
        g = m.groups()
        if m.re.pattern.startswith(r"\b(\d{4})"):
            y, mo, d = int(g[0]), int(g[1]), int(g[2])
        elif g[1].isalpha():
            d, mo, y = int(g[0]), MONTHS.get(g[1][:3].lower(), 0), int(g[2])
        else:
            d, mo, y = int(g[0]), int(g[1]), int(g[2])
        if y < 100:
            y += 2000
        return date(y, mo, d)
    except (ValueError, TypeError):
        return None


DATE_PATTERNS = [
    re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"),
    re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4}|\d{2})\b"),
    re.compile(r"\b(\d{1,2})[\s\-]([A-Za-z]{3,9})[a-z]*[\s\-,]+(\d{4})\b"),
]


def parse_fields(text: str, policy_number=None, member_name=None):
    t = text or ""
    flat = re.sub(r"[ \t]+", " ", t)
    low = flat.lower()

    # amounts: labelled totals win; otherwise the biggest money-looking number
    labelled, all_amounts = [], []
    for line in flat.splitlines():
        ll = line.lower()
        nums = [_to_float(n) for n in re.findall(_NUM, line)]
        nums = [n for n in nums if n and n >= 1]
        if re.search(_TOTAL_WORDS, ll) and not re.search(r"sub\s*total|tax|gst|discount", ll):
            labelled += [n for n in nums if n < 1e9]
    for m in re.finditer(_CUR + r"\s*[:\-]?\s*" + _NUM, low):
        v = _to_float(m.group(1))
        if v and v >= 1:
            all_amounts.append(v)
    for line in flat.splitlines():                                  # numbers with decimals / thousand separators
        for n in re.findall(r"\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+\.\d{2}", line):
            v = _to_float(n)
            if v and v >= 1:
                all_amounts.append(v)
    amount = max(labelled) if labelled else (max(all_amounts) if all_amounts else None)

    dates = []
    for pat in DATE_PATTERNS:
        for m in pat.finditer(flat):
            d = _parse_date(m)
            if d and 1990 <= d.year <= date.today().year + 1:
                dates.append(d)
    dates = sorted(set(dates))

    policy_found = None
    if policy_number:
        norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
        policy_found = norm(policy_number) in norm(flat)
    name_found = None
    if member_name:
        words = [w for w in re.findall(r"[a-z]{3,}", member_name.lower())]
        name_found = bool(words) and sum(1 for w in words if w in low) >= max(1, len(words) // 2 + (len(words) % 2))

    bill = re.search(r"(?:bill|invoice|receipt|inv)\s*(?:no\.?|number|#)?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-/]{3,})", flat, re.I)
    readable = len(re.sub(r"\s", "", t)) >= 25
    score = sum([amount is not None, bool(dates), bool(bill), readable])
    return {
        "readable": readable,
        "chars": len(t.strip()),
        "amount": amount,
        "amount_candidates": sorted(set(all_amounts), reverse=True)[:6],
        "dates": [d.isoformat() for d in dates][:6],
        "bill_no": bill.group(1) if bill else None,
        "policy_number_found": policy_found,
        "name_found": name_found,
        "confidence": ["none", "low", "medium", "high", "high"][score],
    }


def analyze(path: str, policy_number=None, member_name=None):
    text, engine = extract_text(path)
    out = parse_fields(text, policy_number, member_name)
    out["engine"] = engine
    out["text_preview"] = (text or "").strip()[:600]
    out.update(extract_bill_extras(text))
    return out


def cross_check(ocr: dict, claim_amount: float, incident_date, tolerance=0.10):
    """Compare the document with what the customer typed. Returns (list_of_findings, mismatch_bool)."""
    findings, mismatch = [], False
    if not ocr or not ocr.get("readable"):
        return ["Uploaded document could not be read automatically"], False
    amt = ocr.get("amount")
    if amt:
        if claim_amount > amt * (1 + tolerance):
            findings.append(f"Claimed amount Rs. {claim_amount:,.0f} is higher than the amount on the document (Rs. {amt:,.0f})")
            mismatch = True
    else:
        findings.append("No total amount could be found on the document")
    if ocr.get("dates"):
        latest = date.fromisoformat(ocr["dates"][-1]); earliest = date.fromisoformat(ocr["dates"][0])
        if (incident_date - latest).days > 90 or (earliest - incident_date).days > 30:
            findings.append("Dates on the document are far from the incident date")
    if ocr.get("policy_number_found") is False and ocr.get("confidence") in ("medium", "high"):
        pass                                                        # bills rarely print the policy number: informational only
    return findings, mismatch


# ------------------------------------------------------------------ policy document intelligence
VEHICLE_RE = re.compile(r"\b([A-Z]{2})[\s\-]?(\d{1,2})[\s\-]?([A-Z]{1,3})[\s\-]?(\d{4})\b")
_TYPE_WORDS = {
    "Health": ["health", "mediclaim", "hospital", "medical"],
    "Vehicle": ["motor", "vehicle", "two wheeler", "private car", "car insurance", "registration no"],
    "Life": ["life insurance", "sum assured", "term plan", "endowment", "life assured"],
    "Property": ["fire", "home insurance", "property", "householder", "building"],
}


def _label_value(flat: str, labels: str, pattern: str):
    m = re.search(r"(?:" + labels + r")\s*[:\-]?\s*(" + pattern + ")", flat, re.I)
    return m.group(1).strip() if m else None


def _label_date(flat: str, labels: str):
    m = re.search(r"(?:" + labels + r")\s*[:\-]?\s*([^\n]{6,30})", flat, re.I)
    if not m:
        return None
    for pat in DATE_PATTERNS:
        mm = pat.search(m.group(1))
        if mm:
            d = _parse_date(mm)
            if d:
                return d
    return None


def parse_policy_fields(text: str, companies=None):
    """Reads a policy document. Returns the values found (None when not found) plus a `missing` list.
    Nothing is saved: the customer reviews the values first."""
    flat = re.sub(r"[ \t]+", " ", text or "")
    low = flat.lower()
    out = {"policy_number": None, "company_id": None, "company_name": None, "policy_type": None,
           "premium_amount": None, "coverage_amount": None, "start_date": None, "end_date": None,
           "holder_name": None, "vehicle_number": None, "nominee": None, "premium_frequency": None}

    out["policy_number"] = _label_value(flat, r"policy\s*(?:no\.?|number|#)", r"[A-Z0-9][A-Z0-9\-/]{3,}")
    for c in companies or []:
        key = re.sub(r"\s*\(demo\)", "", c["name"], flags=re.I).strip().lower()
        words = [w for w in re.findall(r"[a-z]{3,}", key) if w not in ("insurance", "general", "and", "allied", "company", "limited")]
        if key in low or (words and all(w in low for w in words[:2])):
            out["company_id"], out["company_name"] = c["id"], c["name"]
            break
    best, hits = None, 0
    for t, words in _TYPE_WORDS.items():
        n = sum(1 for w in words if w in low)
        if n > hits:
            best, hits = t, n
    out["policy_type"] = best
    prem = _label_value(flat, r"(?:total\s*)?premium(?:\s*amount|\s*payable)?", r"(?:rs\.?|inr|₹)?\s*[\d,]+(?:\.\d+)?")
    cov = _label_value(flat, r"sum\s*(?:assured|insured)|coverage(?:\s*amount)?|insured\s*value|idv", r"(?:rs\.?|inr|₹)?\s*[\d,]+(?:\.\d+)?")
    out["premium_amount"] = _to_float(re.sub(r"(?i)rs\.?|inr|₹|\s", "", prem)) if prem else None
    out["coverage_amount"] = _to_float(re.sub(r"(?i)rs\.?|inr|₹|\s", "", cov)) if cov else None
    s = _label_date(flat, r"start\s*date|policy\s*start|commencement(?:\s*date)?|period\s*of\s*insurance\s*from|valid\s*from|from\s*date|risk\s*start")
    e = _label_date(flat, r"end\s*date|expiry(?:\s*date)?|valid\s*(?:till|upto|up\s*to)|policy\s*end|to\s*date|maturity(?:\s*date)?|renewal\s*date")
    if not (s and e):
        ds = []
        for pat in DATE_PATTERNS:
            for m in pat.finditer(flat):
                d = _parse_date(m)
                if d and 1990 <= d.year <= date.today().year + 40:
                    ds.append(d)
        ds = sorted(set(ds))
        if len(ds) >= 2:
            s, e = s or ds[0], e or ds[-1]
    out["start_date"] = s.isoformat() if s else None
    out["end_date"] = e.isoformat() if e else None
    out["holder_name"] = _label_value(flat, r"policy\s*holder(?:'s)?(?:\s*name)?|insured(?:\s*name)?|name\s*of\s*(?:the\s*)?insured|life\s*assured|proposer", r"[A-Za-z][A-Za-z .]{2,40}")
    if out["holder_name"]:
        out["holder_name"] = re.split(r"\s{2,}|\b(?:policy|address|dob|age)\b", out["holder_name"], 1, flags=re.I)[0].strip(" .") or None
    out["nominee"] = _label_value(flat, r"nominee(?:\s*name)?", r"[A-Za-z][A-Za-z .]{2,40}")
    if out["nominee"]:
        out["nominee"] = re.split(r"\s{2,}|\b(?:relation|age|dob|policy)\b", out["nominee"], 1, flags=re.I)[0].strip(" .") or None
    vm = VEHICLE_RE.search(flat.upper())
    out["vehicle_number"] = f"{vm.group(1)} {vm.group(2)} {vm.group(3)} {vm.group(4)}" if vm else None
    for f, words in (("Monthly", ["monthly"]), ("Quarterly", ["quarterly"]), ("Half-yearly", ["half yearly", "half-yearly", "semi"]), ("Yearly", ["yearly", "annual"])):
        if any(w in low for w in words):
            out["premium_frequency"] = f
            break

    required = [("policy_number", "Policy number"), ("company_id", "Insurance company"), ("policy_type", "Policy type"),
                ("premium_amount", "Premium amount"), ("coverage_amount", "Coverage / sum assured"),
                ("start_date", "Start date"), ("end_date", "Expiry date"), ("holder_name", "Policy holder name")]
    if out["policy_type"] == "Vehicle":
        required.append(("vehicle_number", "Vehicle number"))
    if out["policy_type"] == "Life":
        required.append(("nominee", "Nominee"))
    out["missing"] = [label for key, label in required if not out[key]]
    out["found_count"] = sum(1 for k, _ in required if out[k])
    out["total_fields"] = len(required)
    return out


def analyze_policy(path: str, companies=None):
    text, engine = extract_text(path)
    out = parse_policy_fields(text, companies)
    out["engine"] = engine
    out["readable"] = len(re.sub(r"\s", "", text or "")) >= 25
    return out


def extract_bill_extras(text: str):
    """Hospital / garage name and vehicle number printed on a claim bill."""
    flat = re.sub(r"[ \t]+", " ", text or "")
    hosp = re.search(r"^\s*([A-Z][A-Za-z&.\- ]{3,60}(?:hospital|clinic|medical|nursing home|garage|motors|workshop|service)[A-Za-z&.\- ]{0,20})\s*$", flat, re.I | re.M)
    vm = VEHICLE_RE.search(flat.upper())
    return {"provider_name": hosp.group(1).strip() if hosp else None,
            "vehicle_number": f"{vm.group(1)} {vm.group(2)} {vm.group(3)} {vm.group(4)}" if vm else None}
