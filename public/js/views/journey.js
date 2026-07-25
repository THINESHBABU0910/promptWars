import { h } from "../dom.js";
import { api } from "../api.js";
import { getState } from "../store.js";
import { announce, speak } from "../voice.js";
import { urgeBarChart, sourceBadge } from "../charts.js";
import { requireProfile } from "./shared.js";

export function renderJourney(_state, root) {
  const box = h("div", { className: "hidden" });
  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "jy-title" },
      h("h2", { id: "jy-title" }, "Journey insights"),
      h("p", { className: "lead" }, "Sobriety streak, urge patterns, timeline, and weekly reflection."),
      h(
        "button",
        {
          type: "button",
          className: "btn",
          onClick: async () => {
            if (!requireProfile()) return;
            try {
              const data = await api(`/api/journey/${getState().profile.id}`);
              const s = data.urge_summary || {};
              box.classList.remove("hidden");
              box.replaceChildren(
                sourceBadge(data.source),
                h("p", {}, h("strong", {}, String(data.days_sober)), " days sober focus"),
                h(
                  "p",
                  {},
                  `Urges (7d): ${s.count || 0} · avg ${s.average_intensity || 0} · max ${s.max_intensity || 0}`,
                ),
                h("h3", {}, "Hour-of-day heatmap"),
                urgeBarChart(s.by_hour || {}),
                h("div", { className: "output" }, data.reflection),
                h("h3", {}, "Recent urges"),
                h(
                  "ul",
                  { className: "timeline" },
                  ...(data.urges || []).map((u) =>
                    h(
                      "li",
                      {},
                      h("strong", {}, `Intensity ${u.intensity}`),
                      ` · ${u.created_at}`,
                      u.note ? ` — ${u.note}` : "",
                    ),
                  ),
                ),
              );
              announce("Journey updated.");
              speak(data.reflection);
            } catch (err) {
              announce(err.message);
            }
          },
        },
        "Refresh journey",
      ),
      box,
    ),
  );
}
