#!/usr/bin/env python3
"""Import a small OSM pedestrian network from an explicit bounding box.

Example: python scripts/import_osm.py --bbox 17.42 78.40 17.45 78.45 --out app/data/local_network.json
Coordinates are ordered south, west, north, east. Overpass usage policies apply.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import httpx

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def haversine_m(a: dict, b: dict) -> float:
    radius = 6_371_000
    lat1, lon1, lat2, lon2 = map(math.radians, [a["lat"], a["lon"], b["lat"], b["lon"]])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return radius * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def parse_width(value):
    if not value:
        return None
    try:
        return float(str(value).replace("m", "").strip())
    except ValueError:
        return None


def build_graph(elements: list[dict]) -> dict:
    nodes = {str(item["id"]): item for item in elements if item.get("type") == "node"}
    ways = [item for item in elements if item.get("type") == "way"]
    used_node_ids = set()
    edges = []
    warnings = ["OSM accessibility tags can be missing or stale; imported data is not field verified."]
    for way in ways:
        tags = way.get("tags", {})
        highway = tags.get("highway", "")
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
            edges.append({
                "id": edge_id,
                "source": left,
                "target": right,
                "length_m": round(haversine_m(source, target), 1),
                "tags": edge_tags,
            })
    output_nodes = []
    for node_id in sorted(used_node_ids):
        node = nodes[node_id]
        output_nodes.append({
            "id": node_id,
            "name": node.get("tags", {}).get("name") or f"Path node {node_id}",
            "lat": node["lat"],
            "lon": node["lon"],
            "tags": node.get("tags", {}),
        })
    return {
        "metadata": {
            "name": "OpenStreetMap pedestrian graph",
            "version": 1,
            "synthetic": False,
            "source": "OpenStreetMap contributors",
            "license": "ODbL 1.0",
            "coordinate_system": "WGS84",
        },
        "warnings": warnings,
        "nodes": output_nodes,
        "edges": edges,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("SOUTH", "WEST", "NORTH", "EAST"))
    parser.add_argument("--out", type=Path, default=Path("app/data/local_network.json"))
    args = parser.parse_args()
    south, west, north, east = args.bbox
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
        parser.error("Invalid bounding box")
    query = f'[out:json][timeout:60];(way["highway"~"footway|pedestrian|path|steps|living_street|corridor"]({south},{west},{north},{east}););(._;>;);out body;'
    print("Requesting a small pedestrian network from Overpass. Please respect usage policies.")
    response = httpx.post(OVERPASS_URL, data={"data": query}, timeout=90.0)
    response.raise_for_status()
    graph = build_graph(response.json().get("elements", []))
    if not graph["nodes"] or not graph["edges"]:
        raise SystemExit("No pedestrian edges found in this bounding box")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(graph, indent=2), encoding="utf-8")
    print(f"Wrote {len(graph['nodes'])} nodes and {len(graph['edges'])} edges to {args.out}")
    print("Review and field-verify the imported accessibility attributes before using the graph.")


if __name__ == "__main__":
    main()
