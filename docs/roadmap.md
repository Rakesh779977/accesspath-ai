# Product and engineering roadmap

## Milestone 0 — Starter baseline (included)

- [x] FastAPI service and React web app
- [x] Synthetic schematic graph
- [x] Accessibility-aware weighted shortest-path planner
- [x] Barrier reports with pending / verified / rejected states
- [x] Optional multimodal photo analysis
- [x] OSM pedestrian-network importer
- [x] Unit/API tests and CI workflow

## Milestone 1 — Real geospatial routing

- [ ] Import OSM graph with spatial indexing and robust pedestrian connectivity
- [x] Render imported geographic networks on an OpenStreetMap / Leaflet map
- [ ] Add GeoJSON/MapLibre route geometry and full turn-by-turn geometry
- [x] Add bounded nearest-node snapping for an explicitly shared current location (prototype; not map matching)
- [x] Respect `oneway:foot` during OSM import and route planning
- [x] Import a categorized public-destination catalogue from OSM nodes, ways and relations
- [x] Search imported destinations by name/category and route through bounded approximate graph-node connectors
- [ ] Expand pedestrian-network interpretation for crossings, kerbs, width, sidewalks and access restrictions
- [ ] Add edge provenance, source timestamp and verification status
- [ ] Add elevation data and grade profiles where trustworthy

## Milestone 2 — Personal navigation experience

- [ ] Mobile-first PWA and optional native mobile client
- [x] Explicit, opt-in browser location permission for nearest-node snapping
- [x] One-shot browser text-to-speech for generated route descriptions
- [ ] Screen-reader-first controls, large targets, continuous voice guidance and haptic cues
- [ ] Off-route detection and safe rerouting
- [ ] Offline route cache and emergency fallback guidance
- [ ] User-defined preferences without unnecessary storage of disability data

## Milestone 3 — Trustworthy AI and data operations

- [ ] Vision evaluation dataset with consented / licensed images
- [x] Basic human-in-the-loop report review queue using a shared operator API key
- [ ] Replace shared-key review with authenticated users and role-based admin permissions
- [ ] Duplicate report clustering and confidence calibration
- [ ] Report abuse controls, image moderation and audit log
- [ ] Evidence provenance, last-verified date and reviewer identity
- [ ] AI evaluation harness and regression tests

## Milestone 4 — Production engineering

- [ ] Alembic migrations
- [ ] Authentication and role-based authorization
- [ ] Rate limits, abuse protection and secure upload pipeline
- [ ] Structured logs, metrics, tracing and alerting
- [ ] Database backups and restore test
- [ ] Privacy policy, data retention and deletion workflows
- [ ] Independent security and accessibility review

## Success metrics

Measure route feasibility against field-verified route audits, percentage of route segments with current accessibility evidence, false-safe rate, barrier report precision, route completion in supervised usability studies, reroute latency, and task success across a diverse set of participants. Do not optimize only for shortest path or model accuracy.
