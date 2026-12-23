def test_health_and_metadata(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert "demo_network" in client.get("/api/meta").json()


def test_network_and_route(client):
    network = client.get("/api/network")
    assert network.status_code == 200
    response = client.post("/api/routes/plan", json={
        "origin_id": "gate",
        "destination_id": "sports",
        "profile": "wheelchair",
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["distance_m"] > 0
    assert payload["node_ids"][0] == "gate"
    assert payload["node_ids"][-1] == "sports"
    assert payload["warnings"]


def test_obstacle_report_starts_pending(client):
    response = client.post("/api/reports", json={
        "edge_id": "e_gate_library",
        "category": "blocked_path",
        "description": "Temporary construction barrier blocks the path.",
    })
    assert response.status_code == 201
    assert response.json()["status"] == "pending"


def test_verified_blocked_report_changes_accessible_route(client):
    from app.config import settings

    previous_key = settings.admin_api_key
    object.__setattr__(settings, "admin_api_key", "test-admin-secret")
    try:
        report = client.post("/api/reports", json={
            "edge_id": "e_gate_court",
            "category": "blocked_path",
            "description": "A confirmed temporary barrier blocks this walkway.",
        }).json()
        review = client.post(
            f"/api/reports/{report['id']}/review",
            headers={"X-Admin-Key": "test-admin-secret"},
            json={"status": "verified", "review_note": "Confirmed for automated test."},
        )
        assert review.status_code == 200
        route = client.post("/api/routes/plan", json={
            "origin_id": "gate",
            "destination_id": "sports",
            "profile": "wheelchair",
        })
        assert route.status_code == 200
        assert "e_gate_court" not in [edge["id"] for edge in route.json()["edges"]]
    finally:
        object.__setattr__(settings, "admin_api_key", previous_key)
