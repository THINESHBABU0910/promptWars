import { h } from "../dom.js";
import { api, apiWithBackoff } from "../api.js";
import { go } from "../router.js";
import { getState, saveProfile, setViewRole } from "../store.js";
import { announce, speak, toast, toggleMic } from "../voice.js";
import { urgeBarChart, riskBadge } from "../charts.js";
import { errorPanel, riskFromSummary } from "./shared.js";
import { enableGuardian, disableGuardian, isGuardianRunning } from "../guardian.js";
import { resolveIntent } from "../intent.js";

async function handleVoiceFromOrb(text) {
  const result = await resolveIntent(text);
  if (result.intent === "open_sos" || result.route === "sos") {
    go("sos");
    setTimeout(() => document.getElementById("run-sos")?.click(), 250);
  } else if (result.route && result.route !== "none") {
    go(result.route);
  }
  if (result.spoken_confirmation) await speak(result.spoken_confirmation);
}

export async function renderDashboard(state, root) {
  if (state.viewRole === "caregiver") {
    await renderCaregiverDashboard(state, root);
    return;
  }
  await renderRecoveryDashboard(state, root);
}

async function renderRecoveryDashboard(state, root) {
  const profile = state.profile;
  const g = state.guardianLast;

  root.append(
    h(
      "section",
      { className: "card hero-card", "aria-labelledby": "dash-title" },
      h("h2", { id: "dash-title" }, "Recovery dashboard"),
      h(
        "p",
        { className: "lead" },
        profile
          ? `Personalized for ${profile.substance} · support: ${profile.support_person}`
          : "Load a demo profile or complete onboarding to unlock personalization.",
      ),
      h(
        "button",
        {
          type: "button",
          className: "voice-orb",
          id: "voice-orb",
          "aria-label": "Tap to speak",
          onClick: () => toggleMic(handleVoiceFromOrb),
        },
        h("span", { className: "voice-orb-label" }, "Tap, or say “help me”"),
      ),
      h(
        "div",
        { className: "toolbar" },
        h("button", { type: "button", className: "btn secondary", id: "seed-demo" }, "Load demo profile"),
        h("button", { type: "button", className: "btn", onClick: () => go("onboarding") }, "Start onboarding"),
        h("button", { type: "button", className: "sos-btn", onClick: () => go("sos") }, "Open SOS"),
      ),
    ),
  );

  const kpiHost = h("div", { className: "kpi-row", id: "kpi-row" });
  const guardianCard = h(
    "section",
    { className: "card", "aria-labelledby": "g-title" },
    h("h3", { id: "g-title" }, "Guardian Mode"),
    h(
      "p",
      { className: "lead" },
      "Proactive prevention. Speaks first when time, place, and ambient risk rise.",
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
            go("dashboard");
          },
        },
        state.guardianOn || isGuardianRunning() ? "Guardian ON — tap to stop" : "Turn Guardian on",
      ),
      h("button", { type: "button", className: "btn ghost", onClick: () => go("guardian") }, "Details"),
    ),
    g
      ? h(
          "p",
          {},
          `Last check · score ${(g.score ?? 0).toFixed(2)} · temporal ${(g.temporal ?? 0).toFixed(2)} · spatial ${(g.spatial ?? 0).toFixed(2)}`,
        )
      : h("p", { className: "muted" }, "No checks yet."),
  );

  const chartHost = h("div", { className: "card", id: "chart-host" }, h("h3", {}, "Urge timing (7 days)"));
  const nextRisk = h("div", { className: "card", id: "next-risk" }, h("h3", {}, "Next risk window"));
  const caregiverStatus = h("div", { className: "card", id: "cg-status" }, h("h3", {}, "Caregiver link"));
  const actions = h(
    "div",
    { className: "tile-grid" },
    ...[
      ["sos", "SOS", "Grounding now"],
      ["scripts", "Scripts", "Say this aloud"],
      ["learn", "Learn", "Cited answers"],
      ["scan", "Scan", "Photo safety"],
      ["safeplaces", "Safe places", "Hospitals nearby"],
      ["guardian", "Guardian", "Speaks first"],
      ["journey", "Journey", "Trends"],
      ["plans", "Saved plans", "Starred help"],
    ].map(([route, title, sub]) =>
      h(
        "button",
        { type: "button", className: "tile", onClick: () => go(route) },
        title,
        h("small", {}, sub),
      ),
    ),
  );
  root.append(
    kpiHost,
    guardianCard,
    nextRisk,
    caregiverStatus,
    chartHost,
    h("section", { className: "card" }, h("h3", {}, "Quick actions"), actions),
  );

  document.getElementById("seed-demo")?.addEventListener("click", async () => {
    try {
      const p = await api("/api/profile/demo/seed", { method: "POST", body: "{}" });
      saveProfile(p);
      setViewRole("recovery");
      announce("Demo profile loaded with linked caregiver.");
      toast("Demo ready — use View as to flip roles");
      go("dashboard");
    } catch (err) {
      announce(err.message);
    }
  });

  if (!profile) {
    kpiHost.append(
      h("div", { className: "stat-card" }, h("div", { className: "label" }, "Days sober"), h("div", { className: "value" }, "—")),
      h("div", { className: "stat-card" }, h("div", { className: "label" }, "Urges (7d)"), h("div", { className: "value" }, "—")),
      h("div", { className: "stat-card" }, h("div", { className: "label" }, "Avg intensity"), h("div", { className: "value" }, "—")),
      h("div", { className: "stat-card" }, h("div", { className: "label" }, "Risk"), h("div", { className: "value" }, "—")),
    );
    chartHost.append(h("p", { className: "empty" }, "Charts appear after onboarding or demo load."));
    nextRisk.append(h("p", { className: "empty" }, "Risk windows appear after urge history."));
    caregiverStatus.append(h("p", { className: "empty" }, "Generate a pair code under Link."));
    return;
  }

  try {
    const data = await api(`/api/journey/${profile.id}`);
    const s = data.urge_summary || {};
    const risk = riskFromSummary(s);
    kpiHost.append(
      h("div", { className: "stat-card streak" }, h("div", { className: "label" }, "Days sober"), h("div", { className: "value" }, String(data.days_sober))),
      h("div", { className: "stat-card" }, h("div", { className: "label" }, "Urges (7d)"), h("div", { className: "value" }, String(s.count || 0))),
      h("div", { className: "stat-card" }, h("div", { className: "label" }, "Avg intensity"), h("div", { className: "value" }, String(s.average_intensity || 0))),
      h("div", { className: "stat-card" }, h("div", { className: "label" }, "Risk"), h("div", { className: "value" }, riskBadge(risk))),
    );
    chartHost.append(urgeBarChart(s.by_hour || {}));
    chartHost.append(h("p", { className: "lead" }, data.reflection));

    const byHour = s.by_hour || {};
    let peakHour = null;
    let peakCount = 0;
    for (const [hr, count] of Object.entries(byHour)) {
      if (Number(count) > peakCount) {
        peakCount = Number(count);
        peakHour = Number(hr);
      }
    }
    nextRisk.append(
      h(
        "p",
        {},
        peakHour != null
          ? `Your urges usually peak around ${peakHour}:00. Guardian watches this window.`
          : "Not enough history yet — keep logging SOS events.",
      ),
    );
  } catch (err) {
    chartHost.append(errorPanel(err, () => go("dashboard")));
  }

  try {
    const link = await api(`/api/link/status/${profile.id}`);
    if (link && link.status === "active") {
      caregiverStatus.append(
        h("p", {}, `${profile.support_person} — connected`),
        h(
          "button",
          {
            type: "button",
            className: "btn secondary",
            onClick: async () => {
              await api("/api/sos", {
                method: "POST",
                body: JSON.stringify({
                  profile_id: profile.id,
                  intensity: 3,
                  note: "Letting caregiver know I'm struggling",
                }),
              });
              announce("Caregiver notified.");
              toast("Alert sent");
            },
          },
          "Let them know I'm struggling",
        ),
      );
    } else if (link) {
      caregiverStatus.append(
        h("p", {}, `Pair code: ${link.code} — waiting for caregiver to claim`),
        h("button", { type: "button", className: "btn ghost", onClick: () => go("link") }, "Manage link"),
      );
    } else {
      caregiverStatus.append(
        h("p", { className: "empty" }, "No caregiver linked yet."),
        h("button", { type: "button", className: "btn", onClick: () => go("link") }, "Create pair code"),
      );
    }
  } catch {
    caregiverStatus.append(h("p", { className: "empty" }, "Link status unavailable."));
  }
}

