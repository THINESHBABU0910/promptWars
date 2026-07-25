/** Single app state store with subscribe. */

const STORAGE_KEY = "steadyon_profile";
const PREFS_KEY = "steadyon_prefs";
const VIEW_ROLE_KEY = "steadyon_view_role";

const state = {
  profile: null,
  caregiverProfile: null,
  viewRole: "recovery", // recovery | caregiver — demo switcher
  route: "dashboard",
  intensity: 3,
  substance: "alcohol",
  daysSober: 0,
  supportPerson: "My sponsor",
  scenario: "refuse_party",
  lastTranscript: "",
  lastIntervention: "",
  lastScript: "",
  lastPractice: "",
  listening: false,
  voiceState: "idle",
  empathicVoice: true,
  shareLocationOnSos: false,
  guardianOn: false,
  guardianLast: null,
  link: null,
  lastLat: null,
  lastLng: null,
  placeSearch: null,
  onboardRole: "self",
};

const listeners = new Set();

export function getState() {
  return state;
}

export function setState(partial) {
  Object.assign(state, partial);
  for (const fn of listeners) fn(state);
}

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function loadProfile() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    state.profile = raw ? JSON.parse(raw) : null;
  } catch {
    state.profile = null;
  }
  try {
    state.viewRole = localStorage.getItem(VIEW_ROLE_KEY) || "recovery";
  } catch {
    state.viewRole = "recovery";
  }
  return state.profile;
}

export function saveProfile(profile) {
  state.profile = profile;
  localStorage.setItem(STORAGE_KEY, JSON.stringify(profile));
  setState({ profile });
}

export function setViewRole(role) {
  state.viewRole = role === "caregiver" ? "caregiver" : "recovery";
  localStorage.setItem(VIEW_ROLE_KEY, state.viewRole);
  setState({ viewRole: state.viewRole });
}

export function loadPrefs() {
  try {
    return JSON.parse(localStorage.getItem(PREFS_KEY) || "{}");
  } catch {
    return {};
  }
}

export function savePrefs(prefs) {
  localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
}
