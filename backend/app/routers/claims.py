import hashlib
import json
import re
import math
import os
import uuid
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from app import nlp, ocr as ocr_engine
from app import settings as cfg
from ml.predict import TYPE_CODE, predict
from app.db import execute, query
from app.security import current_user
from app.routers.policies import fetch_policies

router = APIRouter(prefix="/claims", tags=["claims"])

UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED = {".pdf", ".jpg", ".jpeg", ".png"}
MAGIC = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8"}

CLAIM_SELECT = """SELECT cl.id, cl.policy_id, cl.claim_amount, cl.reason, cl.incident_date,
                         cl.status, cl.reviewer_note, cl.created_at,
                         (cl.document_path IS NOT NULL) AS has_document,
                         p.policy_number, p.policy_type, m.full_name AS member_name
                  FROM policy_claims cl
                  JOIN insurance_policies p ON p.id = cl.policy_id
                  JOIN family_members m ON m.id = p.member_id"""


async def read_upload(document: UploadFile):
    """Validate a claim document and return (ext, bytes). Any picture is converted to a normal JPG."""
    from app.imaging import is_image_name, to_jpg, FRIENDLY
    ext = os.path.splitext(document.filename or "")[1].lower()
    if ext != ".pdf" and not is_image_name(document.filename):
        raise HTTPException(400, f"Only {FRIENDLY} files are allowed")
    content = await document.read()
    if not content:
        raise HTTPException(400, "The file is empty")
    if len(content) > cfg.get("max_upload_mb") * 1024 * 1024:
        raise HTTPException(400, f"File is larger than {cfg.get('max_upload_mb')} MB")
    if ext == ".pdf":
        if not content.startswith(b"%PDF"):
            raise HTTPException(400, "This file is not a real PDF")
        return ".pdf", content
    return ".jpg", await run_in_threadpool(to_jpg, content)


def normalize_invoice(v):
    v = re.sub(r"[^A-Z0-9/\-]", "", (v or "").upper())
    return v if len(v) >= 3 else None


@router.post("/ocr")
async def ocr_preview(document: UploadFile = File(...), policy_id: Optional[int] = Form(None), user=Depends(current_user)):
    """Real-time reading of a bill: lets the form pre-fill amount/date before the claim is submitted."""
    if not cfg.get("ocr_enabled"):
        raise HTTPException(409, "Document reading is switched off by the administrator")
    ext, content = await read_upload(document)
    policy = next((p for p in fetch_policies(user["id"]) if p["id"] == policy_id), None) if policy_id else None
    tmp = os.path.join(UPLOAD_DIR, f"tmp-{uuid.uuid4().hex}{ext}")
    with open(tmp, "wb") as fh:
        fh.write(content)
    try:
        res = await run_in_threadpool(ocr_engine.analyze, tmp, policy["policy_number"] if policy else None,
                                      policy["member_name"] if policy else None)
    finally:
        os.remove(tmp)
    return res


@router.get("")
def my_claims(user=Depends(current_user)):
    return query(CLAIM_SELECT + " WHERE m.user_id=%s ORDER BY cl.id DESC", (user["id"],)) or []


@router.get("/{claim_id}")
def claim_detail(claim_id: int, user=Depends(current_user)):
    row = query(CLAIM_SELECT + " WHERE cl.id=%s AND m.user_id=%s", (claim_id, user["id"]), one=True)
    if not row:
        raise HTTPException(404, "Claim not found")
    return row


@router.get("/{claim_id}/document")
def claim_document(claim_id: int, user=Depends(current_user)):
    row = query("""SELECT cl.document_path FROM policy_claims cl
                   JOIN insurance_policies p ON p.id = cl.policy_id
                   JOIN family_members m ON m.id = p.member_id
                   WHERE cl.id=%s AND m.user_id=%s""", (claim_id, user["id"]), one=True)
    if not row or not row["document_path"]:
        raise HTTPException(404, "Document not found")
    path = os.path.join(UPLOAD_DIR, row["document_path"])
    if not os.path.isfile(path):
        raise HTTPException(404, "File missing on server")
    return FileResponse(path, filename=f"claim-{claim_id}{os.path.splitext(path)[1]}")


