# AccessPath AI

**Accessibility-aware navigation and real-world barrier intelligence.**

AccessPath AI is a research-oriented starter for a navigation system that helps people find routes suited to their mobility and sensory needs. It combines an explainable accessibility-aware route planner, community barrier reports, and optional multimodal AI image analysis.

> **Important safety notice:** This repository currently ships with a synthetic demonstration network. It is not a surveyed or verified map and must not be used for real-world navigation or emergency decisions. AI image analysis is advisory, can be wrong, and does not establish that a path is safe or accessible. Real deployments require verified local mapping, field testing with disabled users, accessibility specialists, and appropriate safety review.

## What works in this starter

- A FastAPI backend with a deterministic, profile-aware route planner.
- Wheelchair, low-vision, and mobility-support routing profiles.
- Explicitly inaccessible/blocked edges are excluded; unknown accessibility attributes are surfaced as uncertainty rather than silently treated as accessible.
- A React + TypeScript interface with an interactive schematic demo map and an OpenStreetMap-backed view for imported geographic networks.
- Explicit opt-in browser geolocation that snaps a shared position to a nearby node in an imported pedestrian graph (approximate snapping, not full map matching).
- Browser text-to-speech for reading the planned route instructions once; it is not continuous turn-by-turn navigation.
- Community barrier reports with a pending/verified/rejected review lifecycle, plus a basic operator review panel when `ADMIN_API_KEY` is configured.
- Optional Gemini multimodal image analysis to identify *possible* barriers in an uploaded photo. The user must review the result before submitting a report.
- An OpenStreetMap importer for pedestrian paths and public destinations such as healthcare, toilets, education, transport, leisure and shopping.
- Search/filter controls for imported destinations, with an approximate connection to a nearby path node when available.
- Tests for routing constraints and API behavior, Docker Compose, and GitHub Actions CI.

## Architecture

```text
Web client (React + TypeScript)
        |
        | REST / JSON + image upload
        v
FastAPI API  -------------------- Gemini Vision API (optional)
        |
        +---- Route planner (Dijkstra + accessibility penalties)
        |
        +---- Obstacle reports (SQLAlchemy)
        |
        +---- Network JSON (synthetic demo or imported OSM)
        |
        v
SQLite for local development / PostgreSQL for deployment
```

The route engine is deterministic. The LLM is deliberately not allowed to invent routes or decide that a route is accessible. It can only provide a tentative visual description of a submitted image. Confirmed map changes are reviewed by a human.

## Quick start (Windows PowerShell)

### 1. Backend

```powershell
cd accesspath-ai\backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item ..\.env.example ..\.env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs: <http://127.0.0.1:8000/docs>

### 2. Frontend (new terminal)

```powershell
cd accesspath-ai\frontend
npm install
npm run dev
```

Open <http://localhost:5173>.

### 3. Optional AI image analysis

Add a Gemini API key to the root `.env` file:

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-helium
```

Restart the backend. Without a key, the route planner and manual barrier reporting still work; the vision endpoint returns a clear `503` response.

### 4. Optional Docker Compose

From the repository root:

```bash
docker compose up --build
```

- Frontend: <http://localhost:5173>
- Backend: <http://localhost:8000>
- API docs: <http://localhost:8000/docs>

Docker Compose uses PostgreSQL. Local non-Docker development defaults to SQLite.

## OSM pedestrian network import

The repository contains a script that downloads pedestrian-access ways and public destination features (nodes, ways and relations) from the OpenStreetMap Overpass API. It converts the paths into a JSON graph and retains supported public places as a separate destination catalogue.

```powershell
cd accesspath-ai\backend
python scripts/import_osm.py --bbox 17.42 78.40 17.45 78.45 --out app/data/local_network.json
```

The bounding box above is only an example. Choose a small area you are authorized to evaluate. Overpass services have usage limits; do not run the importer repeatedly or use it as a live production dependency. The web map uses the community OSM standard tile endpoint for development only; follow the tile usage policy and choose a suitable provider before production. After importing, configure:

```env
ACCESSPATH_NETWORK_PATH=app/data/local_network.json
```

The importer classifies a limited set of public destinations (healthcare, toilets, education, community, food/drink, public transport, visitor destinations, leisure and shopping). `GET /api/places` searches the locally imported catalogue; it does not perform live geocoding. A place is selectable for route planning only when the importer finds a graph node within 120 m. This nearest-node connector is approximate and does not verify a building entrance, crossing, footpath connection or accessible doorway. Places without a connector remain searchable through the API when `linked_only=false`, but cannot be used as route destinations.

