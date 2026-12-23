import { useMemo, useState } from 'react'
import type { ObstacleReport } from '../types'

interface Props {
  reports: ObstacleReport[]
  onReview: (id: number, status: 'verified' | 'rejected', note: string, adminKey: string) => Promise<void>
}

export function ModerationPanel({ reports, onReview }: Props) {
  const [adminKey, setAdminKey] = useState('')
  const [reviewNote, setReviewNote] = useState('')
  const [busyId, setBusyId] = useState<number | null>(null)
  const [feedback, setFeedback] = useState('')
  const pending = useMemo(() => reports.filter((report) => report.status === 'pending'), [reports])

  async function review(id: number, status: 'verified' | 'rejected') {
    if (!adminKey.trim()) {
      setFeedback('Enter the operator API key configured on the backend.')
      return
    }
    setBusyId(id)
    setFeedback('')
    try {
      await onReview(id, status, reviewNote.trim(), adminKey)
      setFeedback(`Report #${id} marked ${status}.`)
      setReviewNote('')
    } catch (error) {
      setFeedback(error instanceof Error ? error.message : 'The report could not be reviewed.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="panel moderation-panel" aria-labelledby="moderation-title">
      <div className="section-heading">
        <div>
          <p className="eyebrow">HUMAN-IN-THE-LOOP</p>
          <h2 id="moderation-title">Barrier report review</h2>
        </div>
        <span className="count-pill">{pending.length} pending</span>
      </div>
      <p className="muted-text">
        Review reports before they influence route calculations. Verification should be based on a recent,
        authorized field check—not an AI suggestion alone.
      </p>
      <label>
        Operator API key
        <input
          className="admin-key-input"
          type="password"
          value={adminKey}
          onChange={(event) => setAdminKey(event.target.value)}
          autoComplete="off"
        />
      </label>
      <label>
        Review note (optional)
        <textarea value={reviewNote} onChange={(event) => setReviewNote(event.target.value)} rows={2} maxLength={500} />
      </label>
      {pending.length === 0 ? (
        <p className="muted-text">There are no pending reports to review.</p>
      ) : (
        <div className="moderation-list">
          {pending.map((report) => (
            <article className="moderation-item" key={report.id}>
              <div className="moderation-copy">
                <strong>#{report.id} · {report.category.replaceAll('_', ' ')}</strong>
                <p>{report.description}</p>
                <span>{new Date(report.created_at).toLocaleString()}</span>
              </div>
              <div className="moderation-actions">
                <button type="button" className="review-approve" disabled={busyId !== null} onClick={() => void review(report.id, 'verified')}>
                  {busyId === report.id ? 'Saving…' : 'Verify'}
                </button>
                <button type="button" className="review-reject" disabled={busyId !== null} onClick={() => void review(report.id, 'rejected')}>
                  Reject
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
      {feedback && <p className="form-message" role="status">{feedback}</p>}
      <p className="tiny-note">
        The key is held in this page's memory only. Send it only over HTTPS. This shared-key prototype is not a
        replacement for authenticated operator accounts and role-based access control.
      </p>
    </section>
  )
}
