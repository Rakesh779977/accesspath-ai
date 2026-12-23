# Architecture notes

## Core design decision

AccessPath separates route calculation from AI. The route planner is a deterministic graph algorithm with explicit constraints, costs and warnings. The image model only proposes a visual description for a human-submitted report. This avoids asking a probabilistic language model to invent or certify physical routes.

## Graph model

- Node: location/junction/building entrance. OSM imports store `lat`/`lon`; the starter demo uses schematic `x`/`y` coordinates.
- Edge: traversable segment between two nodes, with a length and an extensible `tags` object.
- Verified barrier: a reviewed report can mark an edge blocked. Pending reports do not affect routing.

## Routing

The current engine uses Dijkstra's algorithm over an undirected graph. Each edge receives a profile-specific cost multiplier. Known hard constraints (for example, stairs for wheelchair routing, pedestrian access prohibited, or a slope beyond a configured threshold) exclude an edge. Unknown attributes add a penalty and a warning. A strict wheelchair mode can exclude edges with unknown wheelchair tags.

The current travel time is a rough estimate based on profile-level walking speeds. It does not include live congestion, signal delay, rest needs, weather, exact elevation profiles or indoor wayfinding.

## AI image analysis

`POST /api/vision/analyze` sends a user-selected image to the configured Gemini endpoint. The model is constrained to return a small JSON object describing only visible evidence. The API does not save the image. The result is marked `ai_assisted_unverified`; the user has to review it and submit a report manually.

## Persistence

Obstacle reports use SQLAlchemy. SQLite is the local default; Docker Compose configures PostgreSQL. The starter calls `create_all` at application startup; production should replace this with Alembic migrations.

## Security limitations

The starter intentionally has no public user accounts or admin UI. The moderation endpoint is protected by an environment-configured `ADMIN_API_KEY`, but a real deployment needs authentication, authorization, secret rotation, audit logging, rate limiting, anti-spam controls, image processing limits and privacy retention controls.
