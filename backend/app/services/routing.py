from __future__ import annotations

import heapq
import math
from collections import defaultdict


PROFILE_CONFIG = {
    "wheelchair": {
        "speed_m_min": 55,
        "max_incline_pct": 8.0,
        "min_width_m": 0.85,
        "unknown_penalty": 3.0,
        "surface_penalties": {"gravel": 1.25, "cobblestone": 2.2, "paving_stones": 1.15, "sand": 3.0, "dirt": 1.8, "mud": 5.0},
    },
    "low_vision": {
        "speed_m_min": 65,
        "max_incline_pct": 18.0,
        "min_width_m": 0.7,
        "unknown_penalty": 2.2,
        "surface_penalties": {"gravel": 1.25, "cobblestone": 1.5, "sand": 1.8, "dirt": 1.5, "mud": 2.5},
    },
    "mobility_support": {
        "speed_m_min": 50,
        "max_incline_pct": 10.0,
        "min_width_m": 0.75,
        "unknown_penalty": 2.5,
        "surface_penalties": {"gravel": 1.8, "cobblestone": 2.0, "sand": 2.8, "dirt": 1.9, "mud": 4.5},
    },
    "standard_walking": {
        "speed_m_min": 75,
        "max_incline_pct": 25.0,
        "min_width_m": 0.0,
        "unknown_penalty": 1.25,
        "surface_penalties": {"gravel": 1.1, "cobblestone": 1.2, "sand": 1.4, "dirt": 1.2, "mud": 2.0},
    },
}


PROFILE_COVERAGE_FIELDS = {
    "wheelchair": (("wheelchair",), ("surface",), ("smoothness",), ("incline_pct", "incline"), ("width_m", "width"), ("curb_ramp",)),
    "low_vision": (("lit",), ("tactile_paving",), ("crossing",), ("surface",), ("smoothness",)),
    "mobility_support": (("surface",), ("smoothness",), ("incline_pct", "incline"), ("width_m", "width"), ("steps",)),
    "standard_walking": (("surface",), ("smoothness",), ("foot",), ("lit",)),
}


def _known_attribute(tags: dict, aliases: tuple[str, ...]) -> bool:
    for alias in aliases:
        value = tags.get(alias)
        if value is not None and not (isinstance(value, str) and value.strip().lower() in {"", "unknown", "unmapped"}):
            return True
    return False


def _bearing(start: dict, end: dict) -> float | None:
    if all(key in start and key in end for key in ("lat", "lon")):
        lat1 = math.radians(float(start["lat"]))
        lat2 = math.radians(float(end["lat"]))
        delta_lon = math.radians(float(end["lon"]) - float(start["lon"]))
        x = math.sin(delta_lon) * math.cos(lat2)
        y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(delta_lon)
        return (math.degrees(math.atan2(x, y)) + 360) % 360
    if all(key in start and key in end for key in ("x", "y")):
        dx = float(end["x"]) - float(start["x"])
        dy = float(start["y"]) - float(end["y"])
        return (math.degrees(math.atan2(dx, dy)) + 360) % 360
    return None


def _maneuver(incoming: float, outgoing: float) -> str:
    delta = (outgoing - incoming + 540) % 360 - 180
    if abs(delta) <= 30:
        return "Continue straight"
    if abs(delta) >= 150:
        return "Turn around"
    if delta > 0:
        return "Bear right" if delta < 60 else "Turn right"
    return "Bear left" if delta > -60 else "Turn left"


def _cardinal(bearing: float) -> str:
    directions = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
    return directions[round(bearing / 45) % 8]


class NoAccessibleRouteError(Exception):
    pass


def _as_bool(value):
    if value is True or value == "yes" or value == "designated":
        return True
    if value is False or value == "no":
        return False
    return None


