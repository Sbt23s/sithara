"""TEST data only: add N labelled historical claims (synthetic patterns) so reviewer-decision training can be demonstrated."""
import json, sys, requests
from app.db import execute, query
from ml.train import make_synthetic
from ml.predict import FEATURES
n = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
pid = query("SELECT id FROM insurance_policies LIMIT 1", one=True)["id"]
X, y = make_synthetic(11, n)
for xi, yi in zip(X, y):
    c = execute("INSERT INTO policy_claims (policy_id,claim_amount,reason,incident_date,status,fraud_label) VALUES (%s,10,'history','2026-01-01',%s,%s)", (pid, 'Rejected' if yi else 'Approved', int(yi)))
    execute("INSERT INTO fraud_predictions (claim_id,risk_score,risk_level,anomaly_flag,reasons,features,model_version) VALUES (%s,%s,%s,0,'[]',%s,'v1')",
            (c, 80 if yi else 10, 'High' if yi else 'Low', json.dumps(dict(zip(FEATURES, map(float, xi))))))
print("added", n)
