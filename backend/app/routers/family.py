from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from app.validation import Name, Relation
from app.db import execute, query
from app.security import current_user

router = APIRouter(prefix="/family", tags=["family"])


class MemberIn(BaseModel):
    full_name: Name
    relation: Relation
    date_of_birth: Optional[date] = None

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v):
        if v is not None:
            if v > date.today():
                raise ValueError("cannot be in the future")
            if v.year < date.today().year - 120:
                raise ValueError("is not realistic (more than 120 years ago)")
        return v


@router.get("")
def list_members(user=Depends(current_user)):
    return query(
        """SELECT m.*, COUNT(p.id) AS policy_count
           FROM family_members m
           LEFT JOIN insurance_policies p ON p.member_id = m.id
           WHERE m.user_id=%s
           GROUP BY m.id ORDER BY m.id""", (user["id"],))


@router.post("", status_code=201)
def add_member(d: MemberIn, user=Depends(current_user)):
    mid = execute(
        "INSERT INTO family_members (user_id,full_name,relation,date_of_birth) VALUES (%s,%s,%s,%s)",
        (user["id"], d.full_name, d.relation, d.date_of_birth))
    return {"id": mid}


@router.put("/{mid}")
def update_member(mid: int, d: MemberIn, user=Depends(current_user)):
    if not query("SELECT id FROM family_members WHERE id=%s AND user_id=%s", (mid, user["id"]), one=True):
        raise HTTPException(404, "Member not found")
    execute("UPDATE family_members SET full_name=%s, relation=%s, date_of_birth=%s WHERE id=%s",
            (d.full_name, d.relation, d.date_of_birth, mid))
    return {"ok": True}


@router.delete("/{mid}")
def delete_member(mid: int, user=Depends(current_user)):
    m = query("SELECT relation FROM family_members WHERE id=%s AND user_id=%s", (mid, user["id"]), one=True)
    if not m:
        raise HTTPException(404, "Member not found")
    if m["relation"] == "Self":
        raise HTTPException(400, "Account holder cannot be deleted")
    execute("DELETE FROM family_members WHERE id=%s", (mid,))
    return {"ok": True}