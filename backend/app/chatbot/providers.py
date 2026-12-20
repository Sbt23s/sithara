"""Multi-provider LLM, translation, STT & TTS REST adapters."""
import base64
import html
import time
from typing import Any, Dict, List, Optional, Tuple
import requests
from .config_store import load_all


def _clean_error(err_text: str, key: str = "") -> str:
    msg = (err_text or "Provider request failed").strip()
    if key and key in msg:
        msg = msg.replace(key, "***")
    return msg[:300]


def _resolve_provider_creds(cfg: Dict[str, Any], override: Optional[Dict[str, Any]] = None) -> Tuple[str, str, str, str]:
    """Return (provider, model, api_key, base_url)."""
    ov = override or {}
    provider = (ov.get("active_provider") or cfg.get("active_provider") or "builtin").lower()
    if provider == "gemini":
        return (
            "gemini",
            ov.get("gemini_model") or ov.get("active_model") or cfg.get("gemini_model") or "gemini-2.5-flash",
            ov.get("gemini_api_key") or cfg.get("gemini_api_key") or "",
            "https://generativelanguage.googleapis.com/v1beta",
        )
    if provider == "openai":
        return (
            "openai",
            ov.get("openai_model") or ov.get("active_model") or cfg.get("openai_model") or "gpt-4o-mini",
            ov.get("openai_api_key") or cfg.get("openai_api_key") or "",
            (ov.get("openai_base_url") or cfg.get("openai_base_url") or "https://api.openai.com/v1").rstrip("/"),
        )
    if provider == "anthropic":
        return (
            "anthropic",
            ov.get("anthropic_model") or ov.get("active_model") or cfg.get("anthropic_model") or "claude-sonnet-4-20250514",
            ov.get("anthropic_api_key") or cfg.get("anthropic_api_key") or "",
            "https://api.anthropic.com/v1",
        )
    if provider == "groq":
        return (
            "groq",
            ov.get("groq_model") or ov.get("active_model") or cfg.get("groq_model") or "llama-3.3-70b-versatile",
            ov.get("groq_api_key") or cfg.get("groq_api_key") or "",
            "https://api.groq.com/openai/v1",
        )
    if provider == "openrouter":
        return (
            "openrouter",
            ov.get("openrouter_model") or ov.get("active_model") or cfg.get("openrouter_model") or "openai/gpt-4o-mini",
            ov.get("openrouter_api_key") or cfg.get("openrouter_api_key") or "",
            "https://openrouter.ai/api/v1",
        )
    if provider == "custom":
        return (
            "custom",
            ov.get("custom_model") or ov.get("active_model") or cfg.get("custom_model") or "llama3.1",
            ov.get("custom_api_key") or cfg.get("custom_api_key") or "",
            (ov.get("custom_base_url") or cfg.get("custom_base_url") or "http://localhost:11434/v1").rstrip("/"),
        )
    return ("builtin", "claimguard-grounded-v1", "", "")


