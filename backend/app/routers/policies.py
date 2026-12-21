from datetime import date
from typing import Literal, Optional
import os, uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, field_validator, model_validator
from app.validation import PolicyNo, _name, _text, _vehicle
from app.db import execute, query
from app.security import current_user

router = APIRouter(tags=["policies"])


class PolicyIn(BaseModel):
    member_id: int
    company_id: int
    policy_type: Literal["Life", "Health", "Vehicle", "Property"]
    policy_number: PolicyNo
    start_date: date
    end_date: date
    premium_amount: float = Field(gt=0, le=1e9)
    coverage_amount: float = Field(gt=0, le=1e10)
    premium_frequency: Literal["Monthly", "Quarterly", "Half-yearly", "Yearly"] = "Yearly"
    nominee: Optional[str] = Field(None, max_length=100)
    vehicle_number: Optional[str] = Field(None, max_length=20)
    property_address: Optional[str] = Field(None, max_length=255)

    @field_validator("nominee", mode="before")
    @classmethod
    def _nominee(cls, v):
        v = (v or "").strip()
        return _name(v) if v else None

    @field_validator("vehicle_number", mode="before")
    @classmethod
    def _veh(cls, v):
        v = (v or "").strip()
        return _vehicle(v) if v else None

    @field_validator("property_address", mode="before")
    @classmethod
    def _addr(cls, v):
        v = _text((v or "")) if v else ""
        if v and len(v) < 5:
            raise ValueError("must be at least 5 characters")
        return v or None

    @model_validator(mode="after")
    def _rules(self):
        if self.start_date.year < 1990:
            raise ValueError("Start date is too old (before 1990)")
        if self.end_date <= self.start_date:
            raise ValueError("End date must be after the start date")
        if (self.end_date - self.start_date).days > 365 * 100:
            raise ValueError("Policy period cannot be longer than 100 years")
        if self.premium_amount > self.coverage_amount:
            raise ValueError("Premium per instalment cannot be more than the coverage amount - please check both amounts")
        return self


def fetch_policies(user_id: int):
    rows = query(
        """SELECT p.*, m.full_name AS member_name, m.relation,
                  c.name AS company_name, c.verification_status,
                  COALESCE((SELECT SUM(cl.claim_amount) FROM policy_claims cl
                            WHERE cl.policy_id = p.id AND cl.status = 'Approved'), 0) AS claimed_amount
           FROM insurance_policies p
           JOIN family_members m ON m.id = p.member_id
           JOIN insurance_companies c ON c.id = p.company_id
           WHERE m.user_id=%s
           ORDER BY p.end_date""", (user_id,)) or []
    today = date.today()
    for r in rows:
        r["status"] = "Active" if r["end_date"] >= today else "Expired"
        r["days_to_expiry"] = (r["end_date"] - today).days
        r["years_running"] = round((today - r["start_date"]).days / 365, 1)
        if r["policy_type"] == "Life":
            r["remaining_coverage"] = None
        else:
            r["remaining_coverage"] = float(r["coverage_amount"]) - float(r["claimed_amount"])
    return rows


@router.post("/policies/extract")
async def extract_policy(document: UploadFile = File(...), user=Depends(current_user)):
    """Reads a policy PDF/photo and returns the values it found. NOTHING is saved here:
    the customer checks the pre-filled form and saves it through POST /policies."""
    from app import ocr as ocr_engine
    from app.routers.claims import read_upload, UPLOAD_DIR
    ext, content = await read_upload(document)
    tmp = os.path.join(UPLOAD_DIR, f"tmp-{uuid.uuid4().hex}{ext}")
    with open(tmp, "wb") as fh:
        fh.write(content)
    try:
        comps = query("SELECT id, name FROM insurance_companies") or []
        res = await run_in_threadpool(ocr_engine.analyze_policy, tmp, comps)
    finally:
        os.remove(tmp)
    return res


@router.get("/policies")
def list_policies(user=Depends(current_user)):
    return fetch_policies(user["id"])


