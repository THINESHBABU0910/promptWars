"""Pairing codes and caregiver alerts."""


def test_create_and_claim_link(client, profile):
    code_res = client.post("/api/link/code", json={"profile_id": profile["id"]})
    assert code_res.status_code == 200
    link = code_res.json()
    assert len(link["code"]) == 6
    assert link["status"] == "pending"

    cg = client.post(
        "/api/profile",
        json={
            "substance": "alcohol",
            "days_sober": 0,
            "support_person": "Caregiver Test",
            "mode": "caregiver",
        },
    ).json()

    claim = client.post(
        "/api/link/claim",
        json={"code": link["code"], "caregiver_profile_id": cg["id"]},
    )
    assert claim.status_code == 200
    assert claim.json()["status"] == "active"
    assert claim.json()["caregiver_profile_id"] == cg["id"]


def test_sos_creates_alert_for_linked_caregiver(client, profile, mock_gemini):
    code = client.post("/api/link/code", json={"profile_id": profile["id"]}).json()["code"]
    cg = client.post(
        "/api/profile",
        json={
            "substance": "alcohol",
            "days_sober": 0,
            "support_person": "Alert CG",
            "mode": "caregiver",
        },
    ).json()
    client.post("/api/link/claim", json={"code": code, "caregiver_profile_id": cg["id"]})

    sos = client.post(
        "/api/sos",
        json={"profile_id": profile["id"], "intensity": 5, "note": "hard urge"},
    )
    assert sos.status_code == 200

    alerts = client.get(f"/api/link/alerts/{cg['id']}")
    assert alerts.status_code == 200
    data = alerts.json()
    assert len(data) >= 1
    assert data[0]["kind"] == "sos"
    # Privacy: note text must not appear in alert body
    assert "hard urge" not in data[0]["body"]


def test_rich_demo_seed(client):
    res = client.post("/api/profile/demo/seed", json={})
    assert res.status_code == 200
    recovery = res.json()
    link = client.get(f"/api/link/status/{recovery['id']}")
    assert link.status_code == 200
    body = link.json()
    assert body is not None
    assert body["status"] == "active"
    assert body["caregiver_profile_id"]
