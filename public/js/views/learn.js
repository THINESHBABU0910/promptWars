import { h } from "../dom.js";
import { api } from "../api.js";
import { getState, setState } from "../store.js";
import { announce, speak, toggleMic } from "../voice.js";
import { sourceBadge, helplineList } from "../charts.js";
import { errorPanel } from "./shared.js";

const STARTERS = [
  "How do I ride out a craving?",
  "What are opioid overdose signs?",
  "What should caregivers say?",
  "India mental health helplines",
];

export async function renderLearn(_state, root) {
  const result = h("div", { className: "output hidden", "aria-live": "polite" });
  const library = h("div", { className: "tile-grid", id: "learn-lib" });
  let inFlight = false;

  function setAskBusy(busy) {
    const btn = document.getElementById("ask-learn");
    if (!btn) return;
    btn.disabled = busy;
    btn.setAttribute("aria-busy", String(busy));
    btn.textContent = busy ? "Asking…" : "Ask";
    // Library and starter tiles are the other entry points into ask().
    root
      .querySelectorAll(".tile")
      .forEach((tile) => {
        tile.disabled = busy;
      });
  }

  // Free text is the primary path — the starters are only a warm start.
  const questionInput = h("input", {
    type: "text",
    id: "learn-question",
    className: "text-input",
    placeholder: "Ask anything, e.g. why do cravings come back?",
    "aria-label": "Your question",
    autocomplete: "off",
    onKeydown: (event) => {
      if (event.key === "Enter") ask(questionInput.value);
    },
  });

  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "ln-title" },
      h("h2", { id: "ln-title" }, "Learn Hub"),
      h(
        "p",
        { className: "lead" },
        "Ask any question in your own words. Answers come only from a curated clinical corpus and every claim is cited — if it isn't in the sources, it says so instead of guessing.",
      ),
      h(
        "div",
        { className: "toolbar" },
        questionInput,
        h(
          "button",
          { type: "button", className: "btn", id: "ask-learn", onClick: () => ask(questionInput.value) },
          "Ask",
        ),
        h(
          "button",
          {
            type: "button",
            className: "btn secondary",
            onClick: () => toggleMic((text) => { questionInput.value = text; ask(text); }),
          },
          "Ask by voice",
        ),
      ),
      h("h3", {}, "Or start here"),
      h(
        "div",
        { className: "tile-grid" },
        ...STARTERS.map((q) =>
          h(
            "button",
            {
              type: "button",
              className: "tile",
              onClick: () => {
                questionInput.value = q;
                ask(q);
              },
            },
            q,
          ),
        ),
      ),
      result,
    ),
    h(
      "section",
      { className: "card" },
      h("h3", {}, "Browse the full library"),
      h("p", { className: "muted" }, "Every source the answers can draw from."),
      library,
    ),
  );

  // A question captured by voice elsewhere lands here ready to send.
  const pending = getState().lastTranscript;
  if (pending && /\b(what|how|why|when|should|can)\b/i.test(pending)) {
    questionInput.value = pending;
  }

  async function ask(rawQuestion) {
    const q = (rawQuestion || "").trim();
    if (!q) {
      announce("Type or say a question first.");
      return;
    }
    // Each ask costs a retrieval embedding plus a generation, so an impatient
    // second click must never become a second round trip.
    if (inFlight) {
      announce("Still working on that one.");
      return;
    }
    inFlight = true;
    setAskBusy(true);

    setState({ lastTranscript: q });
    result.classList.remove("hidden");
    result.replaceChildren(h("p", { className: "muted" }, "Searching the library…"));
    try {
      const data = await api("/api/learn", {
        method: "POST",
        body: JSON.stringify({
          profile_id: getState().profile?.id || null,
          question: q,
        }),
      });
      result.classList.remove("hidden");
      const cites = (data.citations || []).map((c) =>
        h("li", {}, h("strong", {}, c.title), ` — ${c.source}`),
      );
      result.replaceChildren(
        sourceBadge(data.source),
        h("p", {}, data.answer),
        cites.length ? h("h3", {}, "Citations") : null,
        cites.length ? h("ul", {}, ...cites) : null,
        helplineList(data.helplines),
      );
      announce("Learn answer ready.");
      speak(data.answer);
    } catch (err) {
      result.replaceChildren(errorPanel(err, () => ask(q)));
      announce("Could not load that answer.");
    } finally {
      inFlight = false;
      setAskBusy(false);
    }
  }

  try {
    const lib = await api("/api/learn/topics");
    library.replaceChildren(
      ...(lib.passages || []).map((p) =>
        h(
          "button",
          {
            type: "button",
            className: "tile",
            onClick: () => ask(p.title),
          },
          p.title,
          h("small", {}, p.topic),
        ),
      ),
    );
  } catch {
    library.append(h("p", { className: "empty" }, "Library unavailable."));
  }
}
