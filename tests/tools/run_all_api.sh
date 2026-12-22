# Every API/ML suite, each on its own fresh TEST database. Prints a one-line summary per suite.
cd /d/Downloads-old/sithara/insurance-ai/backend
PY=./venv/Scripts/python.exe; export DB_NAME=insurance_ai_test PYTHONPATH=.
export PUBLIC_CSV="$(cygpath -w ml/datasets/public_vehicle_claims.csv)"
echo "ml_unit:  $($PY ../tests/ml_unit.py 2>&1 | grep -E '^FAIL' | tail -1)"
bash ../tests/tools/fresh.sh >/dev/null
for t in 62 63 64 65 67; do echo "api-t$t: $($PY ../tests/api-t$t.py 2>&1 | grep -E '^FAIL|Traceback' | tail -3 | tr '\n' ' ')"; done
for t in 68 69 70 71 72 73; do bash ../tests/tools/fresh.sh >/dev/null; echo "api-t$t: $($PY ../tests/api-t$t.py 2>&1 | grep -E '^FAIL|Traceback' | tail -3 | tr '\n' ' ')"; done
