/** Runtime config from the server so the client hardcodes nothing. */

import { api } from "./api.js";

// Used only if /api/config is unreachable (offline first paint).
const NEUTRAL = {
  app: "SteadyOn",
  version: "0",
  maps_enabled: false,
  default_lat: 0,
  default_lng: 0,
  default_region: "IN",
  default_language: "en",
  places_radius_m: 3000,
  place_kinds: [],
  guardian_poll_seconds: 180,
  guardian_ambient_seconds: 5,
  ai_rate_limit_per_minute: 40,
  read_rate_limit_per_minute: 600,
};

let cached = null;
let inflight = null;

export async function loadConfig() {
  if (cached) return cached;
  if (inflight) return inflight;
  inflight = api("/api/config")
    .then((data) => {
      cached = { ...NEUTRAL, ...data };
      return cached;
    })
    .catch(() => {
      cached = { ...NEUTRAL };
      return cached;
    })
    .finally(() => {
      inflight = null;
    });
  return inflight;
}

export function config() {
  return cached || NEUTRAL;
}
