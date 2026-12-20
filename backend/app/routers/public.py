"""Public (no login) endpoints: login-page branding. Safe data only."""
import os
from fastapi import APIRouter
from fastapi.responses import FileResponse, Response
from app import settings as cfg
from app.db import query

router = APIRouter(prefix="/public", tags=["public"])
BRAND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "branding"))
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def hero_row():
    return query("SELECT setting_value, updated_at FROM app_settings WHERE setting_key='login_hero_file'", one=True)


@router.get("/branding")
def branding():
    row = hero_row()
    file_ok = bool(row and os.path.isfile(os.path.join(BRAND_DIR, row["setting_value"])))
    return {"headline": cfg.get("login_headline"), "tagline": cfg.get("login_tagline"),
            "custom_hero": file_ok, "hero_version": str(row["updated_at"]) if file_ok else None}


@router.get("/hero-image")
def hero_image():
    row = hero_row()
    if row:
        path = os.path.join(BRAND_DIR, row["setting_value"])
        if os.path.isfile(path):
            return FileResponse(path, media_type=MIME.get(os.path.splitext(path)[1], "image/png"),
                                headers={"Cache-Control": "public, max-age=3600"})
    return Response(status_code=404)
