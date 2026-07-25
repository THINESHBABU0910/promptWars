"""Regressions for UI faults that were visible to users."""

from __future__ import annotations

import re


def test_ghost_buttons_declare_a_text_colour(client):
    """`.btn` sets white text; `.btn.ghost` sits on a light card, so without an
    explicit colour its label (Directions, Read aloud, Pairing) is invisible."""
    css = client.get("/styles.css").text
    match = re.search(r"\.btn\.ghost\s*\{([^}]*)\}", css)
    assert match, ".btn.ghost rule missing"
    assert "color:" in match.group(1), ".btn.ghost must override the inherited white"


def test_button_anchors_declare_a_text_colour(client):
    """Directions is an <a class='btn ghost'> and needs the same treatment."""
    css = client.get("/styles.css").text
    assert re.search(r"a\.btn\.ghost", css)


def test_pairing_code_is_high_contrast_and_large(client):
    css = client.get("/styles.css").text
    # Several rules target .pair-code (base plus responsive overrides), so the
    # assertion is over their union rather than whichever matches first.
    blocks = re.findall(r"\.pair-code\s*\{([^}]*)\}", css)
    assert blocks, ".pair-code rule missing"
    declarations = "".join(blocks)
    assert "color:" in declarations
    assert "font-size:" in declarations


def test_footer_has_no_hardcoded_phone_numbers(client):
    """Helplines come from the curated bank via /api/config, not the markup."""
    html = client.get("/").text
    footer = html.split('id="app-footer"', 1)[1].split("</footer>", 1)[0]
    assert "tel:" not in footer
    assert not re.search(r"\d{3,}", footer)


def test_config_serves_helplines_with_numbers(client):
    data = client.get("/api/config").json()
    assert data["helplines"], "footer would render empty"
    assert all(item.get("number") for item in data["helplines"])


def test_welcome_requests_mic_and_lists_commands(client):
    js = client.get("/js/welcome.js").text
    assert "getUserMedia" in js
    assert "helpPhrases" in js
    # Must be dismissible and not trap users who deny the mic.
    assert "Skip for now" in js
    assert 'role: "dialog"' in js
    assert '"aria-modal": "true"' in js


def test_footer_module_uses_live_nearest_hospital(client):
    js = client.get("/js/footer.js").text
    assert "/api/places/nearby" in js
    assert "tel:" in js
    # No baked-in coordinates: they come from config or geolocation.
    assert not re.search(r"\d{2}\.\d{4}", js)


def test_learn_accepts_free_text_questions(client):
    """Users complained only a few preset questions existed."""
    js = client.get("/js/views/learn.js").text
    assert "learn-question" in js
    assert 'type: "text"' in js
    assert "toggleMic" in js


def test_how_it_works_page_is_served_and_routed(client):
    js = client.get("/js/views/howitworks.js").text
    assert "renderHowItWorks" in js
    router = client.get("/js/router.js").text
    assert "howitworks" in router
    html = client.get("/").text
    assert 'data-route="howitworks"' in html


def test_header_controls_cannot_crush_page_heading(client):
    """The title owns row one and controls horizontally scroll on row two."""
    css = client.get("/styles.css").text
    title = re.search(r"\.topbar-title\s*\{([^}]*)\}", css)
    actions = re.search(r"\.topbar-actions\s*\{([^}]*)\}", css)
    heading = re.search(r"\.topbar-title h1\s*\{([^}]*)\}", css)

    assert title and "calc(100%" in title.group(1)
    assert actions and "flex: 1 1 100%" in actions.group(1)
    assert "flex-wrap: nowrap" in actions.group(1)
    assert "overflow-x: auto" in actions.group(1)
    assert heading and "word-break: normal" in heading.group(1)
