# Runs the API suites that share one fresh test DB, in order. Output: only FAIL lines + totals.
cd /d/Downloads-old/sithara/insurance-ai/backend
bash ../tests/tools/fresh.sh > /dev/null
export DB_NAME=insurance_ai_test PYTHONPATH=.
for t in 62 63 64 65 67; do echo "=== api-t$t"; ./venv/Scripts/python.exe ../tests/api-t$t.py 2>&1 | grep -E "^FAIL|Traceback|Error|passed" | head -12; done
