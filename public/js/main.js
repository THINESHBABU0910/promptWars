import { clear } from "./dom.js";
import { loadConfig } from "./config.js";
import { initRouter, go, applyNavFilter } from "./router.js";
import { resolveIntent, helpPhrases } from "./intent.js";
import {
  getState,
  loadProfile,
  loadPrefs,
  savePrefs,
  setState,
  setViewRole,
} from "./store.js";
import {
  announce,
  speak,
  speakEmpathic,
  toggleMic,
  toast,
  setAutoListen,
  setVoiceState,
  bargeIn,
} from "./voice.js";
import { handleOnboardingVoice } from "./views/onboarding.js";
import { renderDashboard } from "./views/dashboard.js";
import { renderOnboarding } from "./views/onboarding.js";
import { renderSos } from "./views/sos.js";
import { renderScripts } from "./views/scripts.js";
import { renderCaregiver } from "./views/caregiver.js";
import { renderLearn } from "./views/learn.js";
import { renderScan } from "./views/scan.js";
import { renderJourney } from "./views/journey.js";
import { renderPlans } from "./views/plans.js";
import { renderSafeplaces, searchPlaceByVoice } from "./views/safeplaces.js";
import { renderGuardian } from "./views/guardian.js";
import { renderAlerts } from "./views/alerts.js";
import { renderLink } from "./views/link.js";
import { renderHowItWorks } from "./views/howitworks.js";
import { startGuardianLoop, stopGuardianLoop } from "./guardian.js";
import { renderFooter, primeNearestHospital } from "./footer.js";
import { hasSeenWelcome, showWelcome } from "./welcome.js";

const views = {
  dashboard: renderDashboard,
  onboarding: renderOnboarding,
  sos: renderSos,
  scripts: renderScripts,
  caregiver: renderCaregiver,
  learn: renderLearn,
  scan: renderScan,
  journey: renderJourney,
  plans: renderPlans,
  safeplaces: renderSafeplaces,
  guardian: renderGuardian,
  alerts: renderAlerts,
  link: renderLink,
  howitworks: renderHowItWorks,
};

