from __future__ import annotations

import hmac
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile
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


@router.post("/routes/plan")
def create_route(request: RouteRequest, db: Session = Depends(get_db)):
    try:
        payload = get_network()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"Could not load route network: {exc}") from exc

    known_edge_ids = {edge["id"] for edge in payload["edges"]}
    verified_reports = db.scalars(
        select(ObstacleReport).where(ObstacleReport.status == "verified")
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
