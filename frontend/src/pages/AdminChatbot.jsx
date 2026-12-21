import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";
import BrandLoader from "../components/BrandLoader";
import { useToast } from "../components/Toast";
import {
  Alert,
  Badge,
  Button,
  Card,
  ErrorState,
  Field,
  PageHeader,
  ProgressBar,
  Select,
  StatCard,
  Textarea,
} from "../components/ui";
import { dateTimeText } from "../utils";

const TABS = [
  ["providers", "AI Providers & Keys"],
  ["voice", "Voice, Language & Branding"],
  ["rbac", "Universal App & Role Policies"],
  ["analytics", "Analytics & Logs"],
];

export default function AdminChatbot() {
  const toast = useToast();
  const [tab, setTab] = useState("providers");
  const [cfg, setCfg] = useState(null);
  const [form, setForm] = useState({});
  const [baseline, setBaseline] = useState("");      // saved state, to know whether anything was edited
  const dirty = baseline !== "" && JSON.stringify(form) !== baseline;
  const [analytics, setAnalytics] = useState(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [ttsTesting, setTtsTesting] = useState(false);
  const [ttsTestResult, setTtsTestResult] = useState(null);
  const [ttsTestLang, setTtsTestLang] = useState("en");
  const [logoBusy, setLogoBusy] = useState(false);
  const [logoUrl, setLogoUrl] = useState(null);

  const loadConfig = useCallback(async () => {
    setError("");
    try {
      const res = await api.get("/admin/chatbot/config");
      setCfg(res.data);
      const loaded = {
        ...res.data,
        role_policies_str: JSON.stringify(res.data.role_policies_json || {}, null, 2),
        data_modules_str: JSON.stringify(res.data.data_modules_json || [], null, 2),
      };
      setForm(loaded);
      setBaseline(JSON.stringify(loaded));
      if (res.data.custom_logo_file) {
        try {
          const r = await api.get("/chatbot/logo", { responseType: "blob" });
          setLogoUrl(URL.createObjectURL(r.data));
        } catch {
          setLogoUrl(null);
        }
      } else {
        setLogoUrl(null);
      }
    } catch (err) {
      setError(errorText(err));
    }
  }, []);

  const loadAnalytics = useCallback(async () => {
    try {
      const res = await api.get("/admin/chatbot/analytics");
      setAnalytics(res.data);
    } catch (err) {
      toast.error(errorText(err));
    }
  }, [toast]);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  useEffect(() => {     // warn before closing the tab with unsaved edits
    if (!dirty) return undefined;
    const warn = (e) => { e.preventDefault(); e.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  useEffect(() => {
    if (tab === "analytics") loadAnalytics();
  }, [tab, loadAnalytics]);

  const setVal = (k, v) => setForm((prev) => ({ ...prev, [k]: v }));

  const providers = cfg?._providers || [];
  const ttsProviders = cfg?._tts_providers || [];
  const sttProviders = cfg?._stt_providers || [];
  const secretsSet = cfg?._secrets_set || {};
  const activeProvObj = providers.find((p) => p.id === form.active_provider) || providers[0];
  const activeTtsObj = ttsProviders.find((p) => p.id === (form.tts_provider || "browser")) || ttsProviders[0];
  const activeSttObj = sttProviders.find((p) => p.id === (form.stt_provider || "browser")) || sttProviders[0];

  const handleProviderChange = (newProv) => {
    const found = providers.find((p) => p.id === newProv);
    const defaultModel = found?.models?.[0]?.id || "";
    const modelField =
      newProv === "gemini"
        ? "gemini_model"
        : newProv === "openai"
        ? "openai_model"
        : newProv === "anthropic"
        ? "anthropic_model"
        : newProv === "groq"
        ? "groq_model"
        : newProv === "openrouter"
        ? "openrouter_model"
        : newProv === "custom"
        ? "custom_model"
        : "active_model";
    setForm((prev) => ({
      ...prev,
      active_provider: newProv,
      active_model: prev[modelField] || defaultModel,
    }));
    setTestResult(null);
  };

  const buildPayload = () => {
    const payload = {};
    const skip = new Set(["_secrets_set", "_providers", "_tts_providers", "_stt_providers", "role_policies_str", "data_modules_str"]);
    for (const [k, v] of Object.entries(form)) {
      if (skip.has(k)) continue;
      if (k.endsWith("_key")) {
        if (v && String(v).trim() !== "") payload[k] = String(v).trim();
      } else {
        payload[k] = v;
      }
    }
    if (form.role_policies_str) {
      payload.role_policies_json = JSON.parse(form.role_policies_str);
    }
    if (form.data_modules_str) {
      payload.data_modules_json = JSON.parse(form.data_modules_str);
    }
    return payload;
  };

  const save = async () => {
    let payload;
    try {
      payload = buildPayload();
    } catch {
      return toast.error("Role Policies or Data Modules JSON is invalid.");
    }
    setSaving(true);
    try {
      await api.put("/admin/chatbot/config", { values: payload });
      toast.success("AI Chatbot settings saved and active immediately.");
      await loadConfig();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setSaving(false);
    }
  };

  const testConnection = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const override = {
        active_provider: form.active_provider,
        active_model: form.active_model,
        gemini_model: form.gemini_model,
        openai_model: form.openai_model,
        openai_base_url: form.openai_base_url,
        anthropic_model: form.anthropic_model,
        groq_model: form.groq_model,
        openrouter_model: form.openrouter_model,
        custom_model: form.custom_model,
        custom_base_url: form.custom_base_url,
      };
      for (const k of ["gemini_api_key", "openai_api_key", "anthropic_api_key", "groq_api_key", "openrouter_api_key", "custom_api_key"]) {
        if (form[k] && String(form[k]).trim()) override[k] = String(form[k]).trim();
      }
      const res = await api.post("/admin/chatbot/test-provider", { override });
      setTestResult(res.data);
      if (res.data.ok) toast.success(`Connected to ${res.data.provider} (${res.data.latency_ms} ms)`);
      else toast.error(res.data.error || "Connection test failed");
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setTesting(false);
    }
  };

  const clearApiKey = async (keyField) => {
    try {
      await api.put("/admin/chatbot/config", { values: { [keyField]: "__CLEAR__" } });
      toast.success("API key cleared.");
      loadConfig();
    } catch (err) {
      toast.error(errorText(err));
    }
  };

  const testTtsVoice = async () => {
    setTtsTesting(true);
    setTtsTestResult(null);
    const sampleText =
      ttsTestLang === "ta"
        ? "வணக்கம்! ClaimGuard குரல் உதவி தயார் நிலையில் உள்ளது."
        : "Hello! ClaimGuard real-time voice assistant is configured and ready.";
    try {
      const override = {
        tts_provider: form.tts_provider || "browser",
        tts_rate: form.tts_rate || 1.0,
        elevenlabs_voice_id: form.elevenlabs_voice_id,
        elevenlabs_model_id: form.elevenlabs_model_id,
        openai_tts_model: form.openai_tts_model,
        openai_tts_voice: form.openai_tts_voice,
        openai_base_url: form.openai_base_url,
        google_tts_voice_en: form.google_tts_voice_en,
        google_tts_voice_ta: form.google_tts_voice_ta,
        azure_speech_region: form.azure_speech_region,
        azure_tts_voice_en: form.azure_tts_voice_en,
        azure_tts_voice_ta: form.azure_tts_voice_ta,
        custom_tts_url: form.custom_tts_url,
      };
      for (const k of ["tts_api_key", "elevenlabs_api_key", "google_tts_api_key", "azure_speech_key", "custom_tts_api_key", "openai_api_key"]) {
        if (form[k] && String(form[k]).trim()) override[k] = String(form[k]).trim();
      }
      const res = await api.post("/admin/chatbot/test-tts", { text: sampleText, language: ttsTestLang, override });
      setTtsTestResult(res.data);
      if (res.data.ok) {
        if (res.data.audio_b64) {
          const audio = new Audio(`data:${res.data.mime || "audio/mpeg"};base64,${res.data.audio_b64}`);
          audio.play().catch(() => {});
        } else if ("speechSynthesis" in window) {
          const u = new SpeechSynthesisUtterance(sampleText);
          u.lang = ttsTestLang === "ta" ? "ta-IN" : "en-IN";
          u.rate = Number(form.tts_rate) || 1.0;
          window.speechSynthesis.speak(u);
        }
        toast.success(`Voice test passed (${res.data.provider})`);
      } else {
        toast.error(res.data.error || "Voice test failed");
      }
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setTtsTesting(false);
    }
  };

  const uploadLogo = async (e) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    if (!f.type.startsWith("image/") && !/\.(png|jpe?g|jfif|webp|gif|bmp)$/i.test(f.name)) return toast.error("Please choose an image file (PNG, JPG or WEBP).");
    if (f.size > 8 * 1024 * 1024) return toast.error("The image is larger than 8 MB.");
    setLogoBusy(true);
    try {
      const fd = new FormData();
      fd.append("image", f);
      await api.post("/admin/chatbot/logo", fd);
      toast.success("Company chatbot logo updated.");
      loadConfig();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setLogoBusy(false);
    }
  };

  const resetLogo = async () => {
    setLogoBusy(true);
    try {
      await api.delete("/admin/chatbot/logo");
      toast.success("Default ClaimGuard company logo restored.");
      loadConfig();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setLogoBusy(false);
    }
  };

  const header = (
    <PageHeader
      title="AI Chatbot Configuration"
      subtitle="Configure AI providers, API keys, models, Tamil/English voice, role policies, universal app settings & analytics."
      actions={
        <>
          <Link className="btn btn-secondary" to="/admin/knowledge">Knowledge Base (RAG)</Link>
          <Link className="btn btn-primary" to="/assistant">Open AI Assistant</Link>
        </>
      }
    />
  );

  if (error && !cfg) return <>{header}<ErrorState message={error} onRetry={loadConfig} /></>;
  if (!cfg) {
    return (
      <>
        {header}
        <Card><div style={{ padding: 36, display: "grid", placeItems: "center" }}><BrandLoader size="lg" label="Loading AI Chatbot Configuration..." /></div></Card>
      </>
    );
  }

  const keyFieldMap = {
    gemini: "gemini_api_key",
    openai: "openai_api_key",
    anthropic: "anthropic_api_key",
    groq: "groq_api_key",
    openrouter: "openrouter_api_key",
    custom: "custom_api_key",
  };
  const modelFieldMap = {
    gemini: "gemini_model",
    openai: "openai_model",
    anthropic: "anthropic_model",
    groq: "groq_model",
    openrouter: "openrouter_model",
    custom: "custom_model",
  };
  const activeKeyField = keyFieldMap[form.active_provider];
  const activeModelField = modelFieldMap[form.active_provider];

  return (
    <>
      {header}

      <div className="cg-tabs" role="tablist">
        {TABS.map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={`cg-tab${tab === id ? " active" : ""}`}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "providers" && (
        <>
          <Alert tone="blue">
            API keys are encrypted at rest and never exposed in browser responses. You can use the <strong>Built-in Grounded AI Engine</strong> with zero keys, or connect Gemini, OpenAI, Anthropic, Groq, OpenRouter, or a custom local/self-hosted model.
          </Alert>

          <Card
            title="Active AI Provider & Model"
            actions={
              <Button variant="secondary" loading={testing} onClick={testConnection}>
                Test AI Connection
              </Button>
            }
          >
            <div className="form-grid">
              <Select
                label="AI Provider"
                value={form.active_provider || "builtin"}
                onChange={(e) => handleProviderChange(e.target.value)}
                hint={activeProvObj?.description}
              >
                {providers.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </Select>

              {activeProvObj && activeProvObj.models?.length > 0 && (
                <Select
                  label="Preset Model"
                  value={
                    activeProvObj.models.some((m) => m.id === (form[activeModelField] || form.active_model))
                      ? form[activeModelField] || form.active_model
                      : "__custom__"
                  }
                  onChange={(e) => {
                    const val = e.target.value;
                    if (val !== "__custom__") {
                      setVal("active_model", val);
                      if (activeModelField) setVal(activeModelField, val);
                    }
                  }}
                >
                  {activeProvObj.models.map((m) => (
                    <option key={m.id} value={m.id}>{m.label}</option>
                  ))}
                  <option value="__custom__">Custom model ID...</option>
                </Select>
              )}

              {activeModelField && (
                <Field
                  label="Model ID (Editable)"
                  value={form[activeModelField] || ""}
                  onChange={(e) => {
                    setVal(activeModelField, e.target.value);
                    setVal("active_model", e.target.value);
                  }}
                  hint="Type any exact model slug supported by the chosen provider."
                />
              )}

              {activeKeyField && (
                <div>
                  <Field
                    label={`${activeProvObj?.name || ""} API Key`}
                    type="password"
                    autoComplete="new-password"
                    value={form[activeKeyField] || ""}
                    placeholder={secretsSet[activeKeyField] ? "Saved (encrypted) — type to replace" : "Paste API key"}
                    onChange={(e) => setVal(activeKeyField, e.target.value)}
                    hint={secretsSet[activeKeyField] ? "Key is securely stored." : "Required for this cloud provider."}
                  />
                  {secretsSet[activeKeyField] && (
                    <Button variant="secondary" className="btn-sm" onClick={() => clearApiKey(activeKeyField)} style={{ marginTop: -6, marginBottom: 12 }}>
                      Remove stored key
                    </Button>
                  )}
                </div>
              )}

              {(form.active_provider === "openai" || form.active_provider === "custom") && (
                <Field
                  label="API Base URL"
                  value={form.active_provider === "openai" ? form.openai_base_url || "" : form.custom_base_url || ""}
                  onChange={(e) =>
                    setVal(form.active_provider === "openai" ? "openai_base_url" : "custom_base_url", e.target.value)
                  }
                  hint="Example: https://api.openai.com/v1 or http://localhost:11434/v1"
                />
              )}

              <Field
                label="Temperature (0.0 – 1.5)"
                type="number"
                step="0.05"
                min="0"
                max="1.5"
                value={form.temperature ?? 0.2}
                onChange={(e) => setVal("temperature", e.target.value)}
                hint="Lower values (0.1–0.3) give stricter factual accuracy."
              />

              <Field
                label="Max Output Tokens"
                type="number"
                min="100"
                max="8192"
                value={form.max_tokens ?? 900}
                onChange={(e) => setVal("max_tokens", e.target.value)}
              />

              <Field
                label="RAG Top-K Chunks"
                type="number"
                min="1"
                max="15"
                value={form.rag_top_k ?? 5}
                onChange={(e) => setVal("rag_top_k", e.target.value)}
              />

              <Field
                label="Rate Limit (Messages / Min / User)"
                type="number"
                min="1"
                max="300"
                value={form.rate_limit_per_min ?? 30}
                onChange={(e) => setVal("rate_limit_per_min", e.target.value)}
              />
            </div>

            <label className="check-row">
              <input
                type="checkbox"
                checked={!!form.fallback_to_builtin}
                onChange={(e) => setVal("fallback_to_builtin", e.target.checked)}
              />
              <span>
                <strong>Automatic fallback to Built-in Grounded Engine</strong>
                <br />
                <span className="cell-sub">If an external AI provider fails or has no key configured, seamlessly answer using real-time DB + RAG.</span>
              </span>
            </label>

            <label className="check-row">
              <input
                type="checkbox"
                checked={!!form.strict_grounding}
                onChange={(e) => setVal("strict_grounding", e.target.checked)}
              />
              <span>
                <strong>Strict Anti-Hallucination & RBAC Grounding</strong>
                <br />
                <span className="cell-sub">Forbids inventing statistics or exposing fields outside the logged-in user's permissions.</span>
              </span>
            </label>

            {testResult && (
              <Alert tone={testResult.ok ? "green" : "red"}>
                <strong>{testResult.ok ? "Connection Verified" : "Connection Failed"}</strong> · {testResult.provider} ({testResult.model})
                {testResult.ok ? ` · ${testResult.latency_ms} ms — "${testResult.reply}"` : ` — ${testResult.error}`}
              </Alert>
            )}
          </Card>

          <Card title="All Saved Provider Keys Overview">
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Provider</th>
                    <th>Configured Model</th>
                    <th>API Key Status</th>
                  </tr>
                </thead>
                <tbody>
                  {providers.map((p) => {
                    const kf = keyFieldMap[p.id];
                    const mf = modelFieldMap[p.id];
                    return (
                      <tr key={p.id}>
                        <td>
                          <strong>{p.name}</strong>{" "}
                          {form.active_provider === p.id && <Badge tone="green">Active</Badge>}
                        </td>
                        <td><code>{mf ? form[mf] : p.models[0]?.id}</code></td>
                        <td>
                          {!kf ? (
                            <Badge tone="blue">No key required</Badge>
                          ) : secretsSet[kf] ? (
                            <Badge tone="green">Saved (Encrypted)</Badge>
                          ) : (
                            <Badge tone="gray">Not set</Badge>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}

      {tab === "voice" && (
        <>
          <Alert tone="blue">
            Configure dedicated API keys for <strong>Text-to-Voice (TTS)</strong> and <strong>Speech-to-Text (STT)</strong> independently from your LLM provider. All voice API keys are encrypted at rest and never exposed in browser responses.
          </Alert>

          <Card
            title="Text-to-Voice (TTS) Provider & API Key"
            actions={
              <div className="row" style={{ gap: 8 }}>
                <select className="input" style={{ width: "auto", padding: "6px 10px" }} value={ttsTestLang} onChange={(e) => setTtsTestLang(e.target.value)}>
                  <option value="en">Sample: English</option>
                  <option value="ta">Sample: தமிழ்</option>
                </select>
                <Button variant="secondary" loading={ttsTesting} onClick={testTtsVoice}>
                  🔊 Test Voice &amp; Play
                </Button>
              </div>
            }
          >
            <div className="form-grid">
              <Select
                label="Text-to-Voice (TTS) Provider"
                value={form.tts_provider || "browser"}
                onChange={(e) => {
                  const val = e.target.value;
                  setVal("tts_provider", val);
                  setVal("tts_engine", val === "browser" ? "browser" : "openai_or_browser");
                  setTtsTestResult(null);
                }}
                hint={activeTtsObj?.description}
              >
                {ttsProviders.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </Select>

              <Field
                label="Speech Playback Rate (0.5 – 2.0)"
                type="number"
                step="0.1"
                min="0.5"
                max="2.0"
                value={form.tts_rate ?? 1.0}
                onChange={(e) => setVal("tts_rate", e.target.value)}
              />

              {form.tts_provider === "elevenlabs" && (
                <>
                  <div>
                    <Field
                      label="ElevenLabs API Key"
                      type="password"
                      autoComplete="new-password"
                      value={form.elevenlabs_api_key || ""}
                      placeholder={secretsSet.elevenlabs_api_key ? "Saved (encrypted) — type to replace" : "Paste ElevenLabs xi-api-key"}
                      onChange={(e) => setVal("elevenlabs_api_key", e.target.value)}
                    />
                    {secretsSet.elevenlabs_api_key && (
                      <Button variant="secondary" className="btn-sm" onClick={() => clearApiKey("elevenlabs_api_key")} style={{ marginTop: -6, marginBottom: 12 }}>
                        Remove ElevenLabs Key
                      </Button>
                    )}
                  </div>
                  <Select
                    label="ElevenLabs Model (Multilingual EN & தமிழ்)"
                    value={form.elevenlabs_model_id || "eleven_multilingual_v2"}
                    onChange={(e) => setVal("elevenlabs_model_id", e.target.value)}
                  >
                    {(activeTtsObj?.models || []).map((m) => (
                      <option key={m.id} value={m.id}>{m.label}</option>
                    ))}
                  </Select>
                  <Select
                    label="Preset Voice"
                    value={
                      (activeTtsObj?.voices || []).some((v) => v.id === form.elevenlabs_voice_id)
                        ? form.elevenlabs_voice_id
                        : "__custom__"
                    }
                    onChange={(e) => e.target.value !== "__custom__" && setVal("elevenlabs_voice_id", e.target.value)}
                  >
                    {(activeTtsObj?.voices || []).map((v) => (
                      <option key={v.id} value={v.id}>{v.label}</option>
                    ))}
                    <option value="__custom__">Custom Voice ID...</option>
                  </Select>
                  <Field
                    label="ElevenLabs Voice ID"
                    value={form.elevenlabs_voice_id || ""}
                    onChange={(e) => setVal("elevenlabs_voice_id", e.target.value)}
                  />
                </>
              )}

              {form.tts_provider === "openai_tts" && (
                <>
                  <div>
                    <Field
                      label="Dedicated TTS API Key (OpenAI)"
                      type="password"
                      autoComplete="new-password"
                      value={form.tts_api_key || ""}
                      placeholder={secretsSet.tts_api_key ? "Saved (encrypted) — type to replace" : secretsSet.openai_api_key ? "Blank = reuse OpenAI LLM key" : "Paste OpenAI TTS key"}
                      onChange={(e) => setVal("tts_api_key", e.target.value)}
                    />
                    {secretsSet.tts_api_key && (
                      <Button variant="secondary" className="btn-sm" onClick={() => clearApiKey("tts_api_key")} style={{ marginTop: -6, marginBottom: 12 }}>
                        Remove TTS Key
                      </Button>
                    )}
                  </div>
                  <Select
                    label="OpenAI TTS Model"
                    value={form.openai_tts_model || "gpt-4o-mini-tts"}
                    onChange={(e) => setVal("openai_tts_model", e.target.value)}
                  >
                    {(activeTtsObj?.models || []).map((m) => (
                      <option key={m.id} value={m.id}>{m.label}</option>
                    ))}
                  </Select>
                  <Select
                    label="OpenAI Voice"
                    value={form.openai_tts_voice || "alloy"}
                    onChange={(e) => setVal("openai_tts_voice", e.target.value)}
                  >
                    {(activeTtsObj?.voices || []).map((v) => (
                      <option key={v.id} value={v.id}>{v.label}</option>
                    ))}
                  </Select>
                </>
              )}

              {form.tts_provider === "google_tts" && (
                <>
                  <div>
                    <Field
                      label="Google Cloud TTS API Key"
                      type="password"
                      autoComplete="new-password"
                      value={form.google_tts_api_key || ""}
                      placeholder={secretsSet.google_tts_api_key ? "Saved (encrypted) — type to replace" : "Paste Google Cloud TTS API key"}
                      onChange={(e) => setVal("google_tts_api_key", e.target.value)}
                    />
                    {secretsSet.google_tts_api_key && (
                      <Button variant="secondary" className="btn-sm" onClick={() => clearApiKey("google_tts_api_key")} style={{ marginTop: -6, marginBottom: 12 }}>
                        Remove Google TTS Key
                      </Button>
                    )}
                  </div>
                  <Field
                    label="English Voice Name"
                    value={form.google_tts_voice_en || "en-IN-Neural2-D"}
                    onChange={(e) => setVal("google_tts_voice_en", e.target.value)}
                  />
                  <Field
                    label="Tamil Voice Name (தமிழ்)"
                    value={form.google_tts_voice_ta || "ta-IN-Wavenet-A"}
                    onChange={(e) => setVal("google_tts_voice_ta", e.target.value)}
                  />
                </>
              )}

              {form.tts_provider === "azure_tts" && (
                <>
                  <div>
                    <Field
                      label="Azure Speech API Key"
                      type="password"
                      autoComplete="new-password"
                      value={form.azure_speech_key || ""}
                      placeholder={secretsSet.azure_speech_key ? "Saved (encrypted) — type to replace" : "Paste Azure Speech Key"}
                      onChange={(e) => setVal("azure_speech_key", e.target.value)}
                    />
                    {secretsSet.azure_speech_key && (
                      <Button variant="secondary" className="btn-sm" onClick={() => clearApiKey("azure_speech_key")} style={{ marginTop: -6, marginBottom: 12 }}>
                        Remove Azure Key
                      </Button>
                    )}
                  </div>
                  <Field
                    label="Azure Region"
                    value={form.azure_speech_region || "centralindia"}
                    onChange={(e) => setVal("azure_speech_region", e.target.value)}
                  />
                  <Field
                    label="English Neural Voice"
                    value={form.azure_tts_voice_en || "en-IN-NeerjaNeural"}
                    onChange={(e) => setVal("azure_tts_voice_en", e.target.value)}
                  />
                  <Field
                    label="Tamil Neural Voice (தமிழ்)"
                    value={form.azure_tts_voice_ta || "ta-IN-PallaviNeural"}
                    onChange={(e) => setVal("azure_tts_voice_ta", e.target.value)}
                  />
                </>
              )}

              {form.tts_provider === "custom_tts" && (
                <>
                  <Field
                    label="Custom TTS Endpoint URL"
                    value={form.custom_tts_url || ""}
                    placeholder="https://your-tts-host/v1"
                    onChange={(e) => setVal("custom_tts_url", e.target.value)}
                  />
                  <Field
                    label="Custom TTS API Key (Optional)"
                    type="password"
                    autoComplete="new-password"
                    value={form.custom_tts_api_key || ""}
                    placeholder={secretsSet.custom_tts_api_key ? "Saved (encrypted)" : "Optional Bearer token"}
                    onChange={(e) => setVal("custom_tts_api_key", e.target.value)}
                  />
                </>
              )}
            </div>

            <label className="check-row">
              <input type="checkbox" checked={form.tts_fallback_browser !== false} onChange={(e) => setVal("tts_fallback_browser", e.target.checked)} />
              <span><strong>Fallback to Browser Neural Voice if Cloud TTS fails or has no key</strong></span>
            </label>
            <label className="check-row">
              <input type="checkbox" checked={!!form.tts_auto_speak} onChange={(e) => setVal("tts_auto_speak", e.target.checked)} />
              <span><strong>Auto-speak every assistant reply (even in text mode)</strong></span>
            </label>

            {ttsTestResult && (
              <Alert tone={ttsTestResult.ok ? "green" : "red"}>
                <strong>{ttsTestResult.ok ? "Voice Verified" : "Voice Test Failed"}</strong> · {ttsTestResult.provider}
                {ttsTestResult.ok ? ` · ${ttsTestResult.latency_ms} ms — ${ttsTestResult.message}` : ` — ${ttsTestResult.error}`}
              </Alert>
            )}
          </Card>

          <Card title="Speech-to-Text (STT), Realtime Voice & Bilingual Settings">
            <div className="form-grid">
              <Select
                label="Speech-to-Text (STT) Provider"
                value={form.stt_provider || "browser"}
                onChange={(e) => {
                  const v = e.target.value;
                  setVal("stt_provider", v);
                  setVal("stt_engine", v === "browser" ? "browser_with_fallback" : "whisper");
                }}
                hint={activeSttObj?.description}
              >
                {sttProviders.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </Select>

              <Select
                label="Default Language Mode"
                value={form.default_language || "auto"}
                onChange={(e) => setVal("default_language", e.target.value)}
              >
                <option value="auto">Auto-detect (English / தமிழ்)</option>
                <option value="en">English (EN)</option>
                <option value="ta">Tamil (தமிழ்)</option>
              </Select>

              {form.stt_provider && form.stt_provider !== "browser" && form.stt_provider !== "elevenlabs_stt" && form.stt_provider !== "deepgram_stt" && (
                <div>
                  <Field
                    label="Dedicated STT API Key"
                    type="password"
                    autoComplete="new-password"
                    value={form.stt_api_key || ""}
                    placeholder={secretsSet.stt_api_key ? "Saved (encrypted)" : "Optional if matching OpenAI/Groq LLM key is set"}
                    onChange={(e) => setVal("stt_api_key", e.target.value)}
                  />
                  {secretsSet.stt_api_key && (
                    <Button variant="secondary" className="btn-sm" onClick={() => clearApiKey("stt_api_key")} style={{ marginTop: -6, marginBottom: 12 }}>
                      Remove STT Key
                    </Button>
                  )}
                </div>
              )}

              {form.stt_provider === "deepgram_stt" && (
                <>
                  <div>
                    <Field
                      label="Deepgram API Key"
                      type="password"
                      autoComplete="new-password"
                      value={form.deepgram_api_key || ""}
                      placeholder={secretsSet.deepgram_api_key ? "Saved (encrypted)" : "Paste Deepgram API Key"}
                      onChange={(e) => setVal("deepgram_api_key", e.target.value)}
                    />
                    {secretsSet.deepgram_api_key && (
                      <Button variant="secondary" className="btn-sm" onClick={() => clearApiKey("deepgram_api_key")} style={{ marginTop: -6, marginBottom: 12 }}>
                        Remove Deepgram Key
                      </Button>
                    )}
                  </div>
                  <Field label="Deepgram Model" value={form.deepgram_model || "nova-2"} onChange={(e) => setVal("deepgram_model", e.target.value)} />
                </>
              )}

              {form.stt_provider === "custom_stt" && (
                <Field
                  label="Custom Whisper Endpoint URL"
                  value={form.custom_stt_url || ""}
                  placeholder="https://your-whisper-host/v1"
                  onChange={(e) => setVal("custom_stt_url", e.target.value)}
                />
              )}

              <Field
                label="Realtime VAD Silence Delay (ms)"
                type="number"
                min="400"
                max="5000"
                value={form.voice_vad_silence_ms ?? 1400}
                onChange={(e) => setVal("voice_vad_silence_ms", e.target.value)}
                hint="Auto-sends spoken turn after this silence duration (400–5000 ms)."
              />
            </div>

            <label className="check-row">
              <input type="checkbox" checked={!!form.voice_enabled} onChange={(e) => setVal("voice_enabled", e.target.checked)} />
              <span><strong>Enable Voice Conversations (STT & TTS)</strong></span>
            </label>
            <label className="check-row">
              <input type="checkbox" checked={form.realtime_voice_enabled !== false} onChange={(e) => setVal("realtime_voice_enabled", e.target.checked)} />
              <span><strong>Enable Fullscreen Realtime Voice Call Mode (with Live Audio Orb & VAD)</strong></span>
            </label>
            <label className="check-row">
              <input type="checkbox" checked={form.voice_barge_in !== false} onChange={(e) => setVal("voice_barge_in", e.target.checked)} />
              <span><strong>Allow Voice Barge-In (Interrupt Assistant & Speak)</strong></span>
            </label>
            <label className="check-row">
              <input type="checkbox" checked={!!form.auto_detect_language} onChange={(e) => setVal("auto_detect_language", e.target.checked)} />
              <span><strong>Automatic Tamil / English Language Detection</strong></span>
            </label>
            <label className="check-row">
              <input type="checkbox" checked={!!form.auto_translate} onChange={(e) => setVal("auto_translate", e.target.checked)} />
              <span><strong>Allow On-Demand &amp; Auto EN ↔ தமிழ் Translation</strong></span>
            </label>
          </Card>

          <Card title="Chatbot Identity & Company Logo Loading Animation">
            <div className="form-grid">
              <Field label="Chatbot Name" value={form.bot_name || ""} onChange={(e) => setVal("bot_name", e.target.value)} />
              <Field label="Chatbot Subtitle" value={form.bot_subtitle || ""} onChange={(e) => setVal("bot_subtitle", e.target.value)} />
              <div className="span-2">
                <Textarea label="Welcome Message (English)" value={form.welcome_message_en || ""} onChange={(e) => setVal("welcome_message_en", e.target.value)} />
              </div>
              <div className="span-2">
                <Textarea label="Welcome Message (Tamil / தமிழ்)" value={form.welcome_message_ta || ""} onChange={(e) => setVal("welcome_message_ta", e.target.value)} />
              </div>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: 28, flexWrap: "wrap", marginTop: 12, padding: 20, border: "1px solid var(--border)", borderRadius: 12, background: "#f8fafc" }}>
              <BrandLoader size="xl" logoUrl={logoUrl} label="Centered Big Loading Animation" />
              <div style={{ flex: 1, minWidth: 240 }}>
                <div className="field-label">Company Logo for Loading Animation & Chatbot Header</div>
                <p className="muted small" style={{ marginBottom: 10 }}>
                  Uses the existing ClaimGuard company logo by default, or upload a custom logo (any PNG/JPG/WEBP picture up to 8 MB; it is resized automatically).
                </p>
                <div className="row">
                  <label className="btn btn-secondary btn-sm" style={{ cursor: "pointer" }}>
                    {logoBusy ? "Uploading..." : "Upload Custom Logo"}
                    <input type="file" accept="image/*" onChange={uploadLogo} disabled={logoBusy} hidden />
                  </label>
                  <Button variant="secondary" className="btn-sm" disabled={logoBusy || !form.custom_logo_file} onClick={resetLogo}>
                    Use Default Company Logo
                  </Button>
                </div>
              </div>
            </div>
          </Card>
        </>
      )}

      {tab === "rbac" && (
        <Card title="Universal Application Profile, System Prompt & Role Access Matrix">
          <Alert tone="blue">
            Configure this chatbot to adapt to any application domain and control exact capabilities and instructions per role.
          </Alert>
          <div className="form-grid">
            <Field label="Application Name" value={form.app_name || ""} onChange={(e) => setVal("app_name", e.target.value)} />
            <Field label="Application Domain" value={form.app_domain || ""} onChange={(e) => setVal("app_domain", e.target.value)} />
            <div className="span-2">
              <Textarea
                label="Global System Prompt"
                rows={4}
                value={form.system_prompt || ""}
                onChange={(e) => setVal("system_prompt", e.target.value)}
              />
            </div>
            <div className="span-2">
              <Textarea
                label="Role Policies JSON (Per-role enabled state, instructions & allowed modules)"
                rows={10}
                value={form.role_policies_str || ""}
                onChange={(e) => setVal("role_policies_str", e.target.value)}
                style={{ fontFamily: "ui-monospace, Consolas, monospace", fontSize: 12.5 }}
              />
            </div>
            <div className="span-2">
              <Textarea
                label="Universal Data Modules Registry JSON"
                rows={8}
                value={form.data_modules_str || ""}
                onChange={(e) => setVal("data_modules_str", e.target.value)}
                style={{ fontFamily: "ui-monospace, Consolas, monospace", fontSize: 12.5 }}
              />
            </div>
          </div>
        </Card>
      )}

      {tab === "analytics" && (
        <>
          {!analytics ? (
            <Card><div style={{ padding: 30, display: "grid", placeItems: "center" }}><BrandLoader size="md" label="Loading chatbot analytics..." /></div></Card>
          ) : (
            <>
              <div className="grid-4">
                <StatCard label="Conversations" value={analytics.totals.conversations} tone="blue" hint={`${analytics.totals.active_users} active users`} />
                <StatCard label="Total Queries" value={analytics.totals.user_queries} tone="blue" hint={`${analytics.totals.messages} total messages`} />
                <StatCard label="Voice / Tamil Queries" value={`${analytics.totals.voice_queries} / ${analytics.totals.tamil_queries}`} tone="amber" hint="Voice · Tamil interactions" />
                <StatCard label="Avg Response Time" value={`${analytics.totals.avg_latency_ms} ms`} tone="green" hint={`👍 ${analytics.totals.feedback_up} · 👎 ${analytics.totals.feedback_down}`} />
              </div>

              <div className="grid-2">
                <Card title="Queries by User Role">
                  {analytics.by_role.length === 0 ? (
                    <p className="muted">No chat queries recorded yet.</p>
                  ) : (
                    analytics.by_role.map((r) => (
                      <div key={r.role} className="type-row">
                        <div className="type-head"><span>{r.role}</span><strong>{r.count}</strong></div>
                        <ProgressBar value={r.count} max={Math.max(1, analytics.totals.user_queries)} tone="blue" />
                      </div>
                    ))
                  )}
                </Card>

                <Card title="Responses by AI Provider">
                  {analytics.by_provider.length === 0 ? (
                    <p className="muted">No assistant responses recorded yet.</p>
                  ) : (
                    analytics.by_provider.map((p) => (
                      <div key={p.provider} className="type-row">
                        <div className="type-head"><span>{p.provider}</span><strong>{p.count}</strong></div>
                        <ProgressBar value={p.count} max={Math.max(1, analytics.totals.user_queries)} tone="green" />
                      </div>
                    ))
                  )}
                </Card>
              </div>

              <Card title="Recent Chatbot Interactions">
                {analytics.recent.length === 0 ? (
                  <p className="muted">No interactions yet.</p>
                ) : (
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>When</th>
                          <th>User</th>
                          <th>Role</th>
                          <th>Query</th>
                          <th>Lang / Mode</th>
                          <th>Provider</th>
                          <th>Latency</th>
                        </tr>
                      </thead>
                      <tbody>
                        {analytics.recent.map((r) => (
                          <tr key={r.id}>
                            <td className="nowrap">{dateTimeText(r.created_at)}</td>
                            <td>{r.user_name}</td>
                            <td><Badge tone={r.user_role === "admin" ? "red" : r.user_role === "reviewer" ? "amber" : "blue"}>{r.user_role}</Badge></td>
                            <td style={{ maxWidth: 320, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={r.content}>{r.content}</td>
                            <td>{r.response_lang} · {r.input_mode}</td>
                            <td>{r.provider_used || "builtin"}</td>
                            <td>{r.latency_ms != null ? `${r.latency_ms} ms` : "-"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </>
          )}
        </>
      )}

      {tab !== "analytics" && (
        <div className="sticky-save">
          <Button loading={saving} disabled={!dirty} onClick={save}>{dirty ? "Save Chatbot Configuration" : "All changes saved"}</Button>
          <Button variant="secondary" disabled={!dirty || saving} onClick={loadConfig}>Reset Unsaved Edits</Button>
          {dirty && <span className="small" style={{ color: "#b7791f" }}>You have unsaved changes</span>}
        </div>
      )}
    </>
  );
}
