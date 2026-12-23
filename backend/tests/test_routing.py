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
