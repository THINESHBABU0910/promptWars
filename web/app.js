/* SteadyOn frontend — zero-typing PWA */
(() => {
  "use strict";

  const STORAGE_KEY = "steadyon_profile";
  const PREFS_KEY = "steadyon_prefs";

  const state = {
    profile: null,
    route: "home",
    listening: false,
    recognition: null,
    lastTranscript: "",
    intensity: 3,
    substance: "alcohol",
    daysSober: 0,
    supportPerson: "My sponsor",
    scenario: "refuse_party",
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const view = () => $("#view");
  const announceEl = () => $("#announce");

  function announce(msg) {
    announceEl().textContent = msg;
  }

  function speak(text) {
    if (!window.speechSynthesis || !text) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.rate = 0.95;
    window.speechSynthesis.speak(u);
  }

  function loadPrefs() {
    try {
      return JSON.parse(localStorage.getItem(PREFS_KEY) || "{}");
    } catch {
      return {};
    }
  }

  function savePrefs(prefs) {
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  }

  function applyPrefs() {
    const prefs = loadPrefs();
    document.documentElement.classList.toggle("high-contrast", !!prefs.contrast);
    document.documentElement.classList.toggle("large-text", !!prefs.large);
    document.documentElement.classList.toggle("reduce-motion", !!prefs.motion);
    $("#toggle-contrast")?.setAttribute("aria-pressed", String(!!prefs.contrast));
    $("#toggle-large")?.setAttribute("aria-pressed", String(!!prefs.large));
    $("#toggle-motion")?.setAttribute("aria-pressed", String(!!prefs.motion));
  }

  function loadProfile() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      state.profile = raw ? JSON.parse(raw) : null;
    } catch {
      state.profile = null;
    }
    updateModePill();
  }

  function saveProfile(profile) {
    state.profile = profile;
    localStorage.setItem(STORAGE_KEY, JSON.stringify(profile));
    updateModePill();
  }

  function updateModePill() {
    const pill = $("#mode-pill");
    if (!pill) return;
    const mode = state.profile?.mode || "self";
    pill.textContent = mode === "caregiver" ? "Caregiver mode" : "Self mode";
    $("#toggle-mode")?.setAttribute("aria-pressed", String(mode === "caregiver"));
  }

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: options.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
      ...options,
    });
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const data = await res.json();
        detail = data.detail || detail;
      } catch {
        /* ignore */
      }
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return res.json();
  }

  function requireProfile() {
    if (!state.profile?.id) {
      announce("Please complete onboarding first.");
      location.hash = "#onboarding";
      return false;
    }
    return true;
  }

  function helplineHtml(helplines = []) {
    if (!helplines.length) return "";
    return `<ul class="helpline-list" aria-label="Helplines">
      ${helplines
        .map(
          (h) =>
            `<li><strong>${escapeHtml(h.name)}</strong>: <a href="tel:${escapeHtml(h.number)}">${escapeHtml(h.number)}</a> — ${escapeHtml(h.note || "")}</li>`,
        )
        .join("")}
    </ul>`;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function sourcePill(source) {
    const label = source === "gemini" ? "AI" : source === "crisis" ? "Crisis gate" : "Offline bank";
    const cls = source === "gemini" ? "ok" : "warn";
    return `<span class="status-pill ${cls}">Source: ${label}</span>`;
  }

  /* ---------- Voice ---------- */
  function initSpeech() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return null;
    const rec = new SR();
    rec.lang = "en-IN";
    rec.interimResults = false;
    rec.continuous = false;
    rec.onresult = (event) => {
      const text = event.results[0][0].transcript;
      state.lastTranscript = text;
      announce(`Heard: ${text}`);
      handleVoiceCommand(text);
    };
    rec.onerror = () => {
      state.listening = false;
      $("#btn-mic")?.setAttribute("aria-pressed", "false");
      announce("Mic stopped. You can use tap tiles instead.");
    };
    rec.onend = () => {
      state.listening = false;
      $("#btn-mic")?.setAttribute("aria-pressed", "false");
    };
    return rec;
  }

  function toggleMic() {
    if (!state.recognition) {
      announce("Voice input is not supported in this browser. Use large tap tiles.");
      return;
    }
    if (state.listening) {
      state.recognition.stop();
      state.listening = false;
      $("#btn-mic").setAttribute("aria-pressed", "false");
      return;
    }
    state.listening = true;
    $("#btn-mic").setAttribute("aria-pressed", "true");
    announce("Listening…");
    state.recognition.start();
  }

  function handleVoiceCommand(text) {
    const t = text.toLowerCase();
    if (t.includes("sos") || t.includes("panic") || t.includes("help me")) {
      location.hash = "#sos";
      setTimeout(() => $("#run-sos")?.click(), 200);
      return;
    }
    if (state.route === "onboarding") {
      const substances = ["alcohol", "opioids", "stimulants", "cannabis", "tobacco", "multiple", "other"];
      for (const s of substances) {
        if (t.includes(s)) {
          state.substance = s;
          render();
          announce(`Substance set to ${s}`);
          return;
        }
      }
      const days = t.match(/(\d+)\s*day/);
      if (days) {
        state.daysSober = Number(days[1]);
        render();
        announce(`Days sober set to ${days[1]}`);
        return;
      }
      if (t.includes("sponsor") || t.includes("person") || t.includes("my ")) {
        state.supportPerson = text.replace(/^(my support person is|support person|my person is)\s*/i, "").trim() || text;
        render();
        announce(`Support person set to ${state.supportPerson}`);
        return;
      }
      if (t.includes("save") || t.includes("finish") || t.includes("done")) {
        $("#save-profile")?.click();
      }
    }
    if (state.route === "learn") {
      $("#learn-q").value = text;
      $("#ask-learn")?.click();
    }
  }

  /* ---------- Views ---------- */
  function homeView() {
    const p = state.profile;
    return `
      <section class="panel" aria-labelledby="home-title">
        <h2 id="home-title">You are not alone in this moment</h2>
        <p class="lead">Voice-first recovery tools for when cognitive load is highest. Tap SOS anytime. No typing required.</p>
        ${
          p
            ? `<p>Profile ready: <strong>${escapeHtml(p.days_sober)} days</strong> focused on <strong>${escapeHtml(p.substance)}</strong>. Support: <strong>${escapeHtml(p.support_person)}</strong>.</p>`
            : `<p><strong>Start with a 30-second voice onboarding</strong> so every tool personalizes to you.</p>`
        }
        <div class="tile-grid" style="margin-top:1rem">
          <button type="button" class="tile" data-go="onboarding">Onboard <small>Voice profile</small></button>
          <button type="button" class="tile" data-go="sos">SOS <small>60s grounding</small></button>
          <button type="button" class="tile" data-go="scripts">Scripts <small>Say this</small></button>
          <button type="button" class="tile" data-go="caregiver">Caregiver <small>Family tools</small></button>
          <button type="button" class="tile" data-go="learn">Learn <small>Grounded Q&amp;A</small></button>
          <button type="button" class="tile" data-go="scan">Scan <small>Photo safety</small></button>
        </div>
        <div class="toolbar">
          <button type="button" class="btn secondary" id="seed-demo">Load demo profile</button>
        </div>
      </section>`;
  }

  function onboardingView() {
    const substances = ["alcohol", "opioids", "stimulants", "cannabis", "tobacco", "multiple", "other"];
    const days = [0, 1, 3, 7, 14, 30, 90, 365];
    const people = ["My sponsor", "Partner", "Sibling", "Friend", "Counselor"];
    return `
      <section class="panel" aria-labelledby="ob-title">
        <h2 id="ob-title">Voice onboarding</h2>
        <p class="lead">Three taps or speak your answers. This Recovery Profile personalizes SOS, scripts, and caregiver tools.</p>
        <h3>1. Substance focus</h3>
        <div class="tile-grid" role="group" aria-label="Substance">
          ${substances
            .map(
              (s) =>
                `<button type="button" class="tile" data-substance="${s}" aria-pressed="${state.substance === s}">${s}</button>`,
            )
            .join("")}
        </div>
        <h3>2. Days sober</h3>
        <div class="chip-row" role="group" aria-label="Days sober">
          ${days
            .map(
              (d) =>
                `<button type="button" class="chip" data-days="${d}" aria-pressed="${state.daysSober === d}">${d}</button>`,
            )
            .join("")}
        </div>
        <h3>3. Support person</h3>
        <div class="chip-row" role="group" aria-label="Support person">
          ${people
            .map(
              (p) =>
                `<button type="button" class="chip" data-person="${escapeHtml(p)}" aria-pressed="${state.supportPerson === p}">${escapeHtml(p)}</button>`,
            )
            .join("")}
        </div>
        <p>Selected: <strong>${escapeHtml(state.substance)}</strong> · <strong>${state.daysSober}</strong> days · <strong>${escapeHtml(state.supportPerson)}</strong></p>
        <button type="button" class="btn" id="save-profile">Save profile</button>
      </section>`;
  }

  function sosView() {
    return `
      <section class="panel" aria-labelledby="sos-title">
        <h2 id="sos-title">SOS — 60 second grounding</h2>
        <p class="lead">Breathing starts immediately. Personalized intervention follows. Urge intensity is one tap.</p>
        <div class="breathing" id="breath-orb" aria-hidden="true">Breathe</div>
        <p id="breath-label" aria-live="polite">Tap SOS when ready</p>
        <h3>Urge intensity</h3>
        <div class="intensity-row" role="group" aria-label="Urge intensity 1 to 5">
          ${[1, 2, 3, 4, 5]
            .map(
              (n) =>
                `<button type="button" class="intensity" data-intensity="${n}" aria-pressed="${state.intensity === n}">${n}</button>`,
            )
            .join("")}
        </div>
        <div class="toolbar">
          <button type="button" class="sos-btn" id="run-sos">Start SOS</button>
          <button type="button" class="btn secondary" id="speak-last" disabled>Speak again</button>
        </div>
        <div id="sos-result" class="output hidden" aria-live="assertive"></div>
        <div id="sos-helplines"></div>
      </section>`;
  }

  function scriptsView() {
    const scenarios = [
      ["refuse_party", "Refuse at a party"],
      ["call_sponsor", "Call sponsor at 2am"],
      ["tell_family", "Tell family about a lapse"],
      ["brief_er", "Brief an ER doctor"],
    ];
    return `
      <section class="panel" aria-labelledby="sc-title">
        <h2 id="sc-title">Emergency Script Studio</h2>
        <p class="lead">Personalized words for high cognitive-load moments. Practice out loud.</p>
        <div class="tile-grid" role="group" aria-label="Scenarios">
          ${scenarios
            .map(
              ([id, label]) =>
                `<button type="button" class="tile" data-scenario="${id}" aria-pressed="${state.scenario === id}">${label}</button>`,
            )
            .join("")}
        </div>
        <div class="toolbar">
          <button type="button" class="btn" id="gen-script">Generate script</button>
          <button type="button" class="btn secondary" id="practice-script" disabled>Practice out loud</button>
        </div>
        <div id="script-result" class="output hidden" aria-live="polite"></div>
      </section>`;
  }

  function caregiverView() {
    return `
      <section class="panel" aria-labelledby="cg-title">
        <h2 id="cg-title">Caregiver tools</h2>
        <p class="lead">Overdose checklist, language guides, and an AI digest of recent urge patterns.</p>
        <button type="button" class="btn" id="load-caregiver">Load caregiver digest</button>
        <div id="cg-result" class="hidden" style="margin-top:1rem"></div>
      </section>`;
  }

  function learnView() {
    const starters = [
      "How do I ride out a craving?",
      "What are opioid overdose signs?",
      "What should caregivers say?",
      "India mental health helplines",
    ];
    return `
      <section class="panel" aria-labelledby="ln-title">
        <h2 id="ln-title">Learn Hub</h2>
        <p class="lead">Answers grounded in curated educational sources with citations. Tap a question or use the mic.</p>
        <div class="tile-grid">
          ${starters
            .map((q) => `<button type="button" class="tile" data-learn-q="${escapeHtml(q)}">${escapeHtml(q)}</button>`)
            .join("")}
        </div>
        <label class="sr-only" for="learn-q">Question</label>
        <input class="hidden" id="learn-q" type="text" maxlength="500" value="" />
        <button type="button" class="btn" id="ask-learn">Ask (uses selected or last voice)</button>
        <div id="learn-result" class="output hidden" aria-live="polite" style="margin-top:1rem"></div>
      </section>`;
  }

  function scanView() {
    return `
      <section class="panel" aria-labelledby="scan-title">
        <h2 id="scan-title">Safety Scan</h2>
        <p class="lead">Photograph a pill, medication label, or triggering message. Multimodal AI returns risk guidance — not a diagnosis.</p>
        <label for="scan-file">Choose or capture image</label>
        <input id="scan-file" class="file-input" type="file" accept="image/*" capture="environment" />
        <img id="scan-preview" class="preview hidden" alt="Selected image preview" />
        <div class="toolbar">
          <button type="button" class="btn" id="run-scan" disabled>Analyze safely</button>
        </div>
        <div id="scan-result" class="output hidden" aria-live="polite"></div>
      </section>`;
  }

  function journeyView() {
    return `
      <section class="panel" aria-labelledby="jy-title">
        <h2 id="jy-title">Journey insights</h2>
        <p class="lead">Sobriety streak, urge patterns, and a short weekly reflection.</p>
        <button type="button" class="btn" id="load-journey">Refresh journey</button>
        <div id="journey-result" class="hidden" style="margin-top:1rem"></div>
      </section>`;
  }

  const routes = {
    home: homeView,
    onboarding: onboardingView,
    sos: sosView,
    scripts: scriptsView,
    caregiver: caregiverView,
    learn: learnView,
    scan: scanView,
    journey: journeyView,
  };

  function render() {
    const route = state.route in routes ? state.route : "home";
    view().innerHTML = routes[route]();
    document.querySelectorAll(".nav a").forEach((a) => {
      a.setAttribute("aria-current", a.dataset.route === route ? "page" : "false");
    });
    bindViewEvents();
    const heading = view().querySelector("h2");
    if (heading) heading.setAttribute("tabindex", "-1");
  }

  function startBreathing() {
    const labels = ["Inhale", "Hold", "Exhale", "Hold"];
    let i = 0;
    const label = $("#breath-label");
    const orb = $("#breath-orb");
    if (!label || !orb) return null;
    label.textContent = labels[0];
    orb.textContent = labels[0];
    return setInterval(() => {
      i = (i + 1) % labels.length;
      label.textContent = labels[i];
      orb.textContent = labels[i];
    }, 2000);
  }

  function bindViewEvents() {
    view().querySelectorAll("[data-go]").forEach((el) => {
      el.addEventListener("click", () => {
        location.hash = `#${el.dataset.go}`;
      });
    });

    $("#seed-demo")?.addEventListener("click", async () => {
      try {
        const profile = await api("/api/profile/demo/seed", { method: "POST", body: "{}" });
        saveProfile(profile);
        announce("Demo profile loaded.");
        speak("Demo profile loaded.");
        render();
      } catch (err) {
        announce(err.message);
      }
    });

    view().querySelectorAll("[data-substance]").forEach((el) => {
      el.addEventListener("click", () => {
        state.substance = el.dataset.substance;
        render();
      });
    });
    view().querySelectorAll("[data-days]").forEach((el) => {
      el.addEventListener("click", () => {
        state.daysSober = Number(el.dataset.days);
        render();
      });
    });
    view().querySelectorAll("[data-person]").forEach((el) => {
      el.addEventListener("click", () => {
        state.supportPerson = el.dataset.person;
        render();
      });
    });
    $("#save-profile")?.addEventListener("click", async () => {
      try {
        const profile = await api("/api/profile", {
          method: "POST",
          body: JSON.stringify({
            substance: state.substance,
            days_sober: state.daysSober,
            support_person: state.supportPerson,
            mode: state.profile?.mode || "self",
          }),
        });
        saveProfile(profile);
        announce("Profile saved. SOS is personalized.");
        speak("Profile saved. You can use SOS anytime.");
        location.hash = "#sos";
      } catch (err) {
        announce(err.message);
      }
    });

    view().querySelectorAll("[data-intensity]").forEach((el) => {
      el.addEventListener("click", () => {
        state.intensity = Number(el.dataset.intensity);
        render();
      });
    });

    let lastIntervention = "";
    let breathTimer = null;
    $("#run-sos")?.addEventListener("click", async () => {
      if (!requireProfile()) return;
      if (breathTimer) clearInterval(breathTimer);
      breathTimer = startBreathing();
      announce("Breathing started. Generating intervention…");
      const result = $("#sos-result");
      const help = $("#sos-helplines");
      result.classList.remove("hidden");
      result.textContent = "Stay with the breath. Personalizing…";
      try {
        const data = await api("/api/sos", {
          method: "POST",
          body: JSON.stringify({
            profile_id: state.profile.id,
            intensity: state.intensity,
            note: state.lastTranscript || null,
          }),
        });
        lastIntervention = data.intervention;
        result.classList.toggle("crisis", !!data.crisis);
        result.innerHTML = `${sourcePill(data.source)}<p>${escapeHtml(data.intervention)}</p>`;
        help.innerHTML = helplineHtml(data.helplines);
        $("#speak-last").disabled = false;
        announce(data.crisis ? "Crisis guidance ready." : "Intervention ready.");
        speak(data.intervention);
      } catch (err) {
        result.textContent = err.message;
        announce(err.message);
      }
    });
    $("#speak-last")?.addEventListener("click", () => speak(lastIntervention));

    view().querySelectorAll("[data-scenario]").forEach((el) => {
      el.addEventListener("click", () => {
        state.scenario = el.dataset.scenario;
        render();
      });
    });

    let lastScript = "";
    let lastPractice = "";
    $("#gen-script")?.addEventListener("click", async () => {
      if (!requireProfile()) return;
      try {
        const data = await api("/api/scripts", {
          method: "POST",
          body: JSON.stringify({ profile_id: state.profile.id, scenario: state.scenario }),
        });
        lastScript = data.script;
        lastPractice = data.practice_prompt;
        const box = $("#script-result");
        box.classList.remove("hidden");
        box.innerHTML = `${sourcePill(data.source)}<p><strong>Say this:</strong></p><p>${escapeHtml(data.script)}</p><p><strong>Practice:</strong> ${escapeHtml(data.practice_prompt)}</p>${helplineHtml(data.helplines)}`;
        $("#practice-script").disabled = false;
        announce("Script ready.");
        speak(data.script);
      } catch (err) {
        announce(err.message);
      }
    });
    $("#practice-script")?.addEventListener("click", () => {
      speak(`${lastPractice}. ${lastScript}`);
      announce("Practice mode speaking.");
    });

    $("#load-caregiver")?.addEventListener("click", async () => {
      if (!requireProfile()) return;
      try {
        if (state.profile.mode !== "caregiver") {
          const updated = await api(`/api/profile/${state.profile.id}`, {
            method: "PATCH",
            body: JSON.stringify({ mode: "caregiver" }),
          });
          saveProfile(updated);
        }
        const data = await api("/api/caregiver/digest", {
          method: "POST",
          body: JSON.stringify({ profile_id: state.profile.id }),
        });
        const box = $("#cg-result");
        box.classList.remove("hidden");
        box.innerHTML = `
          ${sourcePill(data.source)}
          <p><strong>Risk level:</strong> ${escapeHtml(data.risk_level)}</p>
          <div class="output">${escapeHtml(data.digest)}</div>
          <div class="two-col">
            <div>
              <h3>Overdose checklist</h3>
              <ol class="checklist">${data.checklist.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ol>
            </div>
            <div>
              <h3>Say</h3>
              <ul class="checklist">${data.say.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ul>
              <h3>Never say</h3>
              <ul class="checklist">${data.never_say.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ul>
            </div>
          </div>
          ${helplineHtml(data.helplines)}`;
        announce(`Caregiver digest ready. Risk ${data.risk_level}.`);
        speak(data.digest);
      } catch (err) {
        announce(err.message);
      }
    });

    let pendingLearn = "";
    view().querySelectorAll("[data-learn-q]").forEach((el) => {
      el.addEventListener("click", () => {
        pendingLearn = el.dataset.learnQ;
        $("#learn-q").value = pendingLearn;
        $("#ask-learn")?.click();
      });
    });
    $("#ask-learn")?.addEventListener("click", async () => {
      const q = $("#learn-q").value || pendingLearn || state.lastTranscript;
      if (!q) {
        announce("Tap a question tile or use the mic.");
        return;
      }
      try {
        const data = await api("/api/learn", {
          method: "POST",
          body: JSON.stringify({
            profile_id: state.profile?.id || null,
            question: q,
          }),
        });
        const box = $("#learn-result");
        box.classList.remove("hidden");
        const cites = (data.citations || [])
          .map((c) => `<li><strong>${escapeHtml(c.title)}</strong> — ${escapeHtml(c.source)}</li>`)
          .join("");
        box.innerHTML = `${sourcePill(data.source)}<p>${escapeHtml(data.answer)}</p>${cites ? `<h3>Citations</h3><ul>${cites}</ul>` : ""}${helplineHtml(data.helplines)}`;
        announce("Learn answer ready.");
        speak(data.answer);
      } catch (err) {
        announce(err.message);
      }
    });

    let scanFile = null;
    $("#scan-file")?.addEventListener("change", (ev) => {
      const file = ev.target.files?.[0];
      scanFile = file || null;
      $("#run-scan").disabled = !file;
      const preview = $("#scan-preview");
      if (file) {
        preview.src = URL.createObjectURL(file);
        preview.classList.remove("hidden");
      } else {
        preview.classList.add("hidden");
      }
    });
    $("#run-scan")?.addEventListener("click", async () => {
      if (!scanFile) return;
      const fd = new FormData();
      fd.append("file", scanFile);
      try {
        const res = await fetch("/api/scan", { method: "POST", body: fd });
        if (!res.ok) throw new Error((await res.json()).detail || "Scan failed");
        const data = await res.json();
        const box = $("#scan-result");
        box.classList.remove("hidden");
        box.classList.toggle("crisis", !!data.crisis);
        box.innerHTML = `${sourcePill(data.source)}<p><strong>Risk:</strong> ${escapeHtml(data.risk_level)}</p><p>${escapeHtml(data.summary)}</p><ul>${(data.guidance || []).map((g) => `<li>${escapeHtml(g)}</li>`).join("")}</ul><p><em>${escapeHtml(data.disclaimer)}</em></p>${helplineHtml(data.helplines)}`;
        announce(`Scan complete. Risk ${data.risk_level}.`);
        speak(data.summary);
      } catch (err) {
        announce(err.message || String(err));
      }
    });

    $("#load-journey")?.addEventListener("click", async () => {
      if (!requireProfile()) return;
      try {
        const data = await api(`/api/journey/${state.profile.id}`);
        const box = $("#journey-result");
        box.classList.remove("hidden");
        const s = data.urge_summary || {};
        box.innerHTML = `
          ${sourcePill(data.source)}
          <p><strong>${data.days_sober}</strong> days sober focus</p>
          <p>Urges (7d): ${s.count || 0} · avg intensity ${s.average_intensity || 0} · max ${s.max_intensity || 0}</p>
          <div class="output">${escapeHtml(data.reflection)}</div>`;
        announce("Journey updated.");
        speak(data.reflection);
      } catch (err) {
        announce(err.message);
      }
    });
  }

  function setRouteFromHash() {
    const hash = (location.hash || "#home").replace("#", "") || "home";
    state.route = hash;
    render();
  }

  function wireChrome() {
    $("#btn-sos-global")?.addEventListener("click", () => {
      location.hash = "#sos";
      setTimeout(() => $("#run-sos")?.click(), 250);
    });
    $("#btn-mic")?.addEventListener("click", toggleMic);
    $("#btn-a11y")?.addEventListener("click", () => {
      const menu = $("#a11y-menu");
      const open = menu.classList.toggle("hidden") === false;
      $("#btn-a11y").setAttribute("aria-expanded", String(open));
    });
    $("#toggle-contrast")?.addEventListener("click", () => {
      const prefs = loadPrefs();
      prefs.contrast = !prefs.contrast;
      savePrefs(prefs);
      applyPrefs();
    });
    $("#toggle-large")?.addEventListener("click", () => {
      const prefs = loadPrefs();
      prefs.large = !prefs.large;
      savePrefs(prefs);
      applyPrefs();
    });
    $("#toggle-motion")?.addEventListener("click", () => {
      const prefs = loadPrefs();
      prefs.motion = !prefs.motion;
      savePrefs(prefs);
      applyPrefs();
    });
    $("#toggle-mode")?.addEventListener("click", async () => {
      if (!state.profile) {
        announce("Create a profile first.");
        location.hash = "#onboarding";
        return;
      }
      const next = state.profile.mode === "caregiver" ? "self" : "caregiver";
      try {
        const updated = await api(`/api/profile/${state.profile.id}`, {
          method: "PATCH",
          body: JSON.stringify({ mode: next }),
        });
        saveProfile(updated);
        announce(next === "caregiver" ? "Caregiver mode on." : "Self mode on.");
        if (next === "caregiver") location.hash = "#caregiver";
      } catch (err) {
        announce(err.message);
      }
    });
  }

  async function boot() {
    applyPrefs();
    loadProfile();
    state.recognition = initSpeech();
    wireChrome();
    window.addEventListener("hashchange", setRouteFromHash);
    setRouteFromHash();
    if ("serviceWorker" in navigator) {
      try {
        await navigator.serviceWorker.register("/sw.js");
      } catch {
        /* optional */
      }
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
