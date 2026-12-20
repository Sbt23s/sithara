"""Convert the public 'insurance_claims.csv' (1000 vehicle claims, fraud_reported Y/N) to ClaimGuard CSV format.
Mapping: claim_amount=total_claim_amount; coverage_amount=2nd number of policy_csl x1000; policy_start=policy_bind_date.
Features the public data lacks (prior claims, insurer verification, duplicates) are set to neutral values."""
import csv, io, sys
from ml.data import TEMPLATE_HEADER

def convert(src_text):
    out = io.StringIO(); w = csv.writer(out); w.writerow(TEMPLATE_HEADER)
    for r in csv.DictReader(io.StringIO(src_text)):
        cover = float(r["policy_csl"].split("/")[1]) * 1000
        w.writerow([r["total_claim_amount"], cover, r["policy_bind_date"], r["incident_date"], 0, "", 1, "Vehicle", 0, 1 if r["fraud_reported"] == "Y" else 0])
    return out.getvalue()

if __name__ == "__main__":
    open(sys.argv[2], "w", encoding="utf-8", newline="").write(convert(open(sys.argv[1], encoding="utf-8").read()))
