from __future__ import annotations

import hmac
import math
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ObstacleReport
from app.schemas import ReportCreate, ReportReview, RouteRequest
from app.services.network import get_network
from app.services.routing import NoAccessibleRouteError, plan_route
from app.services.vision import analyze_accessibility_image

router = APIRouter(prefix="/api")
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


@router.get("/health")
def health():
    return {"status": "ok", "service": "accesspath-api"}


@router.get("/meta")
def meta():
    return {
        "project": "AccessPath AI",
        "ai_vision_enabled": bool(settings.gemini_api_key),
        "admin_review_enabled": bool(settings.admin_api_key),
        "demo_network": settings.demo_network,
        "demo_warning": "Synthetic network data is illustrative and must not be used for real travel.",
        "profiles": ["wheelchair", "low_vision", "mobility_support", "standard_walking"],
    }


@router.get("/network")
def network():
    try:
        payload = get_network()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"Could not load route network: {exc}") from exc
    return payload


@router.get("/places")
def list_places(
    q: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=40),
    linked_only: bool = True,
    limit: int = Query(default=50, ge=1, le=200),
):
    """Search destinations bundled with the active network; no live geocoding is performed."""
    allowed_categories = {
        "healthcare", "toilets", "education", "community", "food_drink",
        "transport", "visitor_destination", "leisure", "shopping",
    }
    if category is not None and category not in allowed_categories:
        raise HTTPException(status_code=422, detail="Unsupported place category")
    try:
        places = get_network().get("places", [])
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"Could not load route network: {exc}") from exc

    search = (q or "").strip().casefold()
    matches = []
    for place in places:
        if category and place["category"] != category:
            continue
        if linked_only and not place.get("route_node_id"):
            continue
        searchable = f'{place["name"]} {place["category"]} {place["subtype"]}'.casefold()
        if search and search not in searchable:
            continue
        matches.append(place)
    return matches[:limit]


@router.get("/network/nearest")
def nearest_network_node(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    max_distance_m: float = Query(default=250, gt=0, le=2000),
):
    """Snap an explicitly shared browser location to a nearby imported graph node."""
    try:
        payload = get_network()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"Could not load route network: {exc}") from exc

    candidates = [
        node for node in payload["nodes"]
        if node.get("lat") is not None and node.get("lon") is not None
    ]
    if not candidates:
        raise HTTPException(
            status_code=422,
            detail="The active network has no geographic coordinates. Import a local OSM graph first.",
        )

    def distance_to(node: dict) -> float:
        lat1, lat2 = math.radians(lat), math.radians(float(node["lat"]))
        delta_lat = lat2 - lat1
        delta_lon = math.radians(float(node["lon"]) - lon)
        haversine = (
            math.sin(delta_lat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
        )
        return 6_371_000 * 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))

    nearest = min(candidates, key=distance_to)
    distance_m = round(distance_to(nearest), 1)
    if distance_m > max_distance_m:
        raise HTTPException(
            status_code=422,
            detail=(
                f"The nearest mapped path junction is {distance_m} m away, "
                f"outside the {max_distance_m:g} m snapping limit."
            ),
        )
    return {"node": nearest, "distance_m": distance_m, "snapping_limit_m": max_distance_m}


@router.post("/routes/plan")
def create_route(request: RouteRequest, db: Session = Depends(get_db)):
    try:
        payload = get_network()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"Could not load route network: {exc}") from exc

    known_edge_ids = {edge["id"] for edge in payload["edges"]}
    report_cutoff = datetime.now(timezone.utc) - timedelta(
        hours=max(1, settings.verified_report_max_age_hours)
    )
    verified_reports = db.scalars(
        select(ObstacleReport).where(
            ObstacleReport.status == "verified",
            ObstacleReport.reviewed_at.is_not(None),
            ObstacleReport.reviewed_at >= report_cutoff,
        )
    ).all()
    edges_by_id = {edge["id"]: edge for edge in payload["edges"]}
    blocked_edge_ids = set()
    reported_hazards_by_edge: dict[str, set[str]] = {}
    for report in verified_reports:
        if not report.edge_id or report.edge_id not in known_edge_ids:
            continue
        edge_tags = edges_by_id[report.edge_id].get("tags", {})
        if report.category == "elevator_outage":
            if edge_tags.get("elevator") is True or edge_tags.get("highway") == "elevator":
                blocked_edge_ids.add(report.edge_id)
            continue
        reported_hazards_by_edge.setdefault(report.edge_id, set()).add(report.category)
    try:
        return plan_route(
            payload,
            request.origin_id,
            request.destination_id,
            request.profile,
            blocked_edge_ids=blocked_edge_ids,
            avoid_unlit=request.avoid_unlit,
            strict_unknown_access=request.strict_unknown_access,
            reported_hazards_by_edge=reported_hazards_by_edge,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
    except NoAccessibleRouteError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _report_out(report: ObstacleReport) -> dict:
    return {
        "id": report.id,
        "edge_id": report.edge_id,
        "category": report.category,
        "description": report.description,
        "latitude": report.latitude,
        "longitude": report.longitude,
        "status": report.status,
        "source": report.source,
        "created_at": report.created_at.isoformat(),
        "reviewed_at": report.reviewed_at.isoformat() if report.reviewed_at else None,
        "review_note": report.review_note,
    }


@router.get("/reports")
def list_reports(db: Session = Depends(get_db)):
    reports = db.scalars(
        select(ObstacleReport).order_by(ObstacleReport.created_at.desc()).limit(100)
    ).all()
    return [_report_out(report) for report in reports]


@router.post("/reports", status_code=201)
def create_report(request: ReportCreate, db: Session = Depends(get_db)):
    if request.edge_id:
        network_payload = get_network()
        valid_edge_ids = {edge["id"] for edge in network_payload["edges"]}
        if request.edge_id not in valid_edge_ids:
            raise HTTPException(status_code=422, detail="edge_id is not present in the active network")
    report = ObstacleReport(
        edge_id=request.edge_id,
        category=request.category,
        description=request.description.strip(),
        latitude=request.latitude,
        longitude=request.longitude,
        source=request.source,
        status="pending",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return _report_out(report)


@router.post("/reports/{report_id}/review")
def review_report(
    report_id: int,
    request: ReportReview,
    x_admin_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    if not settings.admin_api_key or not hmac.compare_digest(x_admin_key or "", settings.admin_api_key):
        raise HTTPException(status_code=403, detail="Report review is not configured or key is invalid")
    report = db.get(ObstacleReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    report.status = request.status
    report.review_note = request.review_note
    report.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(report)
    return _report_out(report)


@router.post("/vision/analyze")
async def analyze_image(image: UploadFile = File(...)):
    if image.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="Upload a JPEG, PNG, or WebP image")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    content = await image.read(max_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Image is empty")
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"Image must be {settings.max_upload_mb} MB or smaller")
    signatures = {
        "image/jpeg": content.startswith(b"\xff\xd8\xff"),
        "image/png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP",
    }
    if not signatures.get(image.content_type, False):
        raise HTTPException(status_code=415, detail="Image contents do not match the declared file type")
    try:
        return await analyze_accessibility_image(content, image.content_type)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        # Avoid returning provider payloads or secrets to the client.
        raise HTTPException(status_code=502, detail="Image analysis failed. Check provider configuration and try again.") from exc
