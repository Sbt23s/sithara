"""Chatbot runtime configuration, encrypted API key storage, provider catalog, and starter KB seeding."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Dict, List, Optional, Tuple
from app.config import JWT_SECRET
from app.db import execute, query

BRAND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "chatbot"))

PROVIDER_CATALOG = [
    {
        "id": "builtin",
        "name": "Built-in Grounded AI Engine",
        "requires_key": False,
        "supports_base_url": False,
        "description": "Zero-cost deterministic engine grounded directly in real-time database queries and Knowledge Base RAG (supports English & Tamil).",
        "models": [
            {"id": "claimguard-grounded-v1", "label": "Grounded DB + RAG Synthesizer (Local)"},
        ],
    },
    {
        "id": "gemini",
        "name": "Google Gemini",
        "requires_key": True,
        "supports_base_url": False,
        "description": "Google Gemini models via Gemini API with multilingual Tamil & English fluency.",
        "models": [
            {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash (Fast & Balanced)"},
            {"id": "gemini-2.5-pro", "label": "Gemini 2.5 Pro (Complex Reasoning)"},
            {"id": "gemini-2.0-flash", "label": "Gemini 2.0 Flash"},
        ],
    },
    {
        "id": "openai",
        "name": "OpenAI",
        "requires_key": True,
        "supports_base_url": True,
        "description": "GPT models plus optional Whisper STT & Neural TTS voice synthesis.",
        "models": [
            {"id": "gpt-4o-mini", "label": "GPT-4o Mini (Fast & Cost-effective)"},
            {"id": "gpt-4o", "label": "GPT-4o (Flagship Multimodal)"},
            {"id": "gpt-4.1-mini", "label": "GPT-4.1 Mini"},
            {"id": "gpt-4.1", "label": "GPT-4.1"},
        ],
    },
    {
        "id": "anthropic",
        "name": "Anthropic Claude",
        "requires_key": True,
        "supports_base_url": False,
        "description": "Anthropic Claude models for precise policy analysis and multilingual explanations.",
        "models": [
            {"id": "claude-sonnet-4-20250514", "label": "Claude Sonnet 4"},
            {"id": "claude-3-7-sonnet-latest", "label": "Claude 3.7 Sonnet"},
            {"id": "claude-3-5-haiku-latest", "label": "Claude 3.5 Haiku (Fast)"},
        ],
    },
    {
        "id": "groq",
        "name": "Groq",
        "requires_key": True,
        "supports_base_url": False,
        "description": "Ultra-low-latency inference (Llama / Mixtral) and Whisper Large v3 voice transcription.",
        "models": [
            {"id": "llama-3.3-70b-versatile", "label": "Llama 3.3 70B Versatile"},
            {"id": "llama-3.1-8b-instant", "label": "Llama 3.1 8B Instant"},
            {"id": "mixtral-8x7b-32768", "label": "Mixtral 8x7B"},
        ],
    },
    {
        "id": "openrouter",
        "name": "OpenRouter",
        "requires_key": True,
        "supports_base_url": False,
        "description": "Unified gateway to 100+ models through a single API key.",
        "models": [
            {"id": "openai/gpt-4o-mini", "label": "OpenAI GPT-4o Mini"},
            {"id": "google/gemini-2.5-flash-preview", "label": "Google Gemini 2.5 Flash"},
            {"id": "anthropic/claude-3.5-sonnet", "label": "Anthropic Claude 3.5 Sonnet"},
            {"id": "meta-llama/llama-3.3-70b-instruct", "label": "Llama 3.3 70B Instruct"},
        ],
    },
    {
        "id": "custom",
        "name": "Custom / Self-Hosted (OpenAI-Compatible)",
        "requires_key": False,
        "supports_base_url": True,
        "description": "Connect Ollama, vLLM, LM Studio, Azure OpenAI, or any OpenAI-compatible endpoint.",
        "models": [
            {"id": "llama3.1", "label": "Llama 3.1 (Local/Custom)"},
            {"id": "qwen2.5", "label": "Qwen 2.5 (Multilingual)"},
        ],
    },
]

TTS_PROVIDER_CATALOG = [
    {
        "id": "browser",
        "name": "Browser Built-in Neural Voices",
        "requires_key": False,
        "description": "Zero-cost Web Speech Synthesis with native English and Tamil voices installed on user's OS/browser.",
        "models": [{"id": "web-speech-api", "label": "OS / Browser Neural Voice"}],
    },
    {
        "id": "elevenlabs",
        "name": "ElevenLabs (Ultra-Realistic EN & தமிழ்)",
        "requires_key": True,
        "key_field": "elevenlabs_api_key",
        "description": "Studio-grade low-latency voices supporting English & Tamil via ElevenLabs Multilingual v2 / Flash v2.5.",
        "models": [
            {"id": "eleven_multilingual_v2", "label": "Eleven Multilingual v2 (Best Tamil & English)"},
            {"id": "eleven_flash_v2_5", "label": "Eleven Flash v2.5 (Ultra Low Latency Realtime)"},
            {"id": "eleven_turbo_v2_5", "label": "Eleven Turbo v2.5"},
        ],
        "voices": [
            {"id": "EXAVITQu4vr4xnSDxMaL", "label": "Sarah (Warm & Natural)"},
            {"id": "21m00Tcm4TlvDq8ikWAM", "label": "Rachel (Clear Professional)"},
            {"id": "pNInz6obpgDQGcFmaJgB", "label": "Adam (Deep Executive)"},
            {"id": "Xb7hH8MSUJpSbSDYk0k2", "label": "Alice (Crisp Support)"},
        ],
    },
    {
        "id": "openai_tts",
        "name": "OpenAI Text-to-Speech",
        "requires_key": True,
        "key_field": "tts_api_key",
        "description": "OpenAI gpt-4o-mini-tts / tts-1-hd neural voices. Uses dedicated TTS API key (or OpenAI LLM key if blank).",
        "models": [
            {"id": "gpt-4o-mini-tts", "label": "GPT-4o Mini TTS (Expressive)"},
            {"id": "tts-1", "label": "TTS-1 (Low Latency)"},
            {"id": "tts-1-hd", "label": "TTS-1 HD (High Definition)"},
        ],
        "voices": [
            {"id": "alloy", "label": "Alloy"},
            {"id": "ash", "label": "Ash"},
            {"id": "coral", "label": "Coral"},
            {"id": "echo", "label": "Echo"},
            {"id": "nova", "label": "Nova"},
            {"id": "onyx", "label": "Onyx"},
            {"id": "sage", "label": "Sage"},
            {"id": "shimmer", "label": "Shimmer"},
        ],
    },
    {
        "id": "google_tts",
        "name": "Google Cloud Text-to-Speech",
        "requires_key": True,
        "key_field": "google_tts_api_key",
        "description": "Google Cloud WaveNet & Neural2 official voices for Tamil (ta-IN) and Indian/US English.",
        "models": [{"id": "wavenet", "label": "Google WaveNet / Neural2"}],
    },
    {
        "id": "azure_tts",
        "name": "Microsoft Azure AI Speech",
        "requires_key": True,
        "key_field": "azure_speech_key",
        "description": "Azure Neural voices including Tamil (ta-IN-PallaviNeural / ValluvarNeural) and English (en-IN-NeerjaNeural).",
        "models": [{"id": "neural", "label": "Azure Neural Speech"}],
    },
    {
        "id": "custom_tts",
        "name": "Custom / Self-Hosted TTS (OpenAI-Compatible)",
        "requires_key": False,
        "key_field": "custom_tts_api_key",
        "description": "Connect Kokoro-FastAPI, OpenedAI-Speech, or any OpenAI /audio/speech endpoint.",
        "models": [{"id": "custom", "label": "Custom TTS Endpoint"}],
    },
]

STT_PROVIDER_CATALOG = [
    {
        "id": "browser",
        "name": "Browser Web Speech + Cloud Fallback",
        "requires_key": False,
        "description": "Instant streaming browser speech recognition for English (en-IN) & Tamil (ta-IN) with automatic audio fallback.",
    },
    {
        "id": "openai_stt",
        "name": "OpenAI Whisper / GPT-4o Transcribe",
        "requires_key": True,
        "key_field": "stt_api_key",
        "description": "High-accuracy multilingual speech-to-text (English & Tamil). Uses dedicated STT key or OpenAI key.",
        "models": [
            {"id": "gpt-4o-mini-transcribe", "label": "GPT-4o Mini Transcribe"},
            {"id": "whisper-1", "label": "Whisper-1"},
        ],
    },
    {
        "id": "groq_stt",
        "name": "Groq Whisper Large v3 (Ultra-Fast)",
        "requires_key": True,
        "key_field": "stt_api_key",
        "description": "Real-time speed Whisper Large v3 transcription via Groq. Uses dedicated STT key or Groq key.",
        "models": [
            {"id": "whisper-large-v3-turbo", "label": "Whisper Large v3 Turbo"},
            {"id": "whisper-large-v3", "label": "Whisper Large v3"},
        ],
    },
    {
        "id": "deepgram_stt",
        "name": "Deepgram Nova-2 / Nova-3",
        "requires_key": True,
        "key_field": "deepgram_api_key",
        "description": "Real-time enterprise speech recognition with Tamil & English support.",
        "models": [
            {"id": "nova-2", "label": "Deepgram Nova-2"},
            {"id": "nova-3", "label": "Deepgram Nova-3"},
        ],
    },
    {
        "id": "elevenlabs_stt",
        "name": "ElevenLabs Scribe STT",
        "requires_key": True,
        "key_field": "elevenlabs_api_key",
        "description": "ElevenLabs Scribe multilingual speech-to-text.",
        "models": [{"id": "scribe_v1", "label": "Scribe v1"}],
    },
    {
        "id": "custom_stt",
        "name": "Custom Whisper Endpoint",
        "requires_key": False,
        "key_field": "stt_api_key",
        "description": "Self-hosted Faster-Whisper / OpenAI-compatible /audio/transcriptions URL.",
    },
]

DEFAULT_ROLE_POLICIES = {
    "user": {
        "enabled": True,
        "label": "Customer",
        "description": "Can query own family members, policies, remaining coverage, premium payments, own claims (without fraud scores), notifications, verified companies, and customer KB guides.",
        "instructions": "Be warm, clear, and helpful. Never expose internal fraud risk scores, anomaly flags, or other users' records.",
        "allowed_modules": ["own_family", "own_policies", "own_payments", "own_claims", "own_notifications", "companies_directory", "navigation"],
    },
    "reviewer": {
        "enabled": True,
        "label": "Reviewer",
        "description": "Can query platform claim queues, AI fraud risk analysis, OCR cross-check results, platform claims statistics, and reviewer KB guides.",
        "instructions": "Provide concise, objective claim-review insights. Do not disclose admin-only user lists, audit logs, or system API settings.",
        "allowed_modules": ["platform_stats", "claims_review", "claims_fraud", "companies_directory", "navigation"],
    },
    "admin": {
        "enabled": True,
        "label": "Administrator",
        "description": "Full access to application-wide real-time statistics, role-based user counts, families, policies, claims, fraud analysis, companies, ML model status, audit logs, chatbot analytics, and non-secret settings.",
        "instructions": "Provide authoritative executive summaries and exact database figures. Never echo raw API keys or password hashes.",
        "allowed_modules": ["platform_stats", "users_summary", "claims_review", "claims_fraud", "families_admin", "policies_admin", "companies_admin", "ml_status", "audit_logs", "chatbot_analytics", "settings_safe", "navigation"],
    },
}

DEFAULT_DATA_MODULES = [
    {"id": "users", "name": "Users & Roles", "description": "Account counts by role (user, reviewer, admin), verification & active status", "roles": ["admin"]},
    {"id": "family_members", "name": "Family Members", "description": "Insured family profiles (scoped to owner for customers, aggregate for admin)", "roles": ["user", "admin"]},
    {"id": "insurance_policies", "name": "Policies & Coverage", "description": "Life, Health, Vehicle, Property policies, remaining coverage, expiry dates", "roles": ["user", "admin"]},
    {"id": "premium_payments", "name": "Premium Payments", "description": "Instalment schedule, paid totals, overdue and due-soon premiums", "roles": ["user", "admin"]},
    {"id": "policy_claims", "name": "Claims & Status", "description": "Claim submissions, approvals, rejections, pending review queues", "roles": ["user", "reviewer", "admin"]},
    {"id": "fraud_predictions", "name": "AI Fraud Risk Analysis", "description": "ML risk score (0-100), risk level, anomaly flags, OCR cross-check", "roles": ["reviewer", "admin"]},
    {"id": "insurance_companies", "name": "Insurance Companies", "description": "Insurer directory and verification status", "roles": ["user", "reviewer", "admin"]},
    {"id": "ml_models", "name": "ML Fraud Model Registry", "description": "Active model version, AUC metrics, labelled feedback count", "roles": ["admin"]},
    {"id": "audit_logs", "name": "Audit Trail", "description": "Security & administrative activity log", "roles": ["admin"]},
    {"id": "chatbot_analytics", "name": "Chatbot Analytics", "description": "Conversation volume, voice usage, language distribution, latency", "roles": ["admin"]},
]

# key: (type, is_secret, default)
CHATBOT_SCHEMA: Dict[str, Tuple[str, bool, Any]] = {
    "app_name": ("str", False, "ClaimGuard"),
    "app_domain": ("str", False, "Intelligent Insurance Claim Analysis, Policy & Fraud Risk Management"),
    "bot_name": ("str", False, "ClaimGuard AI"),
    "bot_subtitle": ("str", False, "Role-Aware Voice & Bilingual Assistant"),
    "welcome_message_en": ("str", False, "Hello! I am ClaimGuard AI. Ask me anything permitted for your role in English or Tamil, by text or voice."),
    "welcome_message_ta": ("str", False, "வணக்கம்! நான் ClaimGuard AI. உங்கள் பங்கிற்கு (Role) அனுமதிக்கப்பட்ட அனைத்து தகவல்களையும் தமிழ் அல்லது ஆங்கிலத்தில் உரை அல்லது குரல் மூலம் கேட்கலாம்."),
    "system_prompt": ("str", False, (
        "You are a universal, role-aware, bilingual (English & Tamil) enterprise assistant integrated into the application. "
        "Always ground every number, status, count, and record strictly in the AUTHORIZED REAL-TIME DATA and AUTHORIZED KNOWLEDGE BASE CONTEXT provided in this prompt. "
        "Never fabricate statistics, never guess unverified records, and never expose data outside the user's permissions."
    )),
    "universal_mode": ("bool", False, True),
    "active_provider": ("str", False, "builtin"),
    "active_model": ("str", False, "claimguard-grounded-v1"),
    "fallback_to_builtin": ("bool", False, True),
    "temperature": ("float", False, 0.2),
    "max_tokens": ("int", False, 900),
    "rag_top_k": ("int", False, 5),
    "rag_min_score": ("float", False, 0.06),
    "strict_grounding": ("bool", False, True),
    "max_history_messages": ("int", False, 10),
    "rate_limit_per_min": ("int", False, 30),
    # Provider keys & per-provider defaults
    "gemini_api_key": ("secret", True, ""),
    "gemini_model": ("str", False, "gemini-2.5-flash"),
    "openai_api_key": ("secret", True, ""),
    "openai_base_url": ("str", False, "https://api.openai.com/v1"),
    "openai_model": ("str", False, "gpt-4o-mini"),
    "openai_stt_model": ("str", False, "whisper-1"),
    "openai_tts_model": ("str", False, "tts-1"),
    "openai_tts_voice": ("str", False, "alloy"),
    "anthropic_api_key": ("secret", True, ""),
    "anthropic_model": ("str", False, "claude-sonnet-4-20250514"),
    "groq_api_key": ("secret", True, ""),
    "groq_model": ("str", False, "llama-3.3-70b-versatile"),
    "groq_stt_model": ("str", False, "whisper-large-v3"),
    "openrouter_api_key": ("secret", True, ""),
    "openrouter_model": ("str", False, "openai/gpt-4o-mini"),
    "custom_api_key": ("secret", True, ""),
    "custom_base_url": ("str", False, "http://localhost:11434/v1"),
    "custom_model": ("str", False, "llama3.1"),
    # Voice, Dedicated Text-to-Voice (TTS), Speech-to-Text (STT) & Realtime Settings
    "voice_enabled": ("bool", False, True),
    "realtime_voice_enabled": ("bool", False, True),
    "voice_barge_in": ("bool", False, True),
    "voice_vad_silence_ms": ("int", False, 1400),
    "default_language": ("str", False, "auto"),
    "auto_detect_language": ("bool", False, True),
    "auto_translate": ("bool", False, True),
    "tts_engine": ("str", False, "browser"),
    "tts_provider": ("str", False, "browser"),
    "tts_api_key": ("secret", True, ""),
    "tts_auto_speak": ("bool", False, False),
    "tts_rate": ("float", False, 1.0),
    "tts_fallback_browser": ("bool", False, True),
    "elevenlabs_api_key": ("secret", True, ""),
    "elevenlabs_voice_id": ("str", False, "EXAVITQu4vr4xnSDxMaL"),
    "elevenlabs_model_id": ("str", False, "eleven_multilingual_v2"),
    "google_tts_api_key": ("secret", True, ""),
    "google_tts_voice_en": ("str", False, "en-IN-Neural2-D"),
    "google_tts_voice_ta": ("str", False, "ta-IN-Wavenet-A"),
    "azure_speech_key": ("secret", True, ""),
    "azure_speech_region": ("str", False, "centralindia"),
    "azure_tts_voice_en": ("str", False, "en-IN-NeerjaNeural"),
    "azure_tts_voice_ta": ("str", False, "ta-IN-PallaviNeural"),
    "custom_tts_url": ("str", False, ""),
    "custom_tts_api_key": ("secret", True, ""),
    "stt_engine": ("str", False, "browser_with_fallback"),
    "stt_provider": ("str", False, "browser"),
    "stt_api_key": ("secret", True, ""),
    "deepgram_api_key": ("secret", True, ""),
    "deepgram_model": ("str", False, "nova-2"),
    "custom_stt_url": ("str", False, ""),
    # Role & Universal Module policies
    "role_policies_json": ("json", False, json.dumps(DEFAULT_ROLE_POLICIES)),
    "data_modules_json": ("json", False, json.dumps(DEFAULT_DATA_MODULES)),
    "custom_logo_file": ("str", False, ""),
}

_CACHE: Dict[str, Any] = {"t": 0.0, "vals": None}


def _derive_key(salt: bytes) -> bytes:
    return hashlib.sha256(JWT_SECRET.encode("utf-8") + salt).digest()


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    salt = secrets.token_bytes(16)
    key = _derive_key(salt)
    data = plaintext.encode("utf-8")
    stream = b"".join(hashlib.sha256(key + i.to_bytes(4, "big")).digest() for i in range((len(data) // 32) + 1))
    cipher = bytes(a ^ b for a, b in zip(data, stream))
    mac = hmac.new(key, salt + cipher, hashlib.sha256).digest()
    blob = base64.urlsafe_b64encode(salt + mac + cipher).decode("ascii")
    return f"enc1:{blob}"


def decrypt_secret(stored: str) -> str:
    if not stored:
        return ""
    if not stored.startswith("enc1:"):
        return stored
    try:
        raw = base64.urlsafe_b64decode(stored[5:].encode("ascii"))
        salt, mac, cipher = raw[:16], raw[16:48], raw[48:]
        key = _derive_key(salt)
        expected = hmac.new(key, salt + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected):
            return ""
        stream = b"".join(hashlib.sha256(key + i.to_bytes(4, "big")).digest() for i in range((len(cipher) // 32) + 1))
        plain = bytes(a ^ b for a, b in zip(cipher, stream))
        return plain.decode("utf-8")
    except Exception:
        return ""


def _coerce(key: str, raw: Any) -> Any:
    typ, is_secret, default = CHATBOT_SCHEMA[key]
    if is_secret:
        return decrypt_secret(str(raw)) if raw else ""
    if typ == "bool":
        if isinstance(raw, bool):
            return raw
        return str(raw).strip().lower() in ("1", "true", "yes", "on")
    if typ == "int":
        return int(float(raw))
    if typ == "float":
        return float(raw)
    if typ == "json":
        if isinstance(raw, (dict, list)):
            return raw
        return json.loads(str(raw))
    return str(raw)


def invalidate_cache():
    _CACHE["t"] = 0.0
    _CACHE["vals"] = None


def load_all() -> Dict[str, Any]:
    now = time.time()
    if _CACHE["vals"] is not None and (now - _CACHE["t"]) < 15:
        return dict(_CACHE["vals"])
    rows = query("SELECT setting_key, setting_value FROM chatbot_settings") or []
    stored = {r["setting_key"]: r["setting_value"] for r in rows}
    vals: Dict[str, Any] = {}
    for k, (typ, is_secret, default) in CHATBOT_SCHEMA.items():
        if k in stored:
            try:
                vals[k] = _coerce(k, stored[k])
                continue
            except Exception:
                pass
        vals[k] = _coerce(k, default) if typ == "json" else default
    _CACHE["t"] = now
    _CACHE["vals"] = vals
    return dict(vals)


def get_setting(key: str) -> Any:
    return load_all().get(key)


def public_admin_view() -> Dict[str, Any]:
    vals = load_all()
    out: Dict[str, Any] = {}
    secrets_set: Dict[str, bool] = {}
    for k, (typ, is_secret, _default) in CHATBOT_SCHEMA.items():
        if is_secret:
            out[k] = ""
            secrets_set[k] = bool(vals.get(k))
        else:
            out[k] = vals.get(k)
    out["_secrets_set"] = secrets_set
    out["_providers"] = PROVIDER_CATALOG
    out["_tts_providers"] = TTS_PROVIDER_CATALOG
    out["_stt_providers"] = STT_PROVIDER_CATALOG
    return out


def public_user_bootstrap() -> Dict[str, Any]:
    vals = load_all()
    logo_file = vals.get("custom_logo_file") or ""
    has_custom_logo = bool(logo_file and os.path.isfile(os.path.join(BRAND_DIR, logo_file)))
    return {
        "app_name": vals["app_name"],
        "app_domain": vals["app_domain"],
        "bot_name": vals["bot_name"],
        "bot_subtitle": vals["bot_subtitle"],
        "welcome_message_en": vals["welcome_message_en"],
        "welcome_message_ta": vals["welcome_message_ta"],
        "voice_enabled": vals["voice_enabled"],
        "realtime_voice_enabled": vals["realtime_voice_enabled"],
        "voice_barge_in": vals["voice_barge_in"],
        "voice_vad_silence_ms": vals["voice_vad_silence_ms"],
        "default_language": vals["default_language"],
        "auto_detect_language": vals["auto_detect_language"],
        "auto_translate": vals["auto_translate"],
        "tts_engine": vals["tts_engine"],
        "tts_provider": vals["tts_provider"],
        "tts_auto_speak": vals["tts_auto_speak"],
        "tts_rate": vals["tts_rate"],
        "tts_fallback_browser": vals["tts_fallback_browser"],
        "stt_engine": vals["stt_engine"],
        "stt_provider": vals["stt_provider"],
        "active_provider": vals["active_provider"],
        "active_model": vals["active_model"],
        "custom_logo": has_custom_logo,
        "custom_logo_file": logo_file if has_custom_logo else None,
    }


def save_settings(updates: Dict[str, Any], user_id: int) -> Tuple[Optional[List[str]], Dict[str, str]]:
    clean: Dict[str, str] = {}
    errors: Dict[str, str] = {}
    valid_providers = {p["id"] for p in PROVIDER_CATALOG}
    valid_tts = {p["id"] for p in TTS_PROVIDER_CATALOG}
    valid_stt = {p["id"] for p in STT_PROVIDER_CATALOG}

    for k, raw in updates.items():
        if k not in CHATBOT_SCHEMA:
            continue
        typ, is_secret, _default = CHATBOT_SCHEMA[k]
        if is_secret:
            if raw is None or raw == "":
                continue  # blank means keep existing encrypted key
            if str(raw).strip() == "__CLEAR__":
                clean[k] = ""
                continue
            clean[k] = encrypt_secret(str(raw).strip())
            continue
        try:
            if typ == "bool":
                v = bool(raw) if isinstance(raw, bool) else str(raw).lower() in ("1", "true", "yes", "on")
                clean[k] = "true" if v else "false"
            elif typ == "int":
                iv = int(float(raw))
                if k == "max_tokens" and not (100 <= iv <= 8192):
                    raise ValueError("Must be between 100 and 8192")
                if k == "rag_top_k" and not (1 <= iv <= 15):
                    raise ValueError("Must be between 1 and 15")
                if k == "max_history_messages" and not (0 <= iv <= 40):
                    raise ValueError("Must be between 0 and 40")
                if k == "rate_limit_per_min" and not (1 <= iv <= 300):
                    raise ValueError("Must be between 1 and 300")
                if k == "voice_vad_silence_ms" and not (400 <= iv <= 5000):
                    raise ValueError("Voice silence delay must be between 400 and 5000 ms")
                clean[k] = str(iv)
            elif typ == "float":
                fv = float(raw)
                if k == "temperature" and not (0.0 <= fv <= 1.5):
                    raise ValueError("Temperature must be between 0.0 and 1.5")
                if k == "tts_rate" and not (0.5 <= fv <= 2.0):
                    raise ValueError("Speech rate must be between 0.5 and 2.0")
                if k == "rag_min_score" and not (0.0 <= fv <= 1.0):
                    raise ValueError("RAG minimum score must be between 0.0 and 1.0")
                clean[k] = str(round(fv, 3))
            elif typ == "json":
                parsed = raw if isinstance(raw, (dict, list)) else json.loads(str(raw))
                clean[k] = json.dumps(parsed, ensure_ascii=False)
            else:
                sv = str(raw).strip()
                if k == "active_provider" and sv not in valid_providers:
                    raise ValueError("Unsupported AI provider")
                if k == "default_language" and sv not in ("auto", "en", "ta"):
                    raise ValueError("Default language must be auto, en, or ta")
                if k == "tts_engine" and sv not in ("browser", "openai_or_browser", "cloud_or_browser"):
                    raise ValueError("Invalid TTS engine")
                if k == "tts_provider" and sv not in valid_tts:
                    raise ValueError("Unsupported TTS provider")
                if k == "stt_engine" and sv not in ("browser_with_fallback", "whisper", "cloud"):
                    raise ValueError("Invalid STT engine")
                if k == "stt_provider" and sv not in valid_stt:
                    raise ValueError("Unsupported STT provider")
                if k in ("openai_base_url", "custom_base_url", "custom_tts_url", "custom_stt_url") and sv and not sv.lower().startswith(("http://", "https://")):
                    raise ValueError("URL must start with http:// or https://")
                clean[k] = sv
        except Exception as e:
            errors[k] = str(e) or "Invalid value"

    if errors:
        return None, errors

    changed: List[str] = []
    for k, v in clean.items():
        execute(
            """INSERT INTO chatbot_settings (setting_key, setting_value, is_secret, updated_by)
               VALUES (%s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value), is_secret=VALUES(is_secret), updated_by=VALUES(updated_by)""",
            (k, v, int(CHATBOT_SCHEMA[k][1]), user_id),
        )
        changed.append(k)
    invalidate_cache()
    return changed, {}
