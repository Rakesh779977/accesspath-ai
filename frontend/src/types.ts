export type Profile = 'wheelchair' | 'low_vision' | 'mobility_support' | 'standard_walking'

export interface NetworkNode {
  id: string
  name: string
  x?: number
  y?: number
  lat?: number
  lon?: number
  tags?: Record<string, unknown>
}

export interface NetworkEdge {
  id: string
  source: string
  target: string
  length_m: number
  tags: Record<string, unknown>
}

export interface NetworkData {
  metadata: { name: string; synthetic?: boolean; [key: string]: unknown }
  warnings: string[]
  nodes: NetworkNode[]
  edges: NetworkEdge[]
}

export interface RouteResult {
  origin_id: string
  destination_id: string
  profile: Profile
  node_ids: string[]
  nodes: NetworkNode[]
  edges: NetworkEdge[]
  distance_m: number
  estimated_minutes: number
  data_coverage: number
  data_coverage_label: string
  warnings: string[]
  instructions: string[]
  excluded_edges_count: number
}

export interface ObstacleReport {
  id: number
  edge_id: string | null
  category: string
  description: string
  status: string
  created_at: string
  reviewed_at: string | null
  review_note: string | null
}

export interface VisionResult {
  hazard_detected: boolean
  hazard_type: string
  confidence: number
  description: string
  visible_accessibility_features: string[]
  limitations: string[]
  status: string
  review_notice: string
}
