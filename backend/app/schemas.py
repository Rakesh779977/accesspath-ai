from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


ProfileName = Literal["wheelchair", "low_vision", "mobility_support", "standard_walking"]
ReportCategory = Literal[
    "blocked_path",
    "broken_ramp",
    "stairs",
    "steep_slope",
    "poor_surface",
    "poor_lighting",
    "no_tactile_paving",
    "elevator_outage",
    "other",
]


class RouteRequest(BaseModel):
    origin_id: str = Field(min_length=1, max_length=100)
    destination_id: str = Field(min_length=1, max_length=100)
    profile: ProfileName = "wheelchair"
    avoid_unlit: bool = False
    strict_unknown_access: bool = False


class RouteNode(BaseModel):
    id: str
    name: str
    x: float | None = None
    y: float | None = None
    lat: float | None = None
    lon: float | None = None
    tags: dict = Field(default_factory=dict)


class RouteEdge(BaseModel):
    id: str
    source: str
    target: str
    length_m: float
    tags: dict = Field(default_factory=dict)


class RouteResponse(BaseModel):
    origin_id: str
    destination_id: str
    profile: str
    node_ids: list[str]
    nodes: list[dict]
    edges: list[dict]
    distance_m: float
    estimated_minutes: int
    data_coverage: float
    data_coverage_label: str
    warnings: list[str]
    instructions: list[str]
    excluded_edges_count: int


class ReportCreate(BaseModel):
    edge_id: str | None = Field(default=None, max_length=100)
    category: ReportCategory
    description: str = Field(min_length=8, max_length=1000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    source: Literal["community"] = "community"


class ReportReview(BaseModel):
    status: Literal["verified", "rejected"]
    review_note: str | None = Field(default=None, max_length=500)


class VisionAnalysis(BaseModel):
    hazard_detected: bool
    hazard_type: Literal[
        "blocked_path", "stairs", "broken_ramp", "steep_slope", "poor_surface",
        "poor_lighting", "missing_tactile_paving", "elevator_outage", "other", "unclear",
    ]
    confidence: float = Field(ge=0, le=1)
    description: str = Field(max_length=1000)
    visible_accessibility_features: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    status: str = "ai_assisted_unverified"
    review_notice: str = "AI output is unverified and is not a safety assessment."


class ReportOut(BaseModel):
    id: int
    edge_id: str | None
    category: str
    description: str
    latitude: float | None
    longitude: float | None
    status: str
    source: str
    created_at: str
    reviewed_at: str | None
    review_note: str | None
