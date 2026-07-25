/** Voice state machine: idle → listening → thinking → speaking → idle. */

import { api } from "./api.js";
import { getState, setState } from "./store.js";

let recognition = null;
let mediaRecorder = null;
let chunks = [];
let currentAudio = null;
let autoListen = false;
let onResultCb = null;
let silenceTimer = null;

export function announce(msg) {
  const el = document.getElementById("announce");
  if (el) el.textContent = msg;
  updateHud({ heard: msg });
}

export function toast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 3200);
}

export function setVoiceState(voiceState) {
  setState({ voiceState });
  updateHud({ state: voiceState });
  document.getElementById("btn-mic")?.setAttribute("aria-pressed", String(voiceState === "listening"));
  document.body.dataset.voice = voiceState;
}

function updateHud(partial = {}) {
  const stateEl = document.getElementById("voice-hud-state");
  const heardEl = document.getElementById("voice-hud-heard");
  const hintEl = document.getElementById("voice-hud-hint");
  if (stateEl && partial.state) stateEl.textContent = labelFor(partial.state);
  if (heardEl && partial.heard != null) heardEl.textContent = partial.heard;
  if (hintEl && partial.hint != null) hintEl.textContent = partial.hint;
}

function labelFor(state) {
  return (
    {
      idle: "Ready",
      listening: "Listening…",
      thinking: "Thinking…",
      speaking: "Speaking…",
    }[state] || state
  );
}

export function bargeIn() {
  if (window.speechSynthesis) window.speechSynthesis.cancel();
  if (currentAudio) {
    try {
      currentAudio.pause();
    } catch {
      /* ignore */
    }
    currentAudio = null;
  }
}

export function speak(text) {
  if (!window.speechSynthesis || !text) return Promise.resolve();
  bargeIn();
  setVoiceState("speaking");
  return new Promise((resolve) => {
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 0.95;
    u.onend = () => {
      setVoiceState("idle");
      maybeAutoListen();
      resolve();
    };
    u.onerror = () => {
      setVoiceState("idle");
      resolve();
    };
    window.speechSynthesis.speak(u);
  });
}

export async function speakEmpathic(text) {
  bargeIn();
  setVoiceState("speaking");
  try {
    const fd = new FormData();
    fd.append("text", text);
    const res = await api("/api/voice/tts", { method: "POST", body: fd });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const audio = new Audio(url);
    currentAudio = audio;
    await new Promise((resolve, reject) => {
      audio.onended = resolve;
      audio.onerror = reject;
      audio.play().catch(reject);
    });
    setVoiceState("idle");
    maybeAutoListen();
    return;
  } catch {
    await speak(text);
  }
}

function initRecognition() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return null;
  const rec = new SR();
  rec.lang = "en-IN";
  rec.interimResults = false;
  rec.continuous = false;
  return rec;
}

export function setAutoListen(enabled) {
  autoListen = !!enabled;
  updateHud({
    hint: enabled
      ? "Hands-free SOS listening on. Say stop to pause."
      : "Tap Mic, or say help me",
  });
}

function maybeAutoListen() {
  if (autoListen && getState().voiceState === "idle") {
    setTimeout(() => startMic(onResultCb), 400);
  }
}

export async function toggleMic(onResult) {
  onResultCb = onResult;
  if (getState().voiceState === "listening" || getState().listening) {
    stopMic();
    return;
  }
  await startMic(onResult);
}

export async function startMic(onResult) {
  onResultCb = onResult;
  bargeIn();
  recognition = recognition || initRecognition();
  if (recognition) {
    recognition.onresult = (event) => {
      clearTimeout(silenceTimer);
      const text = event.results[0][0].transcript;
      setState({ lastTranscript: text, listening: false });
      setVoiceState("thinking");
      announce(`Heard: ${text}`);
      updateHud({ heard: text });
      onResult?.(text);
    };
    recognition.onerror = () => stopMic();
    recognition.onend = () => {
      if (getState().listening) setState({ listening: false });
      if (getState().voiceState === "listening") setVoiceState("idle");
    };
    setState({ listening: true });
    setVoiceState("listening");
    announce("Listening…");
    recognition.start();
    silenceTimer = setTimeout(() => stopMic(), 8000);
    return;
  }

  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : "audio/webm";
    chunks = [];
    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size) chunks.push(e.data);
    };
    mediaRecorder.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      const blob = new Blob(chunks, { type: mime.split(";", 1)[0] });
      const fd = new FormData();
      fd.append("file", blob, "voice.webm");
      setVoiceState("thinking");
      try {
        const data = await api("/api/voice/transcribe", { method: "POST", body: fd });
        setState({ lastTranscript: data.text || "", listening: false });
        if (data.text) {
          announce(`Heard: ${data.text}`);
          updateHud({ heard: data.text });
          onResult?.(data.text);
        } else {
          announce("No speech detected. Try tap tiles instead.");
          setVoiceState("idle");
        }
      } catch (err) {
        announce(err.message || "Voice failed");
        setState({ listening: false });
        setVoiceState("idle");
      }
    };
    setState({ listening: true });
    setVoiceState("listening");
    announce("Recording… tap Mic again to stop");
    mediaRecorder.start();
    setTimeout(() => {
      if (mediaRecorder && mediaRecorder.state === "recording") mediaRecorder.stop();
    }, 6000);
  } catch {
    announce("Microphone unavailable. Use large tap tiles.");
    setVoiceState("idle");
  }
}

export function stopMic() {
  clearTimeout(silenceTimer);
  if (recognition) {
    try {
      recognition.stop();
    } catch {
      /* ignore */
    }
  }
  if (mediaRecorder && mediaRecorder.state === "recording") mediaRecorder.stop();
  setState({ listening: false });
  if (getState().voiceState === "listening") setVoiceState("idle");
}

export async function recordAmbientSeconds(seconds = 5) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
    ? "audio/webm;codecs=opus"
    : "audio/webm";
  const localChunks = [];
  const recorder = new MediaRecorder(stream);
  return new Promise((resolve, reject) => {
    recorder.ondataavailable = (e) => {
      if (e.data.size) localChunks.push(e.data);
    };
    recorder.onerror = reject;
    recorder.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      resolve(new Blob(localChunks, { type: mime.split(";", 1)[0] }));
    };
    recorder.start();
    setTimeout(() => {
      if (recorder.state === "recording") recorder.stop();
    }, seconds * 1000);
  });
}
