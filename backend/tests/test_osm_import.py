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
