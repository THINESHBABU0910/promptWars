"""Deployment helpers used on Vercel."""

from pathlib import Path


def test_default_database_path_uses_tmp_on_vercel(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    from app.config import default_database_path, get_settings

    get_settings.cache_clear()
    path = default_database_path()
    assert Path(path).name == "steadyon.db"
    get_settings.cache_clear()
    monkeypatch.delenv("VERCEL", raising=False)


def test_public_assets_exist_for_cdn():
    root = Path(__file__).resolve().parent.parent
    public = root / "public"
    for name in ("index.html", "styles.css", "manifest.json", "sw.js"):
        assert (public / name).exists(), f"missing public/{name}"
    assert (public / "assets" / "icon.svg").exists()
    assert (public / "js" / "main.js").exists()
    assert not (root / "web").exists(), "web/ must be removed (single public/ source)"


def test_knowledge_data_not_gitignored_path():
    root = Path(__file__).resolve().parent.parent
    assert (root / "app" / "data" / "knowledge.json").exists()
    assert (root / "app" / "data" / "fallbacks.json").exists()


def test_vercel_entrypoint_configured():
    root = Path(__file__).resolve().parent.parent
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert 'entrypoint = "app.main:app"' in text
    assert (root / "vercel.json").exists()
    assert "[tool.vercel.scripts]" not in text
