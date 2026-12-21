"""FastAPI routes for the Universal Voice & Bilingual Role-Based Chatbot, Admin Config, Analytics & Knowledge Base."""
import io
import json
import os
import uuid
from typing import Any, Dict, Literal, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from app.audit import log_action
from app.db import execute, query
from app.security import current_user, require_permission
from app.chatbot.adapters import get_active_adapter, get_universal_app_metadata
from app.chatbot.config_store import (
    BRAND_DIR,
    PROVIDER_CATALOG,
    STT_PROVIDER_CATALOG,
    TTS_PROVIDER_CATALOG,
    get_setting,
    public_admin_view,
    public_user_bootstrap,
    save_settings,
)
from app.chatbot.engine import process_chat_message, process_chat_stream, translate_message_text
from app.chatbot.providers import (
    synthesize_speech,
    test_provider_connection,
    test_tts_connection,
    transcribe_audio_whisper,
)
from app.chatbot.rag import (
    SUPPORTED_DOC_EXTS,
    create_kb_entry,
    ensure_kb_seeded,
    extract_text_from_bytes,
    reindex_document,
    retrieve_kb,
    seed_default_kb,
)
from app.chatbot.rbac import resolve_role_context, role_starter_prompts

router = APIRouter(tags=["chatbot"])

LOGO_TYPES = {".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8", ".webp": b"RIFF"}


# ------------------------------------------------------------------ User / Role-aware Chat
@router.get("/chatbot/bootstrap")
def chatbot_bootstrap(user=Depends(current_user)):
    ensure_kb_seeded()
    boot = public_user_bootstrap()
    role_ctx = resolve_role_context(user)
    adapter = get_active_adapter()
    boot["user"] = {
        "id": user["id"],
        "full_name": user["full_name"],
        "role": user["role"],
        "role_label": role_ctx["role_label"],
        "enabled": role_ctx["enabled"],
        "permissions": role_ctx["permissions"],
        "allowed_capabilities": role_ctx["allowed_capabilities"],
    }
    boot["starter_prompts"] = role_starter_prompts(user["role"])
    boot["accessible_pages"] = adapter.get_navigation(user)
    return boot


@router.get("/chatbot/logo")
def chatbot_logo(user=Depends(current_user)):
    fname = get_setting("custom_logo_file") or ""
    if fname:
        path = os.path.join(BRAND_DIR, fname)
        if os.path.isfile(path):
            ext = os.path.splitext(path)[1].lower()
            mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext, "image/png")
            return FileResponse(path, media_type=mime, headers={"Cache-Control": "public, max-age=1800"})
    return Response(status_code=404)


@router.get("/chatbot/conversations")
def list_conversations(limit: int = 30, user=Depends(current_user)):
    limit = max(1, min(limit, 100))
    rows = query(
        """SELECT c.id, c.title, c.user_role, c.language, c.is_archived, c.created_at, c.updated_at,
                  (SELECT COUNT(*) FROM chatbot_messages m WHERE m.conversation_id = c.id) AS message_count,
                  (SELECT m2.content FROM chatbot_messages m2 WHERE m2.conversation_id = c.id ORDER BY m2.id DESC LIMIT 1) AS last_message
           FROM chatbot_conversations c
           WHERE c.user_id = %s AND c.is_archived = 0
           ORDER BY c.updated_at DESC, c.id DESC LIMIT %s""",
        (user["id"], limit),
    ) or []
    return rows


