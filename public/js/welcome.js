/** First-run dialog: pick a role, grant the mic, learn the commands.
 *
 * Permission is requested from an explicit user gesture (browsers reject
 * anything else) and is always skippable — every voice action has a tap twin.
 */

import { h } from "./dom.js";
import { helpPhrases } from "./intent.js";
import { loadPrefs, savePrefs, setViewRole } from "./store.js";
import { announce, speak, toast } from "./voice.js";

const SEEN_KEY = "welcomeSeen";

export function hasSeenWelcome() {
  return !!loadPrefs()[SEEN_KEY];
}

function markSeen() {
  const prefs = loadPrefs();
  prefs[SEEN_KEY] = true;
  savePrefs(prefs);
}

export async function requestMicPermission() {
  if (!navigator.mediaDevices?.getUserMedia) return "unsupported";
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    // Release immediately; we only needed the permission grant.
    stream.getTracks().forEach((track) => track.stop());
    return "granted";
  } catch {
    return "denied";
  }
}

export function showWelcome({ onDone } = {}) {
  const existing = document.getElementById("welcome-overlay");
  if (existing) existing.remove();

  const status = h("p", { className: "muted", role: "status", "aria-live": "polite" });

  function close() {
    markSeen();
    overlay.remove();
    document.getElementById("btn-mic")?.focus();
    onDone?.();
  }

  const commandList = h(
    "ul",
    { className: "checklist command-list" },
    ...helpPhrases()
      .slice(0, 8)
      .map((phrase) => h("li", {}, h("q", {}, phrase))),
  );

  const card = h(
    "div",
    {
      className: "card welcome-card",
      role: "dialog",
      "aria-modal": "true",
      "aria-labelledby": "welcome-title",
      "aria-describedby": "welcome-desc",
    },
    h("h2", { id: "welcome-title" }, "Welcome to SteadyOn"),
    h(
      "p",
      { id: "welcome-desc", className: "lead" },
      "Two ways in. If you are in recovery, everything works by voice so you never have to type. If you are a caregiver, everything works by touch.",
    ),
    h("h3", {}, "Say any of these"),
    commandList,
    h(
      "p",
      { className: "muted small" },
      "The microphone is only used when you tap it or turn on Guardian Mode. Nothing is recorded or stored.",
    ),
    status,
    h(
      "div",
      { className: "toolbar" },
      h(
        "button",
        {
          type: "button",
          className: "btn",
          id: "welcome-voice",
          onClick: async () => {
            status.textContent = "Waiting for microphone permission…";
            const result = await requestMicPermission();
            setViewRole("recovery");
            if (result === "granted") {
              toast("Microphone ready");
              close();
              await speak(
                "Microphone ready. Say help me for grounding, or find help near me to see hospitals.",
              );
            } else {
              status.textContent =
                "No microphone access — that is fine. Every voice action also has a large button.";
              announce("Microphone unavailable. Use the large buttons instead.");
              setTimeout(close, 2200);
            }
          },
        },
        "I'm in recovery — enable voice",
      ),
      h(
        "button",
        {
          type: "button",
          className: "btn secondary",
          onClick: () => {
            setViewRole("caregiver");
            close();
            toast("Caregiver view");
          },
        },
        "I'm a caregiver — use touch",
      ),
      h("button", { type: "button", className: "btn ghost", onClick: close }, "Skip for now"),
    ),
  );

  const overlay = h("div", { className: "welcome-overlay", id: "welcome-overlay" }, card);

  overlay.addEventListener("keydown", (event) => {
    if (event.key === "Escape") close();
  });

  document.body.append(overlay);
  card.querySelector("#welcome-voice")?.focus();
}