async function renderCaregiverDashboard(state, root) {
  const profile = state.profile;
  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "cg-dash-title" },
      h("h2", { id: "cg-dash-title" }, "Caregiver dashboard"),
      h(
        "p",
        { className: "lead" },
        "How are they doing, and what do you say? Alerts first — private urge notes are never shown.",
      ),
      h(
        "div",
        { className: "toolbar" },
        h("button", { type: "button", className: "btn secondary", id: "seed-demo-cg" }, "Load demo profile"),
        h("button", { type: "button", className: "btn", onClick: () => go("alerts") }, "Open alerts"),
        h("button", { type: "button", className: "btn ghost", onClick: () => go("link") }, "Pairing"),
      ),
    ),
  );

  const alertHost = h("section", { className: "card" }, h("h3", {}, "Live alert feed"));
  const digestHost = h("section", { className: "card" }, h("h3", {}, "AI risk digest"));
  const chartHost = h("section", { className: "card" }, h("h3", {}, "Urge trends (aggregates only)"));
  const actions = h(
    "div",
    { className: "tile-grid" },
    ...[
      ["alerts", "Alerts", "SOS + Guardian"],
      ["caregiver", "Language", "Say / never say"],
      ["scripts", "Respond scripts", "What you can say"],
      ["safeplaces", "Safe places", "If location shared"],
      ["learn", "Learn", "Cited answers"],
      ["link", "Link", "Pairing codes"],
    ].map(([route, title, sub]) =>
      h(
        "button",
        { type: "button", className: "tile", onClick: () => go(route) },
        title,
        h("small", {}, sub),
      ),
    ),
  );
  root.append(alertHost, digestHost, chartHost, h("section", { className: "card" }, h("h3", {}, "Tools"), actions));

  document.getElementById("seed-demo-cg")?.addEventListener("click", async () => {
    try {
      const p = await api("/api/profile/demo/seed", { method: "POST", body: "{}" });
      // For caregiver view, claim/use the linked caregiver via status on recovery — keep recovery id in store for digest
      saveProfile(p);
      setViewRole("caregiver");
      // Find caregiver via link
      const link = await api(`/api/link/status/${p.id}`);
      if (link?.caregiver_profile_id) {
        const cg = await api(`/api/profile/${link.caregiver_profile_id}`);
        saveProfile(cg);
      }
      toast("Caregiver demo loaded");
      go("dashboard");
    } catch (err) {
      announce(err.message);
    }
  });

  if (!profile) {
    alertHost.append(h("p", { className: "empty" }, "Load demo or claim a pair code."));
    digestHost.append(h("p", { className: "empty" }, "The digest appears once you are paired."));
    chartHost.append(h("p", { className: "empty" }, "Trends appear once there is urge history."));
    return;
  }

  try {
    const alerts = await apiWithBackoff(`/api/link/alerts/${profile.id}`);
    if (!alerts.length) {
      alertHost.append(
        h(
          "p",
          { className: "empty" },
          "No alerts yet — this fills up when an SOS or Guardian warning fires.",
        ),
      );
    } else {
      alertHost.append(
        h(
          "ul",
          { className: "alert-list" },
          ...alerts.slice(0, 8).map((a) =>
            h(
              "li",
              { className: `alert-item alert-${a.kind}` },
              h("strong", {}, a.title),
              h("span", { className: "muted" }, ` · ${a.created_at}`),
              h("p", {}, a.body),
              a.lat_coarse != null
                ? h("p", { className: "muted" }, `Coarse location: ${a.lat_coarse}, ${a.lng_coarse}`)
                : null,
            ),
          ),
        ),
      );
    }
  } catch (err) {
    alertHost.append(errorPanel(err, () => go("dashboard")));
  }

  // Digest uses linked recovery profile when caregiver is viewing
  let recoveryId = profile.id;
  try {
    const link = await api(`/api/link/status/${profile.id}`);
    if (link?.recovery_profile_id && profile.mode === "caregiver") {
      recoveryId = link.recovery_profile_id;
    } else if (link?.caregiver_profile_id && profile.mode !== "caregiver") {
      // viewing caregiver role with recovery profile still loaded
      recoveryId = profile.id;
    }
    const data = await api("/api/caregiver/digest", {
      method: "POST",
      body: JSON.stringify({ profile_id: recoveryId }),
    });
    digestHost.append(
      riskBadge(data.risk_level),
      h("div", { className: "output" }, data.digest),
      h("p", { className: "muted" }, "Private urge notes are never shown here."),
    );
    const s = data.summary || {};
    chartHost.append(urgeBarChart(s.by_hour || {}));
  } catch (err) {
    digestHost.append(errorPanel(err, () => go("dashboard")));
  }
}
