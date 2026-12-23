import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts/import_osm.py"
SPEC = importlib.util.spec_from_file_location("import_osm", SCRIPT)
assert SPEC and SPEC.loader
import_osm = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(import_osm)


def test_osm_builder_creates_walk_edges_and_coordinates():
    elements = [
        {"type": "node", "id": 1, "lat": 17.0, "lon": 78.0, "tags": {}},
        {"type": "node", "id": 2, "lat": 17.001, "lon": 78.001, "tags": {}},
        {"type": "way", "id": 20, "nodes": [1, 2], "tags": {"highway": "footway", "surface": "concrete", "wheelchair": "yes"}},
    ]
    graph = import_osm.build_graph(elements)
    assert len(graph["nodes"]) == 2
    assert len(graph["edges"]) == 1
    assert graph["edges"][0]["length_m"] > 0
    assert graph["metadata"]["license"] == "ODbL 1.0"



def test_osm_import_preserves_oneway_foot_and_excludes_private_ways():
    elements = [
        {"type": "node", "id": 1, "lat": 17.0, "lon": 78.0, "tags": {}},
        {"type": "node", "id": 2, "lat": 17.001, "lon": 78.001, "tags": {}},
        {"type": "node", "id": 3, "lat": 17.002, "lon": 78.002, "tags": {}},
        {
            "type": "way",
            "id": 20,
            "nodes": [1, 2],
            "tags": {"highway": "footway", "oneway:foot": "yes", "surface": "concrete"},
        },
        {
            "type": "way",
            "id": 21,
            "nodes": [2, 3],
            "tags": {"highway": "footway", "access": "private"},
        },
    ]
    graph = import_osm.build_graph(elements)
    assert len(graph["edges"]) == 1
    assert graph["edges"][0]["tags"]["oneway_foot"] == "yes"


def test_osm_imports_named_place_nodes_and_area_centroids():
    elements = [
        {"type": "node", "id": 1, "lat": 17.0, "lon": 78.0, "tags": {}},
        {"type": "node", "id": 2, "lat": 17.0005, "lon": 78.0005, "tags": {}},
        {"type": "way", "id": 20, "nodes": [1, 2], "tags": {"highway": "footway"}},
        {
            "type": "node", "id": 10, "lat": 17.0001, "lon": 78.0001,
            "tags": {"amenity": "clinic", "name": "Community Clinic", "wheelchair": "yes"},
        },
        {"type": "node", "id": 11, "lat": 17.001, "lon": 78.001, "tags": {}},
        {"type": "node", "id": 12, "lat": 17.001, "lon": 78.002, "tags": {}},
        {
            "type": "way", "id": 30, "nodes": [11, 12],
            "center": {"lat": 17.001, "lon": 78.0015},
            "tags": {"amenity": "hospital", "name": "City Hospital"},
        },
    ]

    graph = import_osm.build_graph(elements)
    places = {place["name"]: place for place in graph["places"]}

    assert places["Community Clinic"]["category"] == "healthcare"
    assert places["Community Clinic"]["route_node_id"] in {"1", "2"}
    assert places["Community Clinic"]["tags"]["wheelchair"] == "yes"
    assert places["City Hospital"]["location_kind"] == "mapped_area_centroid"
    assert places["City Hospital"]["lat"] == 17.001
    assert places["City Hospital"]["lon"] == 78.0015


def test_osm_import_supports_relation_places_and_unlinked_destinations():
    elements = [
        {"type": "node", "id": 1, "lat": 17.0, "lon": 78.0, "tags": {}},
        {"type": "node", "id": 2, "lat": 17.0005, "lon": 78.0005, "tags": {}},
        {"type": "way", "id": 20, "nodes": [1, 2], "tags": {"highway": "footway"}},
        {
            "type": "relation", "id": 40,
            "center": {"lat": 17.0002, "lon": 78.0002},
            "tags": {"public_transport": "station", "name": "Central Stop"},
        },
        {
            "type": "node", "id": 50, "lat": 17.02, "lon": 78.02,
            "tags": {"amenity": "pharmacy", "name": "Remote Pharmacy"},
        },
        {
            "type": "node", "id": 60, "lat": 17.0003, "lon": 78.0003,
            "tags": {"amenity": "toilets", "name": "Public Toilet"},
        },
    ]

    graph = import_osm.build_graph(elements)
    places = {place["name"]: place for place in graph["places"]}

    assert places["Central Stop"]["id"] == "osm:relation:40"
    assert places["Central Stop"]["category"] == "transport"
    assert places["Central Stop"]["route_node_id"] is not None
    assert places["Remote Pharmacy"]["category"] == "healthcare"
    assert places["Remote Pharmacy"]["route_node_id"] is None
    assert places["Public Toilet"]["category"] == "toilets"


def test_osm_import_classifies_bus_stops_as_transport():
    elements = [
        {"type": "node", "id": 1, "lat": 17.0, "lon": 78.0, "tags": {}},
        {"type": "node", "id": 2, "lat": 17.0005, "lon": 78.0005, "tags": {}},
        {"type": "way", "id": 20, "nodes": [1, 2], "tags": {"highway": "footway"}},
        {
            "type": "node", "id": 30, "lat": 17.0002, "lon": 78.0002,
            "tags": {"highway": "bus_stop", "name": "Main Road Stop"},
        },
        {
            "type": "node", "id": 31, "lat": 17.0003, "lon": 78.0003,
            "tags": {"amenity": "bus_station", "name": "Bus Terminal"},
        },
    ]
    places = {place["name"]: place for place in import_osm.build_graph(elements)["places"]}
    assert places["Main Road Stop"]["category"] == "transport"
    assert places["Bus Terminal"]["category"] == "transport"

