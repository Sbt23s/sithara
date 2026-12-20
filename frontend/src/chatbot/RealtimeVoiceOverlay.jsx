import BrandLoader from "../components/BrandLoader";
import Icon from "../components/Icon";

export default function RealtimeVoiceOverlay({
  boot,
  logoUrl,
  lang,
  setLang,
  voice,
  sending,
  lastUserText,
  lastReplyText,
  onClose,
}) {
  const state = sending || voice.isTranscribing
    ? "thinking"
    : voice.speakingId
    ? "speaking"
    : voice.isListening
    ? "listening"
    : "idle";

  const scale = state === "listening" ? 1 + (voice.audioLevel || 0) * 0.32 : 1;
  const ringColor =
    state === "listening"
      ? "#ef4444"
      : state === "speaking"
      ? "#f59e0b"
      : state === "thinking"
      ? "#60a5fa"
      : "rgba(148, 163, 184, 0.5)";

  return (
    <div className="cg-rt-overlay" role="dialog" aria-label="Realtime Voice Conversation">
      <div className="cg-rt-top">
        <div>
          <strong>{boot?.bot_name || "ClaimGuard AI"} · Realtime Voice</strong>
          <div style={{ fontSize: 12, color: "#cbd5e1" }}>
            TTS: {boot?.tts_provider || "browser"} · STT: {boot?.stt_provider || "browser"}
          </div>
        </div>
        <div className="cg-head-controls">
          <div className="cg-lang-tabs">
            {[
              ["auto", "Auto"],
              ["en", "EN"],
              ["ta", "தமிழ்"],
            ].map(([k, lbl]) => (
              <button
                key={k}
                type="button"
                className={lang === k ? "active" : ""}
                onClick={() => {
                  setLang(k);
                  voice.setMicLang(k === "ta" ? "ta-IN" : "en-IN");
                }}
              >
                {lbl}
              </button>
            ))}
          </div>
          <button type="button" className="cg-head-btn" onClick={onClose}>
            ✕ Exit Voice Call
          </button>
        </div>
      </div>

      <div className="cg-rt-center">
        {state === "thinking" ? (
          <BrandLoader
            size="xl"
            logoUrl={logoUrl}
            label={
              voice.isTranscribing
                ? "Transcribing speech..."
                : lang === "ta"
                ? "நிகழ்நேர தகவல்களை ஆராய்கிறது..."
                : "Analyzing real-time data..."
            }
          />
        ) : (
          <div className="cg-rt-orb-wrap">
            <span
              className="cg-rt-pulse-ring"
              style={{ transform: `scale(${scale})`, borderColor: ringColor }}
            />
            <div className="cg-rt-orb">
              {logoUrl ? <img src={logoUrl} alt="Logo" /> : <Icon name="shield" size={42} />}
            </div>
          </div>
        )}

        {state === "speaking" && (
          <div className="cg-rt-eq" aria-hidden="true">
            <span /><span /><span /><span /><span />
          </div>
        )}

        <div style={{ fontSize: 15, fontWeight: 700, color: "#fbbf24" }}>
          {state === "listening" &&
            `Listening (${voice.micLang === "ta-IN" ? "தமிழ்" : "English"}) — Speak naturally...`}
          {state === "thinking" && "Processing your request..."}
          {state === "speaking" && "Speaking response..."}
          {state === "idle" && "Tap Speak to ask your next question"}
        </div>

        {(voice.interimText || lastUserText || lastReplyText) && (
          <div className="cg-rt-caption">
            {voice.interimText ? (
              <div>
                <strong>You:</strong> {voice.interimText}
              </div>
            ) : (
              <>
                {lastUserText && (
                  <div style={{ color: "#93c5fd", marginBottom: lastReplyText ? 6 : 0 }}>
                    <strong>You:</strong> {lastUserText}
                  </div>
                )}
                {lastReplyText && <div>{lastReplyText}</div>}
              </>
            )}
          </div>
        )}
      </div>

      <div className="cg-rt-actions">
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => voice.setMicLang(voice.micLang === "ta-IN" ? "en-IN" : "ta-IN")}
        >
          Mic: {voice.micLang === "ta-IN" ? "தமிழ் (TA)" : "English (EN)"}
        </button>

        {state === "speaking" && boot?.voice_barge_in !== false ? (
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => voice.interruptAndListen(voice.micLang)}
          >
            🎙 Interrupt &amp; Speak
          </button>
        ) : state === "listening" ? (
          <button type="button" className="btn btn-danger" onClick={() => voice.stopListening()}>
            ⏹ Stop Mic
          </button>
        ) : (
          <button
            type="button"
            className="btn btn-primary"
            disabled={state === "thinking"}
            onClick={() => voice.startListening(voice.micLang, true)}
          >
            🎙 Speak Now
          </button>
        )}

        {state === "speaking" && (
          <button type="button" className="btn btn-secondary" onClick={() => voice.stopSpeaking()}>
            🔇 Mute Reply
          </button>
        )}
      </div>
    </div>
  );
}
