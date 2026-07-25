import { h } from "../dom.js";
import { go } from "../router.js";
import { speak } from "../voice.js";

const RECOVERY_FLOW = [
  [
    "onboarding",
    "Set up profile",
    "Substance, days sober, and who your support person is. Answerable entirely by voice. Everything after this is personalised from it.",
  ],
  [
    "sos",
    "SOS — calm me now",
    "The moment an urge hits. Logs the urge, runs a 60-second breathing timer, and speaks a grounding intervention written for your substance and intensity. At intensity 4+ your caregiver is alerted automatically.",
  ],
  [
    "scripts",
    "Scripts — what to say",
    "Refusal and exit lines for a specific situation (a party, a dealer, a family dinner), plus a rehearsal prompt so you can practise saying it out loud before you need it.",
  ],
  [
    "learn",
    "Learn — ask anything",
    "Ask any question in your own words. Answers are retrieved from a curated clinical corpus and every claim carries a citation. If the corpus has no answer, it says so instead of inventing one.",
  ],
  [
    "scan",
    "Scan a photo",
    "Point the camera at an unlabelled pill, a bottle, or a situation. Returns a risk level and concrete next steps — never a diagnosis or a dosage.",
  ],
  [
    "safeplaces",
    "Safe places nearby",
    "Live location finds real hospitals, de-addiction centres, counsellors, support groups, pharmacies and doctors from Google Maps, with a working phone number and directions for each.",
  ],
  [
    "guardian",
    "Guardian — prevention",
    "Opt-in. Works before an urge instead of after. Explained in full below.",
  ],
  [
    "journey",
    "Journey — progress",
    "Days sober, urge counts, and the hours of day your urges cluster in. This history is what Guardian uses to predict your risk windows.",
  ],
  ["plans", "Saved plans", "Star any intervention or script so it is one tap away next time."],
  [
    "link",
    "Link a caregiver",
    "Generates a 6-character code. Your caregiver enters it on their device and the two accounts are paired.",
  ],
];

const CAREGIVER_FLOW = [
  [
    "dashboard",
    "Caregiver dashboard",
    "Live alert feed, an AI risk digest, and urge trends. Aggregates only — the private notes written during an urge are never shown to you.",
  ],
  [
    "alerts",
    "Alerts",
    "Every SOS above intensity 4 and every Guardian warning lands here, with coarse location if it was shared.",
  ],
  [
    "caregiver",
    "Language coaching",
    "What to say and what never to say, plus an overdose response checklist.",
  ],
  [
    "safeplaces",
    "Find treatment options",
    "Search any facility by name with autocomplete, or browse a category in any area, so you can suggest concrete options.",
  ],
  ["link", "Pairing", "Claim the code your person generated."],
];

function flowList(items) {
  return h(
    "ol",
    { className: "flow-list" },
    ...items.map(([route, title, body]) =>
      h(
        "li",
        { className: "flow-item" },
        h(
          "button",
          { type: "button", className: "link-button", onClick: () => go(route) },
          h("strong", {}, title),
        ),
        h("p", {}, body),
      ),
    ),
  );
}

export function renderHowItWorks(_state, root) {
  const summary =
    "SteadyOn has two sides. The person in recovery uses voice only. The caregiver uses touch. " +
    "They are paired by a code, and alerts flow from one to the other.";

  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "hiw-title" },
      h("h2", { id: "hiw-title" }, "How SteadyOn works"),
      h("p", { className: "lead" }, summary),
      h(
        "button",
        { type: "button", className: "btn ghost", onClick: () => speak(summary) },
        "Read aloud",
      ),
    ),

    h(
      "section",
      { className: "card", "aria-labelledby": "hiw-flow" },
      h("h3", { id: "hiw-flow" }, "The core loop"),
      h(
        "p",
        {},
        "Set up once → an urge hits → SOS grounds you and logs it → the log builds your risk pattern → Guardian uses that pattern to speak up before the next one → your caregiver sees what happened and knows what to say.",
      ),
    ),

    h(
      "section",
      { className: "card", "aria-labelledby": "hiw-recovery" },
      h("h3", { id: "hiw-recovery" }, "If you are in recovery"),
      h(
        "p",
        { className: "muted" },
        "Every screen below is reachable by voice. Tap any title to open it.",
      ),
      flowList(RECOVERY_FLOW),
    ),

    h(
      "section",
      { className: "card", "aria-labelledby": "hiw-caregiver" },
      h("h3", { id: "hiw-caregiver" }, "If you are a caregiver"),
      flowList(CAREGIVER_FLOW),
    ),

    h(
      "section",
      { className: "card", "aria-labelledby": "hiw-guardian" },
      h("h3", { id: "hiw-guardian" }, "What Guardian Mode actually does"),
      h(
        "p",
        {},
        "Relapse rarely starts at the moment of craving — it starts when time of day, location, and social setting line up. Guardian watches those three signals and speaks before the urge peaks.",
      ),
      h(
        "ol",
        { className: "checklist" },
        h(
          "li",
          {},
          h("strong", {}, "Time. "),
          "Your own urge history says which hours are risky for you.",
        ),
        h(
          "li",
          {},
          h("strong", {}, "Place. "),
          "Google Maps checks whether you are near a bar or liquor store.",
        ),
        h(
          "li",
          {},
          h("strong", {}, "Sound. "),
          "Only if time and place are already elevated does it record five seconds of ambient audio, classify the setting into one word, and discard the audio.",
        ),
        h(
          "li",
          {},
          h("strong", {}, "Decision. "),
          "The three scores are combined by fixed arithmetic, not by a model, so the risk number cannot be hallucinated. AI only phrases the sentence you hear.",
        ),
      ),
      h(
        "p",
        { className: "muted" },
        "Off by default. One tap turns it off. No audio is ever stored, and saved events keep location rounded to about 110 metres.",
      ),
      h("button", { type: "button", className: "btn", onClick: () => go("guardian") }, "Open Guardian"),
    ),

    h(
      "section",
      { className: "card", "aria-labelledby": "hiw-reliability" },
      h("h3", { id: "hiw-reliability" }, "What happens when something fails"),
      h(
        "ul",
        { className: "checklist" },
        h("li", {}, "If a model key is rate-limited, the next model in the chain answers."),
        h("li", {}, "If every model is down, a curated offline bank answers instead."),
        h("li", {}, "If Maps is unavailable, verified helplines are shown."),
        h("li", {}, "If the microphone is blocked, every voice action still has a large button."),
        h("li", {}, "Answers are cached, so repeating an action costs no quota."),
      ),
    ),
  );
}
