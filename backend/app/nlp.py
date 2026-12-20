"""Claim description analysis (rule-based NLP, no external model): extracts the incident type, dates, damaged parts
and checks that the description fits the policy type. Returns plain-language findings for the reviewer."""
import re
from datetime import date
from app.ocr import _parse_date, DATE_PATTERNS

CATEGORY_WORDS = {
    "Vehicle": ["car", "bike", "scooter", "vehicle", "accident", "bumper", "headlight", "collision", "engine", "tyre", "windshield", "dent", "garage"],
    "Health": ["hospital", "surgery", "treatment", "doctor", "fever", "illness", "admitted", "medical", "operation", "diagnosis", "medicine", "fracture", "dialysis"],
    "Life": ["death", "died", "demise", "passed away", "maturity", "critical illness", "funeral", "deceased"],
    "Property": ["fire", "flood", "theft", "burglary", "robbery", "house", "home", "shop", "building", "roof", "water damage", "stolen", "earthquake"],
}
PARTS = ["front bumper", "rear bumper", "bumper", "headlight", "tail light", "windshield", "door", "bonnet", "mirror", "tyre", "engine", "roof", "window", "wall"]
INCIDENTS = [("Vehicle accident", ["accident", "collision", "hit"]), ("Hospitalisation", ["hospital", "admitted", "surgery"]),
             ("Fire", ["fire"]), ("Flood / water damage", ["flood", "water damage"]), ("Theft", ["theft", "stolen", "burglary", "robbery"]),
             ("Death", ["death", "died", "demise", "passed away"])]
_LOW = re.compile(r"[a-z]+")


def analyze_description(text: str, policy_type: str, incident_date=None):
    t = (text or "").lower()
    words = set(_LOW.findall(t))
    out = {"incident_type": None, "parts": [], "dates": [], "category_hits": {}, "findings": []}
    for name, keys in INCIDENTS:
        if any((k in t) if " " in k else (k in words) for k in keys):
            out["incident_type"] = name
            break
    out["parts"] = [p for p in PARTS if p in t and not any(p != q and p in q and q in t for q in PARTS)]
    for pat in DATE_PATTERNS:
        for m in pat.finditer(text or ""):
            d = _parse_date(m)
            if d:
                out["dates"].append(d.isoformat())
    for cat, keys in CATEGORY_WORDS.items():
        n = sum(1 for k in keys if ((k in t) if " " in k else (k in words)))
        if n:
            out["category_hits"][cat] = n
    own = out["category_hits"].get(policy_type, 0)
    other = max(((c, n) for c, n in out["category_hits"].items() if c != policy_type), key=lambda x: x[1], default=None)
    if other and other[1] >= 2 and own == 0:
        out["findings"].append(f"Description looks like a {other[0]} claim but the policy is {policy_type}")
    if out["dates"] and incident_date:
        far = [d for d in out["dates"] if abs((date.fromisoformat(d) - incident_date).days) > 7]
        if far and incident_date.isoformat() not in out["dates"]:
            out["findings"].append(f"Date mentioned in the description ({far[0]}) differs from the incident date entered ({incident_date.isoformat()})")
    if len(set(words)) < 3:
        out["findings"].append("Claim description is too short to analyse")
    return out
