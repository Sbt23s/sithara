import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import api, { errorText } from "../api";
import { useAuth } from "../auth/AuthContext";
import BrandLoader from "../components/BrandLoader";
import Icon from "../components/Icon";
import { useToast } from "../components/Toast";
import RealtimeVoiceOverlay from "./RealtimeVoiceOverlay";
import { useVoiceChatbot } from "./useVoiceChatbot";
import "./chatbot.css";

function renderInline(text) {
  const parts = String(text || "").split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((p, idx) => {
    if (p.startsWith("**") && p.endsWith("**") && p.length > 4) {
      return <strong key={idx}>{p.slice(2, -2)}</strong>;
    }
    if (p.startsWith("`") && p.endsWith("`") && p.length > 2) {
      return <code key={idx}>{p.slice(1, -1)}</code>;
    }
    return <Fragment key={idx}>{p}</Fragment>;
  });
}

function FormattedText({ text }) {
  const lines = String(text || "").split(/\r?\n/);
  const blocks = [];
  let bullets = [];

  const flushBullets = () => {
    if (bullets.length) {
      blocks.push({ type: "ul", items: bullets });
      bullets = [];
    }
  };

  for (const raw of lines) {
    const line = raw.trimEnd();
    const bulletMatch = line.match(/^\s*[-*•]\s+(.+)$/);
    if (bulletMatch) {
      bullets.push(bulletMatch[1]);
    } else {
      flushBullets();
      if (line.trim()) blocks.push({ type: "p", text: line });
    }
  }
  flushBullets();

  return (
    <div>
      {blocks.map((b, i) =>
        b.type === "ul" ? (
          <ul key={i}>
            {b.items.map((it, j) => (
              <li key={j}>{renderInline(it)}</li>
            ))}
          </ul>
        ) : (
          <p key={i}>{renderInline(b.text)}</p>
        )
      )}
    </div>
  );
}