def call_llm(
    system_prompt: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 900,
    override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Call the configured AI provider. Raises RuntimeError on failure."""
    cfg = load_all()
    provider, model, api_key, base_url = _resolve_provider_creds(cfg, override)
    if provider == "builtin":
        raise RuntimeError("Built-in engine selected")

    if provider in ("gemini", "openai", "anthropic", "groq", "openrouter") and not api_key:
        raise RuntimeError(f"No API key configured for {provider}")

    t0 = time.perf_counter()

    if provider == "gemini":
        url = f"{base_url}/models/{model}:generateContent?key={api_key}"
        contents = []
        for m in messages:
            role = "model" if m["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": float(temperature), "maxOutputTokens": int(max_tokens)},
        }
        r = requests.post(url, json=payload, timeout=30)
        if r.status_code >= 400:
            try:
                err_msg = r.json().get("error", {}).get("message") or r.text
            except Exception:
                err_msg = r.text
            raise RuntimeError(_clean_error(err_msg, api_key))
        data = r.json()
        cands = data.get("candidates") or []
        parts = (cands[0].get("content") or {}).get("parts", []) if cands else []
        text = "\n".join(p.get("text", "") for p in parts).strip()
        if not text:
            raise RuntimeError("Gemini returned an empty response")
        usage = data.get("usageMetadata") or {}
        tokens = int(usage.get("totalTokenCount") or 0) or None
        return {
            "text": text,
            "provider": provider,
            "model": model,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "tokens_used": tokens,
        }

    if provider == "anthropic":
        url = f"{base_url}/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
            "system": system_prompt,
            "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
        }
        r = requests.post(url, headers=headers, json=payload, timeout=30)
        if r.status_code >= 400:
            try:
                err_msg = r.json().get("error", {}).get("message") or r.text
            except Exception:
                err_msg = r.text
            raise RuntimeError(_clean_error(err_msg, api_key))
        data = r.json()
        blocks = data.get("content") or []
        text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        if not text:
            raise RuntimeError("Anthropic returned an empty response")
        usage = data.get("usage") or {}
        tokens = int(usage.get("input_tokens", 0) + usage.get("output_tokens", 0)) or None
        return {
            "text": text,
            "provider": provider,
            "model": model,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "tokens_used": tokens,
        }

    # OpenAI, Groq, OpenRouter, Custom OpenAI-compatible
    url = f"{base_url}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if provider == "openrouter":
        headers["HTTP-Referer"] = "http://localhost:5178"
        headers["X-Title"] = cfg.get("app_name") or "ClaimGuard"
    payload = {
        "model": model,
        "temperature": float(temperature),
        "max_tokens": int(max_tokens),
        "messages": [{"role": "system", "content": system_prompt}]
        + [{"role": m["role"], "content": m["content"]} for m in messages],
    }
    r = requests.post(url, headers=headers, json=payload, timeout=30)
    if r.status_code >= 400:
        try:
            err_msg = r.json().get("error", {}).get("message") or r.text
        except Exception:
            err_msg = r.text
        raise RuntimeError(_clean_error(err_msg, api_key))
    data = r.json()
    choices = data.get("choices") or []
    text = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
    if not text:
        raise RuntimeError(f"{provider} returned an empty response")
    usage = data.get("usage") or {}
    tokens = int(usage.get("total_tokens") or 0) or None
    return {
        "text": text,
        "provider": provider,
        "model": model,
        "latency_ms": int((time.perf_counter() - t0) * 1000),
        "tokens_used": tokens,
    }


def test_provider_connection(override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = load_all()
    provider, model, _api_key, _base_url = _resolve_provider_creds(cfg, override)
    if provider == "builtin":
        return {
            "ok": True,
            "provider": "builtin",
            "model": model,
            "latency_ms": 1,
            "reply": "Built-in Grounded DB + RAG Synthesizer is active and ready.",
            "error": None,
        }
    try:
        res = call_llm(
            system_prompt="You are performing a health check. Reply briefly in one sentence confirming you are online.",
            messages=[{"role": "user", "content": "Say hello and confirm model readiness."}],
            temperature=0.0,
            max_tokens=80,
            override=override,
        )
        return {
            "ok": True,
            "provider": res["provider"],
            "model": res["model"],
            "latency_ms": res["latency_ms"],
            "reply": res["text"],
            "error": None,
        }
    except Exception as e:
        return {
            "ok": False,
            "provider": provider,
            "model": model,
            "latency_ms": 0,
            "reply": None,
            "error": str(e),
        }


def translate_via_llm(text: str, target_lang: str) -> Optional[str]:
    """Translate text cleanly between English and Tamil using active external LLM if available."""
    cfg = load_all()
    if (cfg.get("active_provider") or "builtin") == "builtin":
        return None
    target_name = "Tamil (தமிழ்)" if target_lang == "ta" else "English"
    sys_prompt = (
        f"You are a precise bilingual translator for an enterprise application. Translate the user's text into {target_name}. "
        "Preserve all numbers, IDs, policy numbers, currency amounts (Rs.), dates, and Markdown structure exactly. "
        "Output ONLY the translated text with no preamble."
    )
    try:
        res = call_llm(sys_prompt, [{"role": "user", "content": text}], temperature=0.1, max_tokens=1200)
        return res["text"]
    except Exception:
        return None


def transcribe_audio_whisper(
    audio_bytes: bytes,
    filename: str,
    content_type: str,
    language_hint: Optional[str] = None,
    override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Unified Speech-to-Text across OpenAI, Groq, Deepgram, ElevenLabs Scribe, or custom Whisper endpoint."""
    cfg = load_all()
    ov = override or {}
    stt_provider = (ov.get("stt_provider") or cfg.get("stt_provider") or "browser").lower()

    # Backward compatibility: if stt_provider is 'browser', still check legacy stt_engine / saved keys
    if stt_provider == "browser":
        openai_key = ov.get("stt_api_key") or cfg.get("stt_api_key") or cfg.get("openai_api_key") or ""
        groq_key = cfg.get("groq_api_key") or ""
        active = (cfg.get("active_provider") or "builtin").lower()
        if active == "groq" and groq_key:
            stt_provider = "groq_stt"
        elif openai_key:
            stt_provider = "openai_stt"
        elif groq_key:
            stt_provider = "groq_stt"
        else:
            raise RuntimeError("Browser speech recognition is active (no cloud STT key configured).")

    if stt_provider == "deepgram_stt":
        key = ov.get("deepgram_api_key") or ov.get("stt_api_key") or cfg.get("deepgram_api_key") or cfg.get("stt_api_key") or ""
        if not key:
            raise RuntimeError("Deepgram API key is required.")
        model = ov.get("deepgram_model") or cfg.get("deepgram_model") or "nova-2"
        params = {"model": model, "smart_format": "true"}
        if language_hint in ("en", "ta"):
            params["language"] = "ta" if language_hint == "ta" else "en"
        else:
            params["detect_language"] = "true"
        r = requests.post(
            "https://api.deepgram.com/v1/listen",
            headers={"Authorization": f"Token {key}", "Content-Type": content_type or "audio/webm"},
            params=params,
            data=audio_bytes,
            timeout=30,
        )
        if r.status_code >= 400:
            raise RuntimeError(_clean_error(r.text, key))
        alts = (((r.json().get("results") or {}).get("channels") or [{}])[0].get("alternatives") or [{}])
        text = (alts[0].get("transcript") or "").strip()
        return {"text": text, "provider": "deepgram", "model": model}

    if stt_provider == "elevenlabs_stt":
        key = ov.get("elevenlabs_api_key") or ov.get("stt_api_key") or cfg.get("elevenlabs_api_key") or cfg.get("stt_api_key") or ""
        if not key:
            raise RuntimeError("ElevenLabs API key is required for Scribe STT.")
        data: Dict[str, Any] = {"model_id": "scribe_v1"}
        if language_hint in ("en", "ta"):
            data["language_code"] = "tam" if language_hint == "ta" else "eng"
        r = requests.post(
            "https://api.elevenlabs.io/v1/speech-to-text",
            headers={"xi-api-key": key},
            files={"file": (filename or "voice.webm", audio_bytes, content_type or "audio/webm")},
            data=data,
            timeout=30,
        )
        if r.status_code >= 400:
            raise RuntimeError(_clean_error(r.text, key))
        return {"text": (r.json().get("text") or "").strip(), "provider": "elevenlabs", "model": "scribe_v1"}

    if stt_provider == "groq_stt":
        key = ov.get("stt_api_key") or cfg.get("stt_api_key") or cfg.get("groq_api_key") or ""
        if not key:
            raise RuntimeError("Groq STT API key is required.")
        base = "https://api.groq.com/openai/v1"
        model = ov.get("groq_stt_model") or cfg.get("groq_stt_model") or "whisper-large-v3-turbo"
        prov = "groq"
    elif stt_provider == "custom_stt":
        key = ov.get("stt_api_key") or cfg.get("stt_api_key") or ""
        base = (ov.get("custom_stt_url") or cfg.get("custom_stt_url") or "").rstrip("/")
        if not base:
            raise RuntimeError("Custom STT endpoint URL is required.")
        model = "whisper-1"
        prov = "custom_stt"
        url = base if base.endswith("/transcriptions") else f"{base}/audio/transcriptions"
    else:
        key = ov.get("stt_api_key") or ov.get("openai_api_key") or cfg.get("stt_api_key") or cfg.get("openai_api_key") or ""
        if not key:
            raise RuntimeError("OpenAI STT API key is required.")
        base = (ov.get("openai_base_url") or cfg.get("openai_base_url") or "https://api.openai.com/v1").rstrip("/")
        model = ov.get("openai_stt_model") or cfg.get("openai_stt_model") or "whisper-1"
        prov = "openai"

    if stt_provider != "custom_stt":
        url = f"{base}/audio/transcriptions"

    data = {"model": model}
    if language_hint in ("en", "ta"):
        data["language"] = language_hint
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    r = requests.post(
        url,
        headers=headers,
        files={"file": (filename or "voice.webm", audio_bytes, content_type or "audio/webm")},
        data=data,
        timeout=30,
    )
    if r.status_code >= 400:
        raise RuntimeError(_clean_error(r.text, key))
    text = (r.json().get("text") or "").strip()
    return {"text": text, "provider": prov, "model": model}


def synthesize_speech(
    text: str,
    lang: str = "en",
    override: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[bytes], str, str]:
    """
    Unified Text-to-Voice (TTS) across ElevenLabs, OpenAI TTS, Google Cloud TTS, Azure AI Speech, and Custom TTS.
    Returns (audio_bytes_or_None, mime_type, provider_used). Raises RuntimeError on explicit API error when provider != browser.
    """
    cfg = load_all()
    ov = override or {}
    provider = (ov.get("tts_provider") or cfg.get("tts_provider") or "").lower()
    if not provider or provider == "browser":
        if cfg.get("tts_engine") == "openai_or_browser" and (ov.get("tts_api_key") or cfg.get("tts_api_key") or cfg.get("openai_api_key")):
            provider = "openai_tts"
        else:
            return None, "audio/mpeg", "browser"

    clean = (text or "").strip()[:4000]
    if not clean:
        raise RuntimeError("Empty text cannot be synthesized.")

    if provider == "elevenlabs":
        key = ov.get("elevenlabs_api_key") or cfg.get("elevenlabs_api_key") or ""
        if not key:
            raise RuntimeError("ElevenLabs API key is not configured.")
        voice_id = (ov.get("elevenlabs_voice_id") or cfg.get("elevenlabs_voice_id") or "EXAVITQu4vr4xnSDxMaL").strip()
        model_id = (ov.get("elevenlabs_model_id") or cfg.get("elevenlabs_model_id") or "eleven_multilingual_v2").strip()
        r = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
            json={"text": clean, "model_id": model_id, "voice_settings": {"stability": 0.45, "similarity_boost": 0.78}},
            timeout=30,
        )
        if r.status_code >= 400:
            raise RuntimeError(_clean_error(r.text, key))
        return r.content, "audio/mpeg", "elevenlabs"

    if provider == "google_tts":
        key = ov.get("google_tts_api_key") or cfg.get("google_tts_api_key") or ""
        if not key:
            raise RuntimeError("Google Cloud TTS API key is not configured.")
        voice_name = (
            (ov.get("google_tts_voice_ta") or cfg.get("google_tts_voice_ta") or "ta-IN-Wavenet-A")
            if lang == "ta"
            else (ov.get("google_tts_voice_en") or cfg.get("google_tts_voice_en") or "en-IN-Neural2-D")
        ).strip()
        lang_code = "ta-IN" if lang == "ta" else ("-".join(voice_name.split("-")[:2]) if "-" in voice_name else "en-IN")
        r = requests.post(
            f"https://texttospeech.googleapis.com/v1/text:synthesize?key={key}",
            json={
                "input": {"text": clean},
                "voice": {"languageCode": lang_code, "name": voice_name},
                "audioConfig": {"audioEncoding": "MP3", "speakingRate": float(ov.get("tts_rate") or cfg.get("tts_rate") or 1.0)},
            },
            timeout=30,
        )
        if r.status_code >= 400:
            raise RuntimeError(_clean_error(r.text, key))
        b64 = r.json().get("audioContent") or ""
        if not b64:
            raise RuntimeError("Google Cloud TTS returned empty audio.")
        return base64.b64decode(b64), "audio/mpeg", "google_tts"

    if provider == "azure_tts":
        key = ov.get("azure_speech_key") or cfg.get("azure_speech_key") or ""
        region = (ov.get("azure_speech_region") or cfg.get("azure_speech_region") or "centralindia").strip()
        if not key:
            raise RuntimeError("Azure Speech API key is not configured.")
        voice_name = (
            (ov.get("azure_tts_voice_ta") or cfg.get("azure_tts_voice_ta") or "ta-IN-PallaviNeural")
            if lang == "ta"
            else (ov.get("azure_tts_voice_en") or cfg.get("azure_tts_voice_en") or "en-IN-NeerjaNeural")
        ).strip()
        xml_lang = "ta-IN" if lang == "ta" else "en-IN"
        ssml = (
            f"<speak version='1.0' xml:lang='{xml_lang}'>"
            f"<voice xml:lang='{xml_lang}' name='{html.escape(voice_name)}'>{html.escape(clean)}</voice>"
            "</speak>"
        )
        r = requests.post(
            f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
            headers={
                "Ocp-Apim-Subscription-Key": key,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
                "User-Agent": "ClaimGuardAI",
            },
            data=ssml.encode("utf-8"),
            timeout=30,
        )
        if r.status_code >= 400:
            raise RuntimeError(_clean_error(r.text, key))
        return r.content, "audio/mpeg", "azure_tts"

    if provider == "custom_tts":
        url = (ov.get("custom_tts_url") or cfg.get("custom_tts_url") or "").strip().rstrip("/")
        key = ov.get("custom_tts_api_key") or cfg.get("custom_tts_api_key") or ""
        if not url:
            raise RuntimeError("Custom TTS URL is not configured.")
        endpoint = url if url.endswith("/speech") else f"{url}/audio/speech"
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        r = requests.post(
            endpoint,
            headers=headers,
            json={"model": "tts-1", "voice": ov.get("openai_tts_voice") or cfg.get("openai_tts_voice") or "alloy", "input": clean},
            timeout=30,
        )
        if r.status_code >= 400:
            raise RuntimeError(_clean_error(r.text, key))
        return r.content, "audio/mpeg", "custom_tts"

    # openai_tts
    key = ov.get("tts_api_key") or ov.get("openai_api_key") or cfg.get("tts_api_key") or cfg.get("openai_api_key") or ""
    if not key:
        raise RuntimeError("OpenAI TTS API key is not configured.")
    base = (ov.get("openai_base_url") or cfg.get("openai_base_url") or "https://api.openai.com/v1").rstrip("/")
    model = ov.get("openai_tts_model") or cfg.get("openai_tts_model") or "gpt-4o-mini-tts"
    voice = ov.get("openai_tts_voice") or cfg.get("openai_tts_voice") or "alloy"
    r = requests.post(
        f"{base}/audio/speech",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": model, "voice": voice, "input": clean},
        timeout=30,
    )
    if r.status_code >= 400:
        raise RuntimeError(_clean_error(r.text, key))
    return r.content, "audio/mpeg", "openai_tts"


def test_tts_connection(text: str, lang: str = "en", override: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    t0 = time.perf_counter()
    try:
        audio, mime, prov = synthesize_speech(text, lang, override=override)
        latency = int((time.perf_counter() - t0) * 1000)
        if audio is None:
            return {
                "ok": True,
                "provider": "browser",
                "latency_ms": 1,
                "audio_b64": None,
                "mime": None,
                "message": "Browser Neural Speech Synthesis selected (instant client-side voice).",
                "error": None,
            }
        return {
            "ok": True,
            "provider": prov,
            "latency_ms": latency,
            "audio_b64": base64.b64encode(audio).decode("ascii"),
            "mime": mime,
            "message": f"Synthesized {len(audio)} bytes via {prov}.",
            "error": None,
        }
    except Exception as e:
        return {
            "ok": False,
            "provider": (override or {}).get("tts_provider") or load_all().get("tts_provider") or "browser",
            "latency_ms": 0,
            "audio_b64": None,
            "mime": None,
            "message": None,
            "error": str(e),
        }


def synthesize_speech_openai(text: str, lang: str = "en") -> Optional[bytes]:
    try:
        audio, _mime, _prov = synthesize_speech(text, lang)
        return audio
    except Exception:
        return None
