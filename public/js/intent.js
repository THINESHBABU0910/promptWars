/** Local keyword fast-path + AI intent fallback. */

import { api } from "./api.js";
import { getState } from "./store.js";

const HELP_PHRASES = [
  "help me",
  "open SOS",
  "start breathing",
  "go to scripts",
  "go to learn",
  "find help near me",
  "find the nearest de-addiction centre",
  "find a support group meeting",
  "find the nearest hospital",
  "read that again",
  "call my sponsor",
  "what can I say",
  "stop",
];

// Ordered rules. Place categories resolve locally so a spoken search never
// spends an AI call — this is what keeps the demo inside free-tier quota.
const PLACE_RULES = [
  { re: /\b(rehab|de-?addiction|detox|rehabilitation)\b/i, kind: "rehab", label: "de-addiction centres" },
  { re: /\b(counsell?or|counsell?ing|therapist|psychiatrist|psychologist)\b/i, kind: "counselling", label: "counselling" },
  { re: /\b(support group|meeting|aa|na|anonymous|fellowship)\b/i, kind: "support", label: "support groups" },
  { re: /\b(pharmacy|chemist|medical (shop|store)|medicine)\b/i, kind: "pharmacy", label: "pharmacies" },
  { re: /\b(doctor|clinic|gp|physician)\b/i, kind: "doctor", label: "doctors" },
  { re: /\b(hospital|emergency|casualty|a&e)\b/i, kind: "hospital", label: "hospitals" },
];

const RULES = [
  { re: /\b(what can i say|help commands|voice help)\b/i, intent: "what_can_i_say", route: "none", spoken: "You can say help me, go to scripts, find help near me, or stop." },
  { re: /\b(sos|panic|help me|craving|urge)\b/i, intent: "open_sos", route: "sos", spoken: "Opening SOS grounding now." },
  { re: /\b(find|nearest|nearby|near me|safe place|where is)\b/i, intent: "find_help_nearby", route: "safeplaces", spoken: "Finding help near you." },
  { re: /\b(go to |open )?(scripts?)\b/i, intent: "navigate", route: "scripts", spoken: "Opening scripts." },
  { re: /\b(go to |open )?(learn|education)\b/i, intent: "navigate", route: "learn", spoken: "Opening learn hub." },
  { re: /\b(go to |open )?(scan|photo)\b/i, intent: "navigate", route: "scan", spoken: "Opening safety scan." },
  { re: /\b(go to |open )?(journey|progress)\b/i, intent: "navigate", route: "journey", spoken: "Opening journey." },
  { re: /\b(go to |open )?(guardian)\b/i, intent: "navigate", route: "guardian", spoken: "Opening Guardian Mode." },
  { re: /\b(go to |open )?(dashboard|home)\b/i, intent: "navigate", route: "dashboard", spoken: "Opening dashboard." },
  { re: /\b(go to |open )?(plans|saved)\b/i, intent: "navigate", route: "plans", spoken: "Opening saved plans." },
  { re: /\b(read (that |it )?again|speak again|repeat)\b/i, intent: "read_again", route: "none", spoken: "Reading that again." },
  { re: /\b(call (my )?(sponsor|support|partner)|text (my )?support)\b/i, intent: "call_support", route: "none", spoken: "Calling your support person." },
  { re: /\b(start breathing|breathe)\b/i, intent: "start_breathing", route: "sos", spoken: "Starting breathing guide." },
  { re: /\b(stop|cancel|enough)\b/i, intent: "stop", route: "none", spoken: "Stopped." },
  { re: /\b(save (this |the )?(plan|script|intervention))\b/i, intent: "save_plan", route: "plans", spoken: "Saving to your plans." },
];

export function helpPhrases() {
  return HELP_PHRASES;
}

function matchPlaceKind(text) {
  for (const rule of PLACE_RULES) {
    if (rule.re.test(text)) return rule;
  }
  return null;
}

export function matchLocalIntent(text) {
  const t = (text || "").trim();
  if (!t) return null;

  // A spoken category ("find a de-addiction centre") short-circuits to Maps.
  const place = matchPlaceKind(t);
  if (place && /\b(find|nearest|nearby|near me|where|show|take me)\b/i.test(t)) {
    return {
      intent: "find_help_nearby",
      route: "safeplaces",
      slots: { place_kind: place.kind },
      spoken_confirmation: `Finding ${place.label} near you.`,
      source: "local",
      crisis: false,
    };
  }

  for (const rule of RULES) {
    if (rule.re.test(t)) {
      const slots = {};
      const intensity = t.match(/\b([1-5])\b/);
      if (intensity && rule.intent === "open_sos") slots.intensity = Number(intensity[1]);
      if (/\b(what|how|why)\b/i.test(t) && rule.intent === "navigate" && rule.route === "learn") {
        return {
          intent: "answer_question",
          route: "learn",
          slots: { question: t },
          spoken_confirmation: "Looking that up in the learn library.",
          source: "local",
          crisis: false,
        };
      }
      return {
        intent: rule.intent,
        route: rule.route,
        slots,
        spoken_confirmation: rule.spoken,
        source: "local",
        crisis: false,
      };
    }
  }
  if (/\b(what|how|why)\b/i.test(t)) {
    return {
      intent: "answer_question",
      route: "learn",
      slots: { question: t },
      spoken_confirmation: "Looking that up in the learn library.",
      source: "local",
      crisis: false,
    };
  }
  return null;
}

export async function resolveIntent(text) {
  const local = matchLocalIntent(text);
  if (local) return local;
  try {
    return await api("/api/intent", {
      method: "POST",
      body: JSON.stringify({
        transcript: text,
        current_route: getState().route || "dashboard",
      }),
    });
  } catch {
    return {
      intent: "unknown",
      route: "none",
      slots: {},
      spoken_confirmation: "I did not catch that. Say what can I say for options.",
      source: "fallback",
      crisis: false,
    };
  }
}