export default function ChatbotWorkspace({ mode = "drawer", onClose }) {
  const { user } = useAuth();
  const location = useLocation();
  const toast = useToast();

  const [boot, setBoot] = useState(null);
  const [bootLoading, setBootLoading] = useState(true);
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [lang, setLang] = useState("auto");
  const [autoRead, setAutoRead] = useState(() => localStorage.getItem("cg_auto_read") === "1");
  const autoReadRef = useRef(autoRead);
  useEffect(() => {
    autoReadRef.current = autoRead;
    localStorage.setItem("cg_auto_read", autoRead ? "1" : "0");
  }, [autoRead]);
  const [sending, setSending] = useState(false);
  const [voiceMode, setVoiceMode] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(mode === "full");
  const [translations, setTranslations] = useState({});
  const [translatingId, setTranslatingId] = useState(null);

  const listEndRef = useRef(null);
  const voiceModeRef = useRef(false);
  voiceModeRef.current = voiceMode;

  const logoSrc = useMemo(() => {
    if (!boot?.custom_logo) return null;
    return boot._logoObjectUrl || null;
  }, [boot]);

  const loadBootstrap = useCallback(async () => {
    setBootLoading(true);
    try {
      const [bRes, cRes] = await Promise.all([
        api.get("/chatbot/bootstrap"),
        api.get("/chatbot/conversations"),
      ]);
      const data = bRes.data;
      if (data.custom_logo) {
        try {
          const imgResp = await api.get("/chatbot/logo", { responseType: "blob" });
          data._logoObjectUrl = URL.createObjectURL(imgResp.data);
        } catch {}
      }
      setBoot(data);
      setLang(data.default_language || "auto");
      setConversations(cRes.data || []);
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setBootLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    listEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const openConversation = async (cid) => {
    setActiveConvId(cid);
    if (window.innerWidth < 760) setHistoryOpen(false);
    try {
      const res = await api.get(`/chatbot/conversations/${cid}/messages`);
      setMessages(res.data?.messages || []);
    } catch (err) {
      toast.error(errorText(err));
    }
  };

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    if (window.innerWidth < 760) setHistoryOpen(false);
  };

  const removeConversation = async (e, cid) => {
    e.stopPropagation();
    try {
      await api.delete(`/chatbot/conversations/${cid}`);
      setConversations((prev) => prev.filter((c) => c.id !== cid));
      if (activeConvId === cid) {
        setActiveConvId(null);
        setMessages([]);
      }
    } catch (err) {
      toast.error(errorText(err));
    }
  };

  const sendMessageRef = useRef(null);

  const voice = useVoiceChatbot({
    ttsRate: boot?.tts_rate || 1.0,
    ttsEngine: boot?.tts_engine || "browser",
    ttsProvider: boot?.tts_provider || "browser",
    sttProvider: boot?.stt_provider || "browser",
    ttsFallbackBrowser: boot?.tts_fallback_browser !== false,
    vadSilenceMs: boot?.voice_vad_silence_ms || 1400,
    onTranscript: (transcript, autoSend) => {
      if (autoSend) {
        sendMessageRef.current?.(transcript, "voice");
      } else {
        setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    },
    onError: (msg) => toast.error(msg),
  });

  useEffect(() => {
    if (lang === "ta") voice.setMicLang("ta-IN");
    else if (lang === "en") voice.setMicLang("en-IN");
  }, [lang]);

  const sendMessage = async (textOverride, inputMode = "text") => {
    const text = (textOverride !== undefined ? textOverride : input).trim();
    if (!text || sending) return;
    if (textOverride === undefined) setInput("");

    const tempUserId = `tmp-u-${Date.now()}`;
    const tempBotId = `tmp-a-${Date.now()}`;
    const optimisticUser = {
      id: tempUserId,
      role: "user",
      content: text,
      input_mode: inputMode,
      detected_lang: lang === "ta" ? "ta" : "en",
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setSending(true);

    try {
      const token = localStorage.getItem("token");
      const resp = await fetch(`${import.meta.env.VITE_API_URL}/chatbot/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          message: text,
          conversation_id: activeConvId,
          language: lang,
          input_mode: inputMode,
          current_route: location.pathname,
        }),
      });

      if (!resp.ok || !resp.body) {
        let errDetail = "Failed to reach AI assistant";
        try {
          const j = await resp.json();
          errDetail = j.detail || errDetail;
        } catch {}
        throw new Error(errDetail);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      let meta = null;
      let streamedText = "";
      let doneData = null;

      setMessages((prev) => [
        ...prev,
        {
          id: tempBotId,
          role: "assistant",
          content: "",
          response_lang: lang === "ta" ? "ta" : "en",
          input_mode: inputMode,
          provider_used: boot?.active_provider || "builtin",
          sources: [],
        },
      ]);

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const events = buf.split("\n\n");
        buf = events.pop() || "";
        for (const ev of events) {
          const evLine = ev.match(/^event:\s*(.+)$/m)?.[1]?.trim();
          const dataLine = ev.match(/^data:\s*(.+)$/m)?.[1];
          if (!dataLine) continue;
          const payload = JSON.parse(dataLine);
          if (evLine === "meta") {
            meta = payload;
            if (!activeConvId && payload.conversation_id) {
              setActiveConvId(payload.conversation_id);
              api.get("/chatbot/conversations").then((r) => setConversations(r.data || [])).catch(() => {});
            }
          } else if (evLine === "delta") {
            streamedText += payload.text || "";
            setMessages((prev) =>
              prev.map((m) => (m.id === tempBotId ? { ...m, content: streamedText } : m))
            );
          } else if (evLine === "done") {
            doneData = payload;
          }
        }
      }

      const finalReply = doneData?.reply || streamedText;
      const finalLang = meta?.response_lang || "en";
      const finalId = doneData?.message_id || tempBotId;

      setMessages((prev) =>
        prev.map((m) => {
          if (m.id === tempUserId && meta?.user_message_id) {
            return { ...m, id: meta.user_message_id, detected_lang: meta.detected_lang };
          }
          if (m.id === tempBotId) {
            return {
              id: finalId,
              role: "assistant",
              content: finalReply,
              detected_lang: meta?.detected_lang || "en",
              response_lang: finalLang,
              input_mode: inputMode,
              provider_used: meta?.provider_used || "builtin",
              model_used: meta?.model_used || "",
              latency_ms: doneData?.latency_ms,
              sources: doneData?.sources || [],
              feedback: null,
              fallback_note: doneData?.fallback_note,
            };
          }
          return m;
        })
      );

      if (voiceModeRef.current || autoReadRef.current || boot?.tts_auto_speak) {
        voice.speak(finalReply, finalLang, finalId, () => {
          if (voiceModeRef.current && boot?.voice_enabled !== false) {
            setTimeout(() => {
              if (voiceModeRef.current) {
                voice.startListening(finalLang === "ta" ? "ta-IN" : voice.micLang, true);
              }
            }, 320);
          }
        });
      }
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== tempUserId && m.id !== tempBotId));
      toast.error(err.message || errorText(err));
    } finally {
      setSending(false);
    }
  };
  sendMessageRef.current = sendMessage;

  const translateMsg = async (msg) => {
    const existing = translations[msg.id];
    if (existing) {
      setTranslations((prev) => {
        const next = { ...prev };
        delete next[msg.id];
        return next;
      });
      return;
    }
    const target = msg.response_lang === "ta" ? "en" : "ta";
    setTranslatingId(msg.id);
    try {
      const res = await api.post("/chatbot/translate", { text: msg.content, target_lang: target });
      setTranslations((prev) => ({ ...prev, [msg.id]: { text: res.data.translated_text, lang: target } }));
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setTranslatingId(null);
    }
  };

  const giveFeedback = async (msgId, val) => {
    try {
      await api.post(`/chatbot/messages/${msgId}/feedback`, { feedback: val });
      setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, feedback: val } : m)));
    } catch (err) {
      toast.error(errorText(err));
    }
  };

  const toggleVoiceMode = () => {
    if (voiceMode) {
      setVoiceMode(false);
      voice.stopListening();
      voice.stopSpeaking();
    } else {
      setVoiceMode(true);
      voice.startListening(lang === "ta" ? "ta-IN" : voice.micLang, true);
    }
  };

  const starters = useMemo(() => {
    if (!boot?.starter_prompts) return [];
    const pickLang = lang === "ta" ? "ta" : "en";
    return boot.starter_prompts[pickLang] || boot.starter_prompts.en || [];
  }, [boot, lang]);

  const lastUserMsg = useMemo(() => [...messages].reverse().find((m) => m.role === "user")?.content || "", [messages]);
  const lastAssistantMsg = useMemo(() => [...messages].reverse().find((m) => m.role === "assistant")?.content || "", [messages]);

  if (bootLoading && !boot) {
    return (
      <div className={mode === "full" ? "cg-full-shell" : "cg-drawer"} style={{ display: "grid", placeItems: "center", padding: 32 }}>
        <BrandLoader size="xl" label="Initializing Role-Based AI Assistant..." />
      </div>
    );
  }

  return (
    <div className={mode === "full" ? "cg-full-shell" : "cg-drawer"} style={{ position: "relative" }}>
      {/* Header */}
      <header className="cg-head">
        <div className="cg-head-left">
          <button
            type="button"
            className="cg-head-btn"
            onClick={() => setHistoryOpen((o) => !o)}
            title="Toggle conversation history"
          >
            ☰
          </button>
          <div className="cg-head-orb">
            {logoSrc ? <img src={logoSrc} alt="Logo" /> : <Icon name="shield" size={18} />}
          </div>
          <div>
            <div className="cg-head-title">
              <span>{boot?.bot_name || "ClaimGuard AI"}</span>
              <span className="cg-role-pill">{boot?.user?.role_label || user?.role}</span>
            </div>
            <div className="cg-head-sub">
              <span>{boot?.app_name || "ClaimGuard"}</span>
              <span>·</span>
              <span>{boot?.active_provider === "builtin" ? "Grounded Engine" : `${boot?.active_provider} (${boot?.active_model})`}</span>
            </div>
          </div>
        </div>

        <div className="cg-head-controls">
          <div className="cg-lang-tabs" role="group" aria-label="Language mode">
            {[
              ["auto", "Auto"],
              ["en", "EN"],
              ["ta", "தமிழ்"],
            ].map(([k, lbl]) => (
              <button
                key={k}
                type="button"
                className={lang === k ? "active" : ""}
                onClick={() => setLang(k)}
              >
                {lbl}
              </button>
            ))}
          </div>

          <button
            type="button"
            className={`cg-head-btn${autoRead ? " active" : ""}`}
            onClick={() => {
              if (autoRead) voice.stopSpeaking();
              setAutoRead(!autoRead);
            }}
            title={autoRead ? "Auto voice reply ON (click to turn off)" : "Turn on: read every reply aloud"}
          >
            {autoRead ? "🔊 Voice ON" : "🔇 Voice OFF"}
          </button>

          {boot?.voice_enabled !== false && boot?.realtime_voice_enabled !== false && (
            <button
              type="button"
              className={`cg-head-btn${voiceMode ? " active" : ""}`}
              onClick={toggleVoiceMode}
              title="Launch Realtime Voice Conversation"
            >
              {voiceMode ? "🎙 Live Voice" : "🎙 Realtime Voice"}
            </button>
          )}

          {user?.role === "admin" && (
            <>
              <Link to="/admin/chatbot" className="cg-head-btn" onClick={onClose}>
                ⚙ Config
              </Link>
              <Link to="/admin/knowledge" className="cg-head-btn" onClick={onClose}>
                📚 KB
              </Link>
            </>
          )}

          {mode === "drawer" && (
            <Link to="/assistant" className="cg-head-btn" onClick={onClose} title="Open full workspace">
              ⤢ Expand
            </Link>
          )}

          {mode === "drawer" && onClose && (
            <button type="button" className="cg-head-btn" onClick={onClose} aria-label="Close assistant">
              ✕
            </button>
          )}
        </div>
      </header>

      {/* Main Split Body */}
      <div className="cg-body" style={{ position: "relative" }}>
        {historyOpen && (
          <aside className={`cg-history${mode === "drawer" ? " mobile-open" : ""}`}>
            <div className="cg-history-top">
              <button type="button" className="btn btn-primary btn-sm" style={{ width: "100%" }} onClick={startNewChat}>
                + New Conversation
              </button>
            </div>
            <div className="cg-history-list">
              {conversations.length === 0 ? (
                <div className="muted small" style={{ padding: 10, textAlign: "center" }}>
                  No saved conversations yet.
                </div>
              ) : (
                conversations.map((c) => (
                  <div
                    key={c.id}
                    className={`cg-conv-item${activeConvId === c.id ? " active" : ""}`}
                    onClick={() => openConversation(c.id)}
                    role="button"
                    tabIndex={0}
                  >
                    <span className="cg-conv-title" title={c.title}>{c.title}</span>
                    <button
                      type="button"
                      className="cg-conv-del"
                      title="Delete conversation"
                      onClick={(e) => removeConversation(e, c.id)}
                    >
                      ✕
                    </button>
                  </div>
                ))
              )}
            </div>
          </aside>
        )}

        <div className="cg-stage">
          <div className="cg-messages">
            {messages.length === 0 ? (
              <div>
                <div className="cg-sphere-hero">
                  <div className="cg-sphere-orb">
                    <div className="cg-sphere-words">Policy · Family · Risk · Safety</div>
                    <div className="cg-sphere-focus">INSURANCE</div>
                    <div className="cg-sphere-words">Claim · Protection · AI</div>
                  </div>
                  <h3 style={{ margin: 0, fontSize: 17 }}>
                    {lang === "ta" ? "வணக்கம்" : "Hello"}, {user?.full_name}
                  </h3>
                  <p style={{ fontSize: 13, color: "#cbd5e1", maxWidth: 520, margin: "6px auto 0" }}>
                    {lang === "ta" ? boot?.welcome_message_ta : boot?.welcome_message_en}
                  </p>
                </div>

                <div className="cg-starter-grid">
                  {starters.map((q) => (
                    <button
                      key={q}
                      type="button"
                      className="cg-starter-btn"
                      onClick={() => sendMessage(q, "text")}
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div key={m.id} className={`cg-msg-row ${m.role}`}>
                  <div className="cg-bubble">
                    {m.content ? (
                      <FormattedText text={m.content} />
                    ) : (
                      <BrandLoader
                        size="md"
                        inline
                        logoUrl={logoSrc}
                        label={lang === "ta" ? "தகவல்களை ஆராய்கிறது..." : "Analyzing authorized real-time data..."}
                      />
                    )}
                    {translations[m.id] && (
                      <div className="cg-translation-box">
                        <div className="small muted" style={{ marginBottom: 4 }}>
                          {translations[m.id].lang === "ta" ? "தமிழ் மொழிபெயர்ப்பு:" : "English Translation:"}
                        </div>
                        <FormattedText text={translations[m.id].text} />
                      </div>
                    )}
                    {m.fallback_note && (
                      <div className="small muted" style={{ marginTop: 6, fontStyle: "italic" }}>
                        Note: {m.fallback_note}
                      </div>
                    )}
                  </div>

                  {m.role === "assistant" && m.content && (
                    <>
                      <div className="cg-msg-meta">
                        <span>{m.response_lang === "ta" ? "தமிழ்" : "EN"}</span>
                        <span>· {m.provider_used || "builtin"}</span>
                        {m.latency_ms != null && <span>· {m.latency_ms} ms</span>}
                        {boot?.voice_enabled !== false && (
                          <button
                            type="button"
                            className={`cg-chip-btn${voice.speakingId === m.id ? " active" : ""}`}
                            onClick={() =>
                              voice.speakingId === m.id
                                ? voice.stopSpeaking()
                                : voice.speak(
                                    translations[m.id]?.text || m.content,
                                    translations[m.id]?.lang || m.response_lang,
                                    m.id
                                  )
                            }
                          >
                            {voice.speakingId === m.id ? "⏹ Stop" : "🔊 Listen"}
                          </button>
                        )}
                        <button
                          type="button"
                          className={`cg-chip-btn${translations[m.id] ? " active" : ""}`}
                          disabled={translatingId === m.id}
                          onClick={() => translateMsg(m)}
                        >
                          {translatingId === m.id
                            ? "Translating..."
                            : translations[m.id]
                            ? "Hide Translation"
                            : m.response_lang === "ta"
                            ? "Translate → EN"
                            : "Translate → தமிழ்"}
                        </button>
                        <button
                          type="button"
                          className="cg-chip-btn"
                          onClick={() => {
                            navigator.clipboard?.writeText(m.content);
                            toast.success("Copied reply");
                          }}
                        >
                          Copy
                        </button>
                        {typeof m.id === "number" && (
                          <>
                            <button
                              type="button"
                              className={`cg-chip-btn${m.feedback === 1 ? " active" : ""}`}
                              onClick={() => giveFeedback(m.id, 1)}
                              title="Helpful"
                            >
                              👍
                            </button>
                            <button
                              type="button"
                              className={`cg-chip-btn${m.feedback === -1 ? " active" : ""}`}
                              onClick={() => giveFeedback(m.id, -1)}
                              title="Not helpful"
                            >
                              👎
                            </button>
                          </>
                        )}
                      </div>
                    </>
                  )}
                </div>
              ))
            )}

            {voice.isTranscribing && (
              <div className="cg-msg-row assistant">
                <div className="cg-bubble" style={{ padding: "12px 16px" }}>
                  <BrandLoader size="md" inline logoUrl={logoSrc} label="Transcribing voice input..." />
                </div>
              </div>
            )}
            <div ref={listEndRef} />
          </div>

          {voice.isListening && !voiceMode && (
            <div className="cg-voice-banner">
              <span>
                🎙 Listening ({voice.micLang === "ta-IN" ? "தமிழ்" : "English"}): {voice.interimText || "Speak now..."}
              </span>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => voice.stopListening()}>
                Stop Mic
              </button>
            </div>
          )}

          {/* Input Dock */}
          <form
            className="cg-composer"
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(undefined, "text");
            }}
          >
            <div className="cg-composer-row">
              {boot?.voice_enabled !== false && voice.sttSupported && (
                <button
                  type="button"
                  className={`cg-mic-btn${voice.isListening ? " listening" : ""}`}
                  onClick={() => voice.startListening(voice.micLang, true)}
                  title={voice.isListening ? "Stop recording" : "Speak in English or Tamil"}
                  aria-label="Voice input"
                >
                  {voice.isListening ? "⏹" : "🎙"}
                </button>
              )}

              <textarea
                className="cg-textarea"
                rows={1}
                placeholder={
                  lang === "ta"
                    ? "தமிழ் அல்லது ஆங்கிலத்தில் கேள்வி கேளுங்கள்..."
                    : "Ask anything permitted for your role in English or தமிழ்..."
                }
                value={voice.isListening && voice.interimText ? voice.interimText : input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    sendMessage(undefined, "text");
                  }
                }}
              />

              <button type="submit" className="btn btn-primary" disabled={sending || !input.trim()}>
                Send
              </button>
            </div>

            <div className="cg-composer-foot">
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                {boot?.voice_enabled !== false && (
                  <>
                    <span>Mic Language:</span>
                    <button
                      type="button"
                      className={`cg-chip-btn${voice.micLang === "en-IN" ? " active" : ""}`}
                      onClick={() => voice.setMicLang("en-IN")}
                    >
                      English (EN)
                    </button>
                    <button
                      type="button"
                      className={`cg-chip-btn${voice.micLang === "ta-IN" ? " active" : ""}`}
                      onClick={() => voice.setMicLang("ta-IN")}
                    >
                      தமிழ் (TA)
                    </button>
                  </>
                )}
              </div>
              <span>Role-scoped · Real-time DB & RAG · Enter to send</span>
            </div>
          </form>
        </div>
      </div>

      {voiceMode && (
        <RealtimeVoiceOverlay
          boot={boot}
          logoUrl={logoSrc}
          lang={lang}
          setLang={setLang}
          voice={voice}
          sending={sending}
          lastUserText={lastUserMsg}
          lastReplyText={lastAssistantMsg}
          onClose={() => {
            setVoiceMode(false);
            voice.stopListening();
            voice.stopSpeaking();
          }}
        />
      )}
    </div>
  );
}