def _edge_assessment(
    edge: dict,
    profile: str,
    avoid_unlit: bool,
    strict_unknown_access: bool,
    reported_hazards: set[str] | None = None,
):
    cfg = PROFILE_CONFIG[profile]
    tags = edge.get("tags") or {}
    reported_hazards = reported_hazards or set()
    reasons: list[str] = []
    warnings: list[str] = []
    multiplier = 1.0
    hard_exclude = False

    if "blocked_path" in reported_hazards:
        hard_exclude = True
        reasons.append("human-verified blocked path report")
    if profile in {"wheelchair", "mobility_support"} and "broken_ramp" in reported_hazards:
        hard_exclude = True
        reasons.append("human-verified broken ramp report")
    if profile in {"wheelchair", "mobility_support"} and "stairs" in reported_hazards:
        hard_exclude = True
        reasons.append("human-verified stairs report")
    if profile in {"wheelchair", "mobility_support"} and "steep_slope" in reported_hazards:
        hard_exclude = True
        reasons.append("human-verified steep slope report")
    if profile in {"wheelchair", "mobility_support"} and "poor_surface" in reported_hazards:
        multiplier *= 2.2
        warnings.append("A human-verified poor-surface report is attached to this segment")
    if profile == "low_vision" and "poor_lighting" in reported_hazards:
        if avoid_unlit:
            hard_exclude = True
            reasons.append("human-verified poor-lighting report")
        else:
            multiplier *= 1.8
            warnings.append("A human-verified poor-lighting report is attached to this segment")
    if profile == "low_vision" and "no_tactile_paving" in reported_hazards:
        multiplier *= 1.5
        warnings.append("A human-verified missing tactile-paving report is attached to this segment")

    steps = _as_bool(tags.get("steps"))
    if tags.get("highway") == "steps" or steps is True:
        hard_exclude = hard_exclude or profile in {"wheelchair", "mobility_support"}
        if not hard_exclude:
            multiplier *= 2.0
            warnings.append("A stair segment is included")
        reasons.append("stairs")

    if tags.get("access") in {"no", "private"} or tags.get("foot") in {"no", "private"}:
        hard_exclude = True
        reasons.append("pedestrian access is prohibited or private")

    wheelchair = _as_bool(tags.get("wheelchair"))
    if profile == "wheelchair" and wheelchair is False:
        hard_exclude = True
        reasons.append("tagged as not wheelchair accessible")
    elif profile == "wheelchair" and wheelchair is None:
        if strict_unknown_access:
            hard_exclude = True
            reasons.append("wheelchair access unknown (strict mode)")
        else:
            multiplier *= cfg["unknown_penalty"]
            warnings.append("Wheelchair access is not verified on this segment")

    incline = tags.get("incline_pct")
    if incline is None:
        incline_text = tags.get("incline")
        if isinstance(incline_text, str) and incline_text.endswith("%"):
            try:
                incline = abs(float(incline_text[:-1]))
            except ValueError:
                incline = None
    try:
        incline_value = abs(float(incline)) if incline is not None else None
    except (TypeError, ValueError):
        incline_value = None
    if incline_value is not None:
        if incline_value > cfg["max_incline_pct"]:
            hard_exclude = True
            reasons.append(f"slope {incline_value:g}% exceeds profile limit")
        elif incline_value > cfg["max_incline_pct"] * 0.65:
            multiplier *= 1.35
            warnings.append("Steepness may require additional effort")
    else:
        multiplier *= 1.12

    width = tags.get("width_m")
    if width is not None:
        try:
            if float(width) < cfg["min_width_m"]:
                hard_exclude = True
                reasons.append("path is narrower than the profile threshold")
        except (TypeError, ValueError):
            multiplier *= 1.1
    elif profile == "wheelchair":
        multiplier *= 1.15

    surface = str(tags.get("surface", "unknown")).lower()
    multiplier *= cfg["surface_penalties"].get(surface, 1.0)
    if surface in {"unknown", ""}:
        multiplier *= 1.1
        warnings.append("Path surface is unknown")

    if profile == "wheelchair":
        curb_ramp = _as_bool(tags.get("curb_ramp"))
        if tags.get("crossing") and curb_ramp is False:
            multiplier *= 2.0
            warnings.append("Crossing is tagged without a curb ramp")
        elif tags.get("crossing") and curb_ramp is None:
            multiplier *= 1.2
            warnings.append("Curb-ramp information is missing at a crossing")

    if profile == "low_vision":
        tactile = _as_bool(tags.get("tactile_paving"))
        if tactile is False:
            multiplier *= 1.35
            warnings.append("No tactile paving is tagged")
        elif tactile is None:
            multiplier *= 1.15
            warnings.append("Tactile-paving information is missing")
        lit = _as_bool(tags.get("lit"))
        if lit is False and avoid_unlit:
            hard_exclude = True
            reasons.append("unlit segment excluded by preference")
        elif lit is False:
            multiplier *= 1.35
            warnings.append("Segment is tagged as unlit")
        elif lit is None:
            multiplier *= 1.15
            warnings.append("Lighting information is missing")

    if tags.get("smoothness") in {"bad", "very_bad", "horrible", "very_horrible", "impassable"}:
        if profile in {"wheelchair", "mobility_support"}:
            hard_exclude = True
            reasons.append("surface smoothness is unsuitable")
        else:
            multiplier *= 1.8
            warnings.append("Surface smoothness may be poor")

    return {
        "excluded": hard_exclude,
        "multiplier": multiplier,
        "reasons": reasons,
        "warnings": warnings,
    }


