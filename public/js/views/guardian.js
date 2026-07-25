import { h } from "../dom.js";
import { api, apiCached } from "../api.js";
import { getState, setState } from "../store.js";
import { go } from "../router.js";
import { announce, speak, toast } from "../voice.js";
import { enableGuardian, disableGuardian } from "../guardian.js";
import { requireProfile } from "./shared.js";

export async function renderGuardian(state, root) {
  const readout = h("div", { id: "guardian-readout" });
  let thresholds = {};

  async function runDrill() {
    if (!requireProfile()) return;
    const btn = document.getElementById("guardian-drill");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Running…";
    }
    try {
      const result = await api("/api/guardian/drill", {
        method: "POST",
        body: JSON.stringify({ profile_id: getState().profile.id }),
      });
      setState({ guardianLast: result });
      renderReadout();
      announce("Drill complete.");
      toast("Drill — nothing was saved");
      if (result.nudge) await speak(result.nudge);
    } catch (err) {
      announce(err.message);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = "Run a drill";
      }
    }
  }

  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "guard-title" },
      h("h2", { id: "guard-title" }, "Guardian Mode"),
      h(
        "p",
        { className: "lead" },
        "Prevention that speaks first — fusing time-of-day patterns, nearby risk venues, and short ambient audio only when risk is already elevated.",
      ),
      h(
        "div",
        { className: "privacy-box" },
        h("h3", {}, "Privacy contract"),
        h(
          "ul",
          { className: "checklist" },
          h("li", {}, "Opt-in only. Default off. One tap kills it."),
          h("li", {}, "Ambient audio is classified in memory — never stored, never transcribed to text."),
          h("li", {}, "Only a one-word setting label is kept (quiet / social_venue / …)."),
          h("li", {}, "Coordinates are rounded to ~110 m before any event is saved."),
          h("li", {}, "Guardian describes context — never diagnoses you."),
        ),
      ),
      h(
        "div",
        { className: "toolbar" },
        h(
          "button",
          {
            type: "button",
            className: "btn",
            "aria-pressed": String(!!state.guardianOn),
            onClick: async () => {
              if (getState().guardianOn) await disableGuardian();
              else await enableGuardian();
              go("guardian");
            },
          },
          state.guardianOn ? "Guardian is ON — turn off" : "Turn Guardian on",
        ),
        h(
          "button",
          {
            type: "button",
            className: "btn secondary",
            id: "guardian-drill",
            onClick: runDrill,
          },
          "Run a drill",
        ),
        h("button", { type: "button", className: "btn ghost", onClick: () => go("sos") }, "Open SOS"),
        h("button", { type: "button", className: "btn ghost", onClick: () => go("scripts") }, "Exit scripts"),
      ),
      h(
        "p",
        { className: "muted small" },
        "A drill runs the real scoring and the real wording against a scripted high-risk moment. Nobody is alerted and nothing is saved.",
      ),
      readout,
    ),
  );

  try {
    thresholds = await apiCached("/api/guardian/thresholds", 10 * 60 * 1000);
  } catch {
    /* readout falls back to a sensible default threshold */
  }
  renderReadout();

  function signalRow(label, value, meaning) {
    const pct = Math.round((Number(value) || 0) * 100);
    return h(
      "div",
      { className: "signal-row" },
      h("div", { className: "signal-head" }, h("strong", {}, label), h("span", {}, `${pct}%`)),
      h(
        "div",
        { className: "meter", role: "img", "aria-label": `${label} ${pct} percent` },
        h("span", { style: `width:${pct}%` }),
      ),
      h("p", { className: "muted small" }, meaning),
    );
  }

  function renderReadout() {
    const g = getState().guardianLast;
    if (!g) {
      readout.replaceChildren(
        h(
          "p",
          { className: "empty" },
          "No checks yet. Turn Guardian on and keep this tab open, or run a drill to see exactly what it does.",
        ),
      );
      return;
    }

    const threshold = thresholds.nudge_threshold ?? 0.62;
    const score = Number(g.score) || 0;
    const willNudge = !!g.nudge;

    readout.replaceChildren(
      g.simulated
        ? h("p", { className: "badge warn" }, "Drill — nobody was alerted and nothing was saved")
        : null,
      h(
        "p",
        { className: "score-line" },
        h("strong", {}, `Risk score ${score.toFixed(2)}`),
        ` of ${threshold.toFixed(2)} needed to speak up`,
      ),
      signalRow(
        "Time",
        g.temporal,
        Number(g.temporal) > 0
          ? "How often your past urges happened at this hour."
          : "No urges logged at this hour yet — this rises as you use SOS.",
      ),
      signalRow(
        "Place",
        g.spatial,
        g.nearby_venue
          ? `Closest risk venue: ${g.nearby_venue}.`
          : "No bar or liquor store detected nearby.",
      ),
      signalRow(
        "Sound",
        g.acoustic,
        Number(g.acoustic) > 0
          ? `Ambient setting classified as ${g.setting}.`
          : "Not sampled — the microphone is only used once time and place are already elevated.",
      ),
      willNudge
        ? h("div", { className: "output" }, h("strong", {}, "Guardian says: "), g.nudge)
        : h(
            "p",
            { className: "muted" },
            "Below the threshold, so Guardian stays quiet. Silence is the expected state — it only speaks when the signals stack up.",
          ),
    );
  }
}
