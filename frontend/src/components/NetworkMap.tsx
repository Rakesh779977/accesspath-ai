import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip } from 'react-leaflet'
import type { LatLngExpression } from 'leaflet'
import type { NetworkData, RouteResult } from '../types'

interface Props {
  network: NetworkData
  route: RouteResult | null
  selectedEdge: string
  onSelectEdge: (edgeId: string) => void
}

export function NetworkMap({ network, route, selectedEdge, onSelectEdge }: Props) {
  const hasSchematic = network.nodes.some((node) => typeof node.x === 'number' && typeof node.y === 'number')
  const hasGeoCoordinates = network.nodes.length > 0 && network.nodes.every((node) => typeof node.lat === 'number' && typeof node.lon === 'number')
  if (!hasSchematic && hasGeoCoordinates) {
    const center: LatLngExpression = [
      network.nodes.reduce((sum, node) => sum + (node.lat ?? 0), 0) / network.nodes.length,
      network.nodes.reduce((sum, node) => sum + (node.lon ?? 0), 0) / network.nodes.length,
    ]
    const nodesById = new Map(network.nodes.map((node) => [node.id, node]))
    const activeIds = new Set(route?.edges.map((edge) => edge.id) ?? [])
    const latitudes = network.nodes.map((node) => node.lat ?? 0)
    const longitudes = network.nodes.map((node) => node.lon ?? 0)
    const span = Math.max(Math.max(...latitudes) - Math.min(...latitudes), Math.max(...longitudes) - Math.min(...longitudes))
    const zoom = span > 0.04 ? 14 : span > 0.015 ? 15 : span > 0.005 ? 16 : 17
    return (
      <div className="map-shell">
        <div className="map-legend" aria-label="Map legend">
          <span><i className="legend-dot route-dot" /> Recommended route</span>
          <span><i className="legend-dot node-dot" /> Path junction</span>
          <span><i className="legend-dot place-dot" /> Mapped destination</span>
          <span><i className="legend-line" /> Other mapped path</span>
        </div>
        <MapContainer center={center} zoom={zoom} scrollWheelZoom className="geo-map">
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          {network.edges.map((edge) => {
            const a = nodesById.get(edge.source)
            const b = nodesById.get(edge.target)
            if (!a || !b) return null
            const positions: LatLngExpression[] = [[a.lat!, a.lon!], [b.lat!, b.lon!]]
            const selected = selectedEdge === edge.id
            return <Polyline key={edge.id} positions={positions} pathOptions={{ color: selected ? '#f0bd72' : activeIds.has(edge.id) ? '#16a879' : '#64748b', weight: selected ? 8 : activeIds.has(edge.id) ? 7 : 4, opacity: .9 }} eventHandlers={{ click: () => onSelectEdge(edge.id) }} />
          })}
          {network.nodes.map((node) => (
            <CircleMarker key={node.id} center={[node.lat!, node.lon!]} radius={5} pathOptions={{ color: '#10202d', fillColor: route?.node_ids.includes(node.id) ? '#7de0c1' : '#d6e2ec', fillOpacity: 1 }}>
              <Tooltip>{node.name}</Tooltip>
            </CircleMarker>
          ))}
          {(network.places ?? []).filter((place) => place.route_node_id).map((place) => (
            <CircleMarker
              key={place.id}
              center={[place.lat, place.lon]}
              radius={8}
              pathOptions={{ color: '#10202d', fillColor: '#f0bd72', fillOpacity: 1, weight: 2 }}
            >
              <Tooltip>{place.name} · {place.category.replaceAll('_', ' ')}</Tooltip>
            </CircleMarker>
          ))}
        </MapContainer>
        <p className="map-caption">OpenStreetMap basemap. Imported accessibility attributes still require field verification.</p>
      </div>
    )
  }
  const lons = network.nodes.map((node) => node.lon).filter((value): value is number => typeof value === 'number')
  const lats = network.nodes.map((node) => node.lat).filter((value): value is number => typeof value === 'number')
  const minLon = lons.length ? Math.min(...lons) : 0
  const maxLon = lons.length ? Math.max(...lons) : 1
  const minLat = lats.length ? Math.min(...lats) : 0
  const maxLat = lats.length ? Math.max(...lats) : 1
  const lonRange = Math.max(maxLon - minLon, 0.000001)
  const latRange = Math.max(maxLat - minLat, 0.000001)
  const points = network.nodes.map((node) => ({
    ...node,
    px: hasSchematic ? (node.x ?? 0) : 45 + (((node.lon ?? minLon) - minLon) / lonRange) * 760,
    py: hasSchematic ? (node.y ?? 0) : 40 + ((maxLat - (node.lat ?? minLat)) / latRange) * 340,
  }))
  const byId = new Map(points.map((node) => [node.id, node]))
  const routeEdges = new Set(route?.edges.map((edge) => edge.id) ?? [])
  const width = hasSchematic ? 870 : 850
  const height = hasSchematic ? 405 : 420

  return (
    <div className="map-shell">
      <div className="map-legend" aria-label="Map legend">
        <span><i className="legend-dot route-dot" /> Recommended route</span>
        <span><i className="legend-dot node-dot" /> Place</span>
        <span><i className="legend-line" /> Other path</span>
      </div>
      <svg className="network-map" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Schematic map of demo walking paths. Select a path to report a barrier.">
        <defs>
          <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
            <path d="M 32 0 L 0 0 0 32" fill="none" stroke="#263449" strokeWidth="0.7" />
          </pattern>
        </defs>
        <rect width={width} height={height} fill="#101b2a" rx="18" />
        <rect width={width} height={height} fill="url(#grid)" rx="18" />
        {network.edges.map((edge) => {
          const a = byId.get(edge.source)
          const b = byId.get(edge.target)
          if (!a || !b) return null
          const active = routeEdges.has(edge.id)
          const selected = selectedEdge === edge.id
          return (
            <g key={edge.id}>
              <line x1={a.px} y1={a.py} x2={b.px} y2={b.py} className={`map-edge ${active ? 'active' : ''} ${selected ? 'selected' : ''}`} />
              <line
                x1={a.px} y1={a.py} x2={b.px} y2={b.py}
                className="edge-hit-area"
                role="button"
                tabIndex={0}
                aria-label={`Select path ${String(edge.tags.name ?? edge.id)}`}
                onClick={() => onSelectEdge(edge.id)}
                onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') onSelectEdge(edge.id) }}
              />
            </g>
          )
        })}
        {points.map((node) => (
          <g key={node.id}>
            <circle cx={node.px} cy={node.py} r="8" className={`map-node ${route?.node_ids.includes(node.id) ? 'on-route' : ''}`} />
            <text x={node.px + 12} y={node.py - 12} className="map-label">{node.name}</text>
          </g>
        ))}
      </svg>
      <p className="map-caption">{network.metadata.synthetic ? 'Synthetic demonstration network — not a real surveyed map.' : 'Imported OpenStreetMap network — accessibility tags require field verification.'}</p>
    </div>
  )
}
