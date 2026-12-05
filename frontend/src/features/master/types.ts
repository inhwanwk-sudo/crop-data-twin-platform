// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-03 FR-MASTER-04 FR-MASTER-05 FR-MASTER-06 FR-MASTER-07 FR-MASTER-08 FR-MASTER-09 FR-MASTER-10
// Row shapes of the master-data API (API spec Core v1.26 section 1; names are the API field names, WO-101/102 routers).

export type ReviewStatus = 'DRAFT' | 'REVIEWED' | 'APPROVED' | 'DEPRECATED'
export type Confidence = 'A' | 'B' | 'C'
export type SourceStatus = 'PENDING_REVIEW' | 'RESTRICTED_USE' | 'APPROVED' | 'PROHIBITED'

export interface CodeCategory {
  category_id: string
  category_group: string
  category_code: string
  category_name: string
  description: string | null
  is_active: boolean
}

export interface CodeDetail {
  category_id: string
  detail_id: string
  parent_detail_id: string | null
  detail_code: string
  detail_name: string
  confidence_level: Confidence | null
  review_status: ReviewStatus
  is_active: boolean
}

export interface Crop {
  crop_id: string
  crop_code: string
  category_detail_id: string | null
  name: string
  cancelled_at: string | null
  cancel_reason: string | null
}

export interface Variety {
  variety_id: string
  crop_id: string
  variety_code: string
  variety_name: string
  confidence_level: Confidence | null
  review_status: ReviewStatus
}

export interface WorkCode {
  work_code_id: string
  work_code: string
  work_area_detail_id: string | null
  growth_stage_detail_id: string | null
  work_name: string
  is_active: boolean
}

export interface DataSource {
  source_id: string
  source_org: string
  source_name: string
  source_url: string | null
  license_type: string | null
  usage_scope: string | null
  checked_at: string | null
  restriction_note: string | null
  review_status: SourceStatus
}

/** One `audit_log` row of GET /code-details/{id}/history. */
export interface AuditEntry {
  audit_log_id: string
  action_type: string
  before_value: Record<string, unknown> | null
  after_value: Record<string, unknown> | null
  reason: string | null
  performed_at: string
  actor_role: string | null
}
