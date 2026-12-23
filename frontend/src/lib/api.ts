import type { NetworkData, ObstacleReport, Profile, RouteResult, VisionResult } from '../types'

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init)
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const body = await response.json() as { detail?: string }
      message = body.detail ?? message
    } catch {
      // Keep the status-based message when the response is not JSON.
    }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

export const api = {
  network: () => request<NetworkData>('/api/network'),
  nearestNode: (lat: number, lon: number, maxDistanceM = 250) => {
    const query = new URLSearchParams({
      lat: String(lat),
      lon: String(lon),
      max_distance_m: String(maxDistanceM),
    })
    return request<{ node: NetworkData['nodes'][number]; distance_m: number; snapping_limit_m: number }>(
      `/api/network/nearest?${query.toString()}`,
    )
  },
  plan: (payload: { origin_id: string; destination_id: string; profile: Profile; avoid_unlit: boolean; strict_unknown_access: boolean }) =>
    request<RouteResult>('/api/routes/plan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }),
  reports: () => request<ObstacleReport[]>('/api/reports'),
  createReport: (payload: { edge_id: string | null; category: string; description: string }) =>
    request<ObstacleReport>('/api/reports', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }),
  reviewReport: (id: number, status: 'verified' | 'rejected', reviewNote: string, adminKey: string) =>
    request<ObstacleReport>(`/api/reports/${id}/review`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Admin-Key': adminKey },
      body: JSON.stringify({ status, review_note: reviewNote || null }),
    }),
  analyzeImage: async (file: File) => {
    const form = new FormData()
    form.append('image', file)
    return request<VisionResult>('/api/vision/analyze', { method: 'POST', body: form })
  },
  meta: () => request<{
    ai_vision_enabled: boolean
    admin_review_enabled: boolean
    demo_network: boolean
    demo_warning: string
  }>('/api/meta'),
}
