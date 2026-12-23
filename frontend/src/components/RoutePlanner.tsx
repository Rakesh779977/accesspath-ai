import { useEffect, useState } from 'react'
import type { NetworkData, PlaceCategory, Profile, RouteResult } from '../types'

interface Props {
  network: NetworkData
  origin: string
  destination: string
  profile: Profile
  avoidUnlit: boolean
  strictUnknown: boolean
  loading: boolean
  route: RouteResult | null
  error: string
  locating: boolean
  locationMessage: string
  onOrigin: (value: string) => void
  onDestination: (value: string) => void
  onProfile: (value: Profile) => void
  onAvoidUnlit: (value: boolean) => void
  onStrictUnknown: (value: boolean) => void
  onUseCurrentLocation: () => void
  onPlan: () => void
}

export function RoutePlanner(props: Props) {
  const {
    network, origin, destination, profile, avoidUnlit, strictUnknown,
    loading, route, error, locating, locationMessage,
  } = props
  const [speechStatus, setSpeechStatus] = useState('')
  const [destinationSearch, setDestinationSearch] = useState('')
  const [destinationCategory, setDestinationCategory] = useState<PlaceCategory | 'all'>('all')
  const [selectedPlaceId, setSelectedPlaceId] = useState('')

  const places = network.places ?? []
  const visiblePlaces = places
    .filter((place) => destinationCategory === 'all' || place.category === destinationCategory)
    .filter((place) => {
      const query = destinationSearch.trim().toLocaleLowerCase()
      return !query || `${place.name} ${place.category} ${place.subtype}`.toLocaleLowerCase().includes(query)
    })
    .slice(0, 100)

  const hasGeographicNetwork = network.nodes.length > 0 && network.nodes.every(
    (node) => typeof node.lat === 'number' && typeof node.lon === 'number',
  )

  useEffect(() => {
    if (selectedPlaceId && !places.some((place) => place.id === selectedPlaceId && place.route_node_id === destination)) {
      setSelectedPlaceId('')
    }
  }, [destination, selectedPlaceId, places])

  useEffect(() => () => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel()
  }, [])

  function speakDirections() {
    if (!route) return
    if (!('speechSynthesis' in window)) {
      setSpeechStatus('Text-to-speech is not supported in this browser.')
      return
    }
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(route.instructions.join(' '))
    utterance.lang = navigator.language || 'en-IN'
    utterance.rate = 0.9
    utterance.onend = () => setSpeechStatus('Finished reading the route description.')
    utterance.onerror = () => setSpeechStatus('The browser could not read these directions aloud.')
    setSpeechStatus('Reading the route description aloud.')
    window.speechSynthesis.speak(utterance)
  }

  function stopSpeech() {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel()
    setSpeechStatus('Spoken directions stopped.')
  }

  return (
    <section className="panel route-panel" aria-labelledby="route-title">
      <div className="section-heading">
        <div>
          <p className="eyebrow">PERSONALIZED ROUTING</p>
          <h2 id="route-title">Plan an accessible route</h2>
        </div>
        <span className="live-indicator">DEMO ENGINE</span>
      </div>
      <div className="form-grid">
        <label>Starting point
          <select value={origin} onChange={(event) => props.onOrigin(event.target.value)}>
            {network.nodes.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}
          </select>
        </label>
        <label>Find a destination
          <input
            type="search"
            value={destinationSearch}
            onChange={(event) => setDestinationSearch(event.target.value)}
            placeholder="Search hospitals, clinics, toilets…"
            aria-label="Search mapped destinations"
          />
        </label>
        <label>Destination category
          <select value={destinationCategory} onChange={(event) => setDestinationCategory(event.target.value as PlaceCategory | 'all')}>
            <option value="all">All categories</option>
            <option value="healthcare">Healthcare</option>
            <option value="toilets">Public toilets</option>
            <option value="transport">Public transport</option>
            <option value="education">Education</option>
            <option value="community">Community</option>
            <option value="food_drink">Food and drink</option>
            <option value="visitor_destination">Visitor destinations</option>
            <option value="leisure">Leisure</option>
            <option value="shopping">Shopping</option>
          </select>
        </label>
        <label className="full-field">Mapped destination
          <select
            value={selectedPlaceId}
            onChange={(event) => {
              const place = places.find((candidate) => candidate.id === event.target.value)
              setSelectedPlaceId(event.target.value)
              if (place?.route_node_id) props.onDestination(place.route_node_id)
            }}
          >
            <option value="">Select an imported place</option>
            {visiblePlaces.map((place) => (
              <option key={place.id} value={place.id} disabled={!place.route_node_id}>
                {place.name} · {place.category.replaceAll('_', ' ')}{place.route_node_id ? '' : ' · not linked to path network'}
              </option>
            ))}
          </select>
        </label>

        <label className="full-field">Navigation profile
          <select value={profile} onChange={(event) => props.onProfile(event.target.value as Profile)}>
            <option value="wheelchair">Wheelchair user — prioritize step-free routes</option>
            <option value="low_vision">Low vision — prioritize lighting and tactile cues</option>
            <option value="mobility_support">Mobility support — reduce steep / rough segments</option>
            <option value="standard_walking">Standard walking</option>
          </select>
        </label>
      </div>
      {places.length > 0 ? (
        <p className="tiny-note destination-hint">
          {visiblePlaces.length} of {places.length} imported places shown. {places.filter((place) => place.route_node_id).length} have an approximate graph connection.
          Place connections use a nearest path node within {places[0]?.connection_limit_m ?? 120} m; they are not verified entrances.
        </p>
      ) : (
        <p className="tiny-note destination-hint">No imported places are available in this network. Import a small OSM area to enable destination search. The synthetic demo network only supports its sample nodes.</p>
      )}
      <details className="manual-destination">
        <summary>Choose a graph node manually</summary>
        <label>Graph destination
          <select
            value={destination}
            onChange={(event) => {
              setSelectedPlaceId('')
              props.onDestination(event.target.value)
            }}
          >
            {network.nodes.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}
          </select>
        </label>
      </details>
      {hasGeographicNetwork && (
        <div className="location-control">
          <button className="location-button" type="button" onClick={props.onUseCurrentLocation} disabled={locating}>
            {locating ? 'Finding a nearby mapped path…' : 'Use my current location'}
          </button>
          {locationMessage && <p className="location-message" role="status">{locationMessage}</p>}
          <p className="tiny-note">Location is requested only after you select this button. The nearest-node match is approximate and is not precise GPS map matching.</p>
        </div>
      )}
      {profile === 'low_vision' && (
        <label className="check-row"><input type="checkbox" checked={avoidUnlit} onChange={(event) => props.onAvoidUnlit(event.target.checked)} /> Exclude paths tagged as unlit</label>
      )}
      {profile === 'wheelchair' && (
        <label className="check-row"><input type="checkbox" checked={strictUnknown} onChange={(event) => props.onStrictUnknown(event.target.checked)} /> Exclude paths with unknown wheelchair-accessibility tags</label>
      )}
      <button className="primary-button" type="button" onClick={props.onPlan} disabled={loading || !origin || !destination || origin === destination}>
        {loading ? 'Calculating route…' : 'Find accessible route'}
      </button>
      {error && <div className="error-message" role="alert">{error}</div>}
      {route && (
        <div className="route-result" aria-live="polite">
          <div className="metric-row">
            <div><strong>{route.distance_m.toLocaleString()} m</strong><span>Route distance</span></div>
            <div><strong>{route.estimated_minutes} min</strong><span>Estimated time</span></div>
            <div><strong>{route.data_coverage}%</strong><span>Attribute coverage</span></div>
          </div>
          <p className="coverage-label">{route.data_coverage_label} · Not a safety probability</p>
          {route.warnings.length > 0 && (
            <div className="notice-list"><strong>Route limitations to review</strong><ul>{route.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul></div>
          )}
          <div className="voice-controls">
            <button className="voice-button" type="button" onClick={speakDirections}>Read directions aloud</button>
            <button className="voice-button secondary" type="button" onClick={stopSpeech}>Stop</button>
          </div>
          {speechStatus && <p className="location-message" role="status">{speechStatus}</p>}
          <details>
            <summary>Step-by-step route description</summary>
            <ol>{route.instructions.map((instruction, index) => <li key={`${index}-${instruction}`}>{instruction}</li>)}</ol>
          </details>
          <p className="tiny-note">Spoken directions read this route description once. This is not continuous turn-by-turn guidance or off-route detection.</p>
        </div>
      )}
    </section>
  )
}
