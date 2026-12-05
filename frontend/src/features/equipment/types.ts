// @trace FR-EQUIP-01 FR-EQUIP-02 FR-EQUIP-07
// Response shapes of the equipment API (API spec Core v1.26 section 8; backend WO-208) and the lookups SCR-EQUIP-01 needs.
// Parsed strictly at the boundary. Amount keys that the server leaves out (FIELD_WORKER) stay undefined, never 0.
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export interface Warning {
  code: string
  message: string
}
export interface UsageRecord {
  equipment_usage_id: string
  work_log_id: string
  equipment_code_id: string | null
  equipment_code: string | null
  equipment_class: string | null
  equipment_name: string
  ownership_type: string
  usage_hours: number | null
  usage_area_m2: number | null
  rate_basis: string | null
  unit_rate_amount?: number | null
  total_cost_amount?: number | null
  is_cancelled: boolean
  updated_at: string
  warnings: Warning[]
}
export interface Group {
  usage_count: number
  usage_hours: number
  usage_area_m2: number
  total_cost_amount: number
}
export interface EquipmentRow extends Group {
  equipment_code_id: string | null
  equipment_code: string | null
  equipment_name: string
}
export interface SummaryRecord {
  crop_cycle_id: string
  totals: Group
  by_ownership: Array<Group & { ownership_type: string }>
  by_rate_basis: Array<Group & { rate_basis: string }>
  by_equipment: EquipmentRow[]
}
export interface LogOption {
  work_log_id: string
  crop_cycle_id: string
  log_date: string
  work_code: string | null
  work_name: string | null
}
export interface CycleOption {
  crop_cycle_id: string
  status: string
}

function items(body: unknown, what: string): Obj[] {
  if (!isObj(body) || !Array.isArray(body.items) || !body.items.every(isObj)) throw new Error(`${what}: unexpected response body`)
  return body.items as Obj[]
}
function reqStr(o: Obj, k: string, what: string): string {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} missing`)
  return v
}
const optStr = (v: unknown): string | null => (typeof v === 'string' ? v : null)
const optNum = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
function reqNum(o: Obj, k: string, what: string): number {
  const v = o[k]
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`${what}: ${k} missing`)
  return v
}

export function parseUsage(o: unknown): UsageRecord {
  if (!isObj(o)) throw new Error('usage: unexpected response body')
  const w = Array.isArray(o.warnings) ? o.warnings.filter(isObj).map((x) => ({ code: optStr(x.code) ?? '', message: optStr(x.message) ?? '' })) : []
  const r: UsageRecord = {
    equipment_usage_id: reqStr(o, 'equipment_usage_id', 'usage'),
    work_log_id: reqStr(o, 'work_log_id', 'usage'),
    equipment_code_id: optStr(o.equipment_code_id),
    equipment_code: optStr(o.equipment_code),
    equipment_class: optStr(o.equipment_class),
    equipment_name: optStr(o.equipment_name) ?? '',
    ownership_type: reqStr(o, 'ownership_type', 'usage'),
    usage_hours: optNum(o.usage_hours),
    usage_area_m2: optNum(o.usage_area_m2),
    rate_basis: optStr(o.rate_basis),
    is_cancelled: o.is_cancelled === true,
    updated_at: optStr(o.updated_at) ?? '',
    warnings: w,
  }
  if ('unit_rate_amount' in o) r.unit_rate_amount = optNum(o.unit_rate_amount)
  if ('total_cost_amount' in o) r.total_cost_amount = optNum(o.total_cost_amount)
  return r
}
export const parseUsages = (body: unknown): UsageRecord[] => items(body, 'equipment usages').map(parseUsage)

function group(o: unknown, what: string): Group {
  if (!isObj(o)) throw new Error(`${what}: unexpected body`)
  return { usage_count: reqNum(o, 'usage_count', what), usage_hours: reqNum(o, 'usage_hours', what), usage_area_m2: reqNum(o, 'usage_area_m2', what), total_cost_amount: reqNum(o, 'total_cost_amount', what) }
}
const list = (v: unknown, what: string): Obj[] => {
  if (!Array.isArray(v) || !v.every(isObj)) throw new Error(`${what}: unexpected body`)
  return v as Obj[]
}
export function parseSummary(body: unknown): SummaryRecord {
  if (!isObj(body)) throw new Error('summary: unexpected response body')
  return {
    crop_cycle_id: reqStr(body, 'crop_cycle_id', 'summary'),
    totals: group(body.totals, 'totals'),
    by_ownership: list(body.by_ownership, 'by_ownership').map((o) => ({ ownership_type: reqStr(o, 'ownership_type', 'by_ownership'), ...group(o, 'by_ownership') })),
    by_rate_basis: list(body.by_rate_basis, 'by_rate_basis').map((o) => ({ rate_basis: reqStr(o, 'rate_basis', 'by_rate_basis'), ...group(o, 'by_rate_basis') })),
    by_equipment: list(body.by_equipment, 'by_equipment').map((o) => ({ equipment_code_id: optStr(o.equipment_code_id), equipment_code: optStr(o.equipment_code), equipment_name: optStr(o.equipment_name) ?? '', ...group(o, 'by_equipment') })),
  }
}
export const parseLogs = (body: unknown): LogOption[] =>
  items(body, 'work-logs').map((o) => ({ work_log_id: reqStr(o, 'work_log_id', 'work log'), crop_cycle_id: reqStr(o, 'crop_cycle_id', 'work log'), log_date: reqStr(o, 'log_date', 'work log'), work_code: optStr(o.work_code), work_name: optStr(o.work_name) }))
export const parseCycles = (body: unknown): CycleOption[] =>
  items(body, 'crop-cycles').map((o) => ({ crop_cycle_id: reqStr(o, 'crop_cycle_id', 'crop cycle'), status: optStr(o.status) ?? '' }))
