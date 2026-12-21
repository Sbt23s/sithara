"""Builds docs/ClaimGuard_User_Manual.pdf (step-by-step user manual with screenshots).
Run:  python docs/build_manual.py   (needs reportlab + pillow)"""
import json, os
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle)

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "manual_img")
OUT = os.path.join(HERE, "ClaimGuard_User_Manual.pdf")
ML = json.load(open(os.environ.get("ML_ROWS", os.path.join(HERE, "ml_rows.json")), encoding="utf-8"))

NAVY = colors.HexColor("#1e3a8a"); GREY = colors.HexColor("#64748b"); SOFT = colors.HexColor("#eef2ff")
ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], textColor=NAVY, fontSize=19, spaceBefore=4, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=NAVY, fontSize=13.5, spaceBefore=12, spaceAfter=5)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], textColor=colors.HexColor("#0f172a"), fontSize=11, spaceBefore=8, spaceAfter=3)
B = ParagraphStyle("B", parent=ss["BodyText"], fontSize=10, leading=14.5, spaceAfter=5)
STEP = ParagraphStyle("STEP", parent=B, leftIndent=18, bulletIndent=2, spaceAfter=3)
CAP = ParagraphStyle("CAP", parent=B, fontSize=8.5, textColor=GREY, alignment=1, spaceAfter=10)
C = ParagraphStyle("C", parent=B, fontSize=8.8, leading=11.8, spaceAfter=0)
CH = ParagraphStyle("CH", parent=C, textColor=colors.white, fontName="Helvetica-Bold")
TIP = ParagraphStyle("TIP", parent=B, backColor=colors.HexColor("#ecfdf5"), borderColor=colors.HexColor("#6ee7b7"), borderWidth=0.6, borderPadding=6, spaceBefore=4, spaceAfter=8)
CODE = ParagraphStyle("CODE", parent=B, fontName="Courier", fontSize=8.3, leading=10.6, backColor=colors.HexColor("#f1f5f9"), borderColor=colors.HexColor("#cbd5e1"), borderWidth=0.5, borderPadding=5, leftIndent=8, spaceBefore=3, spaceAfter=9)
WARN = ParagraphStyle("WARN", parent=TIP, backColor=colors.HexColor("#fffbeb"), borderColor=colors.HexColor("#fcd34d"))

S = []
def h1(t): S.append(Paragraph(t, H1))
def h2(t): S.append(Paragraph(t, H2))
def h3(t): S.append(Paragraph(t, H3))
def p(t): S.append(Paragraph(t, B))
def tip(t): S.append(Paragraph("<b>Tip:</b> " + t, TIP))
def warn(t): S.append(Paragraph("<b>Important:</b> " + t, WARN))
def steps(items):
    for i, t in enumerate(items, 1):
        S.append(Paragraph(f"<b>{i}.</b>&nbsp; {t}", STEP))
    S.append(Spacer(1, 4))
def bl(items):
    for t in items:
        S.append(Paragraph(t, STEP, bulletText="•"))
    S.append(Spacer(1, 3))
