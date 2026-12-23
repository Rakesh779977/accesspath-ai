from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from app.config import settings


def _validate_network(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Network JSON must be an object")
    if not isinstance(payload.get("nodes"), list) or not isinstance(payload.get("edges"), list):
        raise ValueError("Network JSON must contain 'nodes' and 'edges' arrays")
    if not isinstance(payload.get("metadata", {}), dict):
        raise ValueError("Network metadata must be an object")
    if not isinstance(payload.get("warnings", []), list):
        raise ValueError("Network warnings must be an array")

    node_ids: set[str] = set()
    for node in payload["nodes"]:
        if not isinstance(node, dict):
            raise ValueError("Every network node must be an object")
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("Every network node must have a non-empty string ID")
        if node_id in node_ids:
            raise ValueError(f"Network contains duplicate node ID: {node_id}")
        node_ids.add(node_id)
        if not isinstance(node.get("tags", {}), dict):
            raise ValueError(f"Node {node_id} tags must be an object")
        for coordinate in ("lat", "lon", "x", "y"):
            value = node.get(coordinate)
            if value is not None and (not isinstance(value, (int, float)) or not math.isfinite(value)):
                raise ValueError(f"Node {node_id} has an invalid {coordinate} coordinate")
        if (node.get("lat") is None) != (node.get("lon") is None):
            raise ValueError(f"Node {node_id} must provide both latitude and longitude")

    edge_ids: set[str] = set()
    for edge in payload["edges"]:
        if not isinstance(edge, dict):
            raise ValueError("Every network edge must be an object")
        edge_id = edge.get("id")
        if not isinstance(edge_id, str) or not edge_id.strip():
            raise ValueError("Every network edge must have a non-empty string ID")
        if edge_id in edge_ids:
            raise ValueError(f"Network contains duplicate edge ID: {edge_id}")
        edge_ids.add(edge_id)
        if edge.get("source") not in node_ids or edge.get("target") not in node_ids:
            raise ValueError(f"Edge {edge_id} references an unknown node")
        try:
            length = float(edge.get("length_m"))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Edge {edge_id} has an invalid length") from exc
        if not math.isfinite(length) or length <= 0:
            raise ValueError(f"Edge {edge_id} length must be a positive finite number")
        if not isinstance(edge.get("tags", {}), dict):
            raise ValueError(f"Edge {edge_id} tags must be an object")

    places = payload.get("places", [])
    if not isinstance(places, list):
        raise ValueError("Network places must be an array")
    place_ids: set[str] = set()
    allowed_categories = {
        "healthcare", "toilets", "education", "community", "food_drink",
        "transport", "visitor_destination", "leisure", "shopping",
    }
    for place in places:
        if not isinstance(place, dict):
            raise ValueError("Every network place must be an object")
        place_id = place.get("id")
        if not isinstance(place_id, str) or not place_id.strip():
            raise ValueError("Every network place must have a non-empty string ID")
        if place_id in place_ids:
            raise ValueError(f"Network contains duplicate place ID: {place_id}")
        place_ids.add(place_id)
        if not isinstance(place.get("name"), str) or not place["name"].strip():
            raise ValueError(f"Place {place_id} must have a non-empty name")
        category = place.get("category")
        if not isinstance(category, str) or category not in allowed_categories:
            raise ValueError(f"Place {place_id} has an unsupported category")
        if not isinstance(place.get("subtype"), str) or not place["subtype"].strip():
            raise ValueError(f"Place {place_id} must have a subtype")
        for coordinate, lower, upper in (("lat", -90, 90), ("lon", -180, 180)):
            value = place.get(coordinate)
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
                or not lower <= value <= upper
            ):
                raise ValueError(f"Place {place_id} has an invalid {coordinate} coordinate")
        route_node_id = place.get("route_node_id")
        if route_node_id is not None and (
            not isinstance(route_node_id, str) or route_node_id not in node_ids
        ):
            raise ValueError(f"Place {place_id} references an unknown route node")
        for field, allow_zero in (("connection_distance_m", True), ("connection_limit_m", False)):
            value = place.get(field)
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
                or (value < 0 if allow_zero else value <= 0)
            ):
                raise ValueError(f"Place {place_id} has an invalid {field}")
        if place.get("location_kind") not in {"point", "mapped_area_centroid"}:
            raise ValueError(f"Place {place_id} has an invalid location_kind")
        if not isinstance(place.get("tags", {}), dict):
            raise ValueError(f"Place {place_id} tags must be an object")

    return payload


@lru_cache(maxsize=4)
def _load_network(path_string: str, modified_at: float) -> dict:
    path = Path(path_string)
    payload = json.loads(path.read_text(encoding="utf-8"))
    return _validate_network(payload)


def get_network() -> dict:
    path = settings.resolved_network_path
    if not path.exists():
        raise FileNotFoundError(f"Network file not found: {path}")
    return _load_network(str(path), path.stat().st_mtime)


def clear_network_cache() -> None:
    _load_network.cache_clear()
