// @trace FR-DISASTER-01 FR-DISASTER-02 FR-AUTH-04
// Response shapes of the disaster API (API spec Extended v1.10 section 3; backend WO-404). Parsed strictly at the boundary. A viewer without the money right never gets the
// loss estimate out of the parser, even if a (misbehaving) server sent it: the API is the real judge, this is defense in depth (FR-AUTH-04, ADR-0176 #2).
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export type Channel = 'MOBILE' | 'PC'

export interface Photo {
  file_id: string
  upload_channel: Channel
  created_at: string | null
}
export interface DisasterLog {
  disaster_log_id: string
  crop_cycle_id: string
  field_id: string | null
  disaster_detail_id: string
  disaster_detail_name: string
  symptom_detail_id: string | null
  symptom_detail_name: string | null
  start_date: string
  end_date: string | null
  is_ongoing: boolean
  damaged_area_m2: number
  /** Absent for a viewer without the money right; null = not entered yet. */
  estimated_loss_amount?: number | null
  evidence_photo_count: number
  created_by: string | null
  updated_at: string | null
  /** The server cancelled it; the list endpoint leaves such rows out, a locally cancelled row carries the mark until the next read. */
  cancelled: boolean
  cancel_reason: string | null
  evidence_photos: Photo[]
}
export interface DisasterList {
  items: DisasterLog[]
  total: number
}
export interface LossByType {
  disaster_detail_id: string
  name: string
  record_count: number
  amount: number
}
export interface Loss {
  total: number
  is_estimate: boolean
  record_count: number
  unestimated_count: number
  by_type: LossByType[]
}
export interface CycleOption {
  crop_cycle_id: string
  status: string
}

const str = (o: Obj, k: string, what: string): string => {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} is missing`)
  return v
}
const strOrNull = (o: Obj, k: string): string | null => (typeof o[k] === 'string' && o[k] !== '' ? (o[k] as string) : null)
const num = (o: Obj, k: string, what: string): number => {
  const v = o[k]
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`${what}: ${k} must be a number`)
  return v
}
/** A number or a plain numeric text: the real backend answers Decimal sums of the loss endpoint as JSON text ("1000"), the log fields as numbers (probe in WO-423 real run). */
const numLike = (o: Obj, k: string, what: string): number => {
  const v = o[k]
  const n = typeof v === 'string' && /^-?\d+(\.\d+)?$/.test(v.trim()) ? Number(v) : v
  if (typeof n !== 'number' || !Number.isFinite(n)) throw new Error(`${what}: ${k} must be a number`)
  return n
}
const numOrNull = (o: Obj, k: string, what: string): number | null => {
  const v = o[k]
  if (v === null || v === undefined) return null
  return numLike(o, k, what)
}

export function parsePhoto(v: unknown): Photo {
  if (!isObj(v)) throw new Error('photo: unexpected body')
  const ch = v.upload_channel
  if (ch !== 'MOBILE' && ch !== 'PC') throw new Error('photo: upload_channel is unknown')
  return { file_id: str(v, 'file_id', 'photo'), upload_channel: ch, created_at: strOrNull(v, 'created_at') }
}

export function parseLog(v: unknown, showMoney: boolean): DisasterLog {
  if (!isObj(v)) throw new Error('disaster: unexpected response body')
  const w = 'disaster'
  const photos = Array.isArray(v.evidence_photos) ? v.evidence_photos.map(parsePhoto) : []
  const log: DisasterLog = {
    disaster_log_id: str(v, 'disaster_log_id', w),
    crop_cycle_id: str(v, 'crop_cycle_id', w),
    field_id: strOrNull(v, 'field_id'),
    disaster_detail_id: str(v, 'disaster_detail_id', w),
    disaster_detail_name: strOrNull(v, 'disaster_detail_name') ?? '',
    symptom_detail_id: strOrNull(v, 'symptom_detail_id'),
    symptom_detail_name: strOrNull(v, 'symptom_detail_name'),
    start_date: str(v, 'start_date', w),
    end_date: strOrNull(v, 'end_date'),
    is_ongoing: v.end_date === null || v.end_date === undefined,
    damaged_area_m2: num(v, 'damaged_area_m2', w),
    evidence_photo_count: typeof v.evidence_photo_count === 'number' ? v.evidence_photo_count : photos.length,
    created_by: strOrNull(v, 'created_by'),
    updated_at: strOrNull(v, 'updated_at'),
    cancelled: typeof v.cancelled_at === 'string' && v.cancelled_at !== '',
    cancel_reason: strOrNull(v, 'cancel_reason'),
    evidence_photos: photos,
  }
  if (showMoney) log.estimated_loss_amount = numOrNull(v, 'estimated_loss_amount', w)
  return log
}

export function parseList(v: unknown, showMoney: boolean): DisasterList {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('disaster list: unexpected response body')
  const items = v.items.map((x) => parseLog(x, showMoney))
  return { items, total: typeof v.total === 'number' ? v.total : items.length }
}

export function parseLoss(v: unknown): Loss {
  if (!isObj(v)) throw new Error('loss: unexpected response body')
  const w = 'loss'
  const by = Array.isArray(v.by_disaster_type) ? v.by_disaster_type : []
  return {
    total: numLike(v, 'total_estimated_loss_amount', w),
    is_estimate: v.is_estimate !== false,
    record_count: num(v, 'record_count', w),
    unestimated_count: num(v, 'unestimated_count', w),
    by_type: by.map((x) => {
      if (!isObj(x)) throw new Error('loss: by_disaster_type item')
      return { disaster_detail_id: str(x, 'disaster_detail_id', w), name: strOrNull(x, 'disaster_name') ?? '', record_count: num(x, 'record_count', w), amount: numLike(x, 'estimated_loss_amount', w) }
    }),
  }
}

export function parseCycles(v: unknown): CycleOption[] {
  if (!isObj(v) || !Array.isArray(v.items)) throw new Error('cycle list: unexpected response body')
  return v.items.filter(isObj).map((x) => ({ crop_cycle_id: str(x, 'crop_cycle_id', 'cycle'), status: strOrNull(x, 'status') ?? '' }))
}
