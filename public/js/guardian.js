/** Guardian Mode client loop — opt-in, two-stage check. */

import { api } from "./api.js";
import { config, loadConfig } from "./config.js";
import { getState, setState, loadPrefs, savePrefs } from "./store.js";
import { announce, speak, recordAmbientSeconds, toast } from "./voice.js";
import { go } from "./router.js";

let timer = null;
let running = false;

function setIndicator(on) {
  document.getElementById("guardian-indicator")?.classList.toggle("hidden", !on);
}

export function isGuardianRunning() {
  return running;
}

export async function enableGuardian() {
  const prefs = loadPrefs();
  prefs.guardianOn = true;
  savePrefs(prefs);
  setState({ guardianOn: true });
  setIndicator(true);
  startGuardianLoop();
  toast("Guardian Mode on");
  await speak("Guardian Mode is on. I will check quietly and speak only if risk rises.");
}

export async function disableGuardian() {
  const prefs = loadPrefs();
  prefs.guardianOn = false;
  savePrefs(prefs);
  setState({ guardianOn: false });
  stopGuardianLoop();
  setIndicator(false);
  toast("Guardian Mode off");
}

export async function startGuardianLoop() {
  if (timer) return;
  running = true;
  setIndicator(true);
  const cfg = await loadConfig();
  tick();
  timer = setInterval(tick, cfg.guardian_poll_seconds * 1000);
}

export function stopGuardianLoop() {
  running = false;
  if (timer) clearInterval(timer);
  timer = null;
  setIndicator(false);
}

async function getPosition() {
  if (!navigator.geolocation) return { lat: null, lng: null };
  try {
    const pos = await new Promise((resolve, reject) => {
      navigator.geolocation.getCurrentPosition(resolve, reject, {
        enableHighAccuracy: false,
        timeout: 8000,
        maximumAge: 60000,
      });
    });
    const lat = pos.coords.latitude;
    const lng = pos.coords.longitude;
    setState({ lastLat: lat, lastLng: lng });
    return { lat, lng };
  } catch {
    return { lat: getState().lastLat, lng: getState().lastLng };
  }
}

async function tick() {
  if (!getState().guardianOn || getState().viewRole === "caregiver") return;
  const profile = getState().profile;
  if (!profile?.id) return;

  const { lat, lng } = await getPosition();
  try {
    const check = await api("/api/guardian/check", {
      method: "POST",
      body: JSON.stringify({ profile_id: profile.id, lat, lng }),
    });
    setState({ guardianLast: check });

    if (!check.needs_audio) return;

    // Only open mic when temporal+spatial already elevated.
    let blob;
    try {
      blob = await recordAmbientSeconds(config().guardian_ambient_seconds);
    } catch {
      return;
    }
    const fd = new FormData();
    fd.append("profile_id", profile.id);
    fd.append("file", blob, "ambient.webm");
    if (lat != null) fd.append("lat", String(lat));
    if (lng != null) fd.append("lng", String(lng));
    const ambient = await api("/api/guardian/ambient", { method: "POST", body: fd });
    setState({ guardianLast: ambient });

    if (ambient.nudge) {
      announce(ambient.nudge);
      await speak(ambient.nudge);
      if (ambient.offer === "exit_script") {
        go("scripts");
      } else if (ambient.offer === "breathing") {
        go("sos");
        setTimeout(() => document.getElementById("run-sos")?.click(), 400);
      }
    }
  } catch (err) {
    console.warn("Guardian tick failed", err);
  }
}
