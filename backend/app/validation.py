"""Input validation shared by the whole API.
* Reusable field types (names, mobile, password, policy / vehicle numbers ...) that clean the value
  (trim spaces) and reject bad input with a plain-language reason.
* One handler that turns pydantic's technical 422 errors into short messages a customer can act on,
  e.g. "Mobile number must be exactly 10 digits and start with 6, 7, 8 or 9"."""
import re
from typing import Annotated
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, EmailStr, Field

_BAD_NAME = re.compile(r"[\d<>{}\[\]\\/@#$%^&*=+|~`_;:!?()\"]")
_COMMON = {"password", "password1", "12345678", "123456789", "qwerty123", "11111111", "abcd1234", "admin123", "welcome1", "iloveyou"}
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _name(v: str) -> str:
    v = re.sub(r"\s+", " ", v.strip())
    if len(v) < 2:
        raise ValueError("must be at least 2 characters")
    if not re.search(r"[^\W\d_]", v) or _BAD_NAME.search(v):
        raise ValueError("can contain only letters, spaces and . ' -")
    return v


def _mobile(v: str) -> str:
    v = v.strip().replace(" ", "")
    if not re.fullmatch(r"[6-9]\d{9}", v):
        raise ValueError("must be exactly 10 digits and start with 6, 7, 8 or 9")
    return v


def _password(v: str) -> str:
    if v != v.strip():
        raise ValueError("cannot start or end with a space")
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("must contain both letters and numbers")
    if v.lower() in _COMMON:
        raise ValueError("is too common - choose something harder to guess")
    return v


def _policy_no(v: str) -> str:
    v = v.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9\-/ ]{2,59}", v):
        raise ValueError("can contain only letters, numbers, - and / (3 to 60 characters)")
    return re.sub(r"\s+", " ", v)


def _vehicle(v: str) -> str:
    v = re.sub(r"[\s\-]+", "", v.strip().upper())
    if not (re.fullmatch(r"[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{1,4}", v) or re.fullmatch(r"\d{2}BH\d{4}[A-Z]{1,2}", v)):
        raise ValueError("is not a valid registration number (example: TN38AB1234)")
    return v


def _text(v: str) -> str:
    v = v.strip()
    if CONTROL.search(v):
        raise ValueError("contains characters that are not allowed")
    return v


def _lower(v: str) -> str:
    return v.strip().lower()


Name = Annotated[str, Field(max_length=100), AfterValidator(_name)]
Relation = Annotated[str, Field(max_length=30), AfterValidator(_name)]
Mobile = Annotated[str, Field(max_length=20), AfterValidator(_mobile)]
Password = Annotated[str, Field(min_length=8, max_length=72), AfterValidator(_password)]
PolicyNo = Annotated[str, Field(min_length=3, max_length=70), AfterValidator(_policy_no)]
VehicleNo = Annotated[str, Field(max_length=20), AfterValidator(_vehicle)]
Text = Annotated[str, AfterValidator(_text)]
Email = Annotated[EmailStr, AfterValidator(_lower)]

LABELS = {"full_name": "Full name", "email": "Email address", "mobile": "Mobile number", "password": "Password",
          "new_password": "New password", "current_password": "Current password", "policy_number": "Policy number",
          "start_date": "Start date", "end_date": "End date", "premium_amount": "Premium amount", "coverage_amount": "Coverage amount",
          "claim_amount": "Claim amount", "incident_date": "Incident date", "reason": "Reason", "date_of_birth": "Date of birth",
          "vehicle_number": "Vehicle number", "property_address": "Property address", "invoice_no": "Invoice number",
          "reference_no": "Reference number", "paid_on": "Payment date", "amount": "Amount", "relation": "Relation",
          "reviewer_note": "Reviewer note", "registration_no": "Registration number", "website": "Website", "notes": "Notes",
          "name": "Name", "nominee": "Nominee", "member_id": "Family member", "company_id": "Insurance company",
          "policy_id": "Policy", "message": "Message", "token": "Reset link", "to_email": "Email address", "policy_type": "Policy type"}


def _label(loc) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "form", "path")]
    key = parts[-1] if parts else "value"
    return LABELS.get(key, key.replace("_", " ").capitalize())


def friendly(err: dict) -> str:
    t, ctx, lab = err.get("type", ""), err.get("ctx") or {}, _label(err.get("loc", ()))
    if t == "missing":
        return f"{lab} is required"
    if t == "string_too_short":
        n = ctx.get("min_length", 1)
        return f"{lab} is required" if n <= 1 else f"{lab} must be at least {n} characters"
    if t == "too_long":
        return f"{lab} must be at most {ctx.get('max_length')} characters"
    if t == "too_short":
        return f"{lab} must be at least {ctx.get('min_length')} characters"
    if t == "string_too_long":
        return f"{lab} must be at most {ctx.get('max_length')} characters"
    if t == "string_pattern_mismatch":
        return f"{lab} is not in the expected format"
    if t in ("greater_than", "greater_than_equal"):
        g = ctx.get("gt", ctx.get("ge"))
        return f"{lab} must be greater than {g}" if t == "greater_than" else f"{lab} must be at least {g}"
    if t in ("less_than", "less_than_equal"):
        return f"{lab} must be at most {ctx.get('le', ctx.get('lt'))}"
    if t in ("float_parsing", "int_parsing", "float_type", "int_type", "decimal_parsing"):
        return f"{lab} must be a number"
    if t in ("date_parsing", "date_from_datetime_parsing", "date_type", "datetime_parsing"):
        return f"{lab} must be a valid date (YYYY-MM-DD)"
    if t == "literal_error":
        return f"{lab}: please choose one of the listed options"
    if t in ("bool_parsing", "bool_type"):
        return f"{lab} must be yes or no"
    if t == "json_invalid":
        return "The request is not valid. Please refresh the page and try again"
    if t == "value_error":
        msg = str(err.get("msg", "")).replace("Value error, ", "")
        if not [x for x in err.get("loc", ()) if x not in ("body", "query", "form", "path")]:
            return msg                                           # a rule that involves several fields
        if "email" in msg.lower():
            return "Enter a valid email address (for example name@example.com)"
        return f"{lab} {msg}"
    if t in ("string_type", "model_attributes_type", "dict_type"):
        return f"{lab} is not valid"
    return f"{lab} is not valid"


async def validation_handler(request: Request, exc: RequestValidationError):
    errors, order = {}, []
    for e in exc.errors():
        key = ".".join(str(p) for p in e.get("loc", ()) if p not in ("body", "query", "form", "path")) or "value"
        if key not in errors:
            errors[key] = friendly(e)
            order.append(key)
    first = errors[order[0]] if order else "Some details are not valid"
    detail = first + (f" (and {len(order) - 1} more issue{'s' if len(order) > 2 else ''})" if len(order) > 1 else "")
    return JSONResponse(status_code=422, content={"detail": detail, "errors": errors})
