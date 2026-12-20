# Fresh TEST database + users + backend on :8769 using a COPY of the model folder. Run from anywhere.
cd /d/Downloads-old/sithara/insurance-ai/backend
PY=./venv/Scripts/python.exe; T=../tests/tools; TMPM=/c/Users/DELL/AppData/Local/Temp/ml_test_models
PID=$(powershell -c "(Get-NetTCPConnection -LocalPort 8769 -State Listen -ErrorAction SilentlyContinue).OwningProcess"); [ -n "$PID" ] && powershell -c "Stop-Process -Id $PID -Force"
export DB_NAME=insurance_ai_test FRONTEND_ORIGIN=http://localhost:5180 PYTHONPATH=.
$PY $T/mkdb.py insurance_ai_test make >/dev/null; for f in schema phase5_1 phase5_3 phase6_1 phase6_2 phase7_chatbot phase8_insights; do $PY run_sql.py ../database/$f.sql >/dev/null; done; $PY $T/seedusers.py
rm -rf $TMPM && mkdir -p $TMPM && cp ml/models/v1_synthetic.joblib $TMPM/ && printf 'v1_synthetic.joblib' > $TMPM/active.txt
export ML_MODELS_DIR="$(cygpath -w $TMPM)"
nohup $PY -m uvicorn app.main:app --port 8769 > ../tests/tools/server.log 2>&1 &
sleep 6; curl -s localhost:8769/health