def plan_route(
    network: dict,
    origin_id: str,
    destination_id: str,
    profile: str,
    blocked_edge_ids: set[str] | None = None,
    avoid_unlit: bool = False,
    strict_unknown_access: bool = False,
    reported_hazards_by_edge: dict[str, set[str]] | None = None,
) -> dict:
    if profile not in PROFILE_CONFIG:
        raise ValueError("Unsupported navigation profile")
    nodes = {node["id"]: node for node in network["nodes"]}
    if origin_id not in nodes or destination_id not in nodes:
        raise KeyError("Origin or destination does not exist in this network")
    if origin_id == destination_id:
        raise NoAccessibleRouteError("Origin and destination are the same")

    blocked_edge_ids = blocked_edge_ids or set()
    reported_hazards_by_edge = reported_hazards_by_edge or {}
    adjacency: dict[str, list[tuple[str, float, dict]]] = defaultdict(list)
    excluded_count = 0
    assessment_by_id = {}

    for edge in network["edges"]:
        edge_id = edge["id"]
        if edge_id in blocked_edge_ids or (edge.get("tags") or {}).get("blocked") is True:
            assessment_by_id[edge_id] = {"excluded": True, "reasons": ["verified blocked-path report"], "warnings": []}
            excluded_count += 1
            continue
        assessment = _edge_assessment(
            edge,
            profile,
            avoid_unlit,
            strict_unknown_access,
            reported_hazards_by_edge.get(edge_id, set()),
        )
        assessment_by_id[edge_id] = assessment
        if assessment["excluded"]:
            excluded_count += 1
            continue
        length = max(float(edge.get("length_m", 1)), 1.0)
        cost = length * assessment["multiplier"]
        source, target = edge["source"], edge["target"]
        oneway_foot = str((edge.get("tags") or {}).get("oneway_foot", "")).strip().lower()
        if oneway_foot in {"-1", "reverse"}:
            adjacency[target].append((source, cost, edge))
        else:
            adjacency[source].append((target, cost, edge))
            if oneway_foot not in {"yes", "true", "1"}:
                adjacency[target].append((source, cost, edge))

    distances = {origin_id: 0.0}
    previous: dict[str, tuple[str, dict]] = {}
    queue = [(0.0, origin_id)]
    while queue:
        current_cost, current = heapq.heappop(queue)
        if current_cost != distances.get(current):
            continue
        if current == destination_id:
            break
        for neighbor, edge_cost, edge in adjacency[current]:
            new_cost = current_cost + edge_cost
            if new_cost < distances.get(neighbor, math.inf):
                distances[neighbor] = new_cost
                previous[neighbor] = (current, edge)
                heapq.heappush(queue, (new_cost, neighbor))

    if destination_id not in distances:
        raise NoAccessibleRouteError("No route satisfies the selected accessibility constraints")

    path_nodes = [destination_id]
    path_edges = []
    cursor = destination_id
    while cursor != origin_id:
        prior, edge = previous[cursor]
        path_edges.append(edge)
        path_nodes.append(prior)
        cursor = prior
    path_nodes.reverse()
    path_edges.reverse()

    selected_assessments = [assessment_by_id[edge["id"]] for edge in path_edges]
    warnings = list(dict.fromkeys(
        warning for assessment in selected_assessments for warning in assessment.get("warnings", [])
    ))
    warnings.extend(network.get("warnings", []))
    if network.get("metadata", {}).get("synthetic"):
        warnings.append("Synthetic demo network: this route is illustrative and must not be used for travel")

    selected_tags = [edge.get("tags", {}) for edge in path_edges]
    relevant_fields = PROFILE_COVERAGE_FIELDS[profile]
    known_count = sum(
        1
        for tags in selected_tags
        for aliases in relevant_fields
        if _known_attribute(tags, aliases)
    )
    total_fields = len(path_edges) * len(relevant_fields)
    data_coverage = round((known_count / total_fields) * 100, 1) if total_fields else 0.0
    if data_coverage >= 80:
        coverage_label = "High mapped attribute coverage"
    elif data_coverage >= 40:
        coverage_label = "Partial mapped attribute coverage"
    else:
        coverage_label = "Limited mapped attribute coverage"

    distance = sum(float(edge.get("length_m", 0)) for edge in path_edges)
    speed = PROFILE_CONFIG[profile]["speed_m_min"]
    estimated_minutes = max(1, math.ceil(distance / speed))
    warnings.append("Travel time is a heuristic estimate; crossings, delays and rest breaks are not modelled.")
    instructions = [f"Start at {nodes[origin_id]['name']}."]
    for index, edge in enumerate(path_edges):
        source_node = nodes[path_nodes[index]]
        target_node = nodes[path_nodes[index + 1]]
        tags = edge.get("tags", {})
        name = tags.get("name") or target_node["name"]
        segment_distance = round(float(edge.get("length_m", 0)))
        outgoing = _bearing(source_node, target_node)
        if index == 0:
            if outgoing is None:
                instruction = f"Follow {name} for approximately {segment_distance} m toward {target_node['name']}."
            else:
                instruction = (
                    f"Head {_cardinal(outgoing)} along {name} for approximately "
                    f"{segment_distance} m toward {target_node['name']}."
                )
        else:
            previous_node = nodes[path_nodes[index - 1]]
            incoming = _bearing(previous_node, source_node)
            maneuver = _maneuver(incoming, outgoing) if incoming is not None and outgoing is not None else "Continue"
            instruction = (
                f"{maneuver} onto {name} and continue for approximately {segment_distance} m "
                f"toward {target_node['name']}."
            )
        instructions.append(instruction)
    instructions.append(f"Arrive at {nodes[destination_id]['name']}.")

    return {
        "origin_id": origin_id,
        "destination_id": destination_id,
        "profile": profile,
        "node_ids": path_nodes,
        "nodes": [nodes[node_id] for node_id in path_nodes],
        "edges": path_edges,
        "distance_m": round(distance, 1),
        "estimated_minutes": estimated_minutes,
        "data_coverage": data_coverage,
        "data_coverage_label": coverage_label,
        "warnings": list(dict.fromkeys(warnings)),
        "instructions": instructions,
        "excluded_edges_count": excluded_count,
    }
