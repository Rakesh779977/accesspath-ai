#!/usr/bin/env python3
"""Import a small pedestrian graph and nearby public destinations from OSM.

Example:
  python scripts/import_osm.py --bbox 17.42 78.40 17.45 78.45 --out app/data/local_network.json

Coordinates are ordered south, west, north, east. Overpass usage policies apply.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import httpx

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
MAX_PLACE_CONNECTOR_M = 120.0
PEDESTRIAN_HIGHWAYS = {
    "footway",
    "pedestrian",
    "path",
    "steps",
    "living_street",
    "corridor",
}
POI_TAGS = {
    "amenity": {
        "hospital", "clinic", "doctors", "dentist", "pharmacy", "toilets",
        "school", "college", "university", "library", "community_centre",
        "social_facility", "cafe", "restaurant", "food_court", "bus_station",
    },
    "healthcare": {"hospital", "clinic", "doctor", "dentist", "pharmacy"},
    "public_transport": {"station", "platform", "stop_area", "stop_position"},
    "highway": {"bus_stop"},
    "railway": {"station", "halt"},
    "tourism": {"hotel", "hostel", "museum", "attraction", "information"},
    "leisure": {"park", "sports_centre"},
    "shop": {"supermarket", "convenience", "mall"},
}


def haversine_m(a: dict[str, float], b: dict[str, float]) -> float:
    radius = 6_371_000
    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [a["lat"], a["lon"], b["lat"], b["lon"]],
    )
    delta_lat, delta_lon = lat2 - lat1, lon2 - lon1
    value = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    )
    return radius * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def parse_width(value: Any) -> float | None:
    if not value:
        return None
    try:
        return float(str(value).replace("m", "").strip())
    except ValueError:
        return None


def _classify_place(tags: dict[str, Any]) -> tuple[str, str] | None:
    for key in ("amenity", "healthcare", "public_transport", "railway", "highway", "tourism", "leisure", "shop"):
        value = tags.get(key)
        if value in POI_TAGS.get(key, set()):
            if key == "amenity":
                if value in {"hospital", "clinic", "doctors", "dentist", "pharmacy"}:
                    return "healthcare", str(value)
                if value == "toilets":
                    return "toilets", "public_toilets"
                if value == "bus_station":
                    return "transport", "bus_station"
                if value in {"school", "college", "university"}:
                    return "education", str(value)
                if value in {"library", "community_centre", "social_facility"}:
                    return "community", str(value)
                return "food_drink", str(value)
            category = {
                "healthcare": "healthcare",
                "public_transport": "transport",
                "railway": "transport",
                "highway": "transport",
                "tourism": "visitor_destination",
                "leisure": "leisure",
                "shop": "shopping",
            }[key]
            return category, str(value)
    return None


def _element_point(element: dict[str, Any], nodes: dict[str, dict]) -> dict[str, float] | None:
    if element.get("type") == "node":
        if element.get("lat") is None or element.get("lon") is None:
            return None
        return {"lat": float(element["lat"]), "lon": float(element["lon"])}

    center = element.get("center")
    if isinstance(center, dict) and center.get("lat") is not None and center.get("lon") is not None:
        return {"lat": float(center["lat"]), "lon": float(center["lon"])}

    refs = [str(ref) for ref in element.get("nodes", [])]
    coordinates = [
        nodes[ref]
        for ref in refs
        if ref in nodes and nodes[ref].get("lat") is not None and nodes[ref].get("lon") is not None
    ]
    if not coordinates:
        return None
    return {
        "lat": sum(float(node["lat"]) for node in coordinates) / len(coordinates),
        "lon": sum(float(node["lon"]) for node in coordinates) / len(coordinates),
    }


def _build_places(
    elements: list[dict],
    nodes: dict[str, dict],
    path_nodes: list[dict],
) -> list[dict]:
    places = []
    for element in elements:
        element_type = element.get("type")
        if element_type not in {"node", "way", "relation"}:
            continue
        tags = element.get("tags") or {}
        classification = _classify_place(tags)
        if classification is None:
            continue
        point = _element_point(element, nodes)
        if point is None or not path_nodes:
            continue

        category, subtype = classification
        closest = min(
            path_nodes,
            key=lambda node: haversine_m(point, {"lat": node["lat"], "lon": node["lon"]}),
        )
        exact_connector_distance = haversine_m(
            point, {"lat": closest["lat"], "lon": closest["lon"]}
        )
        connector_distance = round(exact_connector_distance, 1)
        display_name = (
            tags.get("name")
            or tags.get("brand")
            or tags.get("operator")
            or f"{subtype.replace('_', ' ').title()} (unnamed)"
        )
        place_tags = {
            key: tags[key]
            for key in (
                "wheelchair",
                "entrance",
                "opening_hours",
                "operator",
                "level",
                "access",
                "fee",
            )
            if tags.get(key) is not None
        }
        places.append(
            {
                "id": f"osm:{element_type}:{element['id']}",
                "name": str(display_name),
                "category": category,
                "subtype": subtype,
                "lat": point["lat"],
                "lon": point["lon"],
                "route_node_id": closest["id"] if exact_connector_distance <= MAX_PLACE_CONNECTOR_M else None,
                "connection_distance_m": connector_distance,
                "connection_limit_m": MAX_PLACE_CONNECTOR_M,
                "location_kind": "point" if element_type == "node" else "mapped_area_centroid",
                "tags": place_tags,
            }
        )
    return sorted(places, key=lambda place: (place["category"], place["name"].casefold(), place["id"]))


def build_graph(elements: list[dict]) -> dict:
    nodes = {
        str(item["id"]): item
        for item in elements
        if item.get("type") == "node" and "id" in item
    }
    ways = [item for item in elements if item.get("type") == "way"]
    used_node_ids = set()
    edges = []
    warnings = [
        "OSM accessibility tags can be missing or stale; imported data is not field verified.",
        "Place-to-path links are approximate nearest-node connections, not surveyed entrances.",
    ]

    for way in ways:
        tags = way.get("tags", {})
        highway = tags.get("highway", "")
        if highway not in PEDESTRIAN_HIGHWAYS:
            continue
        if tags.get("foot") in {"no", "private"} or tags.get("access") in {"no", "private"}:
            continue
        refs = [str(ref) for ref in way.get("nodes", [])]
        for left, right in zip(refs, refs[1:], strict=False):
            if left not in nodes or right not in nodes:
                continue
            source, target = nodes[left], nodes[right]
            used_node_ids.update((left, right))
            edge_tags = {
                "highway": highway,
                "surface": tags.get("surface", "unknown"),
                "smoothness": tags.get("smoothness"),
                "wheelchair": tags.get("wheelchair"),
                "steps": highway == "steps",
                "incline": tags.get("incline"),
                "width_m": parse_width(tags.get("width")),
                "lit": tags.get("lit"),
                "tactile_paving": tags.get("tactile_paving"),
                "curb_ramp": tags.get("kerb") in {"lowered", "flush"} if tags.get("kerb") else None,
                "crossing": tags.get("crossing"),
                "elevator": tags.get("elevator") == "yes" or highway == "elevator",
                "oneway_foot": tags.get("oneway:foot"),
                "name": tags.get("name"),
            }
            edge_id = f"way{way['id']}_{left}_{right}"
            edges.append(
                {
                    "id": edge_id,
                    "source": left,
                    "target": right,
                    "length_m": round(haversine_m(source, target), 1),
                    "tags": edge_tags,
                }
            )

    output_nodes = []
    for node_id in sorted(used_node_ids):
        node = nodes[node_id]
        output_nodes.append(
            {
                "id": node_id,
                "name": node.get("tags", {}).get("name") or f"Path node {node_id}",
                "lat": node["lat"],
                "lon": node["lon"],
                "tags": node.get("tags", {}),
            }
        )

    places = _build_places(elements, nodes, output_nodes)
    if places and not any(place["route_node_id"] for place in places):
        warnings.append("No imported destination is close enough to the pedestrian graph for route planning.")

    return {
        "metadata": {
            "name": "OpenStreetMap pedestrian graph",
            "version": 2,
            "synthetic": False,
            "source": "OpenStreetMap contributors",
            "license": "ODbL 1.0",
            "coordinate_system": "WGS84",
            "place_connector_limit_m": MAX_PLACE_CONNECTOR_M,
        },
        "warnings": warnings,
        "nodes": output_nodes,
        "edges": edges,
        "places": places,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        required=True,
        metavar=("SOUTH", "WEST", "NORTH", "EAST"),
    )
    parser.add_argument("--out", type=Path, default=Path("app/data/local_network.json"))
    args = parser.parse_args()
    south, west, north, east = args.bbox
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        parser.error("Invalid bounding box")

    bbox = f"({south},{west},{north},{east})"
    query = f"""
    [out:json][timeout:60];
    (
      way["highway"~"footway|pedestrian|path|steps|living_street|corridor"]{bbox};
      nwr["amenity"~"hospital|clinic|doctors|dentist|pharmacy|toilets|school|college|university|library|community_centre|social_facility|cafe|restaurant|food_court|bus_station"]{bbox};
      nwr["healthcare"~"hospital|clinic|doctor|dentist|pharmacy"]{bbox};
      nwr["public_transport"~"station|platform|stop_area|stop_position"]{bbox};
      node["highway"="bus_stop"]{bbox};
      nwr["railway"~"station|halt"]{bbox};
      nwr["tourism"~"hotel|hostel|museum|attraction|information"]{bbox};
      nwr["leisure"~"park|sports_centre"]{bbox};
      nwr["shop"~"supermarket|convenience|mall"]{bbox};
    );
    (._;>;);
    out center;
    """
    print("Requesting pedestrian paths and public destinations from Overpass. Respect usage policies.")
    response = httpx.post(OVERPASS_URL, data={"data": query}, timeout=90.0)
    response.raise_for_status()
    graph = build_graph(response.json().get("elements", []))
    if not graph["nodes"] or not graph["edges"]:
        raise SystemExit("No pedestrian edges found in this bounding box")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(graph, indent=2), encoding="utf-8")
    linked_places = sum(bool(place["route_node_id"]) for place in graph["places"])
    print(
        f"Wrote {len(graph['nodes'])} path nodes, {len(graph['edges'])} edges, "
        f"and {len(graph['places'])} places ({linked_places} route-linked) to {args.out}"
    )
    print("Verify destination entrances and all accessibility attributes before relying on routes.")


if __name__ == "__main__":
    main()
