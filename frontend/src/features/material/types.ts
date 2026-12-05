// @trace FR-MATERIAL-01 FR-MATERIAL-02 FR-MATERIAL-03 FR-MATERIAL-04 FR-MATERIAL-05 FR-MATERIAL-07 FR-MATERIAL-08
// Response shapes of the material API (API spec Core v1.26 section 6 DOM-06; backend WO-205 usage, WO-206 stock/safety/cost
// summary) and of the lookups the screens need (crop cycles, work logs). Parsed strictly at the boundary: a body of another
// shape is a load error, never an empty list. Field names are the API field names. A money field that the server left out
// (FIELD_WORKER, FR-AUTH-04) parses as `undefined`, never as 0.

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export interface Warning {
  code: string
  message: string
}

export interface StockItem {
  material_type: string | null
  material_name: string
  material_name_key: string
  unit: string | null
  balance_qty: number
  qty_by_txn_type: Record<string, number>
  /** OK | LOW | UNIT_CHECK | NO_BASELINE (server judged, never recomputed here). */
  safety_status: string
  min_qty: number | null
  last_txn_date: string | null
}

export interface StockTxn {
  stock_txn_id: string
  material_type: string | null
  material_name: string
  material_name_key: string
  txn_type: string
  txn_qty: number
  unit: string | null
  /** undefined = left out by the server. */
  unit_price_amount: number | null | undefined
  txn_date: string
  related_input_usage_id: string | null
  note: string | null
}

export interface StockView {
  items: StockItem[]
  transactions: StockTxn[]
}

export interface StockSaved {
  stock_txn_id: string
  balance_qty: number | null
  safety_status: string | null
  warnings: Warning[]
}

export interface SafetyRow {
  material_safety_stock_id: string
  material_type: string
  material_name: string
  material_name_key: string
  unit: string
  min_qty: number
  effective_start_date: string
  effective_end_date: string | null
  reason: string | null
}

export interface CostSlot {
  amount: number
  count: number
}
export interface CostSummary {
  crop_cycle_id: string
  management: {
    total_amount: number
    usage_count: number
    by_price_source: Record<string, CostSlot>
    by_material_type: Record<string, number>
    by_month: Record<string, number>
    cost_log_total: number
    input_usage_total: number
    matches: boolean
  }
  cash: { total_amount: number; purchase_count: number; by_month: Record<string, number> }
}

export interface FertilizerDetail {
  npk_ratio: string | null
  application_method: string | null
  application_amount_per_area: number | null
}
export interface PesticideDetail {
  target_pest: string | null
  active_ingredient: string | null
  phi_days: number | null
  dilution_ratio: string | null
}

export interface UsageRow {
  input_usage_id: string
  work_log_id: string
  material_type: string
  material_name: string
  quantity: number
  unit: string
  unit_price_type: string
  /** undefined = left out by the server (FIELD_WORKER). */
  unit_price_amount: number | null | undefined
  total_cost_amount: number | null | undefined
  is_cancelled: boolean
  fertilizer_detail: FertilizerDetail | null
  pesticide_detail: PesticideDetail | null
  stock_qty: number | null
  updated_at: string | null
  warnings: Warning[]
}

export interface CycleOption {
  crop_cycle_id: string
  status: string
}

