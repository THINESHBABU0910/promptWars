/** Emergency footer: curated helplines from the server, plus the real
 *  nearest hospital once the browser shares a location. Nothing hardcoded. */

import { h } from "./dom.js";
import { apiCached } from "./api.js";
import { config } from "./config.js";
import { getState, setState } from "./store.js";

const NEAREST_TTL_MS = 10 * 60 * 1000;

function telHref(number) {
  return `tel:${String(number).replace(/[^\d+]/g, "")}`;
}

export function renderFooter() {
  const host = document.getElementById("app-footer");
  if (!host) return;
  const helplines = config().helplines || [];

  const parts = helplines.map((line) =>
    h(
      "span",
      { className: "foot-item" },
      `${line.name}: `,
      h("a", { href: telHref(line.number) }, line.number),
    ),
  );

  host.replaceChildren(
    h("span", { className: "muted" }, "Emergency: "),
    ...(parts.length ? parts : [h("span", { className: "muted" }, "helplines unavailable")]),
    h("span", { className: "foot-item", id: "foot-nearest" }),
  );
}

/** Adds "Nearest hospital · 185 m · Call 044 6166 6666" when location is known. */
export async function refreshNearestHospital(lat, lng) {
  const slot = document.getElementById("foot-nearest");
  if (!slot || !config().maps_enabled) return;

  const la = lat ?? getState().lastLat;
  const ln = lng ?? getState().lastLng;
  if (la == null || ln == null) return;

  try {
    const data = await apiCached(
      `/api/places/nearby?lat=${la}&lng=${ln}&kind=hospital`,
      NEAREST_TTL_MS,
    );
    // Prefer the closest hospital that actually publishes a phone number.
    const best = (data.places || []).find((p) => p.phone) || (data.places || [])[0];
    if (!best) return;
    setState({ nearestHospital: best });

    slot.replaceChildren(
      h("strong", {}, "Nearest hospital: "),
      best.name,
      best.distance_m != null
        ? ` · ${best.distance_m >= 1000 ? `${(best.distance_m / 1000).toFixed(1)} km` : `${best.distance_m} m`}`
        : "",
      best.phone ? " · " : "",
      best.phone ? h("a", { href: telHref(best.phone) }, `Call ${best.phone}`) : null,
    );
  } catch {
    /* footer is supplementary — never block the app on it */
  }
}

/** One-shot coarse location purely to populate the footer. */
export function primeNearestHospital() {
  if (!navigator.geolocation || !config().maps_enabled) return;
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      const { latitude, longitude } = pos.coords;
      setState({ lastLat: latitude, lastLng: longitude });
      refreshNearestHospital(latitude, longitude);
    },
    () => {
      const cfg = config();
      refreshNearestHospital(cfg.default_lat, cfg.default_lng);
    },
    { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 },
  );
}
