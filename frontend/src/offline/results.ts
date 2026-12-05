// @trace FR-WORK-03 FR-WORK-04
// Strict parsing of the POST /work-logs/sync answer (RESULT-WO-204 section 5 A-5, WO-204c): a body of another shape is an error that
// the engine treats as a failed delivery (retry) — never as "everything synced".
import type { ErrorInfo, SyncResultItem } from './types'

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)
const STATUSES = ['SYNCED', 'DUPLICATE', 'CONFLICT', 'ERROR'] as const

function parseError(v: unknown): ErrorInfo {
  if (!isObj(v)) return { status_code: 500, error_code: 'UNKNOWN', message: '', field_errors: [] }
  const fe = Array.isArray(v.field_errors) ? v.field_errors : []
  return {
    status_code: typeof v.status_code === 'number' ? v.status_code : 500,
    error_code: typeof v.error_code === 'string' ? v.error_code : 'UNKNOWN',
    message: typeof v.message === 'string' ? v.message : '',
    field_errors: fe
      .filter(isObj)
      .map((f) => ({ field: String(f.field ?? ''), code: String(f.code ?? ''), message: String(f.message ?? '') })),
  }
}

function parseConflictData(v: unknown): Record<string, { local: unknown; server: unknown }> | null {
  if (!isObj(v)) return null
  const out: Record<string, { local: unknown; server: unknown }> = {}
  for (const [k, x] of Object.entries(v)) if (isObj(x)) out[k] = { local: x.local, server: x.server }
  return out
}

export function parseSyncResponse(body: unknown): SyncResultItem[] {
  if (!isObj(body) || !Array.isArray(body.results)) throw new Error('sync: unexpected response body')
  return body.results.map((raw, i) => {
    if (!isObj(raw)) throw new Error('sync: unexpected result item')
    const tid = raw.client_temp_id
    const status = raw.status
    if (typeof tid !== 'string' || tid === '') throw new Error('sync: result without client_temp_id')
    if (typeof status !== 'string' || !(STATUSES as readonly string[]).includes(status)) throw new Error('sync: unknown result status')
    const id = typeof raw.work_log_id === 'string' && raw.work_log_id !== '' ? raw.work_log_id : null
    if ((status === 'SYNCED' || status === 'DUPLICATE' || status === 'CONFLICT') && id === null) throw new Error('sync: result without work_log_id')
    const item: SyncResultItem = {
      index: typeof raw.index === 'number' ? raw.index : i,
      client_temp_id: tid,
      status: status as SyncResultItem['status'],
      work_log_id: id,
      sync_status: typeof raw.sync_status === 'string' ? raw.sync_status : null,
      conflict_fields: Array.isArray(raw.conflict_fields) ? raw.conflict_fields.filter((x): x is string => typeof x === 'string') : [],
      sync_conflict_data: parseConflictData(raw.sync_conflict_data),
      error: status === 'ERROR' ? parseError(raw.error) : null,
    }
    if (isObj(raw.sub_records)) item.sub_records = raw.sub_records as SyncResultItem['sub_records']
    return item
  })
}
