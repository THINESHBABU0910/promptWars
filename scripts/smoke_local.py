"""End-to-end local smoke test.

Replays the traffic pattern that previously produced 429 storms (a full page
load plus heavy navigation) and checks every endpoint still answers.

Run: python scripts/smoke_local.py [base_url]
"""

from __future__ import annotations

import sys
from pathlib import Path

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"
PUBLIC_JS = Path(__file__).resolve().parent.parent / "public" / "js"


def shell_assets() -> list[str]:
    paths = ["/", "/styles.css", "/manifest.json", "/sw.js", "/assets/icon.svg"]
    paths += [f"/js/{p.relative_to(PUBLIC_JS).as_posix()}" for p in PUBLIC_JS.rglob("*.js")]
    return paths


def main() -> int:
    failures: list[str] = []
    rate_limited: list[str] = []

    with httpx.Client(base_url=BASE, timeout=30.0) as client:
        # 1. Cold page load, three times over (reload-happy judge).
        assets = shell_assets()
        for _ in range(3):
            for path in assets:
                res = client.get(path)
                if res.status_code == 429:
                    rate_limited.append(path)
                elif res.status_code != 200:
                    failures.append(f"{path} -> {res.status_code}")
        print(f"page load: {len(assets)} assets x3 = {len(assets) * 3} requests")

        cfg = client.get("/api/config").json()
        print(f"config: maps_enabled={cfg['maps_enabled']} kinds={cfg['place_kinds']}")

        health = client.get("/health").json()
        print(f"health: providers={health['providers']}")

        profile = client.post(
            "/api/profile",
            json={
                "substance": "alcohol",
                "days_sober": 14,
                "support_person": "Sponsor Priya",
                "mode": "self",
            },
        ).json()
        pid = profile["id"]

        lat, lng = cfg["default_lat"], cfg["default_lng"]

        # 2. Heavy read navigation — the pattern that used to 429.
        reads = [
            f"/api/journey/{pid}",
            f"/api/link/status/{pid}",
            f"/api/link/alerts/{pid}",
            f"/api/plans/{pid}",
        ]
        for _ in range(15):
            for path in reads:
                res = client.get(path)
                if res.status_code == 429:
                    rate_limited.append(path)
                elif res.status_code >= 400:
                    failures.append(f"{path} -> {res.status_code}")
        print(f"navigation: {len(reads) * 15} read requests")

        # 3. Every Maps category plus autocomplete / geocode / static map.
        for kind in cfg["place_kinds"]:
            res = client.get(f"/api/places/nearby?lat={lat}&lng={lng}&kind={kind}")
            data = res.json()
            print(f"  nearby[{kind}]: {res.status_code} source={data.get('source')} n={len(data.get('places', []))}")
            if res.status_code != 200:
                failures.append(f"nearby[{kind}] -> {res.status_code}")

        auto = client.get(f"/api/places/autocomplete?q=hospital&lat={lat}&lng={lng}")
        print(f"  autocomplete: {auto.status_code} n={len(auto.json().get('suggestions', []))}")
        geo = client.get("/api/places/geocode?q=Chennai Central")
        print(f"  geocode: {geo.status_code}")
        smap = client.get(f"/api/places/staticmap?lat={lat}&lng={lng}")
        print(f"  staticmap: {smap.status_code} bytes={len(smap.content)}")
        for name, res in (("autocomplete", auto), ("geocode", geo), ("staticmap", smap)):
            if res.status_code != 200:
                failures.append(f"{name} -> {res.status_code}")

        # 4. Guardian deterministic check (no model call).
        guard = client.post("/api/guardian/check", json={"profile_id": pid, "lat": lat, "lng": lng})
        print(f"  guardian/check: {guard.status_code} score={guard.json().get('score')}")
        if guard.status_code != 200:
            failures.append(f"guardian/check -> {guard.status_code}")

        # 5. AI endpoints — must answer even if every provider is throttled.
        sos = client.post("/api/sos", json={"profile_id": pid, "intensity": 4, "trigger": "party"})
        print(f"  sos: {sos.status_code} source={sos.json().get('source')}")
        intent = client.post(
            "/api/intent",
            json={"transcript": "find the nearest de-addiction centre", "current_route": "dashboard"},
        )
        print(f"  intent: {intent.status_code} -> {intent.json().get('intent')} source={intent.json().get('source')}")
        for name, res in (("sos", sos), ("intent", intent)):
            if res.status_code != 200:
                failures.append(f"{name} -> {res.status_code}")

    print()
    print(f"429s: {len(rate_limited)}")
    if rate_limited:
        print("  ", sorted(set(rate_limited))[:10])
    print(f"failures: {len(failures)}")
    for f in failures[:15]:
        print("  ", f)
    ok = not failures and not rate_limited
    print("\nRESULT:", "ALL OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
