/** Hash router with role-filtered nav and focus management. */

import { setState, getState } from "./store.js";

const titles = {
  dashboard: ["Dashboard", "Overview of your recovery signals"],
  onboarding: ["Onboard", "Create your Recovery Profile in 30 seconds"],
  sos: ["SOS", "60-second grounding when urges peak"],
  scripts: ["Scripts", "Words ready for high-pressure moments"],
  caregiver: ["Caregiver", "Support tools for family and allies"],
  learn: ["Learn", "Grounded educational answers with citations"],
  scan: ["Scan", "Photo safety check for pills, labels, messages"],
  journey: ["Journey", "Streak, trends, and weekly reflection"],
  plans: ["Saved plans", "Starred interventions and scripts"],
  safeplaces: ["Safe places", "Nearby hospitals, rehab, pharmacies"],
  guardian: ["Guardian", "Proactive prevention that speaks first"],
  alerts: ["Alerts", "SOS and Guardian notifications"],
  link: ["Link", "Pair recovery and caregiver profiles"],
  howitworks: ["How it works", "Every screen, the full flow, and what happens on failure"],
};

const RECOVERY_ROUTES = new Set([
  "dashboard",
  "onboarding",
  "sos",
  "scripts",
  "learn",
  "scan",
  "journey",
  "plans",
  "safeplaces",
  "guardian",
  "link",
  "howitworks",
]);

const CAREGIVER_ROUTES = new Set([
  "dashboard",
  "caregiver",
  "alerts",
  "scripts",
  "learn",
  "safeplaces",
  "link",
  "onboarding",
  "howitworks",
]);

let renderFn = null;

export function initRouter(render) {
  renderFn = render;
  window.addEventListener("hashchange", onHash);
  onHash();
}

export function allowedRoutes(viewRole) {
  return viewRole === "caregiver" ? CAREGIVER_ROUTES : RECOVERY_ROUTES;
}

export function applyNavFilter() {
  const role = getState().viewRole || "recovery";
  const allowed = allowedRoutes(role);
  document.querySelectorAll("[data-route]").forEach((a) => {
    const route = a.dataset.route;
    const show = allowed.has(route);
    a.hidden = !show;
    a.classList.toggle("nav-hidden", !show);
  });
  document.body.dataset.role = role;
  const pill = document.getElementById("mode-pill");
  if (pill) pill.textContent = role === "caregiver" ? "View: Caregiver" : "View: Recovery";
}

function onHash() {
  let route = (location.hash || "#dashboard").replace("#", "") || "dashboard";
  const role = getState().viewRole || "recovery";
  const allowed = allowedRoutes(role);
  if (!allowed.has(route)) {
    route = "dashboard";
    location.hash = "#dashboard";
  }
  setState({ route });
  const [title, sub] = titles[route] || titles.dashboard;
  const pageTitle = document.getElementById("page-title");
  const pageSub = document.getElementById("page-sub");
  if (pageTitle) pageTitle.textContent = title;
  if (pageSub) pageSub.textContent = sub;
  applyNavFilter();
  document.querySelectorAll("[data-route]").forEach((a) => {
    a.setAttribute("aria-current", a.dataset.route === route ? "page" : "false");
  });
  if (renderFn) renderFn(getState());
  const main = document.getElementById("main");
  const heading = document.querySelector("#view h2");
  if (heading) {
    heading.setAttribute("tabindex", "-1");
    heading.focus({ preventScroll: true });
  } else if (main) {
    main.focus({ preventScroll: true });
  }
}

export function go(route) {
  location.hash = `#${route}`;
}