@router.post("", status_code=201)
async def submit_claim(
    policy_id: int = Form(...),
    claim_amount: float = Form(..., gt=0, le=1e9),
    reason: str = Form(..., min_length=5, max_length=500),
    incident_date: date = Form(...),
    document: Optional[UploadFile] = File(None),
    invoice_no: Optional[str] = Form(None, max_length=60),
    user=Depends(current_user),
):
    if invoice_no and invoice_no.strip() and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\-/ ]{2,59}", invoice_no.strip()):
        raise HTTPException(400, "Invoice number can contain only letters, numbers, - and / (3 to 60 characters)")
    # 1. policy must belong to this user
    policy = next((p for p in fetch_policies(user["id"]) if p["id"] == policy_id), None)
    if not policy:
        raise HTTPException(404, "Policy not found")

    # 2. business rules
    if not math.isfinite(claim_amount) or claim_amount < 1:
        raise HTTPException(400, "Claim amount must be at least Rs. 1")
    claim_amount = round(claim_amount, 2)
    reason = reason.strip()
    if len(reason) < 5:
        raise HTTPException(400, "Reason must be at least 5 characters")
    if incident_date > date.today():
        raise HTTPException(400, "Incident date cannot be in the future")
    if not (policy["start_date"] <= incident_date <= policy["end_date"]):
        raise HTTPException(400, "Incident date is outside the policy period")

    if policy["remaining_coverage"] is None:          # Life: sum assured is not reduced
        available = float(policy["coverage_amount"])
        if claim_amount > available:
            raise HTTPException(400, "Claim exceeds the sum assured")
    else:                                             # Health / Vehicle / Property
        pending = (query("""SELECT COALESCE(SUM(claim_amount),0) AS s FROM policy_claims
                            WHERE policy_id=%s AND status IN ('Pending','Under Review')""",
                         (policy_id,), one=True) or {"s": 0})["s"]
        available = policy["remaining_coverage"] - float(pending)
        if claim_amount > available:
            raise HTTPException(400, f"Claim exceeds available coverage (Rs. {max(available, 0):,.0f})")

    # 3. optional supporting document
    saved_name, ocr_result, ocr_findings, ocr_mismatch = None, None, [], False
    file_hash = None
    if document is not None and document.filename:
        ext, content = await read_upload(document)
        file_hash = hashlib.sha256(content).hexdigest()
        saved_name = f"{uuid.uuid4().hex}{ext}"
        with open(os.path.join(UPLOAD_DIR, saved_name), "wb") as fh:
            fh.write(content)
        if cfg.get("ocr_enabled"):
            ocr_result = await run_in_threadpool(ocr_engine.analyze, os.path.join(UPLOAD_DIR, saved_name),
                                                 policy["policy_number"], policy["member_name"])
            ocr_findings, ocr_mismatch = ocr_engine.cross_check(ocr_result, claim_amount, incident_date)

    # 3b. invoice / bill number (typed by the customer, else read from the document) -> duplicate check
    inv = normalize_invoice(invoice_no) or normalize_invoice((ocr_result or {}).get("bill_no"))
    dup_invoice = query("SELECT id FROM policy_claims WHERE invoice_no=%s ORDER BY id LIMIT 1", (inv,), one=True) if inv else None

    dup_file = query("SELECT id FROM policy_claims WHERE file_hash=%s ORDER BY id LIMIT 1", (file_hash,), one=True) if file_hash else None
    nlp_res = nlp.analyze_description(reason, policy["policy_type"], incident_date)

    # 4. ML fraud risk analysis
    history = query("""SELECT COUNT(*) AS n, MAX(incident_date) AS last_date
                       FROM policy_claims WHERE policy_id=%s""", (policy_id,), one=True) or {"n": 0, "last_date": None}
    duplicate = query("""SELECT id FROM policy_claims
                         WHERE policy_id=%s AND claim_amount=%s
                           AND created_at >= NOW() - INTERVAL %s DAY LIMIT 1""",
                      (policy_id, claim_amount, cfg.get("duplicate_days")), one=True)
    features = {
        "claim_ratio": min(claim_amount / available, 1.0),
        "policy_age_days": max((incident_date - policy["start_date"]).days, 0),
        "prior_claims": int(history["n"]),
        "days_since_last": abs((incident_date - history["last_date"]).days) if history["last_date"] else 999,
        "company_unverified": 0 if policy["verification_status"] == "Verified" else 1,
        "type_code": TYPE_CODE[policy["policy_type"]],
        "duplicate": 1 if duplicate else 0,
    }
    result = predict(features, {k: cfg.get(k) for k in ("risk_low_max", "risk_medium_max", "anomaly_bonus", "score_scale")})
    for f in ocr_findings:
        result["reasons"].append("Document check: " + f)
    if ocr_mismatch:
        result["score"] = min(100, result["score"] + cfg.get("ocr_mismatch_points"))
    if dup_invoice:                                     # rule (not an ML feature, so existing models stay valid)
        result["score"] = min(100, result["score"] + cfg.get("duplicate_invoice_points"))
        result["reasons"].append(f"Invoice {inv} already used in claim #{dup_invoice['id']}")
    if dup_file and not dup_invoice:                     # the very same file was uploaded before
        result["score"] = min(100, result["score"] + cfg.get("duplicate_invoice_points"))
        result["reasons"].append(f"The same document file was already uploaded in claim #{dup_file['id']}")
    for f in nlp_res["findings"]:
        result["reasons"].append("Description check: " + f)
    if nlp_res["findings"] and "too short" not in nlp_res["findings"][0]:
        result["score"] = min(100, result["score"] + 10)
    if ocr_mismatch or dup_invoice or dup_file or nlp_res["findings"]:
        from ml.predict import level_for
        result["level"] = level_for(result["score"], cfg.get("risk_low_max"), cfg.get("risk_medium_max"))
    status = "Pending" if result["level"] == "Low" else "Under Review"

    # 5. save claim + prediction + notification
    cid = execute(
        """INSERT INTO policy_claims (policy_id, claim_amount, reason, incident_date, document_path, status, ocr_json, invoice_no, file_hash)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (policy_id, claim_amount, reason, incident_date, saved_name, status,
         json.dumps(ocr_result, default=str) if ocr_result else None, inv, file_hash))
    execute("""INSERT INTO fraud_predictions (claim_id, risk_score, risk_level, anomaly_flag, reasons, features, model_version, contributions)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (cid, result["score"], result["level"], result["anomaly"], json.dumps(result["reasons"]),
             json.dumps(result.get("features")), result.get("model_version"), json.dumps(result.get("contributions") or [])))
    execute("INSERT INTO notifications (user_id, title, message) VALUES (%s,%s,%s)",
            (user["id"], "Claim submitted", f"Claim #{cid} of Rs. {claim_amount:,.0f} received."))
    if result["level"] == "High":   # suspicious-activity alert for every active reviewer / admin
        for staff in query("SELECT id FROM users WHERE role IN ('reviewer','admin') AND is_active=1") or []:
            execute("INSERT INTO notifications (user_id, title, message) VALUES (%s,%s,%s)",
                    (staff["id"], "High-risk claim", f"Claim #{cid} (Rs. {claim_amount:,.0f}) needs detailed review."))
    return {"id": cid, "status": status}
