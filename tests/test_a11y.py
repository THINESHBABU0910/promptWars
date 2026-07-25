"""Accessibility smoke checks on the served shell."""


def test_index_has_landmarks_and_live_region(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.text
    assert 'role="banner"' in html or "<header" in html
    assert 'id="main"' in html
    assert "skip-link" in html
    assert 'aria-live="assertive"' in html
    assert 'type="module"' in html
    assert "/js/main.js" in html


def test_styles_define_focus_and_tap_targets(client):
    res = client.get("/styles.css")
    assert res.status_code == 200
    css = res.text
    assert ":focus-visible" in css
    assert "--tap" in css
    assert "prefers-reduced-motion" in css


def test_autocomplete_follows_aria_combobox_pattern(client):
    """Place search must be keyboard and screen-reader usable, not mouse-only."""
    js = client.get("/js/autocomplete.js").text
    for attribute in (
        'role: "combobox"',
        '"aria-expanded"',
        '"aria-controls"',
        '"aria-autocomplete"',
        '"aria-activedescendant"',
        'role: "listbox"',
        'role: "option"',
        '"aria-selected"',
    ):
        assert attribute in js, f"missing {attribute}"
    # Arrow-key and Escape handling are required by the combobox pattern.
    assert "ArrowDown" in js
    assert "ArrowUp" in js
    assert "Escape" in js
    # Voice parity: the box is fillable without a keyboard.
    assert "setQuery" in js


def test_autocomplete_styles_meet_tap_and_focus_requirements(client):
    css = client.get("/styles.css").text
    assert ".ac-item" in css
    assert "min-height: var(--tap)" in css
    assert '.ac-item[aria-selected="true"]' in css
    assert ".sr-only" in css