export interface WorkLogOption {
  work_log_id: string
  log_date: string
  work_name: string | null
  details: string | null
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
const money = (o: Obj, k: string): number | null | undefined => (k in o ? optNum(o[k]) : undefined)

export function parseWarnings(v: unknown): Warning[] {
  if (!Array.isArray(v)) return []
  return v.filter(isObj).map((w) => ({ code: optStr(w.code) ?? '', message: optStr(w.message) ?? '' }))
}

function numMap(v: unknown): Record<string, number> {
  const out: Record<string, number> = {}
  if (isObj(v)) for (const [k, n] of Object.entries(v)) if (typeof n === 'number' && Number.isFinite(n)) out[k] = n
  return out
}

export function parseStock(body: unknown): StockView {
  if (!isObj(body) || !Array.isArray(body.items) || !Array.isArray(body.transactions)) throw new Error('stock: unexpected response body')
  return {
    items: items({ items: body.items }, 'stock').map((o) => ({
      material_type: optStr(o.material_type),
      material_name: reqStr(o, 'material_name', 'stock item'),
      material_name_key: reqStr(o, 'material_name_key', 'stock item'),
      unit: optStr(o.unit),
      balance_qty: reqNum(o, 'balance_qty', 'stock item'),
      qty_by_txn_type: numMap(o.qty_by_txn_type),
      safety_status: reqStr(o, 'safety_status', 'stock item'),
      min_qty: optNum(o.min_qty),
      last_txn_date: optStr(o.last_txn_date),
    })),
    transactions: items({ items: body.transactions }, 'stock').map((o) => ({
      stock_txn_id: reqStr(o, 'stock_txn_id', 'stock txn'),
      material_type: optStr(o.material_type),
      material_name: optStr(o.material_name) ?? '',
      material_name_key: optStr(o.material_name_key) ?? '',
      txn_type: reqStr(o, 'txn_type', 'stock txn'),
      txn_qty: reqNum(o, 'txn_qty', 'stock txn'),
      unit: optStr(o.unit),
      unit_price_amount: money(o, 'unit_price_amount'),
      txn_date: reqStr(o, 'txn_date', 'stock txn'),
      related_input_usage_id: optStr(o.related_input_usage_id),
      note: optStr(o.note),
    })),
  }
}

export function parseStockSaved(body: unknown): StockSaved {
  if (!isObj(body)) throw new Error('stock save: unexpected response body')
  return {
    stock_txn_id: reqStr(body, 'stock_txn_id', 'stock save'),
    balance_qty: optNum(body.balance_qty),
    safety_status: optStr(body.safety_status),
    warnings: parseWarnings(body.warnings),
  }
}

export function parseSafety(body: unknown): SafetyRow[] {
  return items(body, 'safety-stocks').map((o) => ({
    material_safety_stock_id: reqStr(o, 'material_safety_stock_id', 'safety stock'),
    material_type: optStr(o.material_type) ?? 'OTHER',
    material_name: reqStr(o, 'material_name', 'safety stock'),
    material_name_key: optStr(o.material_name_key) ?? '',
    unit: reqStr(o, 'unit', 'safety stock'),
    min_qty: reqNum(o, 'min_qty', 'safety stock'),
    effective_start_date: reqStr(o, 'effective_start_date', 'safety stock'),
    effective_end_date: optStr(o.effective_end_date),
    reason: optStr(o.reason),
  }))
}

function slotMap(v: unknown): Record<string, CostSlot> {
  const out: Record<string, CostSlot> = {}
  if (isObj(v)) for (const [k, s] of Object.entries(v)) if (isObj(s)) out[k] = { amount: optNum(s.amount) ?? 0, count: optNum(s.count) ?? 0 }
  return out
}

export function parseCostSummary(body: unknown): CostSummary {
  if (!isObj(body) || !isObj(body.management_basis) || !isObj(body.cash_basis)) throw new Error('cost-summary: unexpected response body')
  const m = body.management_basis
  const c = body.cash_basis
  const check = isObj(m.source_check) ? m.source_check : {}
  return {
    crop_cycle_id: reqStr(body, 'crop_cycle_id', 'cost summary'),
    management: {
      total_amount: reqNum(m, 'total_amount', 'cost summary'),
      usage_count: optNum(m.usage_count) ?? 0,
      by_price_source: slotMap(m.by_price_source),
      by_material_type: numMap(m.by_material_type),
      by_month: numMap(m.by_month),
      cost_log_total: optNum(check.cost_log_total) ?? 0,
      input_usage_total: optNum(check.input_usage_total) ?? 0,
      matches: check.matches !== false,
    },
    cash: { total_amount: reqNum(c, 'total_amount', 'cost summary'), purchase_count: optNum(c.purchase_count) ?? 0, by_month: numMap(c.by_month) },
  }
}

function detail<T>(v: unknown, pick: (o: Obj) => T): T | null {
  return isObj(v) ? pick(v) : null
}

function parseUsage(o: Obj): UsageRow {
  return {
    input_usage_id: reqStr(o, 'input_usage_id', 'usage'),
    work_log_id: optStr(o.work_log_id) ?? '',
    material_type: reqStr(o, 'material_type', 'usage'),
    material_name: optStr(o.material_name) ?? '',
    quantity: reqNum(o, 'quantity', 'usage'),
    unit: reqStr(o, 'unit', 'usage'),
    unit_price_type: optStr(o.unit_price_type) ?? 'ACTUAL',
    unit_price_amount: money(o, 'unit_price_amount'),
    total_cost_amount: money(o, 'total_cost_amount'),
    is_cancelled: o.is_cancelled === true,
    fertilizer_detail: detail(o.fertilizer_detail, (d) => ({ npk_ratio: optStr(d.npk_ratio), application_method: optStr(d.application_method), application_amount_per_area: optNum(d.application_amount_per_area) })),
    pesticide_detail: detail(o.pesticide_detail, (d) => ({ target_pest: optStr(d.target_pest), active_ingredient: optStr(d.active_ingredient), phi_days: optNum(d.phi_days), dilution_ratio: optStr(d.dilution_ratio) })),
    stock_qty: optNum(o.stock_qty),
    updated_at: optStr(o.updated_at),
    warnings: parseWarnings(o.warnings),
  }
}

export const parseUsageList = (body: unknown): UsageRow[] => items(body, 'material usages').map(parseUsage)
export function parseUsageOne(body: unknown): UsageRow {
  if (!isObj(body)) throw new Error('material usage: unexpected response body')
  return parseUsage(body)
}

export function parseCycles(body: unknown): CycleOption[] {
  return items(body, 'crop-cycles').map((o) => ({ crop_cycle_id: reqStr(o, 'crop_cycle_id', 'crop cycle'), status: optStr(o.status) ?? '' }))
}

export function parseWorkLogs(body: unknown): WorkLogOption[] {
  return items(body, 'work-logs').map((o) => ({
    work_log_id: reqStr(o, 'work_log_id', 'work log'),
    log_date: reqStr(o, 'log_date', 'work log'),
    work_name: optStr(o.work_name),
    details: optStr(o.details),
  }))
}
