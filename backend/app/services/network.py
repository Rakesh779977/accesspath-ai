from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.config import settings


@lru_cache(maxsize=4)
def _load_network(path_string: str, modified_at: float) -> dict:
    path = Path(path_string)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload.get("nodes"), list) or not isinstance(payload.get("edges"), list):
        raise ValueError("Network JSON must contain 'nodes' and 'edges' arrays")
    node_ids = {node.get("id") for node in payload["nodes"]}
    if len(node_ids) != len(payload["nodes"]):
        raise ValueError("Network contains duplicate node IDs")
    for edge in payload["edges"]:
        if edge.get("source") not in node_ids or edge.get("target") not in node_ids:
            raise ValueError(f"Edge {edge.get('id')} references an unknown node")
    return payload


def get_network() -> dict:
    path = settings.resolved_network_path
    if not path.exists():
        raise FileNotFoundError(f"Network file not found: {path}")
    return _load_network(str(path), path.stat().st_mtime)


def clear_network_cache() -> None:
    _load_network.cache_clear()