def shot(name, caption, max_h=118):
    path = os.path.join(IMG, name + ".jpg")
    if not os.path.exists(path):
        return
    w, h = PILImage.open(path).size
    width = 170 * mm; height = width * h / w
    if height > max_h * mm:
        height = max_h * mm; width = height * w / h
    img = Image(path, width=width, height=height)
    t = Table([[img]], colWidths=[170 * mm])
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    S.append(KeepTogether([t, Paragraph(caption, CAP)]))
def table(rows, widths, head=True):
    data = [[Paragraph(str(c), CH if (head and r == 0) else C) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if head: st.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
    for i in range(2 if head else 1, len(rows), 2): st.append(("BACKGROUND", (0, i), (-1, i), SOFT))
    t.setStyle(TableStyle(st)); S.append(t); S.append(Spacer(1, 7))
def pb(): S.append(PageBreak())

# =============================================================== cover
S.append(Spacer(1, 70))
S.append(Paragraph("ClaimGuard", ParagraphStyle("t", parent=H1, fontSize=38)))
S.append(Paragraph("User Manual", ParagraphStyle("t2", parent=H1, fontSize=24, textColor=GREY)))
S.append(Spacer(1, 10))
S.append(Paragraph("Intelligent Family Insurance Management, Claim Analysis and Fraud Risk Prediction System", B))
S.append(Spacer(1, 18))
table([["For", "Customers · Claim reviewers · Administrators · Project evaluators"],
       ["Version", "1.5 · 22 December 2026"],
       ["Technology", "React · Python FastAPI · MySQL · scikit-learn (machine learning) · RapidOCR"],
       ["Address", "Web application: http://localhost:5178 (API: http://localhost:8000)"]], [30, 140], head=False)
S.append(Spacer(1, 16))
S.append(Paragraph("<b>How to use this manual.</b> Read Chapter 1, then jump to the chapter for your role: Customer (3), Reviewer (4) or Administrator (5). "
                   "Every task is written as numbered steps with a screenshot. Chapter 6 explains the AI in plain language and shows the test results. "
                   "Chapter 7 is a ready checklist to test the whole system.", B))
pb()
h1("Contents")
table([["Chapter", "What you will find"],
       ["1. Getting started", "What the system does, roles, starting the application, demo accounts"],
       ["2. For everyone", "Create account, sign in, forgot password, verify email, notifications, profile"],
       ["3. Customer guide", "Dashboard, family, policies, premium payments, claims with bill reading, reports"],
       ["4. Reviewer guide", "Reviewing claims with the AI score, decisions, reports"],
       ["5. Administrator guide", "Families, policies, companies, users and roles, System Settings, ML model, branding, audit log"],
       ["6. How the AI works + test results", "Plain-language explanation, step-by-step walk-through with screenshots (6.6), and proof that detection works"],
       ["7. Full test checklist", "Step-by-step acceptance test for all roles"],
       ["8. Troubleshooting and FAQ", "Common problems and answers"],
       ["9. Presenting to a client", "5-minute demo script and answers to likely questions"],
       ["10. Glossary", "Simple meaning of the terms used"],
       ["11. Module-by-module analysis", "Each of the 10 project modules checked against the requirement: what is done, where, and what is not included"],
       ["12. Roles, pages and effects", "What every role can do, what every page does, where each change shows up, and how to test it"],
       ["13. What the application is for and how to test it by hand", "Purpose of every feature, 13 hand-test scenarios with expected results, test data and automated test commands"],
       ["14. New AI features (v1.2)", "Policy document reading (OCR) step by step, duplicate bill detection, claim description check, AI family insights + PDF, F1-score and confusion matrix, 'why this score' explanation, claim forecast, company verification history"],
       ["15. ML Model page: step by step", "Every card of the Admin > ML Model page explained and used step by step: live model, versions, F1 and confusion matrix, training from reviewer decisions and CSV, activate and rollback, simulator, monitor, forecast, auto-learning, what the numbers mean"],
       ["16. Input rules and error messages", "What every input box accepts, why a value is refused, and the exact message shown, for all pages"],
       ["17. Setting up on another computer", "Step-by-step installation on a new laptop: software, download from GitHub, MySQL, backend, frontend, first check, moving old data, daily start and stop, problem solving"],
       ["18. Easy start guide for beginners", "For a client with no computer knowledge: install four programs, double-click setup.bat once, then start.bat every day; first use, stop, data care and a simple problem table"]], [45, 125])
pb()

# =============================================================== 1
h1("1. Getting started")
h2("1.1 What is ClaimGuard?")
p("ClaimGuard helps a family keep <b>all its insurance in one place</b> (Life, Health, Vehicle and Property), remember renewals and premiums, and submit claims online. "
  "When a claim is submitted, a <b>machine-learning model gives it a fraud risk score from 0 to 100</b> and explains why. "
  "A human reviewer always makes the final Approve or Reject decision. The customer never sees the score.")
h2("1.2 Who can do what")
table([["Role", "Can do", "Cannot do"],
       ["Customer", "Manage own family, policies, premium payments and claims; download own reports; change profile and password", "See other customers, fraud scores, or any admin page"],
       ["Reviewer", "See all claims sorted by risk, read AI reasons and bill check, Approve / Reject, download claim and overview reports", "Change settings, users, companies; see customers' family pages"],
       ["Administrator", "Everything a reviewer can do, plus families, all policies, companies, users and roles, System Settings, ML model management, login-page branding, audit log", "Nothing is hidden, but every change is recorded in the audit log"]],
      [28, 82, 60])
h2("1.3 Starting the application (one-time help for the person installing it)")
p("Open two PowerShell windows.")
steps(["<b>Window 1 (backend).</b> Type: <font face='Courier'>cd d:\\Downloads-old\\sithara\\insurance-ai\\backend</font> then "
       "<font face='Courier'>.\\venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000</font>",
       "<b>Window 2 (frontend).</b> Type: <font face='Courier'>cd d:\\Downloads-old\\sithara\\insurance-ai\\frontend</font> then <font face='Courier'>npm run dev</font>",
       "Open <b>http://localhost:5178</b> in Chrome. You should see the sign-in page.",
       "To check the backend, open <b>http://localhost:8000/health</b>. It must show <font face='Courier'>{\"status\":\"ok\"}</font>."])
tip("If the page is blank, press <b>Ctrl + Shift + R</b>. If it is still blank, stop the frontend window with Ctrl+C and run <font face='Courier'>npx vite --force</font>.")
h2("1.4 Demo accounts")
table([["Role", "Email", "Password"],
       ["Customer", "ravi@test.com", "Test@1234"],
       ["Reviewer", "reviewer@claimguard.com", "review12345"],
       ["Administrator", "admin@claimguard.com", "admin12345"]], [35, 80, 55])
warn("These are demo passwords shown in the development build only. The reviewer and admin passwords must first be set once with "
     "<font face='Courier'>python reset_password.py</font> (Chapter 8). Before giving the system to a real client, change them to strong passwords.")
pb()

# =============================================================== 2
h1("2. For everyone")
h2("2.1 Sign in")
shot("01_login", "Figure 2.1: The sign-in page. The left side is the product page (the administrator can change its picture and text). The card on the right is the form.", 95)
steps(["Open http://localhost:5178.", "Type your <b>Email</b> and <b>Password</b>, then click <b>Sign in</b>.",
       "Customers go to the Dashboard. Reviewers and administrators go to the Overview.",
       "In the demo build, a box lists the demo accounts. <b>Click a row</b> to fill the email and password automatically."])
h2("2.2 Create a new customer account")
shot("02_register", "Figure 2.2: Registration form.", 95)
steps(["On the sign-in page click <b>Create an account</b>.",
       "Enter full name, email, a 10-digit mobile number and a password (at least 8 characters with letters and numbers). Type the password again to confirm.",
       "Click <b>Create account</b>. You are taken to sign in. A verification email is sent to you."])
tip("Public registration always creates a <b>customer</b>. Reviewer and admin accounts can only be created by an administrator.")
h2("2.3 Verify your email")
bl(["A yellow banner at the top reminds you until your email is verified.", "Open the email, click the link, and the banner disappears. Use <b>Resend email</b> in the banner if the email did not arrive."])
h2("2.4 Forgot your password")
shot("03_forgot", "Figure 2.3: Forgot password.", 85)
steps(["On the sign-in page click <b>Forgot password?</b>.", "Enter your email and click <b>Send reset link</b>. The page always says the same message, so nobody can find out which emails are registered.",
       "Open the email and click the link (it works for a limited time and only once).", "Type the new password twice and click <b>Reset password</b>. Sign in with the new password."])
h2("2.5 Notifications, profile and sign out")
shot("18_notifications", "Figure 2.4: Notifications. The bell at the top right shows the number of unread items.", 95)
bl(["Click the <b>bell</b> or <b>Notifications</b> to see messages: claim submitted, claim decision, policy expiring, premium due or overdue (and, for staff, high-risk claim alerts).",
    "Click a message to mark it read, or use <b>Mark all as read</b>. Use <b>Unread only</b> to filter."])
shot("19_profile", "Figure 2.5: My Profile. Change your name, mobile number or password.", 95)
steps(["Click your name at the top right (or <b>My Profile</b>).", "Change name or mobile and click <b>Save</b>. To change the password enter the current password, then the new one twice.",
       "To leave, click the <b>sign-out icon</b> at the top right."])
pb()

# =============================================================== 3
h1("3. Customer guide")
h2("3.1 Dashboard: your family's insurance at a glance")
shot("10_dashboard", "Figure 3.1: Customer dashboard.", 120)
bl(["<b>Coloured banners</b> warn you about unverified insurance companies and overdue or due-soon premiums.",
    "<b>Four cards</b>: total active cover, Life sum assured, remaining cover (Health, Vehicle, Property) and claim totals.",
    "<b>Coverage used</b> shows how much of your cover has been paid out through approved claims.",
    "<b>Upcoming renewals</b> lists policies ending in the next 60 days.",
    "Click <b>Download report (PDF)</b> to get a printable family insurance report."])
h2("3.2 Family members")
shot("11_family", "Figure 3.2: Family members with their policies and claim history.", 105)
steps(["Click <b>Family Members</b> in the left menu.", "Click <b>+ Add member</b>. Enter name, relation (Spouse, Son, Mother...) and date of birth. Click <b>Add member</b>.",
       "Use <b>Edit</b> to change a member or <b>Delete</b> to remove one (a warning tells you that their policies and claims are deleted too).",
       "The first card, <b>Self</b>, is you. It cannot be deleted. Change your own name in My Profile."])
h2("3.3 Policies")
shot("12_policies", "Figure 3.3: My Policies. Each card shows type, company, period, premium and remaining cover.", 120)
h3("Add a policy")
shot("13b_policy_add", "Figure 3.4: Add insurance policy form.", 100)
steps(["Click <b>My Policies</b>, then <b>+ Add policy</b>.", "Choose the family member and policy type (Life, Health, Vehicle, Property). Extra fields appear: nominee for Life, vehicle number for Vehicle, address for Property.",
       "Choose the insurance company. If it is not verified, an amber warning appears.", "Enter policy number, start and end dates, premium per instalment, how often you pay (Monthly, Quarterly, Half-yearly, Yearly) and the cover amount.",
       "Click <b>Add policy</b>. Red messages under a field tell you what to correct."])
h3("Edit or delete a policy")
shot("13_policy_edit", "Figure 3.5: Editing a policy. The form is pre-filled.", 100)
steps(["On the policy card click <b>Edit</b>, change the details and click <b>Save changes</b>.",
       "You cannot lower the cover below the amount already approved, change the type after claims exist, or move the dates so that existing claims fall outside the policy period.",
       "<b>Delete</b> removes the policy together with its claims and payments (a confirmation is shown).",
       "Use the filters (type, status, member, search) above the cards to find a policy quickly."])
h3("Remaining cover")
p("For Health, Vehicle and Property the bar shows how much of the cover is already paid out by approved claims. <b>Life insurance has no running balance</b> because it pays the sum assured to the nominee.")
pb()
h2("3.4 Premium payments")
shot("14_payments", "Figure 3.6: Premium Payments. Status badges: Overdue (red), Due soon (amber), Up to date (green).", 105)
steps(["Click <b>Premium Payments</b>. Every policy shows the next due date, amount paid so far and instalments paid.",
       "Click <b>Record payment</b> on a policy. The form says which instalment it settles.", "Check the amount, payment date and method (UPI, Card...), optionally add a reference number, and click <b>Save payment</b>.",
       "Click <b>History</b> to see all payments. Use <b>Remove</b> if one was entered by mistake."])
shot("14b_payment_form", "Figure 3.7: Recording a premium payment.", 90)
tip("You get a notification and an email a few days before a premium is due and again if it becomes overdue (the number of days is set by the administrator).")
h2("3.5 Submit a claim")
shot("15_claims", "Figure 3.8: My Claims with status badges.", 100)
steps(["Click <b>My Claims</b> then <b>+ Submit claim</b> (or click <b>Submit claim</b> on a policy card).", "Choose the <b>policy</b>. The remaining cover is shown under it.",
       "Under <b>Supporting document</b> choose your bill or report (PDF, JPG or PNG, up to 5 MB by default). After a few seconds a green box appears with the total found on the bill, the date and the bill number.",
       "Click <b>Use these values</b> to fill the amount and incident date automatically, then check them.", "Write the <b>reason</b> (at least 5 characters) and click <b>Submit claim</b>.",
       "You see a confirmation with the claim number. The claim starts as <b>Pending</b> or <b>Under Review</b>."])
shot("16_claim_form_ocr", "Figure 3.9: Claim form after choosing a bill. The system has read the bill automatically.", 120)
warn("Claim the true amount. The system compares the amount you type with the amount printed on your bill. If your amount is more than 10% higher, the claim is flagged for the reviewer.")
h3("Messages you may see while submitting")
table([["Message", "What to do"],
       ["Claim exceeds available coverage", "Reduce the amount to the remaining cover shown. Claims that are still open also reduce what you can claim."],
       ["Incident date is outside the policy period", "Choose a date between the policy start and end."],
       ["Only PDF, JPG or PNG files are allowed / File is larger than 5 MB", "Choose a supported, smaller file."],
       ["Possible duplicate", "A similar claim was filed recently. Do not submit the same claim twice."]], [70, 100])
h2("3.6 Track a claim")
shot("17_claim_detail", "Figure 3.10: Claim details with the status timeline and reviewer note.", 100)
steps(["Click any row in <b>My Claims</b> to open its details.", "The timeline shows Submitted, Under review and the final decision. After a decision you can read the reviewer's note.",
       "Click <b>Download document</b> to get your uploaded file back. Press Esc to close.", "Use the filters and search above the list to find old claims."])
tip("Customers never see a fraud score. You only see the status: Pending, Under Review, Approved or Rejected.")
h2("3.7 Reports")
bl(["Dashboard: <b>Download report (PDF)</b> = family insurance report (members, policies, renewals, claims).", "My Claims: <b>Download PDF</b> = claims report with totals by status."])
pb()

# =============================================================== 4
h1("4. Reviewer guide")
p("Reviewers check claims. The AI score is only advice; <b>you make the final decision</b>.")
h2("4.1 Overview")
shot("20_reviewer_overview", "Figure 4.1: Reviewer overview with a high-risk alert, totals, status and risk bars.", 120)
bl(["The red banner counts claims with High risk that still need review. Click it to open them.", "Bars show claims by status and by risk level; the chart shows submissions in the last 7 days.",
    "<b>Download report (PDF)</b> creates a system overview report."])
h2("4.2 Review claims")
shot("21_claims_review", "Figure 4.2: Claims Review. The riskiest claims are at the top.", 105)
steps(["Click <b>Claims Review</b>. Claims are sorted by risk score, highest first.", "Filter by status, risk level or policy type, search by customer, email or policy number, and sort by risk, amount or newest.",
       "Click <b>Export this page (CSV)</b> to open the list in Excel.", "Click a row to open the claim."])
h2("4.3 Read a claim")
shot("22_review_detail_high", "Figure 4.3: A High-risk claim (score 71). The reasons explain why it was flagged.", 125)
bl(["<b>Top part</b>: customer, family member, policy, company (and whether it is verified), period, cover, approved so far and remaining cover.",
    "<b>AI fraud risk analysis</b>: score out of 100, level (Low / Medium / High), 'Unusual pattern' if the anomaly model flags it, and the list of reasons.",
    "<b>Download supporting document</b> opens the customer's bill. <b>Download PDF report</b> creates a one-page review report."])
shot("23_review_detail_ocr", "Figure 4.4: Document check. The bill shows Rs. 21,525 but the customer claimed Rs. 80,000, so the claim is marked 'claim is higher'.", 125)
h2("4.4 Decide")
steps(["Read the reasons and the document check, open the bill and, if needed, contact the customer.", "Type a <b>reviewer's note</b>.",
       "When you reject, choose <b>If rejecting, the reason is</b>: <i>Fraud / suspected fraud</i> or <i>Other reason (not fraud)</i>. Approved claims are learned as genuine, a rejection is learned as fraud only if you choose fraud. This is how the AI keeps learning from your decisions.", "Click <b>Approve</b> or <b>Reject</b>. For <b>Pending</b> claims you may first click <b>Move to Under Review</b>.", "The customer gets a notification with your note. The decision, your name and the time are stored."])
shot("43_reject_label", "Figure 4.5: Rejecting needs the fraud / other-reason choice. The message appears if it is left empty.", 110)
table([["Rule", "Why"],
       ["Reject needs a reason of at least 5 characters", "The customer deserves an explanation"],
       ["Reject needs the fraud / other-reason choice", "Gives the AI a correct label to learn from"],
       ["Approving a High-risk claim needs a note of at least 10 characters (the administrator can change this number)", "Shows you checked the risk"],
       ["A decided claim becomes read-only", "Prevents accidental changes"]], [110, 60])
pb()

# =============================================================== 5
h1("5. Administrator guide")
p("The administrator sees everything a reviewer sees, plus the pages below. Every change is written to the Audit Log.")
h2("5.1 Families")
shot("30_families", "Figure 5.1: All customer families.", 95)
steps(["Click <b>Families</b>. Search by name, email or mobile.", "Click a customer to open the family."])
shot("31_family_detail", "Figure 5.2: A family: members, policies and claims.", 125)
bl(["<b>Edit / Delete</b> a family member (the account holder 'Self' is protected).", "<b>Delete</b> a policy (confirmation shown).", "<b>Download family report (PDF)</b> for that customer."])
h2("5.2 All policies")
shot("32_all_policies", "Figure 5.3: Every policy in the system.", 95)
bl(["Filter by type, status (Active / Expired) and company, or search by policy number, customer or member.", "Delete a policy if it was entered wrongly (its claims and payments are removed too)."])
h2("5.3 Insurance companies")
shot("33_companies", "Figure 5.4: Insurance companies and their verification status.", 95)
steps(["Click <b>Companies</b>. The status can be <b>Verified</b>, <b>Verification Required</b> or <b>Unverified</b>.", "Click <b>Verify</b> on a company to change its status. Verified needs a registration number. Unverified needs a reason. A website, if given, must start with http:// or https://.",
       "Click <b>+ Add company</b> to add a new one (duplicate names are refused)."])
tip("Customers see a warning on policies of companies that are not verified, and the AI treats these claims as riskier.")
h2("5.4 Users and roles")
shot("34_users", "Figure 5.5: Users and roles.", 95)
steps(["Click <b>Users &amp; Roles</b>. Filter by role or status, or search by name or email.", "Change a user's role from the drop-down (customer, reviewer, admin). A confirmation appears.",
       "Click <b>Disable</b> to block a user from signing in (reversible with <b>Enable</b>). You cannot change your own row."])
pb()
h2("5.5 System Settings (changes apply immediately)")
p("Click <b>System Settings</b>. Change a value and press <b>Save settings</b>. No restart is needed. Invalid values are refused with a message next to the field. "
  "New claims use the new values at once; old claims keep the score they already have.")
shot("35_settings_ml", "Figure 5.6: System Settings: the Fraud model card links to the ML Model page; below it are the ML and Risk settings.", 125)
table([["Setting", "What it does", "Allowed"],
       ["Low risk up to score", "Scores from 0 to this number are Low (claim starts as Pending)", "5 - 60"],
       ["Medium risk up to score", "Above Low up to this number is Medium; higher is High", "40 - 95 (must be above Low)"],
       ["Anomaly bonus points", "Extra points when the anomaly model sees an unusual pattern", "0 - 40"],
       ["Score scale", "Multiplier from fraud probability to the 0-100 score", "100 - 300"],
       ["OCR mismatch penalty", "Points added when the claimed amount is more than 10% above the bill", "0 - 50"],
       ["Min note length (High-risk approve)", "Characters a reviewer must write to approve a High-risk claim", "5 - 100"],
       ["OCR document reading on/off", "Switch automatic bill reading", "on / off"],
       ["Max upload size, duplicate window", "Largest file (MB) and days used to detect duplicate claims", "1 - 20 MB, 1 - 365 days"],
       ["Expiry reminder days", "e.g. 30,15,7,1 = reminders 30, 15, 7 and 1 day before expiry", "numbers 0 - 365"],
       ["Premium due reminder", "Days before a premium is due", "1 - 60"],
       ["Auto-train candidate (on/off)", "Train a candidate model automatically from reviewer decisions", "on / off"],
       ["New labelled claims needed", "How many new reviewer decisions before a candidate is trained", "10 - 5000"],
       ["Auto-activate if clearly better", "A new auto-trained model goes live only if it beats the live model by 0.02 AUC on the newest decisions it has not seen", "on / off"]], [48, 90, 32])
h3("Fraud model card")
bl(["The card now links to the <b>ML Model</b> page (section 5.6) where training, versions and monitoring are managed."])
h3("Login page branding")
shot("36_settings_branding", "Figure 5.7: Branding. Change the login headline, description and picture.", 110)
steps(["Under <b>Branding</b> edit the headline and description, then <b>Save settings</b>.", "Click <b>Upload new image</b> and choose a PNG, JPG or WEBP (up to 8 MB). It is live immediately. For a sharp result on large screens use 3840 x 2160 (4K); at least 1920 x 1080.",
       "Click <b>Open login page</b> to see the result, or <b>Use default image</b> to go back to the original."])
h3("Email")
shot("37_settings_email", "Figure 5.8: Email settings.", 110)
steps(["Enter the SMTP host, port, username, password, from-address and press <b>Save settings</b> (for Gmail: smtp.gmail.com, port 587, and an app password).", "Type an address and click <b>Send test email</b>.",
       "Click <b>View email outbox</b> to see every email the system sent. If no SMTP host is set, emails are only recorded here (useful for demos: you can open the reset or verify link from the outbox)."])
shot("38_outbox", "Figure 5.9: Email outbox.", 100)
h3("Reminders")
bl(["<b>Run reminders now</b> creates any pending expiry and premium reminders immediately. They also run automatically every hour. Each reminder is sent only once."])
h2("5.6 ML Model page (train, activate, roll back, simulate, monitor)")
p("Click <b>ML Model</b> (administrators only). Every training run is kept as a <b>version</b>. You choose which version is <b>Live</b>. Switching is instant, with no restart, and the next claim is scored by the chosen version.")
shot("40_ml_page", "Figure 5.7: Live model and the list of versions with accuracy figures. Activate any version; activating an older one is a rollback.", 125)
steps(["<b>Model versions</b>: each row shows source (demo data, uploaded CSV or reviewer decisions), claims used, AUC (Random Forest / Logistic Regression), precision / recall and who trained it. Click <b>Activate</b> and confirm to make it live.",
       "<b>Rollback</b>: if a new model behaves badly, activate the previous version. Old claims keep the score and version they were given."])
shot("44_ml_train", "Figure 5.8: Train from reviewer decisions, from a CSV of historical claims, or retrain the demo model.", 125)
steps(["<b>Train from reviewer decisions</b>: every Approve / Reject (with the fraud choice) is a labelled example. The button is enabled when there are at least 300 labelled claims with at least 30 fraud and 30 genuine.",
       "<b>Train from CSV</b>: click <b>Download CSV template</b>, fill it with the insurer's historical claims (columns: claim_amount, coverage_amount, policy_start_date, incident_date, prior_claims, days_since_last, insurer_verified, policy_type, duplicate, is_fraud), choose the file and click <b>Train from CSV</b>. Rows with problems are skipped and reported. Tick <i>Also include reviewer decisions</i> to combine both.",
       "Leave <i>Make the new model live immediately</i> unticked to keep the result as a <b>candidate</b> and compare its AUC, precision and recall first. The page warns when accuracy is low (AUC below 0.65)."])
shot("41_ml_simulator", "Figure 5.9: Simulator. Type a scenario and see the score, level and reasons from the live model. Nothing is saved.", 125)
shot("42_ml_monitor", "Figure 5.10: Live monitor: claims scored, average score, how often flagged claims were really fraud (precision), how much fraud was caught, and the score distribution.", 125)
bl(["<b>Auto-train</b> (System Settings > ML and Risk): when enabled, a candidate is trained after the chosen number of new reviewer decisions and every administrator is notified. By default a candidate is never made live automatically; see 6.7 for the optional safe auto-activation.",
    "<b>Safety</b>: a model is saved completely before it can be activated; if a model file is missing or damaged the system falls back to rule-based scoring and claims still work.",
    "<b>Important</b>: the first model (v1) is trained on computer-generated data. Real accuracy needs the client's own claims (CSV) and the reviewers' decisions. Real fraud data is confidential, so it must come from the client."])
shot("45_settings_autotrain", "Figure 5.11: Auto-train settings.", 95)
h2("5.7 Audit log")
shot("39_audit", "Figure 5.12: Audit log of important actions.", 100)
bl(["Records sign-ins, failed sign-ins, password changes and resets, role and company changes, claim decisions, settings and branding changes, model training and activation, and deletions.", "Use the filter box to search, for example 'settings'."])
h2("5.8 Creating staff accounts and resetting a staff password")
steps(["Open PowerShell in the backend folder.", "New staff: <font face='Courier'>.\\venv\\Scripts\\python.exe create_admin.py</font> and answer the questions.",
       "Forgot a staff password: <font face='Courier'>.\\venv\\Scripts\\python.exe reset_password.py</font>, type the email and the new password twice."])
pb()

# =============================================================== 6
h1("6. How the AI fraud detection works")
h2("6.1 In simple words")
p("Think of an experienced claims officer who has seen thousands of claims. They get suspicious when a claim is very large, filed days after the policy was bought, repeated, duplicated, or made on an unknown insurer. "
  "The model has learned these patterns. For every new claim it calculates a number from 0 to 100. A higher number means more reasons for a human to look closely. <b>The AI never approves or rejects.</b>")
h2("6.2 What the model looks at")
table([["Factor", "Why it matters"],
       ["Claim amount compared with the remaining cover", "Claiming almost everything is suspicious"],
       ["Policy age at the incident", "Claims within the first 60 days are a classic warning sign"],
       ["Number of earlier claims on the policy", "Repeated claims raise risk"],
       ["Days since the last claim", "Back-to-back claims raise risk"],
       ["Insurance company not verified", "Unknown insurer, higher risk"],
       ["Type of policy", "Different base risk for Life, Health, Vehicle, Property"],
       ["Duplicate claim (same policy and amount recently)", "Likely double claiming"],
       ["Bill check (OCR)", "Claimed amount more than 10% above the bill adds penalty points"]], [85, 85])
h2("6.3 Three algorithms")
bl(["<b>Random Forest</b> (main): many decision trees vote; trained so that a bigger risk factor can never lower the score.", "<b>Isolation Forest</b> (anomaly): spots claims that look unlike normal ones and adds bonus points.",
    "<b>Logistic Regression</b> (comparison): a simple baseline. Random Forest scored better (AUC 0.853 vs 0.813), so it is used.",
    "<b>Safety net</b>: if the model file is missing the system automatically uses a simple rule-based score, so claims never fail."])
table([["Score", "Level", "What happens", "What the reviewer does"],
       ["0 - 30", "Low", "Claim starts as Pending", "Normal check"],
       ["31 - 70", "Medium", "Claim starts as Under Review", "Check documents carefully"],
       ["71 - 100", "High", "Under Review and every reviewer/admin gets an alert", "Detailed check; a written note is needed to approve"]], [25, 22, 65, 58])
p("<i>The limits 30 and 70 are the defaults; the administrator can change them in System Settings.</i>")
h2("6.4 Test results: does detection work?")
p("<b>Test A: ten what-if claims</b> sent to the real trained model. Only the listed factor was changed from a normal claim.")
rows = [["Scenario", "Score", "Level", "Unusual?"]]
for name, score, level, anomaly, reasons in ML["rows"]:
    rows.append([name[name.index(" ") + 1:], score, level, "Yes" if anomaly else "No"])
table(rows, [102, 18, 25, 25])
p("<b>Reading the result:</b> a normal claim scores 10 (Low). Each risk factor raises the score; the more factors combine, the higher the score; the worst combination scores 100 (High). Every flagged claim shows its reasons.")
p("<b>Test B: demo claims entered through the real application</b> (document uploaded, reviewer decisions made):")
table([["Claim", "What was tested", "Score / level", "Result"],
       ["Health Rs. 21,000 with a bill of Rs. 21,525", "Honest claim", "13 Low", "Pending, no reasons, approved by reviewer"],
       ["Mother's Health Rs. 80,000 with a bill of Rs. 21,525", "Inflated claim vs bill + unverified insurer", "46 Medium", "Under Review; reasons name the bill mismatch"],
       ["Property Rs. 19,00,000 on a 12-day-old policy, unverified insurer", "Large + new + unverified", "76 High", "Under Review; reviewers got a High-risk alert"],
       ["Vehicle Rs. 45,000", "First claim", "13 Low", "Pending"],
       ["Vehicle Rs. 45,000 again 2 days later", "Duplicate + back-to-back", "78 High", "Flagged as duplicate; reviewer rejected it as fraud"]], [58, 45, 25, 42])
p("<b>Test C: 22 automated checks on the AI and bill-checking code, all passed:</b>")
bl(["Normal claim is Low; duplicate raises the score by more than 20 points; large + new + unverified is High; the worst case is at least 71.",
    "Score never falls when claim ratio or prior claims rise, and never rises when policy age or days since last claim rise (checked on a range of values).",
    "800 random claims: score always between 0 and 100 and the level always matches the limits.",
    "Garbage or empty input does not crash the system.", "Changing the limits in System Settings changes the level without changing the score; changing the score scale changes the score.",
    "Rule-based fallback works when the model file is missing.", "Bill check: honest claim passes, inflated claim flagged, 10% tolerance respected, unreadable document noted without penalty.",
    "Training report (shown on the ML Model page): Random Forest AUC 0.853 is better than Logistic Regression 0.813."])
p("<b>Test D: ML management, 42 API checks and a 19-step browser walkthrough, all passed</b> (on a separate test database):")
bl(["Features and model version are stored with every claim; reviewer decisions store the label (approve = genuine, reject = fraud or other reason, under review = none); a reject without the choice is refused.",
    "Only administrators can use ML endpoints (customer, reviewer and anonymous are refused).",
    "Training from reviewer decisions is refused when there is too little data; with enough data it creates a candidate and the live model does not change.",
    "Activating a version changes scoring immediately without a restart; new claims are stamped with that version; rolling back works; unknown versions are refused.",
    "CSV training: template download, a real public-format insurance dataset of 1000 claims, missing columns refused, too few rows refused, bad rows skipped and reported, non-text files refused.",
    "The server stays responsive while a 5,000-claim model trains (health check answered in under 0.1 s), and a claim submitted after activation is scored by the new version without a restart.", "Simulator validates input, uses the live model and saves nothing; monitor returns the distribution, precision and recall; auto-train makes a candidate (never activates it), notifies administrators and does not retrain repeatedly; actions are in the audit log.",
    "Browser: ML page, versions, activate and rollback, training from the page, simulator, monitor chart, settings link, reviewer cannot see or open the ML page, reject needs the fraud choice."])
p("<b>Test E: a public insurance-fraud dataset.</b> A public dataset of 1000 vehicle claims (247 fraud) was converted and used to train a version. It reached an AUC of only 0.58 (0.5 is guessing), because that dataset has only 3 of ClaimGuard's 7 factors and its fraud depends on details ClaimGuard does not collect. The page shows this honestly and the version was <b>not</b> activated. This is why the model should be trained on the client's own claims.")
h2("6.5 Making the AI work on real data")
steps(["Collect the insurer's historical claims with the 10 template columns and a fraud / genuine label (is_fraud).", "ML Model > Train from CSV (leave 'live immediately' off). Compare AUC, precision and recall with the live version.",
       "Test the candidate in the Simulator with known cases. If it is better, <b>Activate</b> it; if not, keep the current one.", "Let reviewers keep choosing the fraud / other reason on every reject. Turn on Auto-train. Every few months retrain from the decisions and compare in the Monitor."])
h2("6.6 Step by step: the AI working in real time (with screenshots)")
p("This walk-through follows <b>one claim</b> from the customer to the reviewer to the administrator, and shows how the model learns and how a new model goes live without a restart. "
  "The screenshots were taken on a test system that also holds about 1,500 earlier sample claims, so some lists show many small 'Rs. 10' history rows. They are only there so that training has enough examples.")
h3("Part A. The customer submits a claim")
bl(["Sign in as the customer and click <b>My Claims</b>, then <b>+ Submit claim</b>."])
shot("w01_customer_claims", "Step 1: My Claims. Click '+ Submit claim'.", 100)
bl(["Choose the <b>policy</b>, type the <b>amount</b> (here Rs. 4,00,000), the <b>incident date</b> and the <b>reason</b>. Optionally attach the bill. Click <b>Submit claim</b>."])
shot("w02_customer_form", "Step 2: The claim form. The remaining coverage is shown under the policy.", 110)
shot("w03_customer_status", "Step 3: The customer sees only the status. The fraud score is never shown to customers. Behind the scenes the AI has already scored the claim and saved the 7 factors and the model version.", 100)
h3("Part B. The reviewer decides and teaches the AI")
bl(["Sign in as the reviewer, open <b>Claims Review</b>. Use the <b>Status</b> filter if the list is long. Riskiest claims are on top."])
shot("w04_reviewer_list", "Step 4: The claim is in the list with its risk level.", 100)
bl(["Click the claim. Read the reasons. The line <b>Scored by ML model v1</b> tells which model version produced the score."])
shot("w05_reviewer_detail", "Step 5: The claim with its risk score and reasons.", 125)
bl(["Type the reviewer's note and click <b>Reject</b> without choosing the fraud option. The system refuses and shows a message."])
shot("w06_reviewer_needs_label", "Step 6: The reject is refused until the reason type is chosen.", 110)
bl(["Choose <b>Fraud / suspected fraud</b> (or <b>Other reason</b>) and click <b>Reject</b> again."])
shot("w07_reviewer_choose_fraud", "Step 7: The fraud choice is selected.", 110)
shot("w08_reviewer_rejected", "Step 8: The claim is now Rejected and its label (fraud) is saved for the AI to learn from. The customer is notified.", 100)
h3("Part C. The administrator trains and activates a new model")
bl(["Sign in as the administrator and open <b>ML Model</b>. Scroll to <b>Train a new model</b>. The number of labelled claims has increased by one."])
shot("w09_admin_ml_data", "Step 9: Labelled claims available for training (at least 300, with 30 fraud and 30 genuine, are needed).", 125)
bl(["Click <b>Train from reviewer decisions</b>. After a few seconds a green box shows the result: claims used, AUC, precision, recall."])
shot("w10_admin_trained", "Step 10: The new model (v2) is trained. It is only a <b>candidate</b>: the live model is still v1.", 125)
shot("w11_admin_versions_candidate", "Step 11: Compare the versions. Check AUC, precision and recall before activating.", 110)
bl(["Click <b>Activate</b> on the new version and confirm. The <b>Live</b> badge moves at once."])
shot("w12_admin_activated", "Step 12: v2 is Live. No restart was needed.", 110)
bl(["Open the <b>Simulator</b>, type a scenario and click <b>Calculate risk</b>. The result names the model that scored it."])
shot("w13_admin_simulator", "Step 13: The simulator uses the live model (v2). Nothing is saved.", 125)
h3("Part D. Proof that the new model is used immediately")
bl(["As the customer submit another claim, then as the reviewer open it. It says <b>Scored by ML model v2</b>."])
shot("w14_new_version_on_claim", "Step 14: A claim submitted after the activation is scored by v2. Older claims keep the version they were scored with.", 125)
h3("Part E. Training from the insurer's CSV file, mistakes, and roll back")
bl(["On the ML Model page choose a CSV file that does not have the required columns and click <b>Train from CSV</b>. The system explains what is wrong."])
shot("w15_admin_csv_error", "Step 15: A wrong file is refused with a clear message. Use <b>Download CSV template</b> to get the right columns.", 110)
bl(["Choose the correct CSV file. Untick <i>Also include reviewer decisions</i> if you want to use only the file. Click <b>Train from CSV</b>."])
shot("w16_admin_csv_chosen", "Step 16: A correct CSV file is chosen.", 110)
shot("w17_admin_csv_result", "Step 17: The result. Here a public dataset of 1000 vehicle claims gave a low AUC, so the page warns. This version stays a candidate.", 110)
bl(["If a model behaves badly, click <b>Activate</b> on an older version. This is the <b>rollback</b>."])
shot("w18_admin_rollback", "Step 18: v1 is Live again after the rollback.", 110)
shot("w19_admin_monitor", "Step 19: The monitor: claims scored, average score, precision and caught-fraud rates, and the score distribution.", 110)
h3("ML problems and what to do")
table([["What you see", "Meaning and solution"],
       ["'Train from reviewer decisions' is greyed out", "Fewer than 300 labelled claims, or fewer than 30 fraud or 30 genuine. Keep reviewing claims (choose the fraud option on every reject) or train from a CSV."],
       ["CSV refused: 'Missing columns'", "Download the CSV template and use exactly those column names."],
       ["CSV: some rows skipped", "The message lists the first problems (for example a wrong date or policy type). Fix them in the file and upload again."],
       ["'Need at least 300 labelled claims'", "The file or the data is too small for a reliable model."],
       ["Page warns 'Accuracy is low'", "The data does not contain enough signal. Do not activate it; compare with the live version first."],
       ["Reject is refused", "Choose 'Fraud / suspected fraud' or 'Other reason' in the decision box."],
       ["Claims are scored 'Rule-based'", "No model file could be loaded. Run <font face='Courier'>python -m ml.train</font> in the backend folder, or activate a version on the ML Model page."],
       ["ML Model page not visible", "Only administrators can see it."],
       ["Old claims did not change after activating a model", "Correct: old claims keep the score they were given. Only new claims use the new model."]], [58, 112])
h2("6.7 Safe automatic learning (champion / challenger)")
p("To let the AI improve in real time <b>without risk</b>, the administrator can switch on <b>Auto-train</b> and <b>Auto-activate if clearly better</b> in System Settings > ML and Risk. After every chosen number of new reviewer decisions the system does the following by itself:")
bl(["Trains a <b>challenger</b> model on the older 80% of the reviewers' decisions.", "Tests the challenger <b>and the live model (the champion)</b> on the newest 20% of decisions, which the challenger has not seen.",
    "If the challenger is better by at least <b>0.02 AUC</b>, a final model is trained on all decisions and goes live at once. Every administrator gets a notification and the Audit Log records it.",
    "If not, the new model is only saved as a <b>candidate</b>. The notification and the version note say why (for example 'AUC 0.61 vs live 0.64').",
    "If there is not enough data to compare fairly, nothing changes. With the switch off, nothing ever goes live automatically. An administrator can <b>roll back</b> at any time on the ML Model page."])
p("<b>Test F: 11 automated checks, all passed.</b> New decisions that look like what the live model already knows did not replace it. When the reviewers' reality was different (policy type mattered a lot), the better model went live by itself, the next claim used it, the note and notifications and audit entry were created, and rollback worked. With auto-activate switched off the live model never changed.")
warn("The model is trained on <b>synthetic (computer-generated) data</b> because real insurance fraud data is confidential. The method, screens and workflow are real. For a real client, retrain on their historical claims (System Settings, Retrain) and review the accuracy figures before relying on the score.")
pb()

# =============================================================== 7
h1("7. Full test checklist (acceptance test)")
p("Tick each line. 'Expected' tells you what you should see. Use the demo accounts of section 1.4.")
h2("7.1 Everyone")
table([["#", "Do this", "Expected"],
       ["1", "Open the sign-in page", "Picture and text on the left, form on the right"],
       ["2", "Sign in with a wrong password", "Red message, you stay on the page"],
       ["3", "Click Forgot password?, enter ravi@test.com", "Same friendly message for any email"],
       ["4", "Admin > System Settings > View email outbox, open the reset link, set a new password", "Sign-in with the new password works; old one fails"],
       ["5", "Register a new customer", "Account created; verify banner appears; verifying removes it"]], [8, 100, 62])
h2("7.2 Customer")
table([["#", "Do this", "Expected"],
       ["6", "Family > Add member, then Edit, then Delete", "Card appears, changes, disappears (Self cannot be deleted)"],
       ["7", "Policies > add a Quarterly Health policy that started 7 months ago", "Card with remaining cover bar"],
       ["8", "Edit it: change the premium", "New premium shown"],
       ["9", "Premium Payments: look at that policy", "Red Overdue badge; Record payment turns it to Up to date"],
       ["10", "Claims > Submit: choose a bill, click Use these values", "Amount and date filled from the bill"],
       ["11", "Change the amount to 4 times the bill and submit", "Accepted, status Under Review; customer sees no score"],
       ["12", "Try a .txt file or a file over the limit", "Refused with a clear message"],
       ["13", "Dashboard / Claims: download PDF", "PDF downloads and opens"]], [8, 100, 62])
h2("7.3 Reviewer")
table([["#", "Do this", "Expected"],
       ["14", "Sign in as reviewer", "Overview with high-risk alert; Notifications has 'High-risk claim'"],
       ["15", "Claims Review", "Highest risk at the top; filters, search, sort and CSV export work"],
       ["16", "Open the inflated claim", "Score, reasons, Document check says 'claim is higher'"],
       ["17", "Click Reject with an empty note", "Refused: a reason is required"],
       ["18", "Approve a High-risk claim with a 3-letter note, then with a proper note", "First refused, second accepted"],
       ["19", "Sign in as the customer", "Status and reviewer note visible; notification received"],
       ["20", "Reviewer tries /admin/settings in the address bar", "Access denied page"]], [8, 100, 62])
h2("7.4 Administrator and real-time configuration")
table([["#", "Do this", "Expected"],
       ["21", "System Settings: set Low = 5 and Medium = 40, Save", "'Settings saved'"],
       ["22", "As customer, submit a small normal claim", "Now Under Review (was Pending). Restore 30 / 70 afterwards"],
       ["23", "Turn OCR off, Save; customer picks a bill", "No 'Document read' box. Turn it on again"],
       ["24", "Set max upload to 1 MB; upload a bigger file", "Refused. Set 5 MB again"],
       ["25", "Add a policy ending in 5 days, click Run reminders now", "Customer gets 'expires in 5 days'; a second run creates no duplicate"],
       ["26", "Branding: upload a new picture and change the headline", "Sign-in page shows them at once; 'Use default image' restores"],
       ["27", "ML Model > Retrain demo model", "Success message with AUC about 0.85; a new version appears as a candidate"],
       ["27a", "Activate that version, then the previous one", "Live badge moves; Simulator shows the new version name; rollback works"],
       ["27b", "ML Model > Download CSV template, upload it unchanged", "Refused: too few rows"],
       ["27c", "Simulator: a large claim on a 5-day-old policy with an unverified insurer", "High risk with reasons listed"],
       ["27d", "As reviewer reject a claim without choosing fraud / other", "Refused with a message. Choose one and it is accepted"],
       ["27e", "As reviewer or customer open /admin/ml", "Not allowed"],
       ["28", "Families > open a customer > Download family report", "PDF downloads"],
       ["29", "Users & Roles: disable a user, then try to sign in as that user", "Sign-in refused; Enable restores it"],
       ["30", "Audit Log", "All of the above are listed"]], [8, 100, 62])
h2("7.5 Automated test results (summary)")
p("All suites were run on a separate test database with a freshly built system on 20 December 2026. Total: <b>353 API / unit checks and 288 browser checks, all passing</b>, plus a 15-check ML page test and the 19-step ML walkthrough.")
table([["Test suite", "Result"],
       ["Browser: customer (sign-in, family, policies, dashboard)", "34 / 34"],
       ["Browser: customer claims, uploads, notifications, profile", "42 / 42"],
       ["Browser: reviewer and administrator (review, companies, users, audit)", "63 / 63"],
       ["Browser: every page for every role (public, customer, reviewer, admin): loads, no JavaScript errors, full-screen width, access blocked correctly, settings live, PDF, sign out", "117 / 117"],
       ["Browser: ML Model page and reviewer fraud choice", "15 / 15"],
       ["Browser: v1.2 features (scanned policy read and confirm, duplicate bill, AI Insights + PDF, F1 and matrix, company history)", "17 / 17"],
       ["API: input validation (every box on every form: bad values refused with a clear message, good values accepted and cleaned)", "74 / 74"],
       ["API: v1.2 features (document reading, duplicate invoice and file, description check, insights, F1 and matrix, explanation, forecast, company history)", "73 / 73"],
       ["Browser: 19-step ML walkthrough (customer, reviewer, admin, new model used at once, CSV, rollback)", "All steps passed"],
       ["API: authentication, verification, password reset, rate limit", "18 / 18"],
       ["API: payments, policy edit, settings and permissions", "27 / 27"],
       ["API: reminders and notifications", "11 / 11"],
       ["API: bill reading (OCR) and claims", "18 / 18"],
       ["API: reports, admin families and policies", "19 / 19"],
       ["API: ML management (training, activation, rollback, CSV, simulator, monitor, auto-train)", "42 / 42"],
       ["API: automatic safe learning (champion / challenger)", "11 / 11"],
       ["AI scoring and bill-check unit tests", "22 / 22"],
       ["Production build", "Succeeds"]], [118, 52])
pb()

# =============================================================== 8
h1("8. Troubleshooting and FAQ")
table([["Problem", "Solution"],
       ["Blank white page", "Press Ctrl + Shift + R. If still blank: stop the frontend (Ctrl+C) and run <font face='Courier'>npx vite --force</font>. Press F12 > Console and note any red message."],
       ["'Cannot reach the server'", "The backend is not running. Start Window 1 of section 1.3 and check http://localhost:8000/health."],
       ["I forgot the admin or reviewer password", "In the backend folder run <font face='Courier'>.\\venv\\Scripts\\python.exe reset_password.py</font> and type the email and a new password (10+ characters, letters and numbers) twice."],
       ["Reset email does not arrive", "If no SMTP is configured the email is only in Admin > System Settings > View email outbox. Open the link from there. For real delivery enter SMTP details."],
       ["Bill reading is slow the first time", "The reading engine loads once (5 to 10 seconds). After that it takes about 2 to 4 seconds."],
       ["Bill could not be read", "Use a clear, straight, well-lit photo or the original PDF. You can still submit; the reviewer will check it by hand."],
       ["Claim says it exceeds coverage", "Open claims also reserve part of the cover. Lower the amount or wait for the other claim to be decided."],
       ["I cannot see some menu items", "Your role does not allow them. Ask an administrator."],
       ["Session ended suddenly", "Sessions expire after 2 hours. Sign in again."],
       ["Will the AI reject honest customers?", "No. It never rejects. A high score only asks a human to look closer, and shows why."],
       ["Is customer data safe?", "Passwords are hashed, access is checked on the server for every request, customers see only their own data, uploads are checked, and important actions are logged."]], [55, 115])
pb()

# =============================================================== 9
h1("9. Presenting to a client (5 minutes)")
table([["Minute", "Show", "Say"],
       ["0:00", "Sign-in page", "\"This is your branded entry page. You can change the picture and text yourself in System Settings.\""],
       ["0:45", "Customer dashboard, policies, payments", "\"A family sees every policy, remaining cover, renewals and premium dues in one place, with reminders.\""],
       ["1:45", "Submit a claim with a bill", "\"The system reads the bill and fills the form, so customers make fewer mistakes.\""],
       ["2:30", "Submit an inflated claim", "\"The customer only sees 'Under Review'. They never see the fraud score.\""],
       ["3:00", "Reviewer: sorted list, claim detail", "\"The riskiest claims are on top, with reasons and a bill check, so staff save time. The final decision is always human and needs a written note.\""],
       ["4:00", "Admin System Settings", "\"You control the risk limits, OCR, reminders and email live, without a developer or a restart.\""],
       ["4:40", "Audit log", "\"Every change is traceable.\""]], [16, 54, 100])
h2("Likely questions")
table([["Question", "Answer"],
       ["How accurate is it?", "On synthetic data the model's AUC is 0.85 (this is not real-world accuracy). With your own historical claims we retrain and report precision and recall. It is decision support, not automatic rejection."],
       ["Can it connect to our systems?", "Yes. It is a standard REST API with built-in documentation at /docs."],
       ["What is needed for production?", "Your historical claims for retraining, an SMTP account, HTTPS hosting, a managed MySQL database with backups, and strong admin passwords."],
       ["What is not included?", "Mobile SMS OTP (needs an SMS provider) and live insurer verification (no public API); verification is done by your administrator."]], [55, 115])

# =============================================================== 10
h1("10. Glossary")
table([["Term", "Meaning"],
       ["OCR", "Optical Character Recognition: the computer reads the text printed on a photo or scanned PDF"],
       ["F1-score", "One number (0 to 1) that balances precision and recall; better than accuracy when fraud is rare"],
       ["Confusion matrix", "A 2x2 table: fraud caught, fraud missed, genuine claims wrongly flagged, genuine claims passed"],
       ["Policy", "An insurance contract (Life, Health, Vehicle or Property)"],
       ["Sum assured / cover", "The maximum amount the insurer pays"],
       ["Remaining cover", "Cover left after approved claims"],
       ["Premium / instalment", "The amount you pay to keep a policy active, and each part of it (monthly, quarterly...)"],
       ["Claim", "A request to the insurer to pay for a loss"],
       ["Fraud risk score", "0 to 100 number from the AI. Higher = look closer. Not a verdict"],
       ["Anomaly", "A claim whose pattern is unusual compared with normal claims"],
       ["OCR", "Automatic reading of text from a photo or scanned document"],
       ["AUC", "A quality measure of a model from 0.5 (guessing) to 1.0 (perfect)"],
       ["SMTP", "The email server settings used to send emails"],
       ["Audit log", "A permanent list of who did what and when"]], [45, 125])


# =============================================================== 11
pb()
h1("11. Module-by-module analysis")
p("This chapter checks each of the 10 modules of the project requirement against what was built. <b>Done</b> means implemented and tested. Anything not fully covered is stated openly with the reason.")
table([["Module", "Requirement", "Where in ClaimGuard", "Status"],
       ["1. Registration and login", "New user, existing user, email and mobile verification, secure password, profile, forgot password",
        "Register, Sign in, Forgot / Reset password, Verify email link, My Profile (change password). Passwords hashed, login rate-limited, sessions expire.",
        "Done. <b>Mobile SMS OTP is not included</b>: it needs a paid SMS provider. The mobile number is stored and validated."],
       ["2. Family members", "Add / edit / delete, individual insurance, family summary, claim history, family dashboard",
        "Family Members, Dashboard, family PDF report. The account holder 'Self' cannot be deleted.", "Done. Data is shared only inside one account (no cross-account sharing feature)."],
       ["3. Multiple policies", "Life, Health, Vehicle, Property with their own fields",
        "My Policies. Life: policy no., sum assured, premium, start, maturity (end date), nominee. Health: cover, renewal (end) date. Vehicle: vehicle number. Property: address.",
        "Done. Vehicle IDV and property value are entered as the 'coverage amount' (no separate fields)."],
       ["4. Policy analysis", "Type, company, start, duration, coverage, claim used, remaining, status; no balance for Life",
        "Policy cards and detail: coverage, used, remaining, Active / Expired. Life shows sum assured and no balance. Open claims reserve cover.", "Done"],
       ["5. Company verification", "Registration details, website, regulator status, alerts; Verified / Verification Required / Unverified",
        "Admin > Companies. Verified needs a registration number; Unverified needs a reason. Customers see a warning; the AI treats such claims as riskier.",
        "Done. Verification is performed by the administrator; there is no public live regulator API."],
       ["6. Claim submission", "Choose member and policy, amount, reason, documents, submit, track",
        "My Claims > New claim. Bill is read automatically (OCR). Status: Pending, Under Review, Approved, Rejected. Notifications.", "Done (one supporting document per claim)."],
       ["7. AI claim analysis", "Claim history, policy duration, amount, coverage, duplicates, documents, unusual patterns",
        "Every claim: 7 factors + bill cross-check + anomaly model. Reasons are shown to reviewers only.", "Done"],
       ["8. ML fraud risk", "Score 0-100; 0-30 Low, 31-70 Medium, 71-100 High; human decides",
        "Random Forest (main), Isolation Forest (anomaly), Logistic Regression (comparison). Limits are admin-configurable. Reviewer always decides. ML Model page: versions, CSV and reviewer-decision training, rollback, simulator, monitor.",
        "Done. <b>The shipped model is trained on synthetic data</b>; it improves with the client's data (Chapter 6.5). Decision Tree, K-Means and a separate NLP model are optional in the requirement and are not used."],
       ["9. Dashboard and reports", "Members, policies, active / expired, coverage, remaining, claims, pending, alerts, renewals",
        "Customer Dashboard, staff Overview, PDF reports (family, claims, claim review, overview), CSV export.", "Done"],
       ["10. Admin and notifications", "Manage users, families, companies, verification, monitor claims, AI results, reports; five notification types",
        "Families, All Policies, Companies, Users and Roles, Claims Review, Overview, Settings, Audit Log. Notifications: expiry, renewal / premium, claim submitted, status update, suspicious-activity alert (in the app and by email).", "Done"]], [24, 38, 74, 34])
h2("11.1 Workflow check (from the requirement)")
table([["Step", "How it works in the application"],
       ["Register / sign in", "Register creates a customer account; sign in opens the personal dashboard"],
       ["Family group and members", "Created automatically with the account; add members in Family Members"],
       ["Add policies", "My Policies > Add policy for a member"],
       ["Company verification", "The policy shows the company's verification; administrators set it"],
       ["Submit claim", "My Claims > New claim (bill is read, cover is checked)"],
       ["AI analysis and fraud risk", "Score, level and reasons are created at submission; High risk alerts every reviewer"],
       ["Risk report and verification", "Reviewer reads the report, can download the PDF, decides with a note; the customer is notified"]], [50, 120])
h2("11.2 Database tables compared with the suggested design")
table([["Suggested table", "In ClaimGuard"],
       ["users, admin", "<font face='Courier'>users</font> with a role (user, reviewer, admin); staff accounts are created from the command line"],
       ["family_members, insurance_companies, insurance_policies", "Same names"],
       ["insurance_types", "A fixed list (Life, Health, Vehicle, Property) on each policy"],
       ["policy_payments", "<font face='Courier'>premium_payments</font>"],
       ["policy_claims, claim_documents", "<font face='Courier'>policy_claims</font>; the document is stored with the claim"],
       ["claim_analysis, fraud_predictions", "<font face='Courier'>fraud_predictions</font> (score, level, reasons, features, model version) and the bill reading stored with the claim"],
       ["notifications", "Same name. Extra: ml_models, app_settings, audit_logs, password_resets, email_outbox"]], [60, 110])
h2("11.3 Technology")
p("The requirement suggested Java Spring Boot; this project uses <b>React + Python FastAPI + MySQL</b> as chosen by the project team, with scikit-learn for machine learning, JWT for authentication and a REST API (documentation at /docs).")
h2("11.4 Real-time data limitation")
p("As the requirement states, a student application cannot read other insurers' real customer data. Users enter policies, upload bills (read by OCR), and administrators verify companies. The ML model needs real labelled claims from the client to reach real-world accuracy.")

# =============================================================== 12
pb()
h1("12. Roles, pages and effects")
h2("12.1 Who can do what")
table([["Page / feature", "Customer", "Reviewer", "Administrator"],
       ["Dashboard, Family, Policies, Payments, My Claims", "Yes (own data only)", "No", "No"],
       ["Notifications, My Profile, change password", "Yes", "Yes", "Yes"],
       ["Overview (statistics), reports", "No", "Yes", "Yes"],
       ["Claims Review: see AI score and decide", "No", "Yes (not own claims)", "Yes"],
       ["Families, All Policies", "No", "No", "Yes"],
       ["Companies and verification, Users and Roles", "No", "No", "Yes"],
       ["ML Model, System Settings, Audit Log", "No", "No", "Yes"]], [62, 36, 36, 36])
h2("12.2 What every page does")
table([["Page", "Purpose"],
       ["Dashboard", "Family totals: members, policies, active / expired, coverage, remaining, claims, pending, upcoming renewals"],
       ["Family Members", "Add, edit, delete members; see each member's policies"],
       ["My Policies / Payments", "Add or edit policies, see remaining cover; record premium payments and see what is due"],
       ["My Claims", "Submit a claim with a bill, track status, read the reviewer's note, download the report"],
       ["Claims Review", "Risk-sorted list; open a claim to see reasons, bill check, decide"],
       ["Overview", "System statistics and open high-risk claims"],
       ["Families / All Policies", "Look up, correct or remove any customer's data"],
       ["Companies", "Add companies and set Verified / Verification Required / Unverified"],
       ["Users and Roles", "Change roles, disable or enable users"],
       ["ML Model", "Versions, training, activation, simulator, monitor"],
       ["System Settings", "Risk limits, OCR, reminders, email, branding, auto-train"],
       ["Audit Log", "Who did what and when"]], [45, 125])
h2("12.3 Where a change shows up (cause and effect)")
table([["When this happens", "It is reflected here"],
       ["Customer adds a policy or member", "Customer dashboard totals; Admin Families, All Policies and Overview"],
       ["Customer submits a claim", "Customer: 'Claim submitted' notification and status. Reviewer / admin: claim at the top of Claims Review if risky; High risk sends an alert notification to every reviewer and admin; Overview counts"],
       ["Reviewer approves or rejects", "Customer: status, note and notification; policy remaining cover reduces after approval; Audit Log; reviewer label is saved for ML learning; Monitor precision / recall"],
       ["Administrator verifies or unverifies a company", "Policy warning for customers; the next claim on that company is scored higher or lower"],
       ["Administrator changes risk limits in Settings", "The next claim uses the new levels at once (old claims keep their score)"],
       ["Administrator activates a model version", "The next claim is scored by it and stamped with its version; Monitor shows claims per version"],
       ["Administrator changes the login picture or headline", "The sign-in page for everybody"],
       ["Administrator changes a user's role or disables a user", "That user's menu and permissions on the next request; a disabled user cannot sign in"],
       ["Policy nears expiry or premium is due", "Customer notification (and email) created automatically, once each"]], [70, 100])
h2("12.4 How to test")
steps(["Start the backend and frontend (section 1.3) and sign in with the demo accounts (section 1.4).",
       "Follow the checklist in <b>Chapter 7</b>: it has 30+ steps for every role with the expected result.",
       "Test the AI: Administrator > ML Model > Simulator, try a normal claim and a risky one (large, new policy, unverified insurer).",
       "Test the learning loop: as customer submit a claim, as reviewer reject it choosing 'Fraud', as administrator open ML Model and see the labelled count increase.",
       "Test roles: sign in as a customer and try /admin in the address bar (not allowed); as reviewer try /admin/ml (not allowed).",
       "Automated tests are in the <font face='Courier'>tests</font> folder (API tests in Python and browser tests in JavaScript). Run them only against a separate test database, never the real one.",
       "Check <b>Audit Log</b> at the end: every action above is listed."])


# =============================================================== 13
pb()
h1("13. What the application is for and how to test it by hand")
h2("13.1 What each feature is for")
table([["Feature", "What it is for", "Who benefits"],
       ["Family and policies in one account", "Keeps every family member's Life, Health, Vehicle and Property policy together; shows remaining cover so nobody claims more than they have", "Customer"],
       ["Premium payments and reminders", "Records premiums, shows what is due, and warns before a policy expires or a premium is due (in the app and by email)", "Customer"],
       ["Company verification", "Warns customers about unverified insurers and tells the AI to be more careful with claims on them", "Customer, reviewer, admin"],
       ["Claim submission with bill reading (OCR)", "Customers claim online. The bill is read automatically and compared with the amount typed, which catches inflated claims", "Customer, reviewer"],
       ["AI fraud risk score (0-100)", "Tells the reviewer which claims need a closer look and why. It never approves or rejects. The customer never sees it", "Reviewer"],
       ["Reviewer decision with note and fraud choice", "A human makes the final decision. The fraud / other-reason choice also teaches the AI", "Reviewer"],
       ["ML Model page", "Lets the administrator train from the insurer's own data, compare versions, switch live, roll back, test scenarios and watch how well the AI performs", "Admin"],
       ["Auto-train and safe auto-activation", "Keeps improving the AI from reviewers' decisions, and only puts a new model live when it is clearly better", "Admin"],
       ["System Settings", "Changes risk limits, bill reading, reminders, email and the login page without a developer", "Admin"],
       ["Reports (PDF / CSV)", "Family report, claim reports, overview report and exports for records and meetings", "Customer, reviewer, admin"],
       ["Audit Log", "Proves who did what and when", "Admin, auditors"]], [48, 90, 32])
h2("13.2 Test data to use")
bl(["Accounts: section 1.4 (customer, reviewer, administrator). A new customer can be registered on the sign-in page.",
    "Sample hospital bill: <font face='Courier'>tests/fixtures/bill_img.png</font> and <font face='Courier'>bill_scan.pdf</font> (total Rs. 21,525, invoice INV-20481). Generate them with <font face='Courier'>tests/tools/make_fixtures.py</font>.",
    "Training file: on the ML Model page click <b>Download CSV template</b>. A 1000-claim public sample is in <font face='Courier'>backend/ml/datasets/public_vehicle_claims.csv</font>; a wrong file for the error test is <font face='Courier'>tests/fixtures/bad_training.csv</font>.",
    "Use a <b>separate test database</b> for load tests (never the real one). The tools are in <font face='Courier'>tests/tools</font>."])
h2("13.3 Hand-test scenarios")
p("Do the scenarios in order. Each one says what to do and what you must see. If a result differs, note the scenario number and the screen.")
table([["#", "Scenario: do this", "Expected result"],
       ["S1", "Register a new customer. Open the verification link from Admin > System Settings > Email outbox. Sign in", "Dashboard opens; the verify banner disappears after verification"],
       ["S2", "Add a family member, then a Health policy (cover Rs. 5,00,000) for them", "Policy card shows Active and remaining cover Rs. 5,00,000. A Life policy shows no remaining balance"],
       ["S3", "Claim Rs. 20,000 for that policy with the sample bill (Rs. 21,525)", "Bill is read automatically; claim is Pending; the customer sees no score"],
       ["S4", "Claim Rs. 80,000 with the same Rs. 21,525 bill", "Claim goes to Under Review. As reviewer the reasons say the claim is higher than the bill"],
       ["S5", "Submit the same amount again two days later on the same policy", "Reviewer sees 'possible duplicate' and a Medium or High score"],
       ["S6", "On a policy that started a few days ago, claim 90% of the cover, insurer unverified", "High risk; all reviewers and admins receive a 'High-risk claim' notification"],
       ["S7", "As reviewer: Reject without choosing fraud / other. Then choose Fraud and Reject. Approve a Low claim", "First attempt refused; then accepted. Customer gets a notification with the note. Approved cover is reduced from remaining cover"],
       ["S8", "ML Model: Simulator with a normal case, then a risky case", "Normal = Low; risky = High with reasons; nothing is saved"],
       ["S9", "ML Model: Download template, upload it unchanged; upload bad_training.csv", "Both refused with a clear message"],
       ["S10", "ML Model: Retrain demo model, then Activate the new version, submit a claim, open it as reviewer, then roll back", "Claim says 'Scored by ML model vN' with the new version; after rollback the next claim uses the old version"],
       ["S11", "Settings: turn on Auto-train (new decisions needed = 10) and Auto-activate. This needs at least 300 labelled claims (30 fraud, 30 genuine) already, so on a small system use the automated test api-t69.py instead. With enough data make 10 reviewer decisions", "An administrator notification arrives: either 'New ML model is live' or 'candidate ... Not activated: AUC x vs live y'. Without enough data nothing happens (by design)"],
       ["S12", "Settings: change Low limit to 5, submit a small claim, then restore 30", "Claim goes to Under Review immediately; restored value works again"],
       ["S13", "Sign in as customer and open /admin and /admin/ml; as reviewer open /admin/ml; disable a user and try to sign in", "Access denied pages; disabled user cannot sign in"],
       ["S14", "Create a policy that ends in 5 days; Settings > Run reminders now", "Customer notification 'expires in 5 days'; running it again does not repeat it"],
       ["S15", "Download the family PDF, claim review PDF and overview PDF; check the Audit Log", "PDFs open; every action above appears in the Audit Log"]], [10, 88, 72])
h2("13.4 Automated tests (for developers)")
table([["What", "Command (from the backend folder, test database only)"],
       ["AI and bill-check unit tests (22)", "<font face='Courier'>set PYTHONPATH=.</font> then <font face='Courier'>.\\venv\\Scripts\\python.exe ..\\tests\\ml_unit.py</font>"],
       ["ML management API tests (42)", "start a test backend with <font face='Courier'>tests/tools/fresh.sh</font>, then run <font face='Courier'>tests/api-t68.py</font>"],
       ["Auto-activation tests (11)", "same set-up, then <font face='Courier'>tests/api-t69.py</font>"],
       ["Earlier API and browser tests", "<font face='Courier'>tests/api-t62.py</font> ... <font face='Courier'>api-t67.py</font>, <font face='Courier'>tests/e2e-stage1..3</font>"]], [60, 110])
warn("Never run the automated tests against the real database. They create and delete users and claims.")


pb()
h1("14. New AI features (v1.2)")
p("This chapter explains the features added in version 1.2: where each one is, how to use it step by step, what the AI really does, and what you will see when something is missing or wrong. All of them run on your own computer: no cloud service, no data leaves the system.")
h2("14.1 Policy document reading (OCR) - customer")
p("<b>Where:</b> My Policies > <b>+ Add policy</b>. <b>Who:</b> customer. <b>What it does:</b> you upload the policy PDF or a photo/scan of it. The system reads the text, finds the policy details and fills the form for you. <b>Nothing is saved until you check the values and press Add policy.</b>")
h3("How the reading works (in simple words)")
steps(["<b>Text PDF</b> (made on a computer): the text is taken straight from the file (instant and exact).",
       "<b>Scanned PDF or photo</b>: every page is turned into a picture and a neural OCR engine (RapidOCR, running locally) reads the letters. Pictures are limited to the first 4 pages.",
       "<b>Finding the fields</b>: rules look for labels such as 'Policy No', 'Sum Insured', 'Premium', 'Valid till', 'Nominee', for dates in many formats (01/03/2026, 1 March 2026, 2026-03-01) and for vehicle numbers like TN 38 AB 1234. The insurance company is matched against the company list, and the policy type (Health, Life, Vehicle, Property) is guessed from words such as 'Mediclaim', 'Sum Assured', 'Motor'.",
       "<b>Missing fields</b>: anything that could not be found is listed so you know exactly what to type yourself."])
h3("Step by step")
steps(["Sign in as a customer and open <b>My Policies</b>, then click <b>+ Add policy</b>.",
       "In the blue box at the top choose the policy file (PDF, JPG or PNG, up to the size set by the administrator).",
       "Wait a few seconds: 'Reading document...' appears. A scanned photo takes longer than a text PDF.",
       "A green or amber message says 'Read N of M details'. The form below is already filled in. The family member is chosen automatically when the holder name matches one of your members.",
       "Read every field carefully and correct anything wrong. Fields the system could not find are listed after 'Not found - please fill in'.",
       "Press <b>Add policy</b>. Only now is the policy saved. Press Cancel to save nothing."])
shot("p01_policy_upload", "Add policy: upload the policy document at the top (nothing is saved yet).", 95)
shot("p02_policy_prefilled", "After reading a scanned photo: the form is pre-filled. The customer checks it and presses Add policy.", 105)
shot("p03_policy_missing", "A partly readable document: the missing details are listed so the customer can type them.", 105)
h3("Messages you may see")
table([["Message", "Meaning and what to do"],
       ["Read 8 of 8 details...", "Everything was found. Still check each value."],
       ["Not found - please fill in: Expiry date, Premium amount", "Those fields were not printed clearly. Type them."],
       ["The document text could not be read clearly", "The photo is blurry, dark or too small. Take a sharper picture or fill the form by hand."],
       ["The holder name did not match a family member", "Choose the correct member yourself."],
       ["File content does not match its extension", "The file is not really a PDF/JPG/PNG. Upload the original."],
       ["File is larger than N MB", "Compress the file or ask the administrator to raise 'Max upload size'."],
       ["Policy number already exists", "This policy is already saved."]], [60, 110])
warn("OCR can make mistakes, especially on photos. That is why you always confirm before saving. Never skip the check.")
h2("14.2 Bill reading on claims (OCR) - customer")
p("<b>Where:</b> My Claims > <b>+ Submit claim</b> > Supporting document. When you pick a bill the system reads it at once and shows: total amount, date, <b>bill / invoice number</b>, hospital or garage name and vehicle number when printed. Click <b>Use these values</b> to copy the amount, date and invoice number into the form. When you submit, the bill is read again on the server and compared with what you typed (amount higher than the bill, dates far from the incident date). A difference adds risk points that only staff see.")
h2("14.3 Duplicate bill detection - customer and reviewer")
p("<b>Rule:</b> the same invoice / bill number cannot be used for two claims. The number is taken from the <b>Invoice / bill number</b> box (optional) or, if you left it empty, read from the uploaded bill. It is cleaned (capital letters, no spaces) so 'inv-5001' and ' INV-5001 ' are the same. The check covers <b>all customers</b>. A second check compares the exact file (SHA-256 fingerprint): the very same file uploaded again is caught even when the bill number could not be read.")
steps(["Customer submits claim 1 with invoice number INV-5001: accepted normally.",
       "Customer (or another customer) submits claim 2 with the same invoice number: the claim is accepted but marked with extra risk points and goes to <b>Under Review</b>.",
       "Reviewer opens claim 2: the AI box says <b>'Invoice INV-5001 already used in claim #N'</b>.",
       "Reviewer opens claim #N, compares, and decides. A repeated number is not always fraud (a corrected resubmission is possible), so the previous claim's status should be checked."])
shot("p04_claim_invoice", "The claim form has an optional Invoice / bill number box.", 100)
shot("p05_reviewer_duplicate", "Reviewer view: the reason 'Invoice ... already used in claim #...' appears in the AI analysis.", 105)
p("<b>Administrator setting:</b> System Settings > Claims & OCR > <b>Duplicate invoice penalty</b> (default 30 points, 0 to 60). Setting 0 keeps the warning text but adds no points. This is a rule, not a machine-learning input, so all existing models and the CSV template keep working unchanged. The customer never sees the score or the reason.")
h2("14.4 Claim description check - reviewer")
p("The reason written by the customer is analysed with simple language rules: the incident type (accident, hospitalisation, fire, theft, death), damaged parts (front bumper, headlight...), and dates mentioned. If a text clearly describes another kind of claim (for example a car accident on a Health policy) or mentions a date far from the incident date entered, the reviewer sees <b>'Description check: ...'</b> and 10 risk points are added. A very short description only produces a note.")
h2("14.5 'Why this score' explanation - reviewer")
p("Below the score the reviewer sees up to five factors with the points each one added (red) or removed (green) compared with a typical genuine claim. Example: claim amount vs coverage +22 points, policy age +12, company not verified +9. The method is a 'what-if' test: each value is replaced by a normal value and the drop in the score is measured. It is similar in spirit to SHAP but it is <b>not</b> SHAP.")
shot("p10_reviewer_contrib", "Reviewer claim detail: score, reasons and the 'why this score' bars.", 110)
h2("14.6 AI Family Insights and PDF - customer")
p("<b>Where:</b> My Insurance > <b>AI Insights</b>. <b>What it shows:</b> a protection score and findings grouped as <b>Needs attention</b>, <b>Worth a look</b> and <b>For your information</b>. It only uses the data you entered and fixed rules, so every finding can be explained.")
table([["Finding", "When it appears"],
       ["No active Health / Life cover", "A family member has no active policy of that type (children are not asked for Life cover)"],
       ["Low cover", "Health below Rs. 5,00,000 or Life below Rs. 10,00,000, or more than 75% of a policy's cover already used by approved claims"],
       ["Renewal", "A policy has expired, or expires within 30 days (high attention within 7 days)"],
       ["Premium", "An instalment is overdue or due soon"],
       ["Company", "The company is not verified by the administrator"],
       ["Missing details", "Life policy without nominee, Vehicle policy without vehicle number"],
       ["Multiple policies", "A member has two or more active policies of the same type (for information)"],
       ["Claims", "Your claim totals, and a note when many claims were rejected"]], [50, 120])
steps(["Sign in as a customer and click <b>AI Insights</b> in the menu.",
       "Read the red 'Needs attention' items first. Each has a suggested step.",
       "Press <b>Download insights PDF</b> to keep or print the report."])
shot("p06_insights", "AI Insights page with the protection score and findings.", 115)
warn("Different insurance types are not compared with each other (a car value and a health cover cannot be compared). The insights are suggestions, not advice that someone must buy a policy.")
h2("14.7 F1-score and confusion matrix - administrator")
p("<b>Where:</b> Admin > ML Model. Each model version shows precision, recall and the <b>F1-score</b>. Under the versions table the <b>confusion matrix</b> of the live model is shown (measured on 20% of the training data that the model never saw). In the Live monitor a second matrix is built from the claims your reviewers marked as fraud or genuine.")
table([["Cell", "Meaning"],
       ["Actually fraud + Flagged", "Fraud caught (good)"],
       ["Actually fraud + Not flagged", "Fraud missed (the dangerous case)"],
       ["Actually genuine + Flagged", "Honest customer wrongly flagged (extra review work)"],
       ["Actually genuine + Not flagged", "Honest customer passed (good)"]], [70, 100])
p("Accuracy alone is misleading when fraud is rare, so look at F1 (the balance of precision and recall). The demo model (computer-generated data) has F1 0.57; a model trained on real reviewed claims will differ.")
shot("p07_ml_f1", "ML Model page: F1-score column and confusion matrix of the live model.", 110)
shot("p12_ml_monitor_matrix", "Live monitor: score distribution and the matrix built from reviewer decisions.", 105)
h2("14.8 Claim volume forecast - administrator")
p("Under the monitor the page shows claims per month (last 12 months) and an <b>estimate for next month</b> from linear regression, with the trend (rising, steady, falling). With fewer than 3 months of history it says 'Not enough history yet'. This predicts how many claims to expect. It does not detect fraud.")
shot("p11_forecast", "Predicted claim volume for next month.", 100)
h2("14.9 Company verification history - administrator")
p("<b>Where:</b> Admin > Companies. Every time you save a verification, a history row is written: new status, previous status, registration number, reason and who changed it and when.")
steps(["Open <b>Companies</b>, click <b>Verify</b> on a company, choose Verified, enter the registration number (check it on the regulator's official register) and notes, press Save.",
       "The table now shows <b>Last verified</b>: date and administrator name.",
       "Click <b>History</b> to see every change, newest first.",
       "A verified company that was last checked more than <b>180 days</b> ago (System Settings > Claims & OCR > Company re-verification interval) shows an amber <b>Re-check due</b> badge. Companies verified before this feature existed show 'Never recorded' and Re-check due until you verify them again."])
shot("p08_company_last_verified", "Companies list: Last verified column, History button and Re-check due badge.", 110)
shot("p09_company_history", "History window: each status change with reason and administrator.", 100)
warn("Only the official regulator register proves a company is genuine. The system never decides a company is fraudulent by itself.")
h2("14.10 What was NOT added (and why)")
bl(["<b>SHAP library</b>: not installed (large, needs extra disk). The 'why this score' bars use a what-if method instead and say so.",
    "<b>Live regulator search</b> for companies: no free official API; the administrator verifies by hand and the history is recorded.",
    "<b>Image similarity (OpenCV) and TF-IDF text similarity</b>: exact duplicates are found by invoice number and file fingerprint; look-alike photos are not compared.",
    "<b>Trained model quality</b>: the live model still learns from computer-generated data until real labelled client claims are available. Reviewer decisions train better models over time (chapter 6.7)."])
h2("14.11 Hand-test for the new features")
table([["#", "Do this", "Expected result"],
       ["N1", "Add policy > upload the sample policy photo", "Form pre-filled; nothing in My Policies until Add policy is pressed"],
       ["N2", "Upload a policy with missing expiry date", "Message lists 'Expiry date' as not found"],
       ["N3", "Submit two claims with invoice INV-5001", "Reviewer sees 'Invoice INV-5001 already used in claim #...' on the second"],
       ["N4", "Upload the same bill file in another customer's claim", "Reviewer sees 'same document file was already uploaded'"],
       ["N5", "Write 'my car met with an accident' on a Health policy claim", "Reviewer sees 'Description check: ... looks like a Vehicle claim'"],
       ["N6", "Open AI Insights for a family where the mother has only a Life policy", "'Mother has no active Health cover' shown; PDF downloads"],
       ["N7", "Admin > ML Model", "F1 column and confusion matrix visible; forecast card at the bottom"],
       ["N8", "Admin > Companies > Verify then History", "New history row with your name; Last verified updated"]], [8, 90, 72])


pb()
h1("15. ML Model page: step by step")
p("<b>Who:</b> administrator only (Admin > ML Model). <b>Purpose:</b> this page is the control room of the fraud-risk AI. Here you see which model is scoring claims, how good it is, train a better one, switch between versions, test it with a made-up claim and watch how it behaves on real claims. Nothing on this page changes a customer's claim directly; it only changes how <b>new</b> claims are scored.")
h2("15.1 The page at a glance")
shot("p07_ml_f1", "Figure 15.1: Live model card, Model versions table with F1-score, and the confusion matrix of the live model.", 120)
table([["Card (top to bottom)", "What it is for"],
       ["Live model", "Which model scores claims now and its main quality number (AUC). Also says whether auto-training is ON or OFF."],
       ["Model versions", "Every trained model (v1, v2, v3...). Compare, activate or roll back."],
       ["Confusion matrix", "How many frauds the live model caught or missed on data it had never seen."],
       ["Train a new model", "Make a new version from reviewer decisions, from a CSV file, or retrain the demo model."],
       ["Simulator", "Type a made-up claim and see the score the live model gives. Nothing is saved."],
       ["Live monitor", "How the model behaves on real claims: score spread, precision, fraud caught, F1 and a live matrix from reviewer decisions."],
       ["Claim volume forecast", "Claims per month and an estimate for next month."]], [45, 125])
h2("15.2 Step 1: read the Live model card")
steps(["Open <b>ML Model</b> in the Administration menu.",
       "The first card shows for example <b>RandomForest + IsolationForest, Version v1 (Demo data), AUC 0.853</b>. RandomForest gives the fraud probability; IsolationForest marks unusual claims. 'Demo data' means the model learned from computer-generated claims.",
       "If the card says <b>Rule-based fallback</b>, no model file could be loaded; claims are scored by simple rules until you train or activate a model.",
       "The note below tells whether <b>auto-training</b> is ON or OFF (change it in System Settings > ML and Risk)."])
h2("15.3 Step 2: understand the Model versions table")
table([["Column", "Meaning", "Good value"],
       ["Version / Live", "Name of the model. 'Live' is the one scoring claims.", "-"],
       ["Source", "Demo data (computer-generated), Reviewer decisions, or your CSV.", "Real data is better than demo data"],
       ["Claims used", "How many claims the model learned from.", "Hundreds or more"],
       ["AUC (RF / LR)", "How well the model separates fraud from genuine claims (0.5 = guessing, 1.0 = perfect). RF is the RandomForest in use; LR is a simple comparison model.", "0.75 or higher"],
       ["Precision / Recall", "Precision: of the claims flagged, how many were really fraud. Recall: of all real frauds, how many were flagged.", "Both as high as possible"],
       ["F1-score", "One number that balances precision and recall.", "Higher is better; accuracy alone can mislead when fraud is rare"],
       ["Trained", "Date and who trained it.", "-"]], [30, 95, 45])
h2("15.4 Step 3: read the confusion matrix")
steps(["Look at the 2 x 2 table under the versions. Rows are the truth (Actually fraud / Actually genuine). Columns are the model's decision (Flagged / Not flagged).",
       "<b>Green cells are correct</b>: fraud caught (top left) and genuine passed (bottom right).",
       "<b>Top right (red) is fraud missed</b>: the dangerous mistake.",
       "<b>Bottom left (red) is a genuine claim wrongly flagged</b>: extra work for reviewers.",
       "The sentence below the table repeats the numbers and gives F1-score and accuracy. Example: TP 75, FN 51, FP 61, TN 1013, F1 0.573, accuracy 0.907."])
tip("Accuracy 0.907 looks high only because most claims are genuine. Always read F1 and the red cells too.")
h2("15.5 Step 4: train a new model")
shot("44_ml_train", "Figure 15.2: Train a new model.", 115)
h3("A. From reviewer decisions (learns from your own reviewers)")
steps(["Reviewers must first decide claims: when they <b>Reject</b>, they choose 'Fraud suspected' or 'Other reason'; approved claims count as genuine.",
       "The card shows how many labelled claims exist. At least <b>300 claims with 30 fraud and 30 genuine</b> are needed, otherwise the button is off and the reason is shown.",
       "Press <b>Train from reviewer decisions</b>. Training runs in the background; the page stays usable.",
       "A new version appears in the table as a <b>candidate</b>. It is NOT live yet."])
h3("B. From a CSV of historical claims (for example from the insurer)")
steps(["Press <b>Download CSV template</b>. Columns: claim_amount, coverage_amount, policy_start_date, incident_date, prior_claims, days_since_last, insurer_verified, policy_type, duplicate, is_fraud (1 = verified fraud, 0 = genuine).",
       "Fill it with real, investigated claims (never guess the is_fraud column).",
       "Choose the file and, if you like, tick to blend reviewer decisions. Press <b>Train from CSV</b>.",
       "A wrong file is refused with a clear message (missing column, bad number, too few rows, only one class). Fix the file and try again."])
h3("C. Retrain the demo model")
p("Rebuilds the computer-generated demo model. Use it only for demonstrations, never as proof of real accuracy.")
h2("15.6 Step 5: compare, activate and roll back")
shot("w11_admin_versions_candidate", "Figure 15.3: A new candidate version next to the live one.", 105)
steps(["In the versions table compare the new version with the Live one: AUC, precision / recall and F1-score.",
       "If the new one is clearly better, press <b>Activate</b> on its row. It becomes Live at once, with no restart, and new claims use it.",
       "Old claims keep the version they were scored with (shown to the reviewer as 'Scored by ML model vN').",
       "If a version behaves badly, press <b>Activate</b> on an older version: this is a <b>rollback</b>. Every activation is written to the Audit Log."])
shot("w12_admin_activated", "Figure 15.4: v2 is now Live.", 100)
warn("The page warns when a new model is weak (low AUC). Do not activate a weak model just because it is newer.")
h2("15.7 Step 6: test with the Simulator")
shot("41_ml_simulator", "Figure 15.5: The simulator.", 115)
steps(["Enter a made-up claim: claim amount, coverage, policy age in days, previous claims, days since last claim, insurer verified or not, duplicate or not, policy type.",
       "Press the simulate button.",
       "You get the score (0 to 100), the level (Low / Medium / High), whether it looks unusual, and the reasons. <b>Nothing is saved</b> and no customer is affected.",
       "Try a risky case (claim almost equal to the coverage, policy only 5 days old, unverified insurer) and a safe case and check that the scores make sense."])
h2("15.8 Step 7: watch the Live monitor")
shot("p12_ml_monitor_matrix", "Figure 15.6: Live monitor with F1-score and the live confusion matrix.", 115)
table([["Item", "Meaning"],
       ["Claims scored / Average score", "How many claims the AI has scored and their average risk."],
       ["Reviewed by staff", "Claims that a reviewer has marked fraud or genuine. Only these can measure real accuracy."],
       ["Flag precision / Fraud caught / F1-score (live)", "Computed from reviewer decisions on real claims, so it shows how the model really performs in your business."],
       ["Live confusion matrix", "The same 2 x 2 table, built from real reviewed claims. It appears after reviewers have decided claims."],
       ["Score distribution", "Bars for 0-9, 10-19 ... 90-100. Most claims should be low; a bump at the high end means many risky claims."],
       ["Claims per model version", "How many claims each version scored."]], [60, 110])
h2("15.9 Step 8: read the claim volume forecast")
shot("p11_forecast", "Figure 15.7: Claims per month and the estimate for next month.", 100)
p("The bars show claims per month. The sentence 'Estimated claims in 2027-01: N (trend rising)' comes from linear regression. With fewer than 3 months of history it says 'Not enough history yet'. It predicts volume only; it does not detect fraud.")
h2("15.10 Step 9: automatic learning (optional)")
shot("45_settings_autotrain", "Figure 15.8: Auto-train settings (System Settings > ML and Risk).", 90)
steps(["Open <b>System Settings</b> > ML and Risk.",
       "Turn on <b>Auto-train candidate from reviewer decisions</b> and set how many new labelled claims trigger a training run.",
       "Optionally turn on <b>Auto-activate if clearly better (safe)</b>. A new model then goes live only if it beats the live model by at least 0.02 AUC on the newest reviewer decisions it has not trained on; otherwise it stays a candidate and admins are notified.",
       "Check the ML Model page regularly; you can always roll back."])
h2("15.11 What the numbers cannot tell you")
bl(["The demo model learned from computer-generated claims. Its AUC 0.853 and F1 0.573 prove the system works, <b>not</b> that it will catch real fraud at that rate.",
    "Real accuracy needs real, investigated claims from the client (CSV) or from your reviewers' decisions over time. Public datasets that do not match the seven features gave poor results (AUC 0.58) and were not activated.",
    "A high risk score is a reason to look closer, never proof of fraud. The reviewer always makes the final decision."])
h2("15.12 Common messages on this page")
table([["Message", "What to do"],
       ["Need at least 300 labelled claims; there are N. / Need at least 30 fraud and 30 genuine claims", "Let reviewers decide more claims, or train from a CSV."],
       ["File must be a UTF-8 CSV / Missing columns: ... / bad date (use YYYY-MM-DD) / is_fraud must be 0 or 1", "Download the template and keep its column names and formats."],
       ["CSV is larger than 20 MB", "Split the file or remove unused columns."],
       ["Accuracy is low: this data may not contain enough signal. Compare before activating.", "Use a better dataset; keep the current live model."],
       ["Rule-based fallback", "Train or activate a model; scoring continues with simple rules meanwhile."]], [70, 100])


pb()
h1("16. Input rules and error messages")
shot("p13_validation", "Figure 16.1: Register form with wrong values. Each box explains the problem. Letters typed in the mobile box are removed automatically.", 105)
p("Every input box in ClaimGuard is checked twice: first in the browser (instant message under the box, nothing is sent), then again on the server (nobody can bypass the rules). Messages are written in plain words and always say <b>what is wrong and how to fix it</b>. Extra spaces are removed automatically. If several boxes are wrong, each shows its own message and the top message says how many more issues exist.")
h2("16.1 Accounts and sign-in")
table([["Box", "Rule", "Message you will see"],
       ["Full name", "2 to 100 characters; letters, spaces and . ' - only; no digits or symbols like @ # < >", "Full name can contain only letters, spaces and . ' -"],
       ["Email", "Valid address such as name@example.com; saved in lower case", "Enter a valid email address (for example name@example.com)."],
       ["Mobile number", "Exactly 10 digits, starting with 6, 7, 8 or 9. Letters cannot be typed", "Mobile number must be exactly 10 digits (you typed 9)."],
       ["Password (new)", "8 to 72 characters, letters AND numbers, no space at the start or end, not a common password such as password1", "Password must contain both letters and numbers. / Password is too common."],
       ["Confirm password", "Must match the password", "Passwords do not match."],
       ["Sign-in", "Email format is checked before sending; wrong details never say which part is wrong", "Invalid email or password"],
       ["Forgot password", "Valid email; the answer is the same whether or not the email is registered", "If this email is registered, a reset link has been sent."]], [30, 80, 60])
h2("16.2 Family, policies and premium payments")
table([["Box", "Rule", "Message you will see"],
       ["Family member name / Relation", "Same as full name; relation 2 to 30 letters", "Full name is required."],
       ["Date of birth", "Not in the future, not more than 120 years ago, a real date", "Date of birth cannot be in the future."],
       ["Policy number", "3 to 60 characters: letters, numbers, - and / ; saved in capitals; must be unique", "Policy number can contain only letters, numbers, - and / (3 to 60 characters). / Policy number already exists"],
       ["Start / End date", "End after start; start not before 1990; period not over 100 years", "End date must be after the start date"],
       ["Premium / Coverage", "Numbers above 0; premium cannot be more than the coverage", "Premium per instalment cannot be more than the coverage amount. Please check both amounts."],
       ["Nominee (Life)", "A person name (letters only)", "Nominee can contain only letters, spaces and . ' -"],
       ["Vehicle number (Vehicle)", "Indian format such as TN38AB1234 (spaces and dashes are removed, saved in capitals)", "Enter a valid registration number (example: TN38AB1234)."],
       ["Property address", "At least 5 characters", "Enter the property address (at least 5 characters)."],
       ["Payment amount / date", "Amount above 0 and at most Rs. 10,00,00,000; date not in the future and not before the policy start", "Payment date cannot be in the future."],
       ["Reference / receipt no.", "Optional, up to 60 characters", "Reference number must be at most 60 characters"]], [38, 74, 58])
h2("16.3 Claims and documents")
table([["Box", "Rule", "Message you will see"],
       ["Policy", "Must be one of your active policies", "Choose the policy."],
       ["Claim amount", "Above 0, at most Rs. 100 crore, and not more than the available coverage", "This is more than the available coverage (Rs. 4,65,600)."],
       ["Incident date", "Not in the future and inside the policy period", "The incident date cannot be in the future."],
       ["Reason", "5 to 500 characters (spaces do not count)", "Describe the reason (at least 5 characters)."],
       ["Invoice / bill number", "Optional; letters, numbers, - and /", "Invoice number can contain only letters, numbers, - and / (3 to 60 characters)."],
       ["Document", "PDF or any picture (JPG, JFIF, PNG, WEBP, GIF, BMP, TIFF) within the size limit; pictures are converted to JPG automatically; the file must really be what its name says", "File is larger than 5 MB / This file is not a real PDF / This picture could not be read"]], [38, 74, 58])
h2("16.4 Reviewer and administrator pages")
table([["Box", "Rule", "Message you will see"],
       ["Reject reason / note", "Up to 500 characters; High-risk approval needs the minimum note length from Settings", "High-risk claims need a reviewer note (min 10 characters) before approval / A reason (min 5 characters) is required to reject a claim"],
       ["Fraud / other reason (Reject)", "Must be chosen when rejecting", "When rejecting, say whether the claim is fraud or rejected for another reason"],
       ["Company name", "2 to 150 characters, unique", "A company with this name already exists"],
       ["Registration number", "Required to mark Verified; up to 60 characters", "Add the registration number before marking a company as Verified"],
       ["Website", "Must start with http:// or https:// and be a real address", "Website must start with http:// or https:// and be a real address."],
       ["Unverified reason", "At least 5 characters", "Give a reason (min 5 characters) when marking a company as Unverified"],
       ["System Settings numbers", "Each setting has a minimum and maximum shown next to it; a bad value is refused and nothing is saved", "Low risk up to score must be between 5 and 60"],
       ["Simulator and CSV", "Positive amounts; CSV must use the template columns, dates as YYYY-MM-DD and is_fraud 0 or 1", "Missing columns: ... Download the template to see the required columns."]], [38, 74, 58])
tip("If you ever see a message that is not clear, note the page and the box and tell the administrator: every message in the application is meant to say what to correct.")

# =============================================================== 17
pb()
_N = [0]
def h2c(t):
    _N[0] = 0; h2(t)
def csteps(items):
    for t in items:
        _N[0] += 1
        S.append(Paragraph(f"<b>{_N[0]}.</b>&nbsp; {t}", STEP))
    S.append(Spacer(1, 4))
h1("17. Setting up the application on another computer")
p("Use this chapter when you must run ClaimGuard on a new laptop (for a demo, a viva, or the client's machine). "
  "Every step is written exactly as you type it. Lines in the grey boxes are <b>commands</b>: type or paste them in a terminal and press Enter. "
  "The steps are for <b>Windows 10 / 11</b> with PowerShell. A short note for Mac / Linux is at the end of 17.4.")
h2c("17.0 The easy way: three double-clicks")
p("The project contains three small helper files in its main folder, so a client does not have to type commands:")
table([["File", "What it does", "When"],
       ["<b>setup.bat</b>", "Checks Python and Node, creates the Python environment, installs everything, asks for the MySQL password and writes the .env file, creates all database tables, offers to create the admin account, installs the web packages.", "Once, on a new computer (5 to 20 minutes)"],
       ["<b>start.bat</b>", "Starts the backend and the frontend in two windows and opens the browser at http://localhost:5178.", "Every time you want to use the application"],
       ["<b>stop.bat</b>", "Closes both windows and stops the application.", "When you finish"]], [30, 100, 40])
csteps(["Install Git, Python, Node.js and MySQL Server (table in 17.1) and restart the computer.",
        "Download the code (17.2).",
        "Open the project folder in File Explorer and <b>double-click setup.bat</b>. Answer the questions: the MySQL root password (typing is hidden), then <b>Y</b> to create the admin account and type its details.",
        "When it says <i>Setup finished</i>, <b>double-click start.bat</b>. The browser opens the ClaimGuard login page."])
warn("If a window shows [ERROR], read the message, find it in the table of 17.9, fix it and double-click setup.bat again; it is safe to repeat. The sections 17.4 and 17.5 below explain the same work as typed commands, in case you prefer them or a helper file does not run.")
h2c("17.1 What to install first")
table([["Software", "Version", "Where to get it", "Notes"],
       ["Git", "Any recent", "git-scm.com/downloads", "Needed to download the code. Keep all default options."],
       ["Python", "3.12 or 3.13", "python.org/downloads", "On the first installer screen tick <b>Add python.exe to PATH</b>."],
       ["Node.js", "20 LTS or newer", "nodejs.org", "Installs both node and npm."],
       ["MySQL Server", "8.0 or newer", "dev.mysql.com/downloads/installer", "Choose <b>Server only</b> or Developer Default. Set a root password and <b>write it down</b>. Keep the service set to start automatically."],
       ["Editor (optional)", "VS Code", "code.visualstudio.com", "Handy to edit the .env file and see the code."]], [30, 28, 50, 62])
p("The computer needs about 4 GB of free disk space (the Python packages are large) and at least 4 GB of RAM. Internet is needed only for the installation and the download; "
  "the running application works fully offline (OCR and the AI models run on the computer itself).")
warn("After installing Python, Node and Git, <b>close every open terminal and open a new one</b>, otherwise the new programs are not found. "
     "Check the installation by typing the three commands below; each must print a version number.")
S.append(Preformatted("git --version\npython --version\nnode --version", CODE))
h2c("17.2 Download the code")
csteps(["Choose a folder, for example drive D. Open <b>PowerShell</b> (Start menu, type PowerShell).",
       "Type the commands below. The first moves to drive D, the second downloads the project, the third enters it.",
       "Type <b>dir</b>. You must see the folders <b>backend</b>, <b>frontend</b>, <b>database</b> and <b>docs</b>."])
S.append(Preformatted("cd D:\\\ngit clone https://github.com/Sbt23s/sithara.git\ncd sithara\ndir", CODE))
tip("If the project is given to you as a ZIP or pen-drive copy instead, unzip it and use <b>cd</b> to enter that folder. Delete any old <b>venv</b> and <b>node_modules</b> folders inside it: they do not work on another computer and are created again below.")
warn("The secret file <b>.env</b> is never stored on GitHub (on purpose). You create it in 17.4 step 4.")
h2c("17.3 Check that MySQL is running")
csteps(["Press <b>Windows + R</b>, type <b>services.msc</b>, press Enter.",
       "Find <b>MySQL80</b> (or MySQL). Its status must be <b>Running</b>. If not, right-click it and choose <b>Start</b>.",
       "You do <b>not</b> need to create the database by hand: the setup file in step 17.4 creates the database <b>insurance_ai</b> itself."])
h2c("17.4 Set up and start the backend (the server)")
p("The backend is the Python program that holds the logic, the AI and the connection to MySQL. Do all steps in the first PowerShell window.")
csteps(["<b>Go to the backend folder:</b>"])
S.append(Preformatted("cd D:\\sithara\\backend", CODE))
csteps(["<b>Create the Python environment</b> (a private folder called venv for this project's packages). Takes about a minute:"])
S.append(Preformatted("python -m venv venv", CODE))
csteps(["<b>Install the packages</b> (FastAPI, scikit-learn, OCR and others). This downloads about 1 GB and takes 5 to 15 minutes. Wait until the prompt returns. Red warnings about pip version are harmless; an <b>ERROR</b> line is not (see 17.9):"])
S.append(Preformatted(".\\venv\\Scripts\\python.exe -m pip install --upgrade pip\n.\\venv\\Scripts\\python.exe -m pip install -r requirements.txt", CODE))
csteps(["<b>Create the settings file.</b> Copy the example and open it in Notepad:"])
S.append(Preformatted("copy .env.example .env\nnotepad .env", CODE))
p("Change these lines, then save (Ctrl+S) and close Notepad:")
table([["Line in .env", "What to write"],
       ["DB_HOST=localhost", "Leave as it is."],
       ["DB_PORT=3306", "Leave as it is."],
       ["DB_USER=root", "Leave as it is (or your MySQL user)."],
       ["DB_PASSWORD=change-me", "Replace <b>change-me</b> with the MySQL root password you set in 17.1. No spaces, no quotes."],
       ["DB_NAME=insurance_ai", "Leave as it is."],
       ["JWT_SECRET=change-me-to-...", "Replace with a long random text. To make one, run: <b>.\\venv\\Scripts\\python.exe -c \"import secrets; print(secrets.token_urlsafe(48))\"</b> and paste the result."],
       ["FRONTEND_ORIGIN=http://localhost:5178", "Leave exactly like this (it must match the web address in 17.5)."]], [60, 110])
csteps(["<b>Create the tables.</b> Run the eight setup files <b>in this order</b>, one after the other. Each prints a short result such as <i>applied</i> or <i>already done</i>; both are fine. A line starting with <b>ERROR</b> or a red message means something is wrong (see 17.9):"])
S.append(Preformatted(".\\venv\\Scripts\\python.exe run_sql.py ..\\database\\schema.sql\n"
                      ".\\venv\\Scripts\\python.exe run_sql.py ..\\database\\phase5_1.sql\n"
                      ".\\venv\\Scripts\\python.exe run_sql.py ..\\database\\phase5_3.sql\n"
                      ".\\venv\\Scripts\\python.exe run_sql.py ..\\database\\phase6_1.sql\n"
                      ".\\venv\\Scripts\\python.exe run_sql.py ..\\database\\phase6_1b.sql\n"
                      ".\\venv\\Scripts\\python.exe run_sql.py ..\\database\\phase6_2.sql\n"
                      ".\\venv\\Scripts\\python.exe run_sql.py ..\\database\\phase7_chatbot.sql\n"
                      ".\\venv\\Scripts\\python.exe run_sql.py ..\\database\\phase8_insights.sql", CODE))
csteps(["<b>Create the administrator account.</b> The program asks questions; answer each and press Enter. Type <b>admin</b> as the role, your name, email, a 10-digit mobile number, then a password of at least 10 characters with letters and numbers (the password is not shown while you type: this is normal). Run it a second time with the role <b>reviewer</b> to make a claim reviewer:"])
S.append(Preformatted(".\\venv\\Scripts\\python.exe create_admin.py", CODE))
csteps(["<b>The AI model.</b> The first model (v1) is already inside the downloaded folder (backend\\ml\\models). You do not need to train. Only if the Admin > ML Model page later says <i>no model</i>, create one with:"])
S.append(Preformatted(".\\venv\\Scripts\\python.exe -m ml.train", CODE))
csteps(["<b>Start the backend.</b> Leave this window open while you use the application:"])
S.append(Preformatted(".\\venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000", CODE))
csteps(["<b>Check it.</b> The window shows <i>Application startup complete</i>. Open a browser and go to <b>http://localhost:8000/health</b>: it must show <b>{\"status\":\"ok\"}</b>. The page <b>http://localhost:8000/docs</b> lists every API (useful to show an examiner)."])
tip("<b>Mac / Linux:</b> use <b>python3 -m venv venv</b>, then <b>source venv/bin/activate</b>, and afterwards write <b>python</b> instead of <b>.\\venv\\Scripts\\python.exe</b>; use <b>cp</b> instead of <b>copy</b>, and <b>/</b> instead of <b>\\</b> in paths. Everything else is the same.")
h2c("17.5 Set up and start the frontend (the web pages)")
p("Open a <b>second</b> PowerShell window (the first one is busy running the backend).")
csteps(["Go to the frontend folder and create its settings file:"])
S.append(Preformatted("cd D:\\sithara\\frontend\ncopy .env.example .env", CODE))
csteps(["Open <b>.env</b> (type <b>notepad .env</b>). It must contain <b>VITE_API_URL=http://localhost:8000</b>. Save and close.",
       "Install the web packages (3 to 5 minutes, needs internet):"])
S.append(Preformatted("npm install", CODE))
csteps(["Start the web application:"])
S.append(Preformatted("npm run dev", CODE))
csteps(["The window shows <b>Local: http://localhost:5178/</b>. Open that address in Chrome or Edge. The ClaimGuard login page appears."])
h2c("17.6 First check: is everything working?")
table([["#", "Do this", "You must see"],
       ["1", "Open http://localhost:5178 and click Register. Create a customer account.", "A message that the account is created; the customer dashboard opens."],
       ["2", "Sign out. Sign in with the <b>admin</b> account made in 17.4.", "The Administrator overview page with the left menu (Claims Review, Companies, ML Model ...)."],
       ["3", "Admin > ML Model.", "A live model <b>v1</b> with its accuracy numbers."],
       ["4", "Sign in as the customer. Add a family member, a policy, then submit a claim with a bill picture.", "The claim is saved. Reviewer / admin see its AI risk score; the customer does not."],
       ["5", "Sign in as admin > Claims Review > open the claim.", "Risk score, the reasons, and the Approve / Reject buttons."]], [8, 90, 72])
p("If all five work, the new computer is ready. Chapter 7 contains the full acceptance checklist.")
h2c("17.7 Move your existing data from the old computer (optional)")
p("A new install starts <b>empty</b>. To bring the old users, policies and claims, do the following. If you do this, skip the <b>create_admin</b> step (17.4 step 6) because the accounts come with the data.")
csteps(["<b>On the old computer</b>, in PowerShell, make a backup of the database (type the MySQL password when asked). If the command is not found, use the full path: <b>\"C:\\Program Files\\MySQL\\MySQL Server 8.0\\bin\\mysqldump.exe\"</b>:"])
S.append(Preformatted("mysqldump -u root -p insurance_ai > insurance_ai_backup.sql", CODE))
csteps(["Copy two things to the new computer with a pen-drive: the file <b>insurance_ai_backup.sql</b> and the folder <b>backend\\uploads</b> (the uploaded bills and documents).",
       "<b>On the new computer</b>, after step 17.4 step 4 (the .env file), create the empty database and load the backup:"])
S.append(Preformatted("mysql -u root -p -e \"CREATE DATABASE IF NOT EXISTS insurance_ai\"\nmysql -u root -p insurance_ai < insurance_ai_backup.sql", CODE))
csteps(["Put the copied <b>uploads</b> folder inside <b>D:\\sithara\\backend</b> (replace the empty one), then run the eight setup files of 17.4 step 5 once more: they only add what is missing and are safe to repeat."])
h2c("17.8 Every day: start and stop")
table([["Action", "How"],
       ["Start", "Make sure the MySQL service is running. Window 1: <b>cd D:\\sithara\\backend</b> then <b>.\\venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000</b>. Window 2: <b>cd D:\\sithara\\frontend</b> then <b>npm run dev</b>. Open http://localhost:5178."],
       ["Stop", "Click in each window and press <b>Ctrl + C</b>, then close the window."],
       ["Update to the newest code", "<b>cd D:\\sithara</b> then <b>git pull</b>. If the update added new files in the database folder, run them with run_sql.py (safe to repeat). If packages changed, repeat the pip install and npm install commands."],
       ["Make an installable web build (optional)", "<b>cd D:\\sithara\\frontend</b> then <b>npm run build</b>. The ready files appear in the <b>dist</b> folder."]], [42, 128])
h2c("17.9 If something goes wrong")
table([["What you see", "Reason", "What to do"],
       ["'python' or 'git' or 'node' is not recognized", "The program is not installed, or the terminal was open during installation.", "Install it (17.1), tick Add to PATH for Python, close the terminal and open a new one."],
       ["Running scripts is disabled on this system", "Windows blocks script files.", "This guide does not use activate, so use the commands exactly as written (.\\venv\\Scripts\\python.exe ...). Or run: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned."],
       ["pip install shows ERROR ... building wheel / No matching distribution", "Python version is too new or too old, or internet dropped.", "Install Python 3.12 or 3.13 (64-bit), delete the venv folder and repeat steps 2 and 3. Check the internet."],
       ["Access denied for user 'root'@'localhost'", "DB_PASSWORD in backend\\.env is wrong.", "Open backend\\.env, correct the MySQL password, save, stop the backend (Ctrl + C) and start it again."],
       ["Can't connect to MySQL server on 'localhost'", "The MySQL service is stopped.", "services.msc > MySQL80 > Start (17.3)."],
       ["Unknown database 'insurance_ai'", "schema.sql was not run.", "Run the first file of 17.4 step 5, then the rest."],
       ["WinError 10013 / address already in use (port 8000), or Port 5178 is already in use", "An older copy of the program is still running.", "Close the old windows. Or find and stop it: <b>netstat -ano | findstr :8000</b>, then <b>taskkill /PID number /F</b> (use the last number of the line). Same for 5178."],
       ["Login page shows 'Network Error' or the page is blank", "The backend is not running, or VITE_API_URL / FRONTEND_ORIGIN is wrong.", "Open http://localhost:8000/health. If it fails, start the backend. Check that frontend\\.env has VITE_API_URL=http://localhost:8000 and backend\\.env has FRONTEND_ORIGIN=http://localhost:5178, then restart both."],
       ["Everyone is signed out after each restart", "JWT_SECRET is empty in backend\\.env.", "Put a long random value (17.4 step 4)."],
       ["The first bill / document upload is slow", "The OCR engine loads for the first time.", "Wait about 10 to 20 seconds; later uploads are fast."],
       ["Forgot-password email is not received", "No email (SMTP) is set; emails are only recorded.", "Admin > System Settings > Email: enter the SMTP details (Gmail needs an App Password), save and send a test email. Without SMTP, open Admin > System Settings > View email outbox."],
       ["MemoryError or 'not enough disk space'", "The computer is short of memory or the C: drive is nearly full.", "Close other programs and free at least 2 GB on drive C. Restart the backend."]], [52, 50, 68])
tip("Keep the two PowerShell windows open while you present. If the page looks wrong after an update, press <b>Ctrl + F5</b> in the browser to reload it fully.")

# =============================================================== 18
pb()
h1("18. Easy start guide for beginners (no computer knowledge needed)")
p("This chapter is written for a person who has <b>never</b> installed a program like this. Follow the steps in order, exactly as written, and do not skip any. "
  "Each step says <b>what to do</b> and <b>what you will see</b>. The whole job takes about <b>40 to 60 minutes the first time</b> (most of it is waiting for downloads). "
  "After that, using the application takes <b>two double-clicks</b>.")
table([["Words used here", "Meaning"],
       ["Click / Double-click", "Press the left mouse button once / twice quickly."],
       ["Folder", "A place on the computer that holds files (like a drawer)."],
       ["Black window", "A command window. The application works inside it. <b>Do not close it</b> while you use the application."],
       ["Browser", "Google Chrome or Microsoft Edge, the program you use to open websites."]], [45, 125])
h2c("18.1 Before you start: what you need")
bl(["A Windows 10 or Windows 11 computer or laptop.",
    "<b>Internet</b> for the first installation (about 1.5 GB of downloads).",
    "About <b>5 GB of free space</b> on the disk, and at least 4 GB of memory (RAM).",
    "The ClaimGuard project folder. Your supplier gives it as a <b>ZIP file / pen-drive</b> (easiest), or you download it from GitHub (18.7).",
    "A pen and paper: you will write down <b>two passwords</b>: the MySQL password (18.2) and the admin password (18.4)."])
warn("Use an account that is an <b>Administrator</b> on the computer, otherwise Windows may refuse to install programs. If Windows asks <i>Do you want to allow this app to make changes?</i>, click <b>Yes</b>.")
h2c("18.2 Install four free programs (one time only)")
p("Install them in this order. After each one, click <b>Next</b> or <b>Install</b> and wait. <b>Do not change the other options</b> unless this guide tells you.")
h3("Program 1 of 4: Python")
csteps(["Open the browser and go to <b>python.org/downloads</b>.",
        "Click the big yellow button <b>Download Python 3.12.x</b> (any 3.12 or 3.13 is fine). Wait for the file to download, then open it.",
        "<b>Very important:</b> on the first screen, at the bottom, tick the box <b>Add python.exe to PATH</b>.",
        "Click <b>Install Now</b>, then <b>Yes</b>, wait, and click <b>Close</b> when it says <i>Setup was successful</i>."])
h3("Program 2 of 4: Node.js")
csteps(["Go to <b>nodejs.org</b> and click the button marked <b>LTS</b> (Recommended).",
        "Open the downloaded file and click <b>Next</b> on every screen, tick <i>I accept the terms</i> once, then <b>Install</b> and <b>Finish</b>."])
h3("Program 3 of 4: Git")
csteps(["Go to <b>git-scm.com</b> and click <b>Download for Windows</b>.",
        "Open the file and click <b>Next</b> on every screen until <b>Install</b>, then <b>Finish</b>."])
h3("Program 4 of 4: MySQL (the database that stores all the data)")
csteps(["Go to <b>dev.mysql.com/downloads/installer</b>. Click the <b>second, bigger download button</b> (the file name starts with mysql-installer-community and is about 400 MB).",
        "On the next page click the small link <b>No thanks, just start my download</b>. Open the downloaded file.",
        "Choose <b>Server only</b> and click <b>Next</b>, then <b>Execute</b>, wait until the tick appears, then <b>Next</b>.",
        "Keep clicking <b>Next</b> until you reach the page <b>Accounts and Roles</b>. Type a password in <b>MySQL Root Password</b> and again in <b>Repeat Password</b>.",
        "<b>WRITE THIS PASSWORD ON PAPER.</b> You need it in step 18.4. (Suggestion: a simple one you will remember, without spaces.)",
        "Click <b>Next</b> until <b>Execute</b>, click <b>Execute</b>, wait, then click <b>Finish</b>. Leave the box <i>Start MySQL Server at System Startup</i> ticked."])
tip("If the MySQL installer shows a message about missing <i>Visual C++</i> or <i>.NET</i>, click <b>Execute</b> or <b>Install</b> next to it and let it install first, then continue.")
csteps(["<b>Restart the computer now</b> (Start menu, Power, Restart). This is required so that Windows finds the new programs."])
h2c("18.3 Put the ClaimGuard folder on the computer")
csteps(["Insert the pen-drive, or find the ZIP file you were given.",
        "Create the folder <b>D:\\sithara</b> if you have a D drive; otherwise use <b>C:\\sithara</b>. (Open This PC, open the drive, right-click an empty space, choose New, then Folder, and name it <b>sithara</b>.)",
        "If you have a ZIP file: right-click it, choose <b>Extract All</b>, choose the folder <b>sithara</b> and click <b>Extract</b>. If you have a pen-drive folder: copy everything inside it into <b>sithara</b>.",
        "Open the <b>sithara</b> folder. You must see the folders <b>backend</b>, <b>frontend</b>, <b>database</b>, <b>docs</b> and three files <b>setup.bat</b>, <b>start.bat</b>, <b>stop.bat</b>. If you only see one more folder inside, open it: the files are in there, and <b>that</b> is your project folder."])
warn("Do not keep the project in a folder inside <i>Downloads</i> or <i>Desktop</i> with a very long name, and do not put it in OneDrive. Use the short folder <b>sithara</b> as above.")
h2c("18.4 First-time setup (double-click setup.bat)")
csteps(["In the project folder, <b>double-click setup.bat</b>.",
        "If Windows shows a blue box <i>Windows protected your PC</i>, click <b>More info</b>, then <b>Run anyway</b>. This is normal for a file made by the developer.",
        "A black window opens and shows steps <b>[1/6]</b> to <b>[6/6]</b>. It prints a lot of text. <b>This is normal. Wait.</b> Steps 2 and 6 are slow (5 to 20 minutes each).",
        "At step <b>[3/6]</b> it asks questions. For <i>MySQL host</i>, <i>port</i> and <i>user</i> just press <b>Enter</b> each time. For <i>MySQL password</i> <b>type the password from paper</b> and press Enter. (Nothing appears while you type: this is normal.)",
        "At step <b>[5/6]</b> it asks <i>Create an admin / reviewer account now? (Y/N)</i>. Type <b>Y</b> and press Enter. Then answer: <b>Role</b>: type <b>admin</b>; <b>Full name</b>; <b>Email</b>; <b>Mobile</b>: 10 digits; <b>Password</b>: at least 10 characters with letters and numbers (nothing shows while typing). <b>Write the admin email and password on paper.</b>",
        "When you see <b>Setup finished. Now double-click start.bat</b>, press any key. The window closes."])
tip("You may run setup.bat again at any time; it never deletes data. If it stops with <b>[ERROR]</b>, read the message in the black window, find it in the table of 18.9, fix it and double-click setup.bat again.")
h2c("18.5 Start the application (every day)")
csteps(["Make sure the computer has been on for a minute (MySQL starts by itself).",
        "<b>Double-click start.bat.</b> Two black windows open (<i>ClaimGuard Backend</i> and <i>ClaimGuard Frontend</i>). <b>Do not close them.</b>",
        "After about 15 seconds the browser opens the page <b>http://localhost:5178</b> and you see the <b>ClaimGuard login page</b>.",
        "If the page is blank or says it cannot be reached, wait 20 seconds and press the <b>F5</b> key. (The program needs a few seconds to wake up.)"])
h2c("18.6 Use the application for the first time")
table([["Step", "What to do", "What you will see"],
       ["1", "On the login page type the <b>admin email and password</b> you wrote down in 18.4, and click <b>Sign in</b>.", "The Administrator overview page with a menu on the left."],
       ["2", "To act as a customer: click the round name at the top right, choose <b>Sign out</b>, then click <b>Register</b> and create a customer account (name, email, mobile, password).", "The customer dashboard."],
       ["3", "Click <b>Family Members</b>, <b>My Policies</b> and add a policy (the form shows the coverage left). Then click <b>My Claims</b> and <b>Submit claim</b>.", "The claim appears in the list as Pending or Under Review."],
       ["4", "Sign out, sign in as admin, click <b>Claims Review</b> and open the claim.", "The AI risk score, the reasons, and the Approve / Reject buttons."]], [14, 100, 56])
p("The rest of this manual (chapters 2 to 5) explains every page.")
h2c("18.7 Stop, and next time")
bl(["<b>To stop:</b> double-click <b>stop.bat</b>. (Or close the two black windows.) Your data stays safe in MySQL.",
    "<b>Next day:</b> only <b>start.bat</b> is needed. Do not run setup.bat again.",
    "<b>Get the newest version</b> of the project: your supplier sends a new ZIP; copy it over the old files, but <b>do not delete</b> the folders <b>backend\\venv</b>, <b>frontend\\node_modules</b>, <b>backend\\uploads</b> and the file <b>backend\\.env</b>, then double-click setup.bat once.",
    "<b>Download from GitHub instead of a ZIP:</b> open PowerShell, type <b>cd D:\\</b>, press Enter, then <b>git clone https://github.com/Sbt23s/sithara.git</b> and press Enter. The folder <b>sithara</b> is created. (If GitHub asks for a sign-in, the project is private: ask your supplier for access or for the ZIP.)"])
h2c("18.8 Look after your data")
bl(["All customers, policies, claims and settings are stored in the MySQL database on this computer. Uploaded bills are in <b>backend\\uploads</b>.",
    "<b>Backup once a week:</b> copy the folder <b>backend\\uploads</b> to a pen-drive, and ask your supplier for the one-line database backup command (chapter 17.7).",
    "Never delete the <b>backend\\.env</b> file: it holds the database password and the secret key.",
    "Keep the admin password private. Create separate <b>reviewer</b> accounts for staff who check claims (Administrator guide, chapter 5)."])
h2c("18.9 If something goes wrong")
table([["What you see", "What to do"],
       ["Windows says <i>Windows protected your PC</i>", "Click <b>More info</b>, then <b>Run anyway</b>."],
       ["<i>[ERROR] Python is not installed</i> or <i>version is not supported</i>", "Install Python 3.12 (18.2, program 1) and tick <b>Add python.exe to PATH</b>. Restart the computer. Double-click setup.bat again."],
       ["<i>[ERROR] Node.js is not installed</i>", "Install Node.js LTS (program 2), restart the computer, run setup.bat again."],
       ["<i>Access denied for user 'root'</i>", "The MySQL password you typed was wrong. Open the file <b>backend\\.env</b> with Notepad (right-click, Open with, Notepad), correct the line <b>DB_PASSWORD=...</b>, save, and run setup.bat (or start.bat) again."],
       ["<i>Can't connect to MySQL server</i>", "MySQL is not running. Press <b>Windows + R</b>, type <b>services.msc</b>, press Enter, find <b>MySQL80</b>, right-click it and choose <b>Start</b>."],
       ["The browser shows <i>This site can't be reached</i> or a blank page", "Check that the two black windows are still open. Wait 20 seconds and press <b>F5</b>. If a window shows red error lines, double-click <b>stop.bat</b> then <b>start.bat</b>."],
       ["The page shows <i>Network Error</i> at login", "The backend window is closed or has stopped. Close everything with <b>stop.bat</b> and start again with <b>start.bat</b>."],
       ["<i>Port already in use</i> / <i>WinError 10013</i>", "An old copy is still running. Double-click <b>stop.bat</b>, wait 5 seconds, then <b>start.bat</b>. If it repeats, restart the computer."],
       ["Setup stops during the long download", "Check the internet, then double-click setup.bat again. It continues where it stopped."],
       ["The first bill upload is slow", "Normal for the first time (10 to 20 seconds)."],
       ["Anything else", "Take a <b>photo of the screen</b> including the black window text and send it to your supplier."]], [62, 108])
tip("Quick summary to stick near the computer: <b>1. Double-click start.bat. 2. Wait for the browser. 3. Sign in. 4. When finished, double-click stop.bat.</b>")

def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 8); c.setFillColor(GREY)
    c.drawString(20 * mm, 10 * mm, "ClaimGuard User Manual v1.5")
    c.drawRightString(190 * mm, 10 * mm, "Page %d" % d.page); c.restoreState()

SimpleDocTemplate(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm, bottomMargin=17 * mm,
                  title="ClaimGuard User Manual", author="ClaimGuard").build(S, onFirstPage=footer, onLaterPages=footer)
print("ok", OUT, os.path.getsize(OUT) // 1024, "KB")
