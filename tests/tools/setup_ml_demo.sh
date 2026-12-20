# Fresh TEST DB with demo claims, 1500 labelled history claims and ML versions v2 (feedback) + v3 (CSV).
cd /d/Downloads-old/sithara/insurance-ai/backend
bash ../tests/tools/fresh.sh >/dev/null
export DB_NAME=insurance_ai_test PYTHONPATH=.
./venv/Scripts/python.exe ../tests/tools/seed_demo.py | tail -1
./venv/Scripts/python.exe ../tests/tools/bulk_history.py 1500
./venv/Scripts/python.exe - <<'PY'
import requests
B="http://127.0.0.1:8769"
A={"Authorization":"Bearer "+requests.post(B+"/auth/login",json={"email":"admin@t.com","password":"Strong#Pass123"}).json()["token"]}
print(requests.post(B+"/admin/ml/train",headers=A,json={"source":"feedback"}).json()["version"])
print(requests.post(B+"/admin/ml/train-csv",headers=A,files={"file":("p.csv",open("ml/datasets/public_vehicle_claims.csv","rb"),"text/csv")}).json()["version"])
PY
