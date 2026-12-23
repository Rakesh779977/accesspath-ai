from app.services.network import _validate_network


def test_valid_network_passes_validation():
    payload = {
        "metadata": {"name": "test", "synthetic": True},
        "warnings": [],
        "nodes": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
        "edges": [
            {
                "id": "ab",
                "source": "a",
                "target": "b",
                "length_m": 12.5,
                "tags": {},
            }
        ],
    }
    assert _validate_network(payload) is payload


def test_duplicate_edge_ids_are_rejected():
    payload = {
        "metadata": {},
        "nodes": [{"id": "a"}, {"id": "b"}],
        "edges": [
            {"id": "same", "source": "a", "target": "b", "length_m": 10},
            {"id": "same", "source": "b", "target": "a", "length_m": 10},
        ],
    }
    try:
        _validate_network(payload)
    except ValueError as exc:
        assert "duplicate edge ID" in str(exc)
    else:
        raise AssertionError("Expected duplicate edge IDs to be rejected")


def test_non_positive_edge_length_is_rejected():
    payload = {
        "metadata": {},
        "nodes": [{"id": "a"}, {"id": "b"}],
        "edges": [{"id": "ab", "source": "a", "target": "b", "length_m": 0}],
    }
    try:
        _validate_network(payload)
    except ValueError as exc:
        assert "positive finite" in str(exc)
    else:
        raise AssertionError("Expected invalid edge length to be rejected")


def test_partial_geographic_coordinates_are_rejected():
    payload = {
        "metadata": {},
        "nodes": [{"id": "a", "lat": 17.0}, {"id": "b"}],
        "edges": [],
    }
    try:
        _validate_network(payload)
    except ValueError as exc:
        assert "both latitude and longitude" in str(exc)
    else:
        raise AssertionError("Expected incomplete geographic coordinates to be rejected")


def test_valid_network_with_imported_places_passes_validation():
    payload = {
        "metadata": {},
        "warnings": [],
        "nodes": [{"id": "a", "lat": 17.0, "lon": 78.0}],
        "edges": [],
        "places": [
            {
                "id": "osm:node:1",
                "name": "Clinic",
                "category": "healthcare",
                "subtype": "clinic",
                "lat": 17.0001,
                "lon": 78.0001,
                "route_node_id": "a",
                "connection_distance_m": 15.2,
                "connection_limit_m": 120.0,
                "location_kind": "point",
                "tags": {"wheelchair": "yes"},
            }
        ],
    }
    assert _validate_network(payload) is payload


def test_place_with_unknown_route_node_is_rejected():
    payload = {
        "metadata": {},
        "nodes": [{"id": "a"}],
        "edges": [],
        "places": [
            {
                "id": "clinic",
                "name": "Clinic",
                "category": "healthcare",
                "subtype": "clinic",
                "lat": 17.0,
                "lon": 78.0,
                "route_node_id": "missing",
                "connection_distance_m": 15,
                "connection_limit_m": 120,
                "location_kind": "point",
                "tags": {},
            }
        ],
    }
    try:
        _validate_network(payload)
    except ValueError as exc:
        assert "unknown route node" in str(exc)
    else:
        raise AssertionError("Expected unknown place route node to be rejected")

