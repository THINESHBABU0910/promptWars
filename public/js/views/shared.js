import { h } from "../dom.js";
import { getState, setState } from "../store.js";
import { go } from "../router.js";
import { announce } from "../voice.js";

export function requireProfile() {
  if (!getState().profile?.id) {
    announce("Please complete onboarding first.");
    go("onboarding");
    return false;
  }
  return true;
}

/** Friendly fetch/network errors instead of raw browser messages. */
export function friendlyError(err, fallback = "Something went wrong. Please try again.") {
  if (!err) return fallback;
  const msg = String(err.message || err);
  if (/failed to fetch|networkerror|load failed|network request failed/i.test(msg)) {
    return "Connection interrupted. Check that the server is running, then retry.";
  }
  if (/rate limit/i.test(msg)) return "Too many requests. Wait a moment and try again.";
  return msg || fallback;
}

export function errorPanel(err, onRetry) {
  const children = [h("p", { className: "empty" }, friendlyError(err))];
  if (typeof onRetry === "function") {
    children.push(
      h("button", { type: "button", className: "btn secondary", onClick: onRetry }, "Retry"),
    );
  }
  return h("div", { className: "error-panel" }, ...children);
}

export function riskFromSummary(summary = {}) {
  const count = Number(summary.count || 0);
  const avg = Number(summary.average_intensity || 0);
  const mx = Number(summary.max_intensity || 0);
  if (mx >= 5 || (count >= 5 && avg >= 3.5)) return "elevated";
  if (count >= 2 || avg >= 2.5 || mx >= 4) return "moderate";
  return "low";
}

export function pressedGroup(items, selected, onPick, opts = {}) {
  return h(
    "div",
    { className: opts.className || "tile-grid", role: "group", "aria-label": opts.label || "" },
    ...items.map(([value, label]) =>
      h(
        "button",
        {
          type: "button",
          className: opts.chip ? "chip" : "tile",
          "aria-pressed": String(selected === value),
          onClick: () => onPick(value),
        },
        label,
      ),
    ),
  );
}

export function setLocal(key, value) {
  setState({ [key]: value });
}
