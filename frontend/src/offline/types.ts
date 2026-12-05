// @trace FR-WORK-03 FR-WORK-04
// Shapes of the offline outbox (ADR-0085, architecture v1.2 section 8). Only work input values are stored: no token, no personal data,
// no money (FIELD_WORKER never enters or sees a price, ADR-0176). Times are epoch milliseconds.

/** Local sync states of the spec (SCR-WORK-M-01 item 7): LOCAL_SAVED, SYNC_PENDING, SYNCED, SYNC_FAILED. */
export type OutboxStatus = 'LOCAL_SAVED' | 'SYNC_PENDING' | 'SYNCED' | 'SYNC_FAILED'

/** Why a SYNC_FAILED entry failed: decides the guidance text and whether "다시 보내기" is offered. CONFLICT is never resent. */
export type FailureKind = 'VALIDATION' | 'CLOSED_PERIOD' | 'FORBIDDEN' | 'CONFLICT' | 'REJECTED'

/** A sub-record row of a sync item: the body of its module's create call plus the mandatory client_temp_id (ADR-0175). */
export interface SubRow {
  client_temp_id: string
  [key: string]: unknown
}

/** One item of POST /work-logs/sync (API Core v1.26 section 5, RESULT-WO-204/204c). */
export interface WorkLogPayload {
  client_temp_id: string
  crop_cycle_id: string
  work_code_id: string
  log_date: string
  work_plan_id?: string
  is_exception_work: boolean
  complete_plan: boolean
  details?: string
  actual_qty?: number
  actual_unit?: string
  materials?: SubRow[]
  labor?: SubRow[]
  equipment?: SubRow[]
}

export interface FieldErrorInfo {
  field: string
  code: string
  message: string
}

export interface ErrorInfo {
  status_code: number
  error_code: string
  message: string
  field_errors: FieldErrorInfo[]
}

export interface ConflictInfo {
  work_log_id: string | null
  fields: string[]
  /** `{ field: { local, server } }`; money keys are removed by the server for FIELD_WORKER and hidden by the screen too. */
  data: Record<string, { local: unknown; server: unknown }>
}

/** What the lists show without opening the payload. */
export interface DisplayInfo {
  cycle: string
  work_name: string
  plan_label?: string
}

export interface OutboxLog {
  client_temp_id: string
  /** app_user_id of the signed-in user: another user on the same phone never sees or sends it. */
  owner: string
  status: OutboxStatus
  failure_kind: FailureKind | null
  payload: WorkLogPayload
  display: DisplayInfo
  created_at: number
  updated_at: number
  attempts: number
  next_attempt_at: number | null
  last_attempt_at: number | null
  last_error: ErrorInfo | null
  work_log_id: string | null
  conflict: ConflictInfo | null
  synced_at: number | null
}

export type PhotoStatus = 'QUEUED' | 'UPLOADING' | 'FAILED' | 'DONE'

/** Photo queue entry (`outbox_photo`): uploaded only after its log is on the server; the Blob is dropped once uploaded. */
export interface OutboxPhoto {
  photo_id: string
  owner: string
  log_client_temp_id: string
  blob: Blob | null
  name: string
  type: string
  size: number
  status: PhotoStatus
  attempts: number
  next_attempt_at: number | null
  last_error: ErrorInfo | null
  work_log_id: string | null
  created_at: number
}

/** Result of one item of the sync answer. */
export interface SyncResultItem {
  index: number
  client_temp_id: string
  status: 'SYNCED' | 'DUPLICATE' | 'CONFLICT' | 'ERROR'
  work_log_id: string | null
  sync_status: string | null
  conflict_fields: string[]
  sync_conflict_data: Record<string, { local: unknown; server: unknown }> | null
  error: ErrorInfo | null
  sub_records?: Record<string, Array<{ client_temp_id: string; status: string; usage_id?: string }>>
}

export interface Transport {
  /** POST /work-logs/sync; resolves with the parsed JSON body, rejects with an ApiError-like object (`status`). */
  syncBatch(items: WorkLogPayload[]): Promise<unknown>
  /** POST /work-logs/{id}/photos (multipart, channel MOBILE). */
  uploadPhoto(workLogId: string, photo: OutboxPhoto): Promise<void>
}