class ConversationCreateIn(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    language: Literal["auto", "en", "ta"] = "auto"


@router.post("/chatbot/conversations", status_code=201)
def create_conversation(d: ConversationCreateIn, user=Depends(current_user)):
    cid = execute(
        "INSERT INTO chatbot_conversations (user_id, user_role, title, language) VALUES (%s,%s,%s,%s)",
        (user["id"], user["role"], (d.title or "New Conversation").strip()[:200], d.language),
    )
    return {"id": cid, "title": (d.title or "New Conversation").strip()[:200], "language": d.language}


class ConversationPatchIn(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    is_archived: Optional[bool] = None


@router.patch("/chatbot/conversations/{cid}")
def patch_conversation(cid: int, d: ConversationPatchIn, user=Depends(current_user)):
    conv = query("SELECT id FROM chatbot_conversations WHERE id=%s AND user_id=%s", (cid, user["id"]), one=True)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    if d.title is not None:
        execute("UPDATE chatbot_conversations SET title=%s WHERE id=%s", (d.title.strip()[:200], cid))
    if d.is_archived is not None:
        execute("UPDATE chatbot_conversations SET is_archived=%s WHERE id=%s", (int(d.is_archived), cid))
    return {"ok": True}


@router.delete("/chatbot/conversations/{cid}")
def delete_conversation(cid: int, user=Depends(current_user)):
    conv = query("SELECT id FROM chatbot_conversations WHERE id=%s AND user_id=%s", (cid, user["id"]), one=True)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    execute("DELETE FROM chatbot_conversations WHERE id=%s", (cid,))
    return {"ok": True}


@router.get("/chatbot/conversations/{cid}/messages")
def get_messages(cid: int, user=Depends(current_user)):
    conv = query("SELECT id, title, language, created_at FROM chatbot_conversations WHERE id=%s AND user_id=%s", (cid, user["id"]), one=True)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    rows = query(
        """SELECT id, role, content, translated_content, detected_lang, response_lang,
                  input_mode, provider_used, model_used, latency_ms, tokens_used, sources_json, feedback, created_at
           FROM chatbot_messages WHERE conversation_id=%s ORDER BY id ASC""",
        (cid,),
    ) or []
    for r in rows:
        if isinstance(r.get("sources_json"), str):
            try:
                r["sources"] = json.loads(r["sources_json"])
            except Exception:
                r["sources"] = []
        else:
            r["sources"] = r.get("sources_json") or []
        r.pop("sources_json", None)
    return {"conversation": conv, "messages": rows}


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: Optional[int] = None
    language: Optional[Literal["auto", "en", "ta"]] = "auto"
    input_mode: Literal["text", "voice"] = "text"
    current_route: Optional[str] = Field(None, max_length=200)


@router.post("/chatbot/chat")
def send_chat(d: ChatIn, user=Depends(current_user)):
    msg = d.message.strip()
    if not msg:
        raise HTTPException(400, "Message cannot be empty")
    return process_chat_message(
        user=user,
        message_text=msg,
        conversation_id=d.conversation_id,
        language=d.language,
        input_mode=d.input_mode,
        current_route=d.current_route,
    )


@router.post("/chatbot/chat/stream")
def send_chat_stream(d: ChatIn, user=Depends(current_user)):
    msg = d.message.strip()
    if not msg:
        raise HTTPException(400, "Message cannot be empty")
    return StreamingResponse(
        process_chat_stream(
            user=user,
            message_text=msg,
            conversation_id=d.conversation_id,
            language=d.language,
            input_mode=d.input_mode,
            current_route=d.current_route,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class FeedbackIn(BaseModel):
    feedback: Literal[1, -1]


@router.post("/chatbot/messages/{mid}/feedback")
def rate_message(mid: int, d: FeedbackIn, user=Depends(current_user)):
    row = query("SELECT id FROM chatbot_messages WHERE id=%s AND user_id=%s AND role='assistant'", (mid, user["id"]), one=True)
    if not row:
        raise HTTPException(404, "Message not found")
    execute("UPDATE chatbot_messages SET feedback=%s WHERE id=%s", (d.feedback, mid))
    return {"ok": True}


class TranslateIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    target_lang: Literal["en", "ta"]


@router.post("/chatbot/translate")
def translate(d: TranslateIn, user=Depends(current_user)):
    return translate_message_text(d.text, d.target_lang)


# ------------------------------------------------------------------ Voice STT / TTS
@router.post("/chatbot/voice/stt")
async def voice_stt(
    audio: UploadFile = File(...),
    language: Optional[str] = Form(None),
    user=Depends(current_user),
):
    raw = await audio.read()
    if not raw:
        raise HTTPException(400, "Empty audio payload")
    if len(raw) > 15 * 1024 * 1024:
        raise HTTPException(400, "Audio clip exceeds 15 MB limit")
    try:
        res = transcribe_audio_whisper(raw, audio.filename or "voice.webm", audio.content_type or "audio/webm", language)
        return res
    except RuntimeError as e:
        raise HTTPException(501, str(e))


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language: Literal["en", "ta"] = "en"


@router.post("/chatbot/voice/tts")
def voice_tts(d: TtsIn, user=Depends(current_user)):
    try:
        audio, mime, _prov = synthesize_speech(d.text, d.language)
        if audio:
            return Response(content=audio, media_type=mime)
        raise HTTPException(501, "Browser speech synthesis selected.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(501, f"Cloud TTS unavailable ({e}); falling back to browser synthesis.")


# ------------------------------------------------------------------ Admin Configuration
admin_perm = Depends(require_permission("settings:manage"))


@router.get("/admin/chatbot/providers")
def admin_providers(admin=admin_perm):
    return {
        "providers": PROVIDER_CATALOG,
        "tts_providers": TTS_PROVIDER_CATALOG,
        "stt_providers": STT_PROVIDER_CATALOG,
        "app": get_universal_app_metadata(),
    }


@router.get("/admin/chatbot/config")
def admin_get_config(admin=admin_perm):
    ensure_kb_seeded()
    return public_admin_view()


class ChatbotConfigIn(BaseModel):
    values: Dict[str, Any]


@router.put("/admin/chatbot/config")
def admin_save_config(d: ChatbotConfigIn, admin=admin_perm):
    changed, errors = save_settings(d.values, admin["id"])
    if errors:
        raise HTTPException(422, {"message": "Invalid configuration values", "errors": errors})
    if changed:
        safe_keys = [k for k in changed if not k.endswith("_key")]
        secret_keys = [k for k in changed if k.endswith("_key")]
        detail = ", ".join(safe_keys)
        if secret_keys:
            detail = (detail + (", " if detail else "") + f"updated keys: {', '.join(secret_keys)}")
        log_action(admin["id"], "chatbot_config_updated", "chatbot", None, detail)
    return {"changed": changed, "config": public_admin_view()}


class TtsTestIn(BaseModel):
    text: str = Field("Hello, ClaimGuard voice assistant is ready.", min_length=1, max_length=500)
    language: Literal["en", "ta"] = "en"
    override: Optional[Dict[str, Any]] = None


@router.post("/admin/chatbot/test-tts")
def admin_test_tts(d: TtsTestIn, admin=admin_perm):
    return test_tts_connection(d.text, d.language, override=d.override)


class ProviderTestIn(BaseModel):
    override: Optional[Dict[str, Any]] = None


@router.post("/admin/chatbot/test-provider")
def admin_test_provider(d: ProviderTestIn, admin=admin_perm):
    return test_provider_connection(d.override)


@router.post("/admin/chatbot/logo")
async def admin_upload_logo(image: UploadFile = File(...), admin=admin_perm):
    from PIL import Image, ImageOps
    data = await image.read()
    if not data:
        raise HTTPException(400, "The file is empty")
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(400, "Logo image must be 8 MB or smaller")
    try:   # the real image type is detected from the file content, so a wrongly named file still works
        img = Image.open(io.BytesIO(data))
        fmt = (img.format or "").upper()
        if fmt not in ("PNG", "JPEG", "WEBP", "GIF", "BMP"):
            raise ValueError(fmt)
        img = ImageOps.exif_transpose(img).convert("RGBA")
        img.thumbnail((512, 512))
        buf = io.BytesIO()
        img.save(buf, "PNG", optimize=True)
        data, ext = buf.getvalue(), ".png"
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "This is not a valid image. Please choose a PNG, JPG, WEBP, GIF or BMP picture.")
    os.makedirs(BRAND_DIR, exist_ok=True)
    old = get_setting("custom_logo_file") or ""
    if old:
        try:
            os.remove(os.path.join(BRAND_DIR, old))
        except OSError:
            pass
    name = f"logo-{uuid.uuid4().hex}{ext}"
    with open(os.path.join(BRAND_DIR, name), "wb") as fh:
        fh.write(data)
    save_settings({"custom_logo_file": name}, admin["id"])
    log_action(admin["id"], "chatbot_logo_uploaded", "chatbot", None, name)
    return {"ok": True, "file": name}


@router.delete("/admin/chatbot/logo")
def admin_delete_logo(admin=admin_perm):
    old = get_setting("custom_logo_file") or ""
    if old:
        try:
            os.remove(os.path.join(BRAND_DIR, old))
        except OSError:
            pass
    save_settings({"custom_logo_file": ""}, admin["id"])
    log_action(admin["id"], "chatbot_logo_reset", "chatbot", None, None)
    return {"ok": True}


# ------------------------------------------------------------------ Admin Analytics
@router.get("/admin/chatbot/analytics")
def admin_analytics(admin=admin_perm):
    total_convs = int((query("SELECT COUNT(*) AS n FROM chatbot_conversations", one=True) or {"n": 0})["n"])
    total_msgs = int((query("SELECT COUNT(*) AS n FROM chatbot_messages", one=True) or {"n": 0})["n"])
    user_msgs = int((query("SELECT COUNT(*) AS n FROM chatbot_messages WHERE role='user'", one=True) or {"n": 0})["n"])
    active_users = int((query("SELECT COUNT(DISTINCT user_id) AS n FROM chatbot_conversations", one=True) or {"n": 0})["n"])
    voice_msgs = int((query("SELECT COUNT(*) AS n FROM chatbot_messages WHERE role='user' AND input_mode='voice'", one=True) or {"n": 0})["n"])
    tamil_msgs = int((query("SELECT COUNT(*) AS n FROM chatbot_messages WHERE role='user' AND (detected_lang='ta' OR response_lang='ta')", one=True) or {"n": 0})["n"])
    avg_latency = float((query("SELECT COALESCE(AVG(latency_ms),0) AS a FROM chatbot_messages WHERE role='assistant' AND latency_ms IS NOT NULL", one=True) or {"a": 0})["a"])
    fb_up = int((query("SELECT COUNT(*) AS n FROM chatbot_messages WHERE feedback=1", one=True) or {"n": 0})["n"])
    fb_down = int((query("SELECT COUNT(*) AS n FROM chatbot_messages WHERE feedback=-1", one=True) or {"n": 0})["n"])

    by_role = query(
        "SELECT c.user_role AS role, COUNT(m.id) AS count FROM chatbot_conversations c JOIN chatbot_messages m ON m.conversation_id=c.id WHERE m.role='user' GROUP BY c.user_role"
    ) or []
    by_provider = query(
        "SELECT COALESCE(provider_used, 'builtin') AS provider, COUNT(*) AS count FROM chatbot_messages WHERE role='assistant' GROUP BY COALESCE(provider_used, 'builtin')"
    ) or []
    daily = query(
        """SELECT DATE(created_at) AS day, COUNT(*) AS count
           FROM chatbot_messages WHERE role='user' AND created_at >= CURDATE() - INTERVAL 6 DAY
           GROUP BY DATE(created_at) ORDER BY day ASC"""
    ) or []
    recent = query(
        """SELECT m.id, u.full_name AS user_name, c.user_role, m.content, m.detected_lang, m.response_lang,
                  m.input_mode, m.created_at,
                  a.provider_used, a.model_used, a.latency_ms, a.feedback
           FROM chatbot_messages m
           JOIN chatbot_conversations c ON c.id = m.conversation_id
           JOIN users u ON u.id = m.user_id
           LEFT JOIN chatbot_messages a ON a.conversation_id = m.conversation_id AND a.id = (
             SELECT MIN(x.id) FROM chatbot_messages x WHERE x.conversation_id=m.conversation_id AND x.id > m.id AND x.role='assistant'
           )
           WHERE m.role='user' ORDER BY m.id DESC LIMIT 25"""
    ) or []
    for r in recent:
        if r.get("day"):
            r["day"] = str(r["day"])
    for d in daily:
        d["day"] = str(d["day"])

    return {
        "totals": {
            "conversations": total_convs,
            "messages": total_msgs,
            "user_queries": user_msgs,
            "active_users": active_users,
            "voice_queries": voice_msgs,
            "tamil_queries": tamil_msgs,
            "avg_latency_ms": round(avg_latency),
            "feedback_up": fb_up,
            "feedback_down": fb_down,
        },
        "by_role": by_role,
        "by_provider": by_provider,
        "daily": daily,
        "recent": recent,
    }


# ------------------------------------------------------------------ Admin Knowledge Base (RAG)
@router.get("/admin/chatbot/kb")
def kb_list(
    doc_type: Optional[str] = None,
    role: Optional[str] = None,
    q: Optional[str] = None,
    admin=admin_perm,
):
    ensure_kb_seeded()
    rows = query(
        """SELECT d.id, d.title, d.doc_type, d.category, d.source_filename, d.file_ext, d.file_size,
                  d.question, d.answer, d.content, d.tags, d.language, d.allowed_roles, d.is_active,
                  d.chunk_count, d.created_at, d.updated_at, u.full_name AS author
           FROM chatbot_kb_documents d
           LEFT JOIN users u ON u.id = d.created_by
           ORDER BY d.id DESC"""
    ) or []
    filtered = []
    q_low = (q or "").strip().lower()
    for r in rows:
        r["is_active"] = bool(r["is_active"])
        if doc_type and r["doc_type"] != doc_type:
            continue
        if role and role not in (r["allowed_roles"] or "all").split(","):
            continue
        if q_low and not any(q_low in (r.get(f) or "").lower() for f in ("title", "category", "tags", "content", "question", "answer")):
            continue
        filtered.append(r)

    total_chunks = int((query("SELECT COUNT(*) AS n FROM chatbot_kb_chunks", one=True) or {"n": 0})["n"])
    return {
        "items": filtered,
        "stats": {
            "total_docs": len(rows),
            "active_docs": sum(1 for r in rows if r["is_active"]),
            "total_chunks": total_chunks,
        },
    }


@router.get("/admin/chatbot/kb/{doc_id}/chunks")
def kb_chunks(doc_id: int, admin=admin_perm):
    doc = query("SELECT id, title, allowed_roles FROM chatbot_kb_documents WHERE id=%s", (doc_id,), one=True)
    if not doc:
        raise HTTPException(404, "Knowledge entry not found")
    chunks = query("SELECT id, chunk_index, chunk_text, chunk_tokens FROM chatbot_kb_chunks WHERE document_id=%s ORDER BY chunk_index", (doc_id,)) or []
    return {"document": doc, "chunks": chunks}


@router.post("/admin/chatbot/kb/document", status_code=201)
async def kb_upload_document(
    title: str = Form(..., min_length=2, max_length=200),
    category: str = Form("General", max_length=60),
    allowed_roles: str = Form("all", pattern=r"^(all|(user|reviewer|admin)(,(user|reviewer|admin))*)$"),
    language: str = Form("en", pattern="^(en|ta)$"),
    tags: Optional[str] = Form(None, max_length=300),
    doc_type: str = Form("document", max_length=30),
    text_content: Optional[str] = Form(None, max_length=200000),
    file: Optional[UploadFile] = File(None),
    admin=admin_perm,
):
    if doc_type not in ("document", "app_info", "policy_guide"):
        doc_type = "document"
    fname = fext = None
    fsize = None
    extracted = (text_content or "").strip()

    if file and file.filename:
        raw = await file.read()
        if len(raw) > 10 * 1024 * 1024:
            raise HTTPException(400, "Knowledge Base file exceeds 10 MB limit")
        ext = os.path.splitext(file.filename)[1].lower()
        from app.imaging import IMAGE_EXTS
        if ext not in SUPPORTED_DOC_EXTS and ext not in IMAGE_EXTS:
            raise HTTPException(400, f"Unsupported file type. Allowed: {', '.join(sorted(SUPPORTED_DOC_EXTS))}")
        try:
            file_text = extract_text_from_bytes(file.filename, raw)
        except Exception as e:
            raise HTTPException(400, f"Could not extract text from file: {e}")
        extracted = f"{extracted}\n\n{file_text}".strip() if extracted else file_text
        fname = file.filename[:255]
        fext = ext
        fsize = len(raw)

    if len(extracted) < 10:
        raise HTTPException(400, "Document content is empty or too short (minimum 10 characters)")

    did = create_kb_entry(
        title=title.strip(),
        doc_type=doc_type,
        category=category.strip() or "General",
        content=extracted,
        allowed_roles=allowed_roles.strip() or "all",
        language=language,
        tags=tags,
        source_filename=fname,
        file_ext=fext,
        file_size=fsize,
        user_id=admin["id"],
    )
    log_action(admin["id"], "kb_document_created", "kb", did, title.strip())
    return {"id": did, "ok": True}


class FaqIn(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    question: str = Field(min_length=4, max_length=500)
    answer: str = Field(min_length=4, max_length=8000)
    category: str = Field("FAQ", max_length=80)
    tags: Optional[str] = Field(None, max_length=300)
    language: Literal["en", "ta", "bilingual"] = "en"
    allowed_roles: str = Field("all", max_length=100)


@router.post("/admin/chatbot/kb/faq", status_code=201)
def kb_add_faq(d: FaqIn, admin=admin_perm):
    title = (d.title or d.question).strip()[:200]
    content = f"Question: {d.question.strip()}\nAnswer: {d.answer.strip()}"
    did = create_kb_entry(
        title=title,
        doc_type="faq",
        category=d.category.strip() or "FAQ",
        content=content,
        allowed_roles=d.allowed_roles.strip() or "all",
        language=d.language,
        tags=d.tags,
        question=d.question.strip(),
        answer=d.answer.strip(),
        user_id=admin["id"],
    )
    log_action(admin["id"], "kb_faq_created", "kb", did, title)
    return {"id": did, "ok": True}


class AppInfoIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    content: str = Field(min_length=10, max_length=25000)
    doc_type: Literal["app_info", "policy_guide", "document"] = "app_info"
    category: str = Field("Application Info", max_length=80)
    tags: Optional[str] = Field(None, max_length=300)
    language: Literal["en", "ta", "bilingual"] = "en"
    allowed_roles: str = Field("all", max_length=100)


@router.post("/admin/chatbot/kb/app-info", status_code=201)
def kb_add_app_info(d: AppInfoIn, admin=admin_perm):
    did = create_kb_entry(
        title=d.title.strip(),
        doc_type=d.doc_type,
        category=d.category.strip() or "Application Info",
        content=d.content.strip(),
        allowed_roles=d.allowed_roles.strip() or "all",
        language=d.language,
        tags=d.tags,
        user_id=admin["id"],
    )
    log_action(admin["id"], "kb_app_info_created", "kb", did, d.title.strip())
    return {"id": did, "ok": True}


class KbUpdateIn(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=200)
    category: Optional[str] = Field(None, max_length=80)
    content: Optional[str] = Field(None, min_length=4)
    question: Optional[str] = Field(None, max_length=500)
    answer: Optional[str] = None
    tags: Optional[str] = Field(None, max_length=300)
    language: Optional[Literal["en", "ta", "bilingual"]] = None
    allowed_roles: Optional[str] = Field(None, max_length=100)
    is_active: Optional[bool] = None


@router.put("/admin/chatbot/kb/{doc_id}")
def kb_update(doc_id: int, d: KbUpdateIn, admin=admin_perm):
    doc = query("SELECT * FROM chatbot_kb_documents WHERE id=%s", (doc_id,), one=True)
    if not doc:
        raise HTTPException(404, "Knowledge entry not found")
    title = d.title.strip() if d.title is not None else doc["title"]
    category = d.category.strip() if d.category is not None else doc["category"]
    question = d.question.strip() if d.question is not None else doc["question"]
    answer = d.answer.strip() if d.answer is not None else doc["answer"]
    if doc["doc_type"] == "faq" and (d.question is not None or d.answer is not None) and d.content is None:
        content = f"Question: {question or ''}\nAnswer: {answer or ''}"
    else:
        content = d.content.strip() if d.content is not None else doc["content"]
    tags = d.tags if d.tags is not None else doc["tags"]
    language = d.language if d.language is not None else doc["language"]
    allowed_roles = (d.allowed_roles.strip() or "all") if d.allowed_roles is not None else doc["allowed_roles"]
    is_active = int(d.is_active) if d.is_active is not None else doc["is_active"]

    execute(
        """UPDATE chatbot_kb_documents
           SET title=%s, category=%s, content=%s, question=%s, answer=%s, tags=%s, language=%s, allowed_roles=%s, is_active=%s, updated_by=%s
           WHERE id=%s""",
        (title, category, content, question, answer, tags, language, allowed_roles, is_active, admin["id"], doc_id),
    )
    reindex_document(doc_id, content, allowed_roles)
    log_action(admin["id"], "kb_updated", "kb", doc_id, title)
    return {"ok": True}


@router.delete("/admin/chatbot/kb/{doc_id}")
def kb_delete(doc_id: int, admin=admin_perm):
    doc = query("SELECT title FROM chatbot_kb_documents WHERE id=%s", (doc_id,), one=True)
    if not doc:
        raise HTTPException(404, "Knowledge entry not found")
    execute("DELETE FROM chatbot_kb_documents WHERE id=%s", (doc_id,))
    log_action(admin["id"], "kb_deleted", "kb", doc_id, doc["title"])
    return {"ok": True}


class KbTestSearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    role: Literal["user", "reviewer", "admin"] = "admin"
    top_k: int = Field(5, ge=1, le=15)


@router.post("/admin/chatbot/kb/test-search")
def kb_test_search(d: KbTestSearchIn, admin=admin_perm):
    hits = retrieve_kb(d.query, d.role, top_k=d.top_k, min_score=0.01)
    return {"role": d.role, "query": d.query, "hits": hits}


@router.post("/admin/chatbot/kb/reseed")
def kb_reseed(admin=admin_perm):
    added = seed_default_kb(skip_existing_titles=True, user_id=admin["id"])
    return {"added": added}
