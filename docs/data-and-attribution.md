# Data sources and attribution

## Synthetic demo network

`backend/app/data/demo_network.json` is synthetic sample data created for this project. Names, paths and accessibility tags are fictional. Do not use it for real navigation.

## OpenStreetMap

The optional importer uses the Overpass API to retrieve pedestrian-related OpenStreetMap ways and a defined set of public destination objects (amenity, healthcare, public transport, railway, tourism, leisure and shop tags). Supported destinations may be OSM nodes, ways or relations. OpenStreetMap data is licensed under the Open Database License (ODbL). When redistributing OSM-derived data or maps, follow OSM attribution and ODbL requirements. A typical attribution is: **© OpenStreetMap contributors** with a link to https://www.openstreetmap.org/copyright.

Area-based destinations are represented by an Overpass-provided center or a fallback centroid. The route connector is the nearest imported graph node within 120 metres, not a surveyed entrance or verified pedestrian connection. A connector may be on the wrong side of a building or road; users must not rely on it for real navigation.

The importer does not guarantee completeness. Many paths have missing or stale accessibility tags. An OSM `wheelchair=yes` tag is still not a field audit, and absence of a tag does not prove the path is inaccessible.

## AI image processing

When configured, images selected by a user are sent to the Gemini API for analysis. The starter does not persist the image. Review your provider's current data handling terms before processing any real person's image or location. Do not upload identifiable bystanders or sensitive personal data without an appropriate legal basis and consent.


## OpenStreetMap raster tiles

The web map uses the community `tile.openstreetmap.org` endpoint for development. Follow the OSM tile usage policy, preserve visible attribution, and use a suitable contracted or self-hosted tile provider for production/high-volume usage. Do not bulk-download or prefetch standard tiles.