The imported network is a **starting point only**. OpenStreetMap tags are incomplete and are not a guarantee of wheelchair accessibility. Field verification and user testing are mandatory before any real-world use. OSM data is available under the Open Database License; preserve attribution when redistributing maps or derived databases. See `docs/data-and-attribution.md`.

## Contributing

Clone the existing repository:

```powershell
git clone https://github.com/Rakesh779977/accesspath-ai.git
cd accesspath-ai
git switch -c feature/my-change
```

After making changes, run the backend tests and frontend build, then push your branch:

```powershell
cd backend
python -m pytest -q
cd ../frontend
npm ci
npm run build
cd ..
git add .
git commit -m "feat: describe your change"
git push -u origin feature/my-change
```

Open a pull request against `main`. Do not commit a generated `.env` file or API keys.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/meta` | Capabilities and demo-data warning |
| GET | `/api/network` | Current network nodes and edges |
| GET | `/api/network/nearest` | Snap an explicitly shared location to a nearby node in an imported geographic graph |
| GET | `/api/places` | Search imported destinations by name/category (`linked_only=false` includes unlinked places) |
| POST | `/api/routes/plan` | Compute an accessible route |
| GET | `/api/reports` | List recent obstacle reports |
| POST | `/api/reports` | Submit a pending obstacle report |
| POST | `/api/reports/{id}/review` | Verify/reject a report (admin key required) |
| POST | `/api/vision/analyze` | Analyze a barrier photo with Gemini (optional) |

Interactive API documentation is available at `/docs`.

## Review a report (operator-only)

Set a long random `ADMIN_API_KEY` in the root `.env`. Verified temporary reports influence routing for 72 hours after review by default; configure `VERIFIED_REPORT_MAX_AGE_HOURS` for a different freshness window and re-check reports in the field before re-verifying them. Then send a review request from an authenticated operator tool or API client:

```bash
curl -X POST http://localhost:8000/api/reports/1/review \
  -H "Content-Type: application/json" \
  -H "X-Admin-Key: $ADMIN_API_KEY" \
  -d '{"status":"verified","review_note":"Confirmed by an authorized field review."}'
```

The web app includes a basic shared-key review panel, not a full admin console. The shared key is held in page memory and sent in the `X-Admin-Key` header. This is a prototype control only; it is not a substitute for authenticated user accounts, role-based access control, key rotation, audit trails, or abuse prevention. Do not expose the API publicly until those controls are implemented.

## Route-planning behavior

The route planner uses Dijkstra's algorithm with profile-specific edge costs and hard exclusions. It considers attributes such as:

- stairs and step-free status;
- wheelchair accessibility tags;
- path surface and smoothness;
- incline and width when available;
- curb ramps, tactile paving, lighting and crossings;
- verified reports of blocked paths or elevator outages.

Missing attributes are treated as **unknown** and add uncertainty/cost. They are not upgraded to verified accessibility. Only verified reports reviewed within `VERIFIED_REPORT_MAX_AGE_HOURS` are used by route planning. The default is 72 hours so temporary reports are not treated as permanent barriers. The route response includes warnings and profile-specific mapped-attribute coverage; this is not a confidence score or a probability that a route is safe. For geographic networks, the planner can generate bearing-based route descriptions. Browser speech synthesis reads the description once; GPS tracking, off-route detection and continuous turn-by-turn guidance are not implemented.

## Project structure

```text
accesspath-ai/
├── backend/
│   ├── app/                 # FastAPI application, routing, reports, vision
│   ├── scripts/             # OSM graph importer
│   └── tests/               # Routing and API tests
├── frontend/
│   └── src/                 # React application and schematic network view
├── docs/                    # Architecture, safety, data notes and roadmap
├── .github/workflows/       # CI
├── docker-compose.yml
└── .env.example
```

## Before production

This is a strong foundation, not a production-certified accessibility navigation service. Complete the roadmap in `docs/roadmap.md` before deploying for public use. In particular:

1. Add authentication, role-based access control, report abuse protection and privacy controls.
2. Add verified, timestamped accessibility surveys and data provenance.
3. Replace approximate destination-to-node connectors with surveyed entrance/footpath connections and entrance-aware routing.
3. Replace nearest-node snapping with robust geospatial map matching, route geometry, off-route detection and continuous turn-by-turn guidance.
4. Add user testing with wheelchair users and people with visual impairments.
5. Add monitoring, rate limiting, backups, database migrations, expiring/staleness-aware hazard verification and a formal safety review.
6. Keep the AI advisory; require human review for map changes and consequential actions.

## License

MIT for this starter code. OpenStreetMap data remains subject to the ODbL and its attribution requirements.
