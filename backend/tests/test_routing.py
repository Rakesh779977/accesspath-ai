import json
from pathlib import Path

from app.services.routing import plan_route


NETWORK = json.loads((Path(__file__).parents[1] / "app/data/demo_network.json").read_text())


def test_wheelchair_route_excludes_stairs():
    result = plan_route(NETWORK, "gate", "sports", "wheelchair")
    assert result["node_ids"][0] == "gate"
    assert result["node_ids"][-1] == "sports"
    assert "library" not in result["node_ids"] or "e_library_science" not in [e["id"] for e in result["edges"]]
    assert all(not edge["tags"].get("steps") for edge in result["edges"])


def test_verified_blocked_edge_is_not_used():
    result = plan_route(NETWORK, "gate", "sports", "standard_walking", blocked_edge_ids={"e_gate_library"})
    assert "e_gate_library" not in [edge["id"] for edge in result["edges"]]


def test_strict_unknown_access_can_remove_paths():
    # The network still contains verified paths, but unknown wheelchair edges are not usable in strict mode.
    result = plan_route(NETWORK, "gate", "sports", "wheelchair", strict_unknown_access=True)
    assert result["node_ids"][0] == "gate"
    assert result["node_ids"][-1] == "sports"


def test_unknown_nodes_raise_key_error():
    try:
        plan_route(NETWORK, "missing", "sports", "wheelchair")
    except KeyError:
        return
    raise AssertionError("Expected KeyError for an unknown origin")


def test_standard_walking_can_choose_shorter_unlit_gravel_path():
    result = plan_route(NETWORK, "gate", "sports", "standard_walking")
    assert "e_cafe_sports" in [edge["id"] for edge in result["edges"]]


def test_wheelchair_profile_avoids_unknown_gravel_path():
    result = plan_route(NETWORK, "gate", "sports", "wheelchair")
    assert "e_cafe_sports" not in [edge["id"] for edge in result["edges"]]


def test_mobility_support_avoids_rougher_shortcut():
    result = plan_route(NETWORK, "gate", "sports", "mobility_support")
    assert "e_cafe_sports" not in [edge["id"] for edge in result["edges"]]


def test_verified_broken_ramp_report_excludes_segment_for_wheelchair():
    result = plan_route(
        NETWORK,
        "gate",
        "sports",
        "wheelchair",
        reported_hazards_by_edge={"e_gate_court": {"broken_ramp"}},
    )
    assert "e_gate_court" not in [edge["id"] for edge in result["edges"]]


def test_oneway_foot_edge_cannot_be_traversed_in_reverse():
    from app.services.routing import NoAccessibleRouteError

    network = {
        "nodes": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
        "edges": [{
            "id": "ab", "source": "a", "target": "b", "length_m": 20,
            "tags": {"oneway_foot": "yes", "surface": "concrete"},
        }],
    }
    assert plan_route(network, "a", "b", "standard_walking")["node_ids"] == ["a", "b"]
    try:
        plan_route(network, "b", "a", "standard_walking")
    except NoAccessibleRouteError:
        return
    raise AssertionError("Expected reverse travel on a one-way foot edge to fail")


def test_private_pedestrian_path_is_excluded():
    from app.services.routing import NoAccessibleRouteError

    network = {
        "nodes": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
        "edges": [{
            "id": "ab", "source": "a", "target": "b", "length_m": 20,
            "tags": {"access": "private", "surface": "concrete"},
        }],
    }
    try:
        plan_route(network, "a", "b", "standard_walking")
    except NoAccessibleRouteError:
        return
    raise AssertionError("Expected private pedestrian access to be excluded")


def test_blocked_path_cannot_be_reenabled_by_stair_assessment():
    from app.services.routing import NoAccessibleRouteError

    network = {
        "nodes": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
        "edges": [{
            "id": "ab", "source": "a", "target": "b", "length_m": 20,
            "tags": {"highway": "steps", "surface": "concrete"},
        }],
    }
    try:
        plan_route(network, "a", "b", "standard_walking",
                   reported_hazards_by_edge={"ab": {"blocked_path"}})
    except NoAccessibleRouteError:
        return
    raise AssertionError("Verified blocked paths must remain excluded")


def test_route_instructions_describe_turns_when_coordinates_exist():
    network = {
        "nodes": [
            {"id": "a", "name": "A", "lat": 0, "lon": 0},
            {"id": "b", "name": "B", "lat": 0, "lon": 0.001},
            {"id": "c", "name": "C", "lat": 0.001, "lon": 0.001},
        ],
        "edges": [
            {"id": "ab", "source": "a", "target": "b", "length_m": 100, "tags": {"name": "East Walk", "surface": "concrete"}},
            {"id": "bc", "source": "b", "target": "c", "length_m": 100, "tags": {"name": "North Walk", "surface": "concrete"}},
        ],
    }
    result = plan_route(network, "a", "c", "standard_walking")
    assert any("Turn left" in instruction for instruction in result["instructions"])
    assert any("heuristic estimate" in warning for warning in result["warnings"])


def test_attribute_coverage_is_profile_specific():
    network = {
        "nodes": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
        "edges": [{
            "id": "ab", "source": "a", "target": "b", "length_m": 20,
            "tags": {"wheelchair": "yes", "surface": "concrete", "width_m": 1.4, "incline_pct": 2},
        }],
    }
    wheelchair = plan_route(network, "a", "b", "wheelchair")
    low_vision = plan_route(network, "a", "b", "low_vision")
    assert wheelchair["data_coverage"] > low_vision["data_coverage"]