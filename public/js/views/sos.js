import { h } from "../dom.js";
import { api } from "../api.js";
import { getState, setState } from "../store.js";
import { announce, speak, speakEmpathic } from "../voice.js";
import { sourceBadge, helplineList } from "../charts.js";
import { requireProfile } from "./shared.js";

export function renderSos(state, root) {
  const result = h("div", { className: "output hidden", id: "sos-result", "aria-live": "assertive" });
  const help = h("div", { id: "sos-helplines" });
  const breathLabel = h("p", { id: "breath-label", "aria-live": "polite" }, "Tap SOS when ready");
  const orb = h("div", { className: "breathing", id: "breath-orb", "aria-hidden": "true" }, "Breathe");
  let timer = null;

  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "sos-title" },
      h("h2", { id: "sos-title" }, "SOS — 60 second grounding"),
      h("p", { className: "lead" }, "Breathing starts immediately. Personalized intervention follows."),
      orb,
      breathLabel,
      h("h3", {}, "Urge intensity"),
      h(
        "div",
        { className: "intensity-row", role: "group", "aria-label": "Urge intensity 1 to 5" },
        ...[1, 2, 3, 4, 5].map((n) =>
          h(
            "button",
            {
              type: "button",
              className: "intensity",
              "aria-pressed": String(state.intensity === n),
              onClick: () => {
                setState({ intensity: n });
                // re-render pressed state lightly
                root.querySelectorAll(".intensity").forEach((btn, i) => {
                  btn.setAttribute("aria-pressed", String(i + 1 === n));
                });
              },
            },
            String(n),
          ),
        ),
      ),
      h(
        "label",
        { className: "chip", style: "display:inline-flex;align-items:center;gap:.5rem" },
        h("input", {
          type: "checkbox",
          checked: state.empathicVoice,
          onChange: (e) => setState({ empathicVoice: e.target.checked }),
        }),
        "Empathic AI voice (SOS)",
      ),
      h(
        "label",
        { className: "chip", style: "display:inline-flex;align-items:center;gap:.5rem" },
        h("input", {
          type: "checkbox",
          checked: state.shareLocationOnSos,
          onChange: (e) => setState({ shareLocationOnSos: e.target.checked }),
        }),
        "Share coarse location with caregiver",
      ),
      h(
        "div",
        { className: "toolbar" },
        h(
          "button",
          {
            type: "button",
            className: "sos-btn",
            id: "run-sos",
            onClick: async () => {
              if (!requireProfile()) return;
              if (timer) clearInterval(timer);
              const labels = ["Inhale", "Hold", "Exhale", "Hold"];
              let i = 0;
              breathLabel.textContent = labels[0];
              orb.textContent = labels[0];
              timer = setInterval(() => {
                i = (i + 1) % labels.length;
                breathLabel.textContent = labels[i];
                orb.textContent = labels[i];
              }, 2000);
              announce("Breathing started. Generating intervention…");
              result.classList.remove("hidden");
              result.replaceChildren(document.createTextNode("Stay with the breath. Personalizing…"));
              try {
                let lat = getState().lastLat;
                let lng = getState().lastLng;
                if (getState().shareLocationOnSos && navigator.geolocation) {
                  try {
                    const pos = await new Promise((resolve, reject) =>
                      navigator.geolocation.getCurrentPosition(resolve, reject, { timeout: 5000 }),
                    );
                    lat = pos.coords.latitude;
                    lng = pos.coords.longitude;
                    setState({ lastLat: lat, lastLng: lng });
                  } catch {
                    /* optional */
                  }
                }
                const data = await api("/api/sos", {
                  method: "POST",
                  body: JSON.stringify({
                    profile_id: getState().profile.id,
                    intensity: getState().intensity,
                    note: getState().lastTranscript || null,
                    lat,
                    lng,
                    share_location: !!getState().shareLocationOnSos,
                  }),
                });
                setState({ lastIntervention: data.intervention });
                result.classList.toggle("crisis", !!data.crisis);
                result.replaceChildren(
                  sourceBadge(data.source),
                  h("p", {}, data.intervention),
                );
                help.replaceChildren(helplineList(data.helplines) || "");
                announce(data.crisis ? "Crisis guidance ready." : "Intervention ready.");
                if (getState().empathicVoice) await speakEmpathic(data.intervention);
                else speak(data.intervention);
              } catch (err) {
                result.textContent = err.message;
                announce(err.message);
              }
            },
          },
          "Start SOS",
        ),
        h(
          "button",
          {
            type: "button",
            className: "btn secondary",
            onClick: () => speak(getState().lastIntervention),
          },
          "Speak again",
        ),
        h(
          "button",
          {
            type: "button",
            className: "btn ghost",
            onClick: async () => {
              if (!getState().lastIntervention || !requireProfile()) return;
              try {
                await api("/api/plans", {
                  method: "POST",
                  body: JSON.stringify({
                    profile_id: getState().profile.id,
                    entry_type: "intervention",
                    content: getState().lastIntervention,
                  }),
                });
                announce("Saved to plans.");
              } catch (err) {
                announce(err.message);
              }
            },
          },
          "Save plan",
        ),
      ),
      result,
      help,
    ),
  );
}
