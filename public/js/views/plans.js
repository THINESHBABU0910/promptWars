import { h } from "../dom.js";
import { api } from "../api.js";
import { getState } from "../store.js";
import { announce, speak } from "../voice.js";
import { requireProfile } from "./shared.js";

export async function renderPlans(_state, root) {
  const list = h("div", {});
  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "pl-title" },
      h("h2", { id: "pl-title" }, "Saved plans"),
      h("p", { className: "lead" }, "Starred interventions and scripts you can rehearse anytime."),
      list,
    ),
  );

  if (!requireProfile()) {
    list.append(h("p", { className: "empty" }, "Create a profile to save plans."));
    return;
  }

  try {
    const rows = await api(`/api/plans/${getState().profile.id}`);
    if (!rows.length) {
      list.append(h("p", { className: "empty" }, "No saved plans yet. Save from SOS or Scripts."));
      return;
    }
    list.append(
      h(
        "ul",
        { className: "timeline" },
        ...rows.map((row) =>
          h(
            "li",
            {},
            h("div", { className: "badge" }, row.entry_type),
            h("p", {}, row.content),
            h(
              "button",
              {
                type: "button",
                className: "btn secondary",
                onClick: () => {
                  speak(row.content);
                  announce("Speaking saved plan.");
                },
              },
              "Speak",
            ),
          ),
        ),
      ),
    );
  } catch (err) {
    list.append(h("p", { className: "empty" }, err.message));
  }
}
