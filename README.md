# ClaimGuard: Intelligent Insurance Claim Analysis and Fraud Risk Prediction

React 18 + Vite · Python FastAPI · MySQL · scikit-learn · RapidOCR

## Quick start on Windows
1. Install Git, Python 3.12/3.13, Node.js 20+, MySQL 8. 2. `git clone https://github.com/Sbt23s/sithara.git`. 3. Double-click `setup.bat` (once), then `start.bat`; `stop.bat` stops it. Share with a client who has only a browser: `share.bat` (Tailscale, see manual Chapter 18); `backup.bat` saves database + uploads.

## 1. First-time setup (full step-by-step: User Manual chapter 17)
```
git clone https://github.com/Sbt23s/sithara.git ; cd sithara\backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env                           # then edit .env: DB_PASSWORD, JWT_SECRET
# apply the SQL files in this order (schema.sql creates the database)
.\venv\Scripts\python.exe run_sql.py ..\database\schema.sql
.\venv\Scripts\python.exe run_sql.py ..\database\phase5_1.sql
.\venv\Scripts\python.exe run_sql.py ..\database\phase5_3.sql
.\venv\Scripts\python.exe run_sql.py ..\database\phase6_1.sql
.\venv\Scripts\python.exe run_sql.py ..\database\phase6_1b.sql
.\venv\Scripts\python.exe run_sql.py ..\database\phase6_2.sql
.\venv\Scripts\python.exe run_sql.py ..\database\phase7_chatbot.sql
.\venv\Scripts\python.exe run_sql.py ..\database\phase8_insights.sql
.\venv\Scripts\python.exe create_admin.py     # interactive: creates an admin / reviewer
```
`backend/.env` needs: DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME, JWT_SECRET, FRONTEND_ORIGIN=http://localhost:5178.
The first model (v1) is included in `backend/ml/models`; run `python -m ml.train` only if the ML Model page shows no model.

## 2. Run
```
cd backend;  .\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000   # API + Swagger at /docs
cd frontend; npm install; npm run dev                                                  # http://localhost:5178
cd frontend; npm run build                                                             # production build in dist/
```

## 3. Features
Registration · login · email verification · forgot/reset password · profile · family members · 4 policy types with
edit · remaining coverage · premium payment tracking with due/overdue reminders · policy expiry reminders (in-app + email) ·
insurance company verification · claim submission with document upload · live OCR of bills (auto-fills amount/date and
cross-checks the claim) · ML fraud risk score 0-100 with reasons (RandomForest + IsolationForest, LogisticRegression comparison) ·
reviewer/admin claim review with human final decision · PDF reports (family, claims, claim review, system overview) ·
admin: families, all policies, companies, users and roles, audit log, **System Settings** (ML thresholds, OCR, upload limits,
reminders, SMTP email) that apply instantly · ML Model page (versions, CSV / reviewer-decision training, activate and rollback, simulator, monitor, optional auto-train candidates).

## 4. Email
Open Admin > System Settings > Email, enter SMTP host/port/user/password, save, then "Send test email".
With no SMTP host, emails are only recorded in the outbox (Admin > System Settings > View email outbox), which is
enough to demo password reset and verification links.

## 5. Tests (in `tests/`)
* `api-t62..t67.py`: API tests (auth, payments, settings, reminders, OCR, reports). They need a **test** database:
  set `DB_NAME=insurance_ai_test`, start the API on port 8769, seed users, then run with the backend venv python.
* `e2e-stage1..3-*.js`: Playwright browser suites (customer, claims, staff).
Never run tests against your real database.

## 6. Login page branding
Admin > System Settings > Branding: change the headline and description, upload a new login image
(PNG/JPG/WEBP up to 8 MB, 3840 x 2160 recommended) or restore the default. Changes show on Login/Register instantly.

## 7. Forgot an admin / reviewer password?
`cd backend; .\venv\Scripts\python.exe reset_password.py` and type a new password yourself.


## Machine learning (production notes)
- Run `python -m ml.train` once to create the first model (v1, trained on synthetic demo data because real fraud data is confidential). Models live in `backend/ml/models/`; `active.txt` names the live one.
- Admin > **ML Model**: train from a CSV of the insurer's historical claims (template download included) or from reviewers' decisions, compare accuracy, **Activate** or roll back live (no restart), try the simulator, watch the monitor.
- Reviewers choose *fraud / other reason* when rejecting; approvals are learned as genuine. Apply `database/phase6_2.sql` before use.
- A public 1000-claim dataset (`backend/ml/datasets/public_vehicle_claims.csv`) gave AUC 0.58 only (few matching factors), so it is not activated. Real accuracy needs the client's own data.