function applyPrefs() {
  const prefs = loadPrefs();
  const theme = prefs.theme || "system";
  let resolved = theme;
  if (theme === "system") {
    resolved = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  if (prefs.contrast) resolved = "contrast";
  document.documentElement.dataset.theme = resolved;
  document.documentElement.classList.toggle("large-text", !!prefs.large);
  document.getElementById("btn-contrast")?.setAttribute("aria-pressed", String(!!prefs.contrast));
  document.getElementById("btn-large")?.setAttribute("aria-pressed", String(!!prefs.large));
  if (prefs.guardianOn && getState().viewRole === "recovery") {
    setState({ guardianOn: true });
    startGuardianLoop();
  }
}

function updateRoleChrome() {
  applyNavFilter();
  const role = getState().viewRole;
  document.getElementById("btn-view-recovery")?.setAttribute("aria-pressed", String(role === "recovery"));
  document.getElementById("btn-view-caregiver")?.setAttribute("aria-pressed", String(role === "caregiver"));
  document.getElementById("guardian-indicator")?.classList.toggle("hidden", !getState().guardianOn);
}

async function render(state) {
  const root = document.getElementById("view");
  if (!root) return;
  clear(root);
  updateRoleChrome();
  setAutoListen(state.route === "sos" && state.viewRole === "recovery");
  const fn = views[state.route] || views.dashboard;
  await fn(state, root);
}

async function executeIntent(result) {
  const intent = result.intent;
  const route = result.route;
  const slots = result.slots || {};

  if (result.crisis && result.message) {
    go("sos");
    setState({ lastIntervention: result.message });
    await speak(result.message);
    return;
  }

  if (result.spoken_confirmation) {
    announce(result.spoken_confirmation);
  }

  switch (intent) {
    case "what_can_i_say":
      await speak(`You can say: ${helpPhrases().join(", ")}`);
      setVoiceState("idle");
      return;
    case "stop":
      bargeIn();
      setAutoListen(false);
      stopGuardianLoop();
      setState({ guardianOn: false });
      await speak("Stopped.");
      return;
    case "open_sos":
    case "start_breathing":
      if (slots.intensity) setState({ intensity: Number(slots.intensity) });
      go("sos");
      setTimeout(() => document.getElementById("run-sos")?.click(), 280);
      if (result.spoken_confirmation) await speak(result.spoken_confirmation);
      return;
    case "find_help_nearby": {
      go("safeplaces");
      if (result.spoken_confirmation) await speak(result.spoken_confirmation);
      // Let the view mount before driving its category chips / search box.
      setTimeout(() => {
        if (slots.place_kind) document.getElementById(`kind-${slots.place_kind}`)?.click();
        if (slots.place_query) searchPlaceByVoice(slots.place_query);
      }, 320);
      return;
    }
    case "navigate":
      if (route && route !== "none") go(route);
      if (result.spoken_confirmation) await speak(result.spoken_confirmation);
      return;
    case "answer_question":
      setState({ lastTranscript: slots.question || getState().lastTranscript });
      go("learn");
      if (result.spoken_confirmation) await speak(result.spoken_confirmation);
      setTimeout(() => document.getElementById("ask-learn")?.click(), 300);
      return;
    case "read_again": {
      const text = getState().lastIntervention || getState().lastScript;
      if (text) {
        if (getState().empathicVoice) await speakEmpathic(text);
        else await speak(text);
      } else await speak("Nothing to read yet.");
      return;
    }
    case "call_support": {
      const person = getState().profile?.support_person || "your support person";
      await speak(`Call ${person} now. I am with you.`);
      return;
    }
    case "save_plan":
      go("plans");
      if (result.spoken_confirmation) await speak(result.spoken_confirmation);
      return;
    case "unknown":
    default:
      await speak(result.spoken_confirmation || "I did not catch that. Say what can I say.");
  }
}

async function handleVoice(text) {
  setVoiceState("thinking");
  if (getState().route === "onboarding") {
    if (handleOnboardingVoice(text)) {
      setVoiceState("idle");
      return;
    }
  }
  const result = await resolveIntent(text);
  await executeIntent(result);
}

function wireChrome() {
  document.getElementById("btn-sos-global")?.addEventListener("click", () => {
    go("sos");
    setTimeout(() => document.getElementById("run-sos")?.click(), 250);
  });
  document.getElementById("btn-mic")?.addEventListener("click", () => toggleMic(handleVoice));
  document.getElementById("btn-sidebar")?.addEventListener("click", () => {
    document.getElementById("sidebar")?.classList.toggle("open");
  });
  document.getElementById("btn-theme")?.addEventListener("click", () => {
    const prefs = loadPrefs();
    const order = ["system", "light", "dark"];
    const idx = order.indexOf(prefs.theme || "system");
    prefs.theme = order[(idx + 1) % order.length];
    savePrefs(prefs);
    applyPrefs();
    toast(`Theme: ${prefs.theme}`);
  });
  document.getElementById("btn-contrast")?.addEventListener("click", () => {
    const prefs = loadPrefs();
    prefs.contrast = !prefs.contrast;
    savePrefs(prefs);
    applyPrefs();
  });
  document.getElementById("btn-large")?.addEventListener("click", () => {
    const prefs = loadPrefs();
    prefs.large = !prefs.large;
    savePrefs(prefs);
    applyPrefs();
  });
  document.getElementById("btn-view-recovery")?.addEventListener("click", () => {
    setViewRole("recovery");
    updateRoleChrome();
    go("dashboard");
    toast("Viewing as Recovery (voice-first)");
  });
  document.getElementById("btn-view-caregiver")?.addEventListener("click", () => {
    setViewRole("caregiver");
    updateRoleChrome();
    go("dashboard");
    toast("Viewing as Caregiver (touch)");
  });
  document.getElementById("btn-voice-help")?.addEventListener("click", () => {
    showWelcome();
  });
}

async function boot() {
  setVoiceState("idle");
  loadProfile();
  // Runtime config first so no view has to guess defaults.
  await loadConfig();
  applyPrefs();
  wireChrome();
  renderFooter();
  initRouter(render);
  updateRoleChrome();
  primeNearestHospital();

  if (!hasSeenWelcome()) {
    showWelcome({ onDone: () => { updateRoleChrome(); go("dashboard"); } });
  }

  if ("serviceWorker" in navigator) {
    try {
      await navigator.serviceWorker.register("/sw.js");
    } catch {
      /* optional */
    }
  }
}

document.addEventListener("DOMContentLoaded", boot);
