import { useEffect, useMemo, useState } from 'react'
import { api } from './lib/api'
import { NetworkMap } from './components/NetworkMap'
import { RoutePlanner } from './components/RoutePlanner'
import { ReportPanel } from './components/ReportPanel'
import { ModerationPanel } from './components/ModerationPanel'
import type { NetworkData, ObstacleReport, Profile, RouteResult, VisionResult } from './types'

export default function App() {
  const [network, setNetwork] = useState<NetworkData | null>(null)
  const [reports, setReports] = useState<ObstacleReport[]>([])
  const [route, setRoute] = useState<RouteResult | null>(null)
  const [origin, setOrigin] = useState('gate')
  const [destination, setDestination] = useState('sports')
  const [profile, setProfile] = useState<Profile>('wheelchair')
  const [avoidUnlit, setAvoidUnlit] = useState(false)
  const [strictUnknown, setStrictUnknown] = useState(false)
  const [selectedEdge, setSelectedEdge] = useState('')
  const [loading, setLoading] = useState(true)
  const [planning, setPlanning] = useState(false)
  const [error, setError] = useState('')
  const [aiEnabled, setAiEnabled] = useState(false)
  const [adminReviewEnabled, setAdminReviewEnabled] = useState(false)
  const [locating, setLocating] = useState(false)
  const [locationMessage, setLocationMessage] = useState('')

  const selectedEdgeName = useMemo(() => network?.edges.find((edge) => edge.id === selectedEdge)?.tags.name, [network, selectedEdge])

  async function refreshReports() {
    try { setReports(await api.reports()) } catch { /* API panel will remain usable without report history. */ }
  }

  useEffect(() => {
    Promise.all([api.network(), api.meta()])
      .then(([networkData, meta]) => {
        setNetwork(networkData)
        setAiEnabled(meta.ai_vision_enabled)
        setAdminReviewEnabled(meta.admin_review_enabled)
        if (networkData.nodes.length > 1) {
          setOrigin(networkData.nodes[0].id)
          setDestination(networkData.nodes[networkData.nodes.length - 2].id)
        }
      })
      .catch((loadError: unknown) => setError(loadError instanceof Error ? loadError.message : 'Could not load AccessPath API'))
      .finally(() => setLoading(false))
    void refreshReports()
  }, [])

  async function plan() {
    setPlanning(true)
    setError('')
    try {
      setRoute(await api.plan({ origin_id: origin, destination_id: destination, profile, avoid_unlit: avoidUnlit, strict_unknown_access: strictUnknown }))
    } catch (planError) {
      setRoute(null)
      setError(planError instanceof Error ? planError.message : 'Could not calculate route')
    } finally {
      setPlanning(false)
    }
  }

  function useCurrentLocation() {
    if (!navigator.geolocation) {
      setLocationMessage('This browser does not provide geolocation.')
      return
    }
    setLocating(true)
    setLocationMessage('Requesting your location…')
    navigator.geolocation.getCurrentPosition(
      (position) => {
        void api.nearestNode(position.coords.latitude, position.coords.longitude)
          .then((match) => {
            setOrigin(match.node.id)
            setRoute(null)
            setLocationMessage(`Start point set to ${match.node.name}, approximately ${Math.round(match.distance_m)} m from your location.`)
          })
          .catch((locationError: unknown) => {
            setLocationMessage(locationError instanceof Error ? locationError.message : 'Could not match your location to the mapped network.')
          })
          .finally(() => setLocating(false))
      },
      (geoError) => {
        setLocationMessage(geoError.message || 'Location permission was denied or unavailable.')
        setLocating(false)
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 },
    )
  }

  async function submitReport(payload: { edge_id: string | null; category: string; description: string }) {
    await api.createReport(payload)
    await refreshReports()
  }

  async function analyze(file: File): Promise<VisionResult> {
    return api.analyzeImage(file)
  }

  async function moderateReport(id: number, status: 'verified' | 'rejected', note: string, adminKey: string) {
    await api.reviewReport(id, status, note, adminKey)
    await refreshReports()
  }

  if (loading) return <main className="loading-screen"><div className="brand-mark">A</div><p>Loading AccessPath AI…</p></main>

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="#top" aria-label="AccessPath AI home"><span className="brand-mark">A</span><span>accesspath<span className="brand-ai">.ai</span></span></a>
        <nav aria-label="Main navigation"><a href="#planner">Navigation</a><a href="#barrier-report">Barrier reports</a><a href="#principles">Safety principles</a></nav>
        <span className="system-status"><i /> API connected</span>
      </header>

      <section className="hero" id="top">
        <div className="hero-copy">
          <p className="eyebrow">ACCESSIBILITY INTELLIGENCE PLATFORM</p>
          <h1>More than the shortest route.<br /><em>The route that works for you.</em></h1>
          <p className="hero-subtitle">Accessibility-aware route planning and community-powered barrier intelligence. Designed around the needs of people, not just streets.</p>
          <a className="hero-link" href="#planner">Explore the demo <span aria-hidden="true">↘</span></a>
        </div>
        <div className="hero-stat-card">
          <div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="orbit-center"><span>ACCESS</span><strong>+</strong><span>INTELLIGENCE</span></div>
          <div className="orbit-tag tag-one">Step-free first</div><div className="orbit-tag tag-two">Human reviewed</div><div className="orbit-tag tag-three">Evidence aware</div>
        </div>
      </section>

      {network?.metadata.synthetic && <div className="demo-banner" role="status"><strong>Demo environment:</strong> the current path network is synthetic and not safe for real-world navigation. Use it to evaluate software behavior only.</div>}
      {error && !network && <div className="error-message global-error" role="alert">{error}</div>}

      {network && <>
        <section className="workspace" id="planner">
          <div className="workspace-main">
            <div className="section-heading workspace-heading"><div><p className="eyebrow">LIVE ROUTE WORKSPACE</p><h2>Find a route that fits</h2></div><span className="data-tag">{network.metadata.name}</span></div>
            <NetworkMap network={network} route={route} selectedEdge={selectedEdge} onSelectEdge={setSelectedEdge} />
            {selectedEdge && <div className="selected-edge-note"><span>Selected path: <strong>{String(selectedEdgeName ?? selectedEdge)}</strong></span><button type="button" onClick={() => document.getElementById('barrier-report')?.scrollIntoView({ behavior: 'smooth' })}>Report a barrier on this path</button></div>}
          </div>
          <aside className="workspace-side">
            <RoutePlanner
              network={network} origin={origin} destination={destination} profile={profile}
              avoidUnlit={avoidUnlit} strictUnknown={strictUnknown} loading={planning} route={route} error={error}
              onOrigin={(value) => { setOrigin(value); setRoute(null) }}
              onDestination={(value) => { setDestination(value); setRoute(null) }}
              onProfile={setProfile}
              onAvoidUnlit={setAvoidUnlit} onStrictUnknown={setStrictUnknown} onPlan={() => void plan()}
              onUseCurrentLocation={useCurrentLocation} locating={locating} locationMessage={locationMessage}
            />
          </aside>
        </section>

        <section className="lower-grid" id="barrier-report">
          <ReportPanel network={network} reports={reports} selectedEdge={selectedEdge} onSubmit={submitReport} onAnalyze={analyze} />
          <section className="panel ai-panel">
            <p className="eyebrow">MULTIMODAL AI</p>
            <h2>Turn observations into better map data.</h2>
            <p className="muted-text">Optional image analysis can help a person describe a visible barrier. AI suggestions are unverified and never change the route graph automatically.</p>
            <div className="ai-capability"><span className="capability-icon">◉</span><div><strong>Photo-based barrier assistance</strong><p>Describe visible stairs, obstructions, damaged ramps and other possible accessibility barriers.</p></div><span className={`status-chip ${aiEnabled ? 'verified' : 'pending'}`}>{aiEnabled ? 'Configured' : 'API key needed'}</span></div>
            <div className="ai-capability"><span className="capability-icon">⌁</span><div><strong>Explainable route constraints</strong><p>Deterministic routing explains why known blocked or inaccessible paths are excluded.</p></div><span className="status-chip verified">Available</span></div>
            <div className="ai-capability"><span className="capability-icon">✓</span><div><strong>Human-reviewed reports</strong><p>Only verified blocked-path reports influence the route planner.</p></div><span className="status-chip verified">Available</span></div>
            <p className="tiny-note">AI provider: Gemini. Add GEMINI_API_KEY to the root .env and restart the backend to enable image analysis.</p>
          </section>
        </section>
        {adminReviewEnabled && <ModerationPanel reports={reports} onReview={moderateReport} />}
      </>}

      <section className="principles-section" id="principles">
        <div><p className="eyebrow">BUILT AROUND TRUST</p><h2>Accessibility is a data quality problem, too.</h2></div>
        <div className="principle-grid">
          <article><span>01</span><h3>Unknown is not accessible</h3><p>Missing tags are surfaced as uncertainty and add routing cost instead of being silently treated as safe.</p></article>
          <article><span>02</span><h3>AI does not certify safety</h3><p>Vision results are tentative. They require human review and never modify verified map facts by themselves.</p></article>
          <article><span>03</span><h3>People remain in control</h3><p>Reports are pending until reviewed. The platform is designed to support, not replace, lived experience and expert validation.</p></article>
        </div>
      </section>

      <footer><a className="brand" href="#top"><span className="brand-mark">A</span><span>accesspath<span className="brand-ai">.ai</span></span></a><p>Built for more inclusive movement. Research prototype — not for real-world navigation.</p><span>© 2026 AccessPath AI</span></footer>
    </main>
  )
}
