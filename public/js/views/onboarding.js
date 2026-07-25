import { h } from "../dom.js";
import { api } from "../api.js";
import { getState, setState, saveProfile } from "../store.js";
import { go } from "../router.js";
import { announce, speak } from "../voice.js";
import { pressedGroup } from "./shared.js";

const SUBSTANCES = ["alcohol", "opioids", "stimulants", "cannabis", "tobacco", "multiple", "other"];
const DAYS = [0, 1, 3, 7, 14, 30, 90, 365];
const PEOPLE = ["My sponsor", "Partner", "Sibling", "Friend", "Counselor"];

export function renderOnboarding(state, root) {
  const card = h("section", { className: "card", "aria-labelledby": "ob-title" });
  root.append(card);
  if (!getState().onboardRole) setState({ onboardRole: state.viewRole === "caregiver" ? "caregiver" : "self" });

  function paint() {
    const s = getState();
    card.replaceChildren(
      h("h2", { id: "ob-title" }, "Voice onboarding"),
      h("p", { className: "lead" }, "Zero typing. Tap large tiles or speak — substance, days, support person."),
      h("h3", {}, "0. I am…"),
      pressedGroup(
        [
          ["self", "Person in recovery"],
          ["caregiver", "Caregiver / family"],
        ],
        s.onboardRole || "self",
        (v) => {
          setState({ onboardRole: v });
          paint();
        },
        { label: "Role", chip: true, className: "chip-row" },
      ),
      h("h3", {}, "1. Substance focus"),
      pressedGroup(
        SUBSTANCES.map((x) => [x, x]),
        s.substance,
        (v) => {
          setState({ substance: v });
          paint();
        },
        { label: "Substance" },
      ),
      h("h3", {}, "2. Days sober"),
      pressedGroup(
        DAYS.map((d) => [d, String(d)]),
        s.daysSober,
        (v) => {
          setState({ daysSober: v });
          paint();
        },
        { label: "Days sober", chip: true, className: "chip-row" },
      ),
      h("h3", {}, "3. Support person"),
      pressedGroup(
        PEOPLE.map((p) => [p, p]),
        s.supportPerson,
        (v) => {
          setState({ supportPerson: v });
          paint();
        },
        { label: "Support person", chip: true, className: "chip-row" },
      ),
      h(
        "p",
        {},
        `Selected: ${s.substance} · ${s.daysSober} days · ${s.supportPerson}`,
      ),
      h(
        "button",
        {
          type: "button",
          className: "btn",
          onClick: async () => {
            try {
              const profile = await api("/api/profile", {
                method: "POST",
                body: JSON.stringify({
                  substance: getState().substance,
                  days_sober: getState().daysSober,
                  support_person: getState().supportPerson,
                  mode: getState().onboardRole || "self",
                }),
              });
              saveProfile(profile);
              announce("Profile saved. SOS is personalized.");
              speak("Profile saved. You can use SOS anytime.");
              go(profile.mode === "caregiver" ? "dashboard" : "sos");
            } catch (err) {
              announce(err.message);
            }
          },
        },
        "Save profile",
      ),
    );
  }

  paint();
}

export function handleOnboardingVoice(text) {
  const t = text.toLowerCase();
  for (const s of SUBSTANCES) {
    if (t.includes(s)) {
      setState({ substance: s });
      announce(`Substance set to ${s}`);
      go("onboarding");
      return true;
    }
  }
  const days = t.match(/(\d+)\s*day/);
  if (days) {
    setState({ daysSober: Number(days[1]) });
    announce(`Days sober set to ${days[1]}`);
    go("onboarding");
    return true;
  }
  return false;
}
