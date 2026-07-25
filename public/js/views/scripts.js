import { h } from "../dom.js";
import { api } from "../api.js";
import { getState, setState } from "../store.js";
import { announce, speak } from "../voice.js";
import { sourceBadge, helplineList } from "../charts.js";
import { requireProfile, pressedGroup } from "./shared.js";

const SCENARIOS = [
  ["refuse_party", "Refuse at a party"],
  ["call_sponsor", "Call sponsor at 2am"],
  ["tell_family", "Tell family about a lapse"],
  ["brief_er", "Brief an ER doctor"],
];

export function renderScripts(state, root) {
  const result = h("div", { className: "output hidden", "aria-live": "polite" });
  const host = h("section", { className: "card", "aria-labelledby": "sc-title" });
  root.append(host);

  function paint() {
    const s = getState();
    host.replaceChildren(
      h("h2", { id: "sc-title" }, "Emergency Script Studio"),
      h("p", { className: "lead" }, "Personalized words for high cognitive-load moments."),
      pressedGroup(
        SCENARIOS,
        s.scenario,
        (v) => {
          setState({ scenario: v });
          paint();
        },
        { label: "Scenarios" },
      ),
      h(
        "div",
        { className: "toolbar" },
        h(
          "button",
          {
            type: "button",
            className: "btn",
            onClick: async () => {
              if (!requireProfile()) return;
              try {
                const data = await api("/api/scripts", {
                  method: "POST",
                  body: JSON.stringify({
                    profile_id: getState().profile.id,
                    scenario: getState().scenario,
                  }),
                });
                setState({ lastScript: data.script, lastPractice: data.practice_prompt });
                result.classList.remove("hidden");
                result.replaceChildren(
                  sourceBadge(data.source),
                  h("p", {}, h("strong", {}, "Say this:")),
                  h("p", {}, data.script),
                  h("p", {}, h("strong", {}, "Practice: "), data.practice_prompt),
                  helplineList(data.helplines),
                );
                announce("Script ready.");
                speak(data.script);
              } catch (err) {
                announce(err.message);
              }
            },
          },
          "Generate script",
        ),
        h(
          "button",
          {
            type: "button",
            className: "btn secondary",
            onClick: () => {
              const st = getState();
              speak(`${st.lastPractice}. ${st.lastScript}`);
              announce("Practice mode speaking.");
            },
          },
          "Practice out loud",
        ),
        h(
          "button",
          {
            type: "button",
            className: "btn ghost",
            onClick: async () => {
              if (!getState().lastScript || !requireProfile()) return;
              await api("/api/plans", {
                method: "POST",
                body: JSON.stringify({
                  profile_id: getState().profile.id,
                  entry_type: "script",
                  content: getState().lastScript,
                }),
              });
              announce("Script saved.");
            },
          },
          "Save plan",
        ),
      ),
      result,
    );
  }

  paint();
}
