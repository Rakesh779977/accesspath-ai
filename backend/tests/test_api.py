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



def test_nearest_network_node_snaps_explicit_coordinates(client, monkeypatch):
    import app.api

    monkeypatch.setattr(
        app.api,
        "get_network",
        lambda: {
            "nodes": [
                {"id": "n1", "name": "Junction", "lat": 17.0, "lon": 78.0},
                {"id": "n2", "name": "Other", "lat": 17.01, "lon": 78.01},
            ],
            "edges": [],
        },
    )
    response = client.get("/api/network/nearest", params={"lat": 17.0001, "lon": 78.0001})
    assert response.status_code == 200
    assert response.json()["node"]["id"] == "n1"
    assert response.json()["distance_m"] < 100


def test_nearest_network_node_rejects_far_snapping(client, monkeypatch):
    import app.api

    monkeypatch.setattr(
        app.api,
        "get_network",
        lambda: {"nodes": [{"id": "n1", "name": "Junction", "lat": 17.0, "lon": 78.0}], "edges": []},
    )
    response = client.get(
        "/api/network/nearest",
        params={"lat": 18.0, "lon": 79.0, "max_distance_m": 100},
    )
    assert response.status_code == 422


def test_expired_verified_report_does_not_affect_route(client, session_factory):
    from datetime import datetime, timedelta, timezone

    from app.models import ObstacleReport

    db = session_factory()
    try:
        db.add(
            ObstacleReport(
                edge_id="e_gate_court",
                category="blocked_path",
                description="A previously verified temporary obstruction.",
                status="verified",
                reviewed_at=datetime.now(timezone.utc) - timedelta(hours=73),
                review_note="Old field check; must expire.",
            )
        )
        db.commit()
    finally:
        db.close()

    response = client.post(
        "/api/routes/plan",
        json={
            "origin_id": "gate",
            "destination_id": "sports",
            "profile": "wheelchair",
        },
    )
    assert response.status_code == 200
    assert "e_gate_court" in [edge["id"] for edge in response.json()["edges"]]


def test_places_search_filters_by_query_category_and_link_status(client, monkeypatch):
    import app.api

    monkeypatch.setattr(
        app.api,
        "get_network",
        lambda: {
            "nodes": [{"id": "path-a", "name": "Path A"}],
            "edges": [],
            "places": [
                {
                    "id": "clinic-1", "name": "Central Clinic", "category": "healthcare",
                    "subtype": "clinic", "lat": 17.0, "lon": 78.0,
                    "route_node_id": "path-a", "connection_distance_m": 25.0,
                    "connection_limit_m": 120.0, "location_kind": "point", "tags": {},
                },
                {
                    "id": "toilet-1", "name": "Public Toilet", "category": "toilets",
                    "subtype": "public_toilets", "lat": 17.0, "lon": 78.0,
                    "route_node_id": None, "connection_distance_m": 500.0,
                    "connection_limit_m": 120.0, "location_kind": "point", "tags": {},
                },
            ],
        },
    )

    response = client.get("/api/places", params={"q": "clinic", "category": "healthcare"})
    assert response.status_code == 200
    assert [place["id"] for place in response.json()] == ["clinic-1"]

    unlinked = client.get("/api/places", params={"category": "toilets", "linked_only": "false"})
    assert unlinked.status_code == 200
    assert [place["id"] for place in unlinked.json()] == ["toilet-1"]


def test_places_endpoint_returns_empty_list_for_demo_network(client):
    response = client.get("/api/places")
    assert response.status_code == 200
    assert response.json() == []


def test_places_endpoint_rejects_unknown_category(client):
    response = client.get("/api/places", params={"category": "unknown"})
    assert response.status_code == 422

