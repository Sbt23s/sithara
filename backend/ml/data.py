"""Turn raw claim records (CSV upload or reviewer feedback) into the 7 model features."""
import csv
import io
from datetime import date, datetime
import numpy as np
from ml.predict import FEATURES, TYPE_CODE

TEMPLATE_HEADER = ["claim_amount", "coverage_amount", "policy_start_date", "incident_date", "prior_claims",
                   "days_since_last", "insurer_verified", "policy_type", "duplicate", "is_fraud"]
TEMPLATE_ROWS = [
    ["21000", "500000", "2024-01-01", "2026-11-12", "0", "", "1", "Health", "0", "0"],
    ["1900000", "2000000", "2026-12-08", "2026-12-17", "0", "", "0", "Property", "0", "1"],
    ["45000", "600000", "2025-12-01", "2026-09-20", "1", "2", "1", "Vehicle", "1", "1"],
]


def template_csv() -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(TEMPLATE_HEADER)
    w.writerows(TEMPLATE_ROWS)
    return out.getvalue()


def _d(v):
    v = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"bad date '{v}' (use YYYY-MM-DD)")


def parse_csv(text: str, max_rows=200000):
    """Returns (X, y, errors). Rows with problems are skipped and reported (first 20)."""
    reader = csv.DictReader(io.StringIO(text))
    cols = [c.strip().lower() for c in (reader.fieldnames or [])]
    missing = [c for c in TEMPLATE_HEADER if c not in cols and c != "days_since_last"]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing) + ". Download the template to see the required columns.")
    reader.fieldnames = cols
    X, y, errors = [], [], []
    for i, row in enumerate(reader, start=2):
        if i > max_rows + 1:
            errors.append(f"Stopped at {max_rows} rows"); break
        try:
            amount, cover = float(row["claim_amount"]), float(row["coverage_amount"])
            if amount <= 0 or cover <= 0:
                raise ValueError("amount and coverage must be positive")
            ptype = row["policy_type"].strip().capitalize()
            if ptype not in TYPE_CODE:
                raise ValueError(f"policy_type '{row['policy_type']}' must be Life, Health, Vehicle or Property")
            label = int(float(row["is_fraud"]))
            if label not in (0, 1):
                raise ValueError("is_fraud must be 0 or 1")
            start, inc = _d(row["policy_start_date"]), _d(row["incident_date"])
            prior = max(int(float(row["prior_claims"] or 0)), 0)
            dsl = row.get("days_since_last")
            dsl = 999 if dsl in (None, "") else max(int(float(dsl)), 0)
            X.append([min(amount / cover, 1.0), max((inc - start).days, 0), prior, dsl,
                      0 if str(row["insurer_verified"]).strip() in ("1", "1.0", "true", "True", "yes", "Yes") else 1,
                      TYPE_CODE[ptype], 1 if str(row["duplicate"]).strip() in ("1", "1.0", "true", "True", "yes", "Yes") else 0])
            y.append(label)
        except (ValueError, KeyError, TypeError) as e:
            if len(errors) < 20:
                errors.append(f"Row {i}: {e}")
    return np.array(X, dtype=float), np.array(y, dtype=int), errors
