import { h } from "../dom.js";
import { api } from "../api.js";
import { getState } from "../store.js";
import { go } from "../router.js";
import { errorPanel, requireProfile } from "./shared.js";

export async function renderAlerts(_state, root) {
  if (!requireProfile()) return;
  const host = h("div", { id: "alerts-host" });
  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "al-title" },
      h("h2", { id: "al-title" }, "Alert feed"),
      h("p", { className: "lead" }, "SOS and Guardian warnings for the linked person. Private notes are never included."),
      h("button", { type: "button", className: "btn ghost", onClick: () => go("dashboard") }, "Back to dashboard"),
      host,
    ),
  );
  try {
    const alerts = await api(`/api/link/alerts/${getState().profile.id}`);
    if (!alerts.length) {
      host.append(h("p", { className: "empty" }, "No alerts yet."));
      return;
    }
    host.append(
      h(
        "ul",
        { className: "alert-list" },
        ...alerts.map((a) =>
          h(
            "li",
            { className: `alert-item alert-${a.kind}` },
            h("strong", {}, a.title),
            h("span", { className: "muted" }, ` · ${a.kind} · ${a.created_at}`),
            h("p", {}, a.body),
            a.intensity != null ? h("p", { className: "muted" }, `Intensity ${a.intensity}`) : null,
            a.lat_coarse != null
              ? h("p", { className: "muted" }, `Shared coarse location: ${a.lat_coarse}, ${a.lng_coarse}`)
              : null,
          ),
        ),
      ),
    );
  } catch (err) {
    host.append(errorPanel(err, () => go("alerts")));
  }
}
