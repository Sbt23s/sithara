import { useCallback, useEffect, useRef, useState } from "react";
import api from "../api";

let speakToken = 0;   // a newer speak()/stop invalidates older sentence chains
export function cleanTextForSpeech(raw) {
  if (!raw) return "";
  return raw
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/^#+\s*/gm, "")
    .replace(/^[•\-*]\s+/gm, "")
    .replace(/[🔒📄🛡️📊🚨💳📋👨‍👩‍👧‍👦🏢🤖📜🔔📚📁]/g, "")
    .replace(/Rs\.\s*/g, "Rupees ")
    .replace(/\s+/g, " ")
    .trim();
}

export function useVoiceChatbot({
  ttsRate = 1.0,
  ttsEngine = "browser",
  ttsProvider = "browser",
  sttProvider = "browser",
  ttsFallbackBrowser = true,
  vadSilenceMs = 1400,
  onTranscript,
  onError,
}) {
  const [isListening, setIsListening] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [interimText, setInterimText] = useState("");
  const [speakingId, setSpeakingId] = useState(null);
  const [voices, setVoices] = useState([]);
  const [micLang, setMicLang] = useState("en-IN");
  const [audioLevel, setAudioLevel] = useState(0);

  const recRef = useRef(null);
  const mediaRecRef = useRef(null);
  const streamRef = useRef(null);
  const audioRef = useRef(null);
  const audioCtxRef = useRef(null);
  const rafRef = useRef(null);
  const onTranscriptRef = useRef(onTranscript);
  const onErrorRef = useRef(onError);
  onTranscriptRef.current = onTranscript;
  onErrorRef.current = onError;

  const SpeechRecognition =
    typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
  const sttSupported = !!SpeechRecognition || (typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia);
  const ttsSupported = typeof window !== "undefined" && "speechSynthesis" in window;

  useEffect(() => {
    if (!ttsSupported) return;
    const syncVoices = () => {
      const list = window.speechSynthesis.getVoices() || [];
      setVoices(list);
    };
    syncVoices();
    window.speechSynthesis.addEventListener?.("voiceschanged", syncVoices);
    return () => window.speechSynthesis.removeEventListener?.("voiceschanged", syncVoices);
  }, [ttsSupported]);

  const stopMeter = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (audioCtxRef.current) {
      try {
        audioCtxRef.current.close();
      } catch {}
      audioCtxRef.current = null;
    }
    setAudioLevel(0);
  }, []);

  const stopListening = useCallback(() => {
    try {
      recRef.current?.stop();
    } catch {}
    recRef.current = null;
    try {
      if (mediaRecRef.current && mediaRecRef.current.state !== "inactive") {
        mediaRecRef.current.stop();
      }
    } catch {}
    mediaRecRef.current = null;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    stopMeter();
    setIsListening(false);
    setInterimText("");
  }, [stopMeter]);

  const stopSpeaking = useCallback(() => {
    speakToken++;
    if (ttsSupported) {
      try {
        window.speechSynthesis.cancel();
      } catch {}
    }
    if (audioRef.current) {
      try {
        audioRef.current.pause();
        audioRef.current = null;
      } catch {}
    }
    setSpeakingId(null);
  }, [ttsSupported]);

  useEffect(() => {
    return () => {
      stopListening();
      stopSpeaking();
    };
  }, [stopListening, stopSpeaking]);

  const startMediaRecorder = useCallback(
    async (langCode, enableVad = true) => {
      if (!navigator.mediaDevices?.getUserMedia) {
        onErrorRef.current?.("Microphone is not supported in this browser.");
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        streamRef.current = stream;
        const chunks = [];
        const mr = new MediaRecorder(stream);
        mediaRecRef.current = mr;
        setIsListening(true);
        setInterimText("Listening... speak naturally");

        // Real-time RMS audio meter + automatic silence VAD stop
        try {
          const AudioCtx = window.AudioContext || window.webkitAudioContext;
          if (AudioCtx) {
            const ctx = new AudioCtx();
            audioCtxRef.current = ctx;
            const src = ctx.createMediaStreamSource(stream);
            const analyser = ctx.createAnalyser();
            analyser.fftSize = 512;
            src.connect(analyser);
            const buf = new Uint8Array(analyser.frequencyBinCount);
            let heardSpeech = false;
            let lastSoundAt = performance.now();
            const startedAt = performance.now();

            const tick = () => {
              if (!mediaRecRef.current || mediaRecRef.current.state !== "recording") return;
              analyser.getByteTimeDomainData(buf);
              let sum = 0;
              for (let i = 0; i < buf.length; i++) {
                const v = (buf[i] - 128) / 128;
                sum += v * v;
              }
              const rms = Math.sqrt(sum / buf.length);
              setAudioLevel(Math.min(1, rms * 6.5));
              const now = performance.now();
              if (rms > 0.025) {
                heardSpeech = true;
                lastSoundAt = now;
              }
              if (enableVad && heardSpeech && now - lastSoundAt > (Number(vadSilenceMs) || 1400) && now - startedAt > 700) {
                try {
                  mr.stop();
                } catch {}
                return;
              }
              rafRef.current = requestAnimationFrame(tick);
            };
            rafRef.current = requestAnimationFrame(tick);
          }
        } catch {}

        mr.ondataavailable = (e) => {
          if (e.data.size > 0) chunks.push(e.data);
        };
        mr.onstop = async () => {
          stopMeter();
          stream.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
          setIsListening(false);
          setInterimText("");
          if (!chunks.length) return;
          const blob = new Blob(chunks, { type: mr.mimeType || "audio/webm" });
          if (blob.size < 400) return;
          const fd = new FormData();
          fd.append("audio", blob, "voice.webm");
          fd.append("language", langCode.startsWith("ta") ? "ta" : "en");
          setIsTranscribing(true);
          try {
            const res = await api.post("/chatbot/voice/stt", fd);
            if (res.data?.text) onTranscriptRef.current?.(res.data.text, true);
            else onErrorRef.current?.("Could not hear speech clearly.");
          } catch (err) {
            onErrorRef.current?.(
              err.response?.data?.detail || "Cloud STT not configured; switch STT provider to Browser Web Speech."
            );
          } finally {
            setIsTranscribing(false);
          }
        };
        mr.start();
      } catch {
        stopMeter();
        setIsListening(false);
        onErrorRef.current?.("Microphone access was denied.");
      }
    },
    [stopMeter, vadSilenceMs]
  );

  const startListening = useCallback(
    (overrideLang, autoSend = true) => {
      if (isListening) {
        stopListening();
        return;
      }
      stopSpeaking();
      const lang = overrideLang || micLang;

      // If admin explicitly picked a cloud STT provider (OpenAI / Groq / Deepgram / ElevenLabs / Custom), use MediaRecorder + VAD
      if (sttProvider && sttProvider !== "browser") {
        startMediaRecorder(lang, true);
        return;
      }

      if (!SpeechRecognition) {
        startMediaRecorder(lang, true);
        return;
      }

      try {
        const rec = new SpeechRecognition();
        rec.lang = lang;
        rec.interimResults = true;
        rec.continuous = false;
        rec.maxAlternatives = 1;
        recRef.current = rec;
        let finalBuf = "";

        rec.onstart = () => {
          setIsListening(true);
          setInterimText("");
          setAudioLevel(0.45);
        };

        rec.onresult = (ev) => {
          let interim = "";
          for (let i = ev.resultIndex; i < ev.results.length; i++) {
            const t = ev.results[i][0]?.transcript || "";
            if (ev.results[i].isFinal) finalBuf += (finalBuf ? " " : "") + t.trim();
            else interim += t;
          }
          setAudioLevel(interim ? 0.85 : 0.45);
          setInterimText((finalBuf + " " + interim).trim());
        };

        rec.onerror = (ev) => {
          setIsListening(false);
          setInterimText("");
          setAudioLevel(0);
          recRef.current = null;
          if (ev.error === "not-allowed" || ev.error === "service-not-allowed") {
            onErrorRef.current?.("Microphone permission denied. Please allow microphone access.");
          } else if (ev.error === "no-speech") {
            onErrorRef.current?.("No speech detected. Try speaking closer to the microphone.");
          } else if (ev.error === "network") {
            startMediaRecorder(lang, true);
          } else if (ev.error !== "aborted") {
            onErrorRef.current?.(`Voice input error: ${ev.error}`);
          }
        };

        rec.onend = () => {
          setIsListening(false);
          setInterimText("");
          setAudioLevel(0);
          recRef.current = null;
          const clean = finalBuf.trim();
          if (clean) {
            onTranscriptRef.current?.(clean, autoSend);
          }
        };

        rec.start();
      } catch {
        setIsListening(false);
        startMediaRecorder(lang, true);
      }
    },
    [SpeechRecognition, isListening, micLang, startMediaRecorder, stopListening, stopSpeaking, sttProvider]
  );

  const speak = useCallback(
    async (text, lang = "en", messageId = "live", onEndCallback = null) => {
      const clean = cleanTextForSpeech(text);
      if (!clean) {
        onEndCallback?.();
        return;
      }
      stopSpeaking();
      setSpeakingId(messageId);

      const useCloudTts = (ttsProvider && ttsProvider !== "browser") || ttsEngine === "openai_or_browser";
      if (useCloudTts) {
        try {
          const resp = await api.post(
            "/chatbot/voice/tts",
            { text: clean.slice(0, 3500), language: lang === "ta" ? "ta" : "en" },
            { responseType: "blob" }
          );
          const url = URL.createObjectURL(resp.data);
          const audio = new Audio(url);
          audio.playbackRate = Math.min(2.0, Math.max(0.6, Number(ttsRate) || 1.0));
          audioRef.current = audio;
          audio.onended = () => {
            URL.revokeObjectURL(url);
            audioRef.current = null;
            setSpeakingId(null);
            onEndCallback?.();
          };
          audio.onerror = () => {
            URL.revokeObjectURL(url);
            audioRef.current = null;
            setSpeakingId(null);
          };
          await audio.play();
          return;
        } catch (err) {
          if (!ttsFallbackBrowser) {
            setSpeakingId(null);
            onErrorRef.current?.("Cloud TTS failed and browser fallback is disabled.");
            return;
          }
          // Transparent fallback to browser synthesis
        }
      }

      if (!ttsSupported) {
        setSpeakingId(null);
        onErrorRef.current?.("Text-to-speech is not supported in this browser.");
        return;
      }

      try {
        const synth = window.speechSynthesis;
        const all = (synth.getVoices() || []).length ? synth.getVoices() : voices;
        const prefix = lang === "ta" ? "ta" : "en";
        const exact = lang === "ta" ? "ta-in" : "en-in";
        const pool = all.filter((v) => v.lang.toLowerCase().replace("_", "-").startsWith(prefix));
        // prefer natural / online voices, then the India accent, then anything in the language
        const score = (v) => (/natural|online|google/i.test(v.name) ? 2 : 0) + (v.lang.toLowerCase().replace("_", "-") === exact ? 1 : 0);
        const matched = [...pool].sort((x, y) => score(y) - score(x))[0];
        if (!matched && lang === "ta") {
          onErrorRef.current?.("No Tamil voice is installed on this device. Add one in Windows Settings > Time & language > Speech, or use Chrome/Edge.");
        }
        // long answers are spoken sentence by sentence (browsers stop a single long utterance after ~15 s)
        const parts = (clean.match(/[^.!?।\n]+[.!?।]?/g) || [clean]).map((t) => t.trim()).filter(Boolean);
        const chunks = [];
        let cur = "";
        for (const part of parts) {
          if ((cur + " " + part).length > 180 && cur) { chunks.push(cur); cur = part; } else cur = (cur + " " + part).trim();
        }
        if (cur) chunks.push(cur);
        const rate = Math.min(2.0, Math.max(0.6, Number(ttsRate) || 1.0));
        const myToken = ++speakToken;
        let stopped = false;
        const playChunk = (i) => {
          if (stopped || myToken !== speakToken) return;
          if (i >= chunks.length) { setSpeakingId(null); onEndCallback?.(); return; }
          const u = new SpeechSynthesisUtterance(chunks[i]);
          if (matched) u.voice = matched;
          u.lang = matched?.lang || (lang === "ta" ? "ta-IN" : "en-IN");
          u.rate = rate;
          u.onend = () => playChunk(i + 1);
          u.onerror = (ev) => {
            if (ev.error === "interrupted" || ev.error === "canceled") { stopped = true; return; }
            setSpeakingId(null);
            onErrorRef.current?.("Could not play the voice. Check the device volume and try again.");
          };
          synth.speak(u);
        };
        // Chrome ignores speak() right after cancel(); wait a moment, and wake a paused engine
        setTimeout(() => { try { synth.resume(); } catch {} playChunk(0); }, 120);
      } catch {
        setSpeakingId(null);
      }
    },
    [stopSpeaking, ttsEngine, ttsFallbackBrowser, ttsProvider, ttsRate, ttsSupported, voices]
  );

  const interruptAndListen = useCallback(
    (overrideLang) => {
      stopSpeaking();
      startListening(overrideLang || micLang, true);
    },
    [micLang, startListening, stopSpeaking]
  );

  return {
    isListening,
    isTranscribing,
    interimText,
    speakingId,
    micLang,
    setMicLang,
    audioLevel,
    sttSupported,
    ttsSupported,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
    interruptAndListen,
  };
}
