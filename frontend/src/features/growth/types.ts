// @trace FR-GROW-01 FR-GROW-02 FR-GROW-03 FR-GROW-04
// Response shapes of the growth-survey API (API spec Extended v1.10 section 1; backend WO-401, qa-checked in WO-416). Parsed strictly at the boundary: a record without
// its key fields is refused. There is no money key in any of these bodies (FR-AUTH-04).
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export type Channel = 'MOBILE' | 'PC'
export type RipeningStatus = 'MILKY' | 'DOUGH' | 'RIPE'
const RIPENING: readonly string[] = ['MILKY', 'DOUGH', 'RIPE']

export interface GrowthPhoto {
  file_id: string
  upload_channel: Channel
  description: string | null
  created_at: string | null
  created_by: string | null
}
export interface StageOption {
  growth_stage_detail_id: string
  code: string
  name: string
  required_fields: string[]
}
export interface StageList {
  items: StageOption[]
  /** ADR-0078 section 4: the stage table is provisional; anything the server does not mark as final is shown as provisional. */
  is_provisional: boolean
  note: string
}
export interface GrowthObservation {
  observation_id: string
  crop_cycle_id: string
  growth_stage_detail_id: string
  growth_stage_code: string | null
  growth_stage_name: string
  observed_date: string
  plant_height_cm: number | null
  tiller_count: number | null
  leaf_color: string | null
  heading_date: string | null
  heading_rate_pct: number | null
  ripening_status: RipeningStatus | null
  lodging_yn: boolean | null
  extra_data: Obj | null
  measure_method: string | null
  photo_count: number
  photos: GrowthPhoto[]
  created_by: string | null
  updated_at: string | null
  cancelled: boolean
}
export interface ObservationList {
  items: GrowthObservation[]
  total: number
  limit: number
  offset: number
}
export interface CycleOption {
  crop_cycle_id: string
  status: string
}
export interface StageLatest {
  code: string | null
  name: string
  observed_date: string
  plant_height_cm: number | null
  tiller_count: number | null
  leaf_color: string | null
  heading_date: string | null
  heading_rate_pct: number | null
  ripening_status: RipeningStatus | null
  lodging_yn: boolean | null
}
export interface HarvestSummary {
  harvest_count: number
  period_start: string | null
  period_end: string | null
  raw: number | null
  dried: number | null
  processed: number | null
  marketable: number | null
  non_marketable: number | null
}
export interface QualityLatest {
  test_date: string | null
  moisture_percent: number | null
  defect_rate: number | null
  marketable_rate: number | null
  whole_grain_rate: number | null
  official_grade: string | null
  buyer_grade: string | null
}
export interface QualitySummary {
  test_count: number
  latest: QualityLatest | null
}
export interface GrowthSummary {
  crop_cycle_id: string
  note: string
  observations: GrowthObservation[]
  latest_by_stage: StageLatest[]
  harvest: HarvestSummary | null
  quality: QualitySummary | null
}

