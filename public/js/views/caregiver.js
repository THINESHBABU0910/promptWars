import { h } from "../dom.js";
import { api, apiCached } from "../api.js";
import { config } from "../config.js";
import { createPlaceSearch } from "../autocomplete.js";
import { getState } from "../store.js";
import { announce, speak } from "../voice.js";
import { sourceBadge, helplineList, riskBadge } from "../charts.js";
import { errorPanel, requireProfile } from "./shared.js";

export function renderCaregiver(_state, root) {
  const box = h("div", { className: "hidden", id: "cg-result" });
  root.append(
    h(
      "section",
      { className: "card", "aria-labelledby": "cg-title" },
      h("h2", { id: "cg-title" }, "Caregiver tools"),
      h("p", { className: "lead" }, "Overdose checklist, language guides, and an AI digest of urge patterns."),
      h(
        "button",
        {
          type: "button",
          className: "btn",
          onClick: async () => {
            if (!requireProfile()) return;
            try {
              const data = await api("/api/caregiver/digest", {
                method: "POST",
                body: JSON.stringify({ profile_id: getState().profile.id }),
              });
              box.classList.remove("hidden");
              box.replaceChildren(
                sourceBadge(data.source),
                " ",
                riskBadge(data.risk_level),
                h("div", { className: "output" }, data.digest),
                h(
                  "div",
                  { className: "grid-2" },
                  h(
                    "div",
                    {},
                    h("h3", {}, "Overdose checklist"),
                    h(
                      "ol",
                      { className: "checklist" },
                      ...data.checklist.map((i) => h("li", {}, i)),
                    ),
                  ),
                  h(
                    "div",
                    {},
                    h("h3", {}, "Say"),
                    h("ul", { className: "checklist" }, ...data.say.map((i) => h("li", {}, i))),
                    h("h3", {}, "Never say"),
                    h("ul", { className: "checklist" }, ...data.never_say.map((i) => h("li", {}, i))),
                  ),
                ),
                helplineList(data.helplines),
              );
              announce(`Caregiver digest ready. Risk ${data.risk_level}.`);
              speak(data.digest);
            } catch (err) {
              announce(err.message);
            }
          },
        },
        "Load caregiver digest",
      ),
      box,
    ),
    renderFacilityFinder(),
  );
}

/** Caregivers plan ahead: look up treatment options anywhere, not just nearby. */
function renderFacilityFinder() {
  const results = h("div", { id: "cg-facilities" });
  const status = h("p", { className: "muted", role: "status", "aria-live": "polite" });

  const search = createPlaceSearch({
    label: "Look up a hospital, rehab or counsellor",
    placeholder: "e.g. de-addiction centre in Chennai",
    getOrigin: () => ({ lat: getState().lastLat, lng: getState().lastLng }),
    onSelect: async (item) => {
      status.textContent = `Loading ${item.primary}…`;
      try {
        const place = await apiCached(`/api/places/details/${item.place_id}`);
        results.replaceChildren(facilityCard(place));
        status.textContent = "";
      } catch (err) {
        results.replaceChildren(errorPanel(err));
        status.textContent = "";
      }
    },
  });

  const areaInput = h("input", {
    type: "text",
    id: "cg-area",
    className: "text-input",
    placeholder: "Area or address, e.g. T Nagar",
  });

  const kindSelect = h(
    "select",
    { id: "cg-kind", className: "text-input", "aria-label": "Facility type" },
    ...(config().place_kinds.length ? config().place_kinds : ["hospital"]).map((k) =>
      h("option", { value: k }, k),
    ),
  );

  async function searchArea() {
    const area = areaInput.value.trim();
    if (!area) return;
    status.textContent = `Searching near ${area}…`;
    try {
      const geo = await apiCached(`/api/places/geocode?q=${encodeURIComponent(area)}`);
      const data = await apiCached(
        `/api/places/nearby?lat=${geo.lat}&lng=${geo.lng}&kind=${kindSelect.value}`,
      );
      status.textContent = `${data.places.length} results near ${geo.address}.`;
      results.replaceChildren(
        ...(data.places.length
          ? data.places.map(facilityCard)
          : [h("p", { className: "empty" }, "No results — try a wider area.")]),
      );
    } catch (err) {
      results.replaceChildren(errorPanel(err, searchArea));
      status.textContent = "";
    }
  }

  return h(
    "section",
    { className: "card", "aria-labelledby": "cg-find-title" },
    h("h2", { id: "cg-find-title" }, "Find treatment options"),
    h(
      "p",
      { className: "lead" },
      "Search any facility by name, or browse a category in a specific area to suggest options.",
    ),
    search.element,
    h(
      "div",
      { className: "toolbar" },
      areaInput,
      kindSelect,
      h("button", { type: "button", className: "btn secondary", onClick: searchArea }, "Search area"),
    ),
    status,
    results,
  );
}

function facilityCard(place) {
  return h(
    "div",
    { className: "place-item" },
    h("strong", {}, place.name),
    place.rating ? h("span", { className: "muted" }, ` · ★ ${place.rating}`) : null,
    place.open_now === true ? h("span", { className: "pill open" }, "Open now") : null,
    h("p", {}, place.address || ""),
    h(
      "div",
      { className: "toolbar" },
      place.phone
        ? h("a", { className: "btn secondary", href: `tel:${place.phone}` }, `Call ${place.phone}`)
        : null,
      place.maps_uri
        ? h(
            "a",
            { className: "btn ghost", href: place.maps_uri, target: "_blank", rel: "noopener noreferrer" },
            "Directions",
          )
        : null,
      h(
        "button",
        {
          type: "button",
          className: "btn ghost",
          onClick: () => speak(`${place.name}. ${place.address || ""}`),
        },
        "Read aloud",
      ),
    ),
  );
}
