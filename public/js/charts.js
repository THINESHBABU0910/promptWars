/** Inline SVG charts — no CDN, CSP-safe. */

import { h } from "./dom.js";

export function urgeBarChart(byHour = {}) {
  const width = 560;
  const height = 180;
  const pad = 28;
  const hours = Array.from({ length: 24 }, (_, i) => i);
  const values = hours.map((hr) => Number(byHour[hr] || byHour[String(hr)] || 0));
  const max = Math.max(1, ...values);
  const barW = (width - pad * 2) / 24;

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Urge count by hour of day");

  const axis = document.createElementNS("http://www.w3.org/2000/svg", "line");
  axis.setAttribute("x1", String(pad));
  axis.setAttribute("y1", String(height - pad));
  axis.setAttribute("x2", String(width - pad));
  axis.setAttribute("y2", String(height - pad));
  axis.setAttribute("stroke", "currentColor");
  axis.setAttribute("opacity", "0.35");
  svg.appendChild(axis);

  hours.forEach((hr, i) => {
    const v = values[i];
    const hgt = ((height - pad * 2) * v) / max;
    const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    rect.setAttribute("x", String(pad + i * barW + 2));
    rect.setAttribute("y", String(height - pad - hgt));
    rect.setAttribute("width", String(Math.max(2, barW - 4)));
    rect.setAttribute("height", String(hgt));
    rect.setAttribute("rx", "3");
    rect.setAttribute("fill", "var(--accent-strong)");
    rect.setAttribute("opacity", v ? "0.9" : "0.15");
    svg.appendChild(rect);
    if (hr % 6 === 0) {
      const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
      label.setAttribute("x", String(pad + i * barW + barW / 2));
      label.setAttribute("y", String(height - 8));
      label.setAttribute("text-anchor", "middle");
      label.setAttribute("font-size", "11");
      label.setAttribute("fill", "currentColor");
      label.textContent = `${hr}:00`;
      svg.appendChild(label);
    }
  });

  return h("div", { className: "chart-wrap" }, svg);
}

export function riskBadge(level) {
  const cls = level === "elevated" || level === "crisis" ? "danger" : level === "moderate" ? "warn" : "ok";
  return h("span", { className: `badge ${cls}` }, `Risk: ${level || "low"}`);
}

export function sourceBadge(source) {
  const map = {
    gemini: "AI",
    sify: "Sify",
    ollama: "Ollama",
    crisis: "Crisis gate",
    local: "Local voice",
    cloud_tts: "Cloud TTS",
    deterministic: "Guardian",
  };
  const label = map[source] || "Offline bank";
  const cls = source === "crisis" || source === "fallback" ? "warn" : "ok";
  return h("span", { className: `badge ${cls}` }, `Source: ${label}`);
}

export function helplineList(helplines = []) {
  if (!helplines.length) return null;
  return h(
    "ul",
    { className: "helpline-list", "aria-label": "Helplines" },
    ...helplines.map((item) =>
      h(
        "li",
        {},
        h("strong", {}, item.name),
        ": ",
        h("a", { href: `tel:${item.number}` }, item.number),
        item.note ? ` — ${item.note}` : "",
      ),
    ),
  );
}