const str = (o: Obj, k: string, what: string): string => {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} is missing`)
  return v
}
const optStr = (v: unknown): string | null => (typeof v === 'string' && v !== '' ? v : null)
const optNum = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const optRipening = (v: unknown): RipeningStatus | null => (typeof v === 'string' && RIPENING.includes(v) ? (v as RipeningStatus) : null)
const optBool = (v: unknown): boolean | null => (typeof v === 'boolean' ? v : null)

export function parseStages(body: unknown): StageList {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('growth-stages: unexpected response body')
  const items = body.items.filter(isObj).map((o) => ({
    growth_stage_detail_id: str(o, 'growth_stage_detail_id', 'growth stage'),
    code: typeof o.code === 'string' ? o.code : '',
    name: typeof o.name === 'string' ? o.name : '',
    required_fields: Array.isArray(o.required_fields) ? o.required_fields.filter((x): x is string => typeof x === 'string') : [],
  }))
  return { items, is_provisional: body.is_provisional !== false, note: typeof body.note === 'string' ? body.note : '' }
}

function parsePhoto(v: unknown): GrowthPhoto | null {
  if (!isObj(v) || typeof v.file_id !== 'string') return null
  return { file_id: v.file_id, upload_channel: v.upload_channel === 'PC' ? 'PC' : 'MOBILE', description: optStr(v.description), created_at: optStr(v.created_at), created_by: optStr(v.created_by) }
}
export function parsePhoto1(v: unknown): GrowthPhoto {
  const p = parsePhoto(v)
  if (!p) throw new Error('photo: unexpected response body')
  return p
}

export function parseObservation(v: unknown): GrowthObservation {
  if (!isObj(v)) throw new Error('growth-observation: unexpected response body')
  const w = 'growth-observation'
  const photos = (Array.isArray(v.photos) ? v.photos : []).map(parsePhoto).filter((p): p is GrowthPhoto => p !== null)
  const extra = isObj(v.extra_data) ? v.extra_data : null
  return {
    observation_id: str(v, 'observation_id', w),
    crop_cycle_id: str(v, 'crop_cycle_id', w),
    growth_stage_detail_id: str(v, 'growth_stage_detail_id', w),
    growth_stage_code: optStr(v.growth_stage_code),
    growth_stage_name: typeof v.growth_stage_name === 'string' ? v.growth_stage_name : '',
    observed_date: str(v, 'observed_date', w),
    plant_height_cm: optNum(v.plant_height_cm),
    tiller_count: optNum(v.tiller_count),
    leaf_color: optStr(v.leaf_color),
    heading_date: optStr(v.heading_date),
    heading_rate_pct: optNum(v.heading_rate_pct),
    ripening_status: optRipening(v.ripening_status),
    lodging_yn: optBool(v.lodging_yn),
    extra_data: extra,
    measure_method: extra ? optStr(extra.measure_method) : null,
    photo_count: typeof v.photo_count === 'number' ? v.photo_count : photos.length,
    photos,
    created_by: optStr(v.created_by),
    updated_at: optStr(v.updated_at),
    cancelled: typeof v.cancelled_at === 'string' && v.cancelled_at !== '',
  }
}

export function parseObservationList(body: unknown): ObservationList {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('growth-observations: unexpected response body')
  const items = body.items.map(parseObservation)
  const n = (k: string, d: number) => (typeof body[k] === 'number' ? (body[k] as number) : d)
  return { items, total: n('total', items.length), limit: n('limit', items.length), offset: n('offset', 0) }
}

export function parseCycles(body: unknown): CycleOption[] {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('crop-cycles: unexpected response body')
  return body.items.filter(isObj).map((o) => ({ crop_cycle_id: str(o, 'crop_cycle_id', 'crop cycle'), status: typeof o.status === 'string' ? o.status : '' }))
}

export function parseSummary(body: unknown): GrowthSummary {
  if (!isObj(body)) throw new Error('growth-summary: unexpected response body')
  const obs = (Array.isArray(body.observations) ? body.observations : []).map(parseObservation)
  const stages = (Array.isArray(body.latest_by_stage) ? body.latest_by_stage : []).filter(isObj).map((o) => ({
    code: optStr(o.code),
    name: typeof o.name === 'string' ? o.name : '',
    observed_date: typeof o.observed_date === 'string' ? o.observed_date : '',
    plant_height_cm: optNum(o.plant_height_cm),
    tiller_count: optNum(o.tiller_count),
    leaf_color: optStr(o.leaf_color),
    heading_date: optStr(o.heading_date),
    heading_rate_pct: optNum(o.heading_rate_pct),
    ripening_status: optRipening(o.ripening_status),
    lodging_yn: optBool(o.lodging_yn),
  }))
  let harvest: HarvestSummary | null = null
  if (isObj(body.harvest)) {
    const h = body.harvest
    const p = isObj(h.period) ? h.period : {}
    harvest = {
      harvest_count: typeof h.harvest_count === 'number' ? h.harvest_count : 0,
      period_start: optStr(p.start),
      period_end: optStr(p.end),
      raw: optNum(h.raw_harvest_qty_total),
      dried: optNum(h.dried_qty_total),
      processed: optNum(h.processed_qty_total),
      marketable: optNum(h.marketable_qty_total),
      non_marketable: optNum(h.non_marketable_qty_total),
    }
  }
  let quality: QualitySummary | null = null
  if (isObj(body.quality)) {
    const q = body.quality
    const l = isObj(q.latest) ? q.latest : null
    quality = {
      test_count: typeof q.test_count === 'number' ? q.test_count : 0,
      latest: l
        ? {
            test_date: optStr(l.test_date),
            moisture_percent: optNum(l.moisture_percent),
            defect_rate: optNum(l.defect_rate),
            marketable_rate: optNum(l.marketable_rate),
            whole_grain_rate: optNum(l.whole_grain_rate),
            official_grade: optStr(l.official_grade),
            buyer_grade: optStr(l.buyer_grade),
          }
        : null,
    }
  }
  return { crop_cycle_id: str(body, 'crop_cycle_id', 'growth-summary'), note: typeof body.note === 'string' ? body.note : '', observations: obs, latest_by_stage: stages, harvest, quality }
}
