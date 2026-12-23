import type { NetworkData, Profile, RouteResult } from '../types'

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
  onOrigin: (value: string) => void
  onDestination: (value: string) => void
  onProfile: (value: Profile) => void
  onAvoidUnlit: (value: boolean) => void
  onStrictUnknown: (value: boolean) => void
  onPlan: () => void
}

export function RoutePlanner(props: Props) {
  const { network, origin, destination, profile, avoidUnlit, strictUnknown, loading, route, error } = props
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
        <label>Destination
          <select value={destination} onChange={(event) => props.onDestination(event.target.value)}>
            {network.nodes.map((node) => <option key={node.id} value={node.id}>{node.name}</option>)}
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
          <details>
            <summary>Step-by-step route description</summary>
            <ol>{route.instructions.map((instruction, index) => <li key={`${index}-${instruction}`}>{instruction}</li>)}</ol>
          </details>
        </div>
      )}
    </section>
  )
}
