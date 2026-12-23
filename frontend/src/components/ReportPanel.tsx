import { useEffect, useState } from 'react'
import type { NetworkData, ObstacleReport, VisionResult } from '../types'

interface Props {
  network: NetworkData
  reports: ObstacleReport[]
  selectedEdge: string
  onSubmit: (payload: { edge_id: string | null; category: string; description: string }) => Promise<void>
  onAnalyze: (file: File) => Promise<VisionResult>
}

export function ReportPanel({ network, reports, selectedEdge, onSubmit, onAnalyze }: Props) {
  const [edgeId, setEdgeId] = useState(selectedEdge)
  const [category, setCategory] = useState('blocked_path')
  const [description, setDescription] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [imageResult, setImageResult] = useState<VisionResult | null>(null)
  const [visionError, setVisionError] = useState('')

  useEffect(() => {
    if (selectedEdge) setEdgeId(selectedEdge)
  }, [selectedEdge])

  async function submit() {
    setBusy(true)
    setMessage('')
    try {
      await onSubmit({ edge_id: edgeId || null, category, description })
      setDescription('')
      setMessage('Report submitted for human review. It will not change routes until verified.')
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Could not submit report')
    } finally {
      setBusy(false)
    }
  }

  async function analyze(file?: File) {
    if (!file) return
    setVisionError('')
    setImageResult(null)
    try {
      const result = await onAnalyze(file)
      setImageResult(result)
      if (result.hazard_detected && result.description) setDescription(result.description)
      const mapping: Record<string, string> = {
        blocked_path: 'blocked_path', stairs: 'stairs', broken_ramp: 'broken_ramp',
        steep_slope: 'steep_slope', poor_surface: 'poor_surface', poor_lighting: 'poor_lighting',
        missing_tactile_paving: 'no_tactile_paving', elevator_outage: 'elevator_outage', other: 'other', unclear: 'other',
      }
      setCategory(mapping[result.hazard_type] ?? 'other')
    } catch (error) {
      setVisionError(error instanceof Error ? error.message : 'Image analysis failed')
    }
  }

  return (
    <section className="panel" aria-labelledby="report-title">
      <div className="section-heading">
        <div><p className="eyebrow">COMMUNITY INTELLIGENCE</p><h2 id="report-title">Report a barrier</h2></div>
        <span className="count-pill">{reports.length} reports</span>
      </div>
      <p className="muted-text">Help improve the map by reporting a blocked path, broken ramp, poor surface or other barrier. Reports stay pending until reviewed.</p>
      <label>Path segment (optional)
        <select value={edgeId} onChange={(event) => setEdgeId(event.target.value)}>
          <option value="">Select a path segment…</option>
          {network.edges.map((edge) => <option key={edge.id} value={edge.id}>{String(edge.tags.name ?? edge.id)}</option>)}
        </select>
      </label>
      <label>Barrier type
        <select value={category} onChange={(event) => setCategory(event.target.value)}>
          <option value="blocked_path">Blocked path</option><option value="broken_ramp">Broken ramp</option>
          <option value="stairs">Unexpected stairs</option><option value="steep_slope">Steep slope</option>
          <option value="poor_surface">Poor / uneven surface</option><option value="poor_lighting">Poor lighting</option>
          <option value="no_tactile_paving">Missing tactile paving</option><option value="elevator_outage">Elevator outage</option><option value="other">Other</option>
        </select>
      </label>
      <label>Description
        <textarea value={description} onChange={(event) => setDescription(event.target.value)} rows={3} minLength={8} maxLength={1000} placeholder="Describe what is blocked or difficult to navigate…" />
      </label>
      <div className="vision-box">
        <label className="upload-label">Optional photo analysis
          <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(event) => void analyze(event.target.files?.[0])} />
        </label>
        <p className="tiny-note">AI can suggest a barrier type from a photo. It may be wrong; review before submitting. Images are sent to your configured Gemini provider and are not stored by this starter API.</p>
        {visionError && <p className="error-message" role="alert">{visionError}</p>}
        {imageResult && (
          <div className="vision-result" aria-live="polite">
            <strong>{imageResult.hazard_detected ? `Possible ${imageResult.hazard_type.replaceAll('_', ' ')}` : 'No clear barrier identified'}</strong>
            <span>Model confidence: {(imageResult.confidence * 100).toFixed(0)}% · Unverified</span>
            <p>{imageResult.description}</p>
            <p className="tiny-note">{imageResult.review_notice}</p>
          </div>
        )}
      </div>
      <button className="secondary-button" type="button" onClick={() => void submit()} disabled={busy || description.trim().length < 8}>
        {busy ? 'Submitting…' : 'Submit for review'}
      </button>
      {message && <p className="form-message" role="status">{message}</p>}
      <div className="report-list">
        <h3>Recent reports</h3>
        {reports.length === 0 ? <p className="muted-text">No reports yet.</p> : reports.slice(0, 5).map((report) => (
          <div className="report-item" key={report.id}>
            <div><strong>{report.category.replaceAll('_', ' ')}</strong><p>{report.description}</p></div>
            <span className={`status-chip ${report.status}`}>{report.status}</span>
          </div>
        ))}
      </div>
    </section>
  )
}
