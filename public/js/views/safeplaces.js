import { h } from "../dom.js";
import { api, apiCached } from "../api.js";
import { config, loadConfig } from "../config.js";
import { createPlaceSearch } from "../autocomplete.js";
import { getState, setState } from "../store.js";
import { announce, speak } from "../voice.js";
import { errorPanel } from "./shared.js";

const KIND_LABELS = {
  hospital: "Hospitals",
  rehab: "De-addiction & rehab",
  counselling: "Counselling",
  support: "Support groups",
  pharmacy: "Pharmacies",
  doctor: "Doctors",
};

const PLACES_TTL_MS = 10 * 60 * 1000;

let watchId = null;
let currentKind = "hospital";

export async function renderSafeplaces(state, root) {
  const cfg = await loadConfig();
  const kinds = cfg.place_kinds.length ? cfg.place_kinds : ["hospital"];
  currentKind = kinds.includes(currentKind) ? currentKind : kinds[0];

  const list = h("div", { id: "places-list" });
  const mapHost = h("div", { id: "map-host", className: "map-host" });
  const status = h("p", { className: "lead", id: "geo-status", role: "status", "aria-live": "polite" });
  status.textContent = "Locating…";

  const search = createPlaceSearch({
    label: "Search any clinic, hospital or centre",
    placeholder: "e.g. Apollo Hospital",
    getOrigin: () => ({ lat: getState().lastLat, lng: getState().lastLng }),
    onSelect: (item) => showPlaceDetails(item, list, mapHost, status),
  });

  const chipRow = h(
    "div",
    { className: "chip-row", role: "group", "aria-label": "Place category" },
    ...kinds.map((kind) =>
      h(
        "button",
        {
          type: "button",
          className: "chip",
          id: `kind-${kind}`,
          "aria-pressed": String(kind === currentKind),
          onClick: () => {
            currentKind = kind;
            for (const el of chipRow.querySelectorAll(".chip")) {
              el.setAttribute("aria-pressed", String(el.id === `kind-${kind}`));
            }
            loadPlaces(kind, status, list, mapHost);
          },
        },
        KIND_LABELS[kind] || kind,
      ),
    ),
  );

  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "sp-title" },
      h("h2", { id: "sp-title" }, "Safe places nearby"),
      h(
        "p",
        { className: "lead" },
        "Live location finds hospitals, de-addiction centres, counselling and support groups. Say “find help near me”.",
      ),
      status,
      search.element,
      chipRow,
      mapHost,
      list,
    ),
  );

  // Voice parity: a spoken place name fills the same search box.
  setState({ placeSearch: search });

  if (!navigator.geolocation) {
    status.textContent = "Geolocation unavailable — using your region default.";
    loadPlaces(currentKind, status, list, mapHost, cfg.default_lat, cfg.default_lng);
    return;
  }

  watchId = navigator.geolocation.watchPosition(
    (pos) => {
      const lat = pos.coords.latitude;
      const lng = pos.coords.longitude;
      setState({ lastLat: lat, lastLng: lng });
      status.textContent = `Live location · ${lat.toFixed(3)}, ${lng.toFixed(3)} (coarse display)`;
      loadPlaces(currentKind, status, list, mapHost, lat, lng);
      if (watchId != null) {
        navigator.geolocation.clearWatch(watchId);
        watchId = null;
      }
    },
    () => {
      status.textContent = "Location permission denied — using your region default.";
      loadPlaces(currentKind, status, list, mapHost, cfg.default_lat, cfg.default_lng);
    },
    { enableHighAccuracy: true, maximumAge: 15000, timeout: 10000 },
  );
}

async function loadPlaces(kind, status, list, mapHost, lat, lng) {
  const cfg = config();
  const la = lat ?? getState().lastLat ?? cfg.default_lat;
  const ln = lng ?? getState().lastLng ?? cfg.default_lng;
  const label = KIND_LABELS[kind] || kind;

  list.replaceChildren(h("p", { className: "muted" }, `Searching ${label}…`));
  try {
    const data = await apiCached(
      `/api/places/nearby?lat=${la}&lng=${ln}&kind=${kind}`,
      PLACES_TTL_MS,
    );
    paintPlaces(data, list, mapHost, la, ln);
    status.textContent = `${data.places.length} ${label.toLowerCase()} found near you.`;
    announce(`Found ${data.places.length} ${label.toLowerCase()}.`);
  } catch (err) {
    list.replaceChildren(errorPanel(err, () => loadPlaces(kind, status, list, mapHost, la, ln)));
  }
}

async function showPlaceDetails(item, list, mapHost, status) {
  if (!item.place_id) return;
  try {
    const place = await apiCached(`/api/places/details/${item.place_id}`, PLACES_TTL_MS);
    status.textContent = `Showing ${place.name}.`;
    paintPlaces({ places: [place], map_available: place.lat != null }, list, mapHost, place.lat, place.lng);
  } catch (err) {
    list.replaceChildren(errorPanel(err));
  }
}

function paintPlaces(data, list, mapHost, lat, lng) {
  if (data.map_available && lat != null && lng != null) {
    mapHost.replaceChildren(
      h("img", {
        src: `/api/places/staticmap?lat=${lat}&lng=${lng}`,
        alt: "Map showing your current area",
        className: "static-map",
        loading: "lazy",
      }),
    );
  } else {
    mapHost.replaceChildren(
      h("p", { className: "muted" }, "Map preview unavailable — helplines below still work offline."),
    );
  }

  if (!data.places?.length) {
    list.replaceChildren(h("p", { className: "empty" }, "No places found. Try another category."));
    return;
  }

  list.replaceChildren(
    h(
      "ul",
      { className: "place-list" },
      ...data.places.map((p) =>
        h(
          "li",
          { className: "place-item" },
          h("strong", {}, p.name),
          p.distance_m != null ? h("span", { className: "muted" }, ` · ${formatDistance(p.distance_m)}`) : null,
          p.open_now === true ? h("span", { className: "pill open" }, "Open now") : null,
          p.open_now === false ? h("span", { className: "pill closed" }, "Closed") : null,
          p.rating ? h("span", { className: "muted" }, ` · ★ ${p.rating}`) : null,
          h("p", {}, p.address || ""),
          h(
            "div",
            { className: "toolbar" },
            p.phone
              ? h("a", { className: "btn secondary", href: `tel:${p.phone}` }, `Call ${p.phone}`)
              : null,
            p.maps_uri
              ? h(
                  "a",
                  {
                    className: "btn ghost",
                    href: p.maps_uri,
                    target: "_blank",
                    rel: "noopener noreferrer",
                  },
                  "Directions",
                )
              : null,
            h(
              "button",
              {
                type: "button",
                className: "btn ghost",
                onClick: () => speak(`${p.name}. ${p.address || ""}`),
              },
              "Read aloud",
            ),
          ),
        ),
      ),
    ),
  );
}

function formatDistance(metres) {
  return metres >= 1000 ? `${(metres / 1000).toFixed(1)} km` : `${metres} m`;
}

/** Called by the voice layer when the user speaks a place name. */
export function searchPlaceByVoice(text) {
  const search = getState().placeSearch;
  if (!search) return false;
  search.setQuery(text);
  return true;
}
