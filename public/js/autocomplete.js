/** Accessible place-search combobox (WAI-ARIA 1.2 combobox pattern).
 *
 * Debounced so a typing user never floods the Places quota, and fillable by
 * voice via `setQuery` so the recovery role keeps zero-typing parity.
 */

import { h } from "./dom.js";
import { apiCached } from "./api.js";
import { announce } from "./voice.js";

const DEBOUNCE_MS = 300;
const MIN_CHARS = 2;
const SUGGESTION_TTL_MS = 10 * 60 * 1000;

let seq = 0;

export function createPlaceSearch({ label, placeholder, onSelect, getOrigin }) {
  const id = `ac-${++seq}`;
  const listId = `${id}-list`;

  const input = h("input", {
    type: "text",
    id,
    className: "text-input",
    placeholder: placeholder || "Search a place",
    autocomplete: "off",
    role: "combobox",
    "aria-expanded": "false",
    "aria-controls": listId,
    "aria-autocomplete": "list",
    "aria-describedby": `${id}-hint`,
  });

  const listbox = h("ul", {
    id: listId,
    className: "ac-list hidden",
    role: "listbox",
    "aria-label": "Place suggestions",
  });

  const hint = h(
    "p",
    { id: `${id}-hint`, className: "muted small" },
    "Type at least 2 letters, or use the mic — results come from Google Places.",
  );

  const status = h("p", { className: "sr-only", role: "status", "aria-live": "polite" });

  const wrapper = h(
    "div",
    { className: "ac-wrap" },
    h("label", { className: "field-label", htmlFor: id }, label || "Search"),
    input,
    hint,
    listbox,
    status,
  );

  let items = [];
  let active = -1;
  let timer = null;

  function close() {
    listbox.classList.add("hidden");
    listbox.replaceChildren();
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    items = [];
    active = -1;
  }

  function highlight(index) {
    const options = [...listbox.querySelectorAll('[role="option"]')];
    options.forEach((el, i) => el.setAttribute("aria-selected", String(i === index)));
    if (index >= 0 && options[index]) {
      input.setAttribute("aria-activedescendant", options[index].id);
      options[index].scrollIntoView({ block: "nearest" });
    } else {
      input.removeAttribute("aria-activedescendant");
    }
    active = index;
  }

  function choose(index) {
    const item = items[index];
    if (!item) return;
    input.value = item.text || item.primary;
    close();
    announce(`Selected ${item.primary}`);
    onSelect?.(item);
  }

  function paint(suggestions) {
    items = suggestions;
    if (!suggestions.length) {
      close();
      status.textContent = "No matching places.";
      return;
    }
    listbox.replaceChildren(
      ...suggestions.map((s, i) =>
        h(
          "li",
          {
            id: `${listId}-opt-${i}`,
            role: "option",
            className: "ac-item",
            "aria-selected": "false",
            onMousedown: (event) => {
              event.preventDefault();
              choose(i);
            },
          },
          h("strong", {}, s.primary || s.text),
          s.secondary ? h("span", { className: "muted" }, ` ${s.secondary}`) : null,
        ),
      ),
    );
    listbox.classList.remove("hidden");
    input.setAttribute("aria-expanded", "true");
    status.textContent = `${suggestions.length} suggestions available.`;
  }

  async function search(query) {
    const origin = getOrigin?.() || {};
    const params = new URLSearchParams({ q: query });
    if (origin.lat != null && origin.lng != null) {
      params.set("lat", String(origin.lat));
      params.set("lng", String(origin.lng));
    }
    try {
      const data = await apiCached(`/api/places/autocomplete?${params}`, SUGGESTION_TTL_MS);
      paint(data.suggestions || []);
    } catch {
      close();
      status.textContent = "Suggestions unavailable right now.";
    }
  }

  input.addEventListener("input", () => {
    const query = input.value.trim();
    clearTimeout(timer);
    if (query.length < MIN_CHARS) {
      close();
      return;
    }
    timer = setTimeout(() => search(query), DEBOUNCE_MS);
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" && items.length) {
      event.preventDefault();
      highlight((active + 1) % items.length);
    } else if (event.key === "ArrowUp" && items.length) {
      event.preventDefault();
      highlight(active <= 0 ? items.length - 1 : active - 1);
    } else if (event.key === "Enter") {
      if (active >= 0) {
        event.preventDefault();
        choose(active);
      }
    } else if (event.key === "Escape") {
      close();
    }
  });

  input.addEventListener("blur", () => setTimeout(close, 120));

  /** Voice parity: fill and search without a keyboard. */
  function setQuery(text, { immediate = true } = {}) {
    input.value = text;
    if (immediate && text.trim().length >= MIN_CHARS) search(text.trim());
  }

  return { element: wrapper, input, setQuery, close };
}