@router.post("/policies", status_code=201)
def add_policy(d: PolicyIn, user=Depends(current_user)):
    if not query("SELECT id FROM family_members WHERE id=%s AND user_id=%s", (d.member_id, user["id"]), one=True):
        raise HTTPException(404, "Family member not found")
    if not query("SELECT id FROM insurance_companies WHERE id=%s", (d.company_id,), one=True):
        raise HTTPException(404, "Company not found")
    if d.end_date <= d.start_date:
        raise HTTPException(400, "End date must be after start date")
    if query("SELECT id FROM insurance_policies WHERE policy_number=%s", (d.policy_number,), one=True):
        raise HTTPException(409, "Policy number already exists")
    pid = execute(
        """INSERT INTO insurance_policies
           (member_id,company_id,policy_type,policy_number,start_date,end_date,
            premium_amount,coverage_amount,nominee,vehicle_number,property_address,premium_frequency)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (d.member_id, d.company_id, d.policy_type, d.policy_number, d.start_date, d.end_date,
         d.premium_amount, d.coverage_amount, d.nominee, d.vehicle_number, d.property_address, d.premium_frequency))
    execute("INSERT INTO notifications (user_id, title, message) VALUES (%s,%s,%s)",
            (user["id"], "Policy added", f"Policy {d.policy_number} ({d.policy_type}) was added to your account."))
    return {"id": pid}


@router.put("/policies/{pid}")
def edit_policy(pid: int, d: PolicyIn, user=Depends(current_user)):
    cur = query("""SELECT p.* FROM insurance_policies p JOIN family_members m ON m.id = p.member_id
                   WHERE p.id=%s AND m.user_id=%s""", (pid, user["id"]), one=True)
    if not cur:
        raise HTTPException(404, "Policy not found")
    if not query("SELECT id FROM family_members WHERE id=%s AND user_id=%s", (d.member_id, user["id"]), one=True):
        raise HTTPException(404, "Family member not found")
    if not query("SELECT id FROM insurance_companies WHERE id=%s", (d.company_id,), one=True):
        raise HTTPException(404, "Company not found")
    if d.end_date <= d.start_date:
        raise HTTPException(400, "End date must be after start date")
    if query("SELECT id FROM insurance_policies WHERE policy_number=%s AND id<>%s", (d.policy_number, pid), one=True):
        raise HTTPException(409, "Policy number already exists")
    claims = query("""SELECT COUNT(*) AS n, COALESCE(SUM(CASE WHEN status='Approved' THEN claim_amount END),0) AS approved,
                             MIN(incident_date) AS first_d, MAX(incident_date) AS last_d
                      FROM policy_claims WHERE policy_id=%s""", (pid,), one=True)
    if claims["n"]:
        if d.policy_type != cur["policy_type"]:
            raise HTTPException(400, "Policy type cannot be changed after claims exist")
        if float(d.coverage_amount) < float(claims["approved"]):
            raise HTTPException(400, "Sum assured cannot be lower than already approved claims")
        if d.start_date > claims["first_d"] or d.end_date < claims["last_d"]:
            raise HTTPException(400, "Policy dates must still cover the existing claims")
    execute("""UPDATE insurance_policies SET member_id=%s, company_id=%s, policy_type=%s, policy_number=%s,
               start_date=%s, end_date=%s, premium_amount=%s, coverage_amount=%s, nominee=%s,
               vehicle_number=%s, property_address=%s, premium_frequency=%s WHERE id=%s""",
            (d.member_id, d.company_id, d.policy_type, d.policy_number, d.start_date, d.end_date,
             d.premium_amount, d.coverage_amount, d.nominee, d.vehicle_number, d.property_address,
             d.premium_frequency, pid))
    from app.audit import log_action
    log_action(user["id"], "policy_edited", "policy", pid)
    return {"ok": True}


@router.delete("/policies/{pid}")
def delete_policy(pid: int, user=Depends(current_user)):
    if not query("""SELECT p.id FROM insurance_policies p
                    JOIN family_members m ON m.id = p.member_id
                    WHERE p.id=%s AND m.user_id=%s""", (pid, user["id"]), one=True):
        raise HTTPException(404, "Policy not found")
    execute("DELETE FROM insurance_policies WHERE id=%s", (pid,))
    return {"ok": True}


@router.get("/companies", dependencies=[Depends(current_user)])
def companies():
    return query("SELECT * FROM insurance_companies ORDER BY name")