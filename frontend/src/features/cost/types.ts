// @trace FR-COST-01 FR-COST-03 FR-COST-04 FR-COST-09 FR-EQUIP-03 FR-AUTH-04
// Response shapes of the cost API (API spec Core v1.26 section 9; backend WO-301 cost rows/summary/holding costs, WO-302 allocation groups, qa-reviewed in
// WO-316). Parsed strictly at the boundary: another shape throws instead of rendering a half-filled screen. Amount keys the server leaves out (FIELD_WORKER,
// ADR-0176) stay undefined, never 0.
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export type RecognitionBasis = 'CASH' | 'MANAGEMENT'
export type CostOrigin = 'DIRECT' | 'ALLOCATED'

export interface CostRow {
  cost_log_id: string
  crop_cycle_id: string
  cost_category: string
  /** null for a subsidy without a cost item (RESULT-WO-302 B-5: the item is optional there). */
  cost_detail_code_id: string | null
  cost_detail_code: string | null
  cost_detail_name: string | null
  cost_origin: CostOrigin
  recognition_basis: RecognitionBasis
  allocation_basis: string | null
  allocation_group_id: string | null
  amount?: number
  subsidy_type_code: string | null
  subsidy_name: string | null
  source_table: string | null
  equipment_code_id: string | null
  incurred_date: string
  is_manual: boolean
  editable: boolean
  is_cancelled: boolean
  cancel_reason: string | null
  updated_at: string
}
export interface CostList {
  items: CostRow[]
  total: number
  limit: number
  offset: number
}
export interface CategoryAmount {
  cost_category: string
  amount: number
}
export interface CostSummary {
  crop_cycle_id: string
  basis: RecognitionBasis
  row_count: number
  total_amount?: number
  by_category: CategoryAmount[]
  cash_total_amount?: number
  management_total_amount?: number
  difference_amount?: number
  subsidy_breakdown: Record<string, number>
  subsidy_total_amount?: number
}
export interface AllocationGroup {
  allocation_group_id: string
  cost_category: string
  cost_detail_code_id: string | null
  cost_detail_code: string | null
  allocation_basis: string | null
  recognition_basis: string | null
  incurred_date: string | null
  amount?: number
  live_amount?: number
  is_cancelled: boolean
  updated_at: string
  items: CostRow[]
}
export interface HoldingItem {
  cost_detail_code: string
  cost_detail_name: string
  kind: 'OWNED' | 'RENTAL'
  amount?: number
  row_count: number
}
export interface HoldingSummary {
  items: HoldingItem[]
  owned_total?: number
  rental_total?: number
  total?: number
}
export interface CycleOption {
  crop_cycle_id: string
  status: string
}

function reqStr(o: Obj, k: string, what: string): string {
  const v = o[k]
  if (typeof v !== 'string' || v === '') throw new Error(`${what}: ${k} missing`)
  return v
}
const optStr = (v: unknown): string | null => (typeof v === 'string' ? v : null)
const optNum = (v: unknown): number | undefined => (typeof v === 'number' && Number.isFinite(v) ? v : undefined)
function reqNum(o: Obj, k: string, what: string): number {
  const v = o[k]
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`${what}: ${k} missing`)
  return v
}
function oneOf<T extends string>(o: Obj, k: string, allowed: readonly T[], what: string): T {
  const v = o[k]
  if (typeof v !== 'string' || !(allowed as readonly string[]).includes(v)) throw new Error(`${what}: ${k} unexpected`)
  return v as T
}

export function parseCostRow(o: unknown): CostRow {
  if (!isObj(o)) throw new Error('cost row: unexpected response body')
  const r: CostRow = {
    cost_log_id: reqStr(o, 'cost_log_id', 'cost row'),
    crop_cycle_id: reqStr(o, 'crop_cycle_id', 'cost row'),
    cost_category: reqStr(o, 'cost_category', 'cost row'),
    cost_detail_code_id: optStr(o.cost_detail_code_id),
    cost_detail_code: optStr(o.cost_detail_code),
    cost_detail_name: optStr(o.cost_detail_name),
    cost_origin: oneOf(o, 'cost_origin', ['DIRECT', 'ALLOCATED'] as const, 'cost row'),
    recognition_basis: oneOf(o, 'recognition_basis', ['CASH', 'MANAGEMENT'] as const, 'cost row'),
    allocation_basis: optStr(o.allocation_basis),
    allocation_group_id: optStr(o.allocation_group_id),
    subsidy_type_code: optStr(o.subsidy_type_code),
    subsidy_name: optStr(o.subsidy_name),
    source_table: optStr(o.source_table),
    equipment_code_id: optStr(o.equipment_code_id),
    incurred_date: reqStr(o, 'incurred_date', 'cost row'),
    is_manual: o.is_manual === true,
    editable: o.editable === true,
    is_cancelled: o.is_cancelled === true,
    cancel_reason: optStr(o.cancel_reason),
    updated_at: reqStr(o, 'updated_at', 'cost row'),
  }
  if ('amount' in o) r.amount = optNum(o.amount)
  return r
}

export function parseCostList(body: unknown): CostList {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('cost list: unexpected response body')
  const items = body.items.map(parseCostRow)
  return { items, total: optNum(body.total) ?? items.length, limit: optNum(body.limit) ?? items.length, offset: optNum(body.offset) ?? 0 }
}

export function parseSummary(body: unknown): CostSummary {
  if (!isObj(body)) throw new Error('cost summary: unexpected response body')
  const subs: Record<string, number> = {}
  if (isObj(body.subsidy_breakdown)) for (const [k, v] of Object.entries(body.subsidy_breakdown)) if (typeof v === 'number') subs[k] = v
  const by: CategoryAmount[] = []
  if (Array.isArray(body.by_category)) {
    for (const c of body.by_category) if (isObj(c)) by.push({ cost_category: reqStr(c, 'cost_category', 'cost summary'), amount: reqNum(c, 'amount', 'cost summary') })
  }
  const s: CostSummary = {
    crop_cycle_id: reqStr(body, 'crop_cycle_id', 'cost summary'),
    basis: oneOf(body, 'basis', ['CASH', 'MANAGEMENT'] as const, 'cost summary'),
    row_count: optNum(body.row_count) ?? 0,
    by_category: by,
    subsidy_breakdown: subs,
  }
  if ('total_amount' in body) s.total_amount = optNum(body.total_amount)
  if ('cash_total_amount' in body) s.cash_total_amount = optNum(body.cash_total_amount)
  if ('management_total_amount' in body) s.management_total_amount = optNum(body.management_total_amount)
  if ('difference_amount' in body) s.difference_amount = optNum(body.difference_amount)
  if ('subsidy_total_amount' in body) s.subsidy_total_amount = optNum(body.subsidy_total_amount)
  return s
}

export function parseGroup(body: unknown): AllocationGroup {
  if (!isObj(body) || !Array.isArray(body.items)) throw new Error('allocation group: unexpected response body')
  const g: AllocationGroup = {
    allocation_group_id: reqStr(body, 'allocation_group_id', 'allocation group'),
    cost_category: reqStr(body, 'cost_category', 'allocation group'),
    cost_detail_code_id: optStr(body.cost_detail_code_id),
    cost_detail_code: optStr(body.cost_detail_code),
    allocation_basis: optStr(body.allocation_basis),
    recognition_basis: optStr(body.recognition_basis),
    incurred_date: optStr(body.incurred_date),
    is_cancelled: body.is_cancelled === true,
    updated_at: reqStr(body, 'updated_at', 'allocation group'),
    items: body.items.map(parseCostRow),
  }
  if ('amount' in body) g.amount = optNum(body.amount)
  if ('live_amount' in body) g.live_amount = optNum(body.live_amount)
  return g
}

export function parseHolding(body: unknown): HoldingSummary {
  if (!isObj(body)) throw new Error('holding costs: unexpected response body')
  const items: HoldingItem[] = []
  if (Array.isArray(body.holding_costs)) {
    for (const i of body.holding_costs) {
      if (!isObj(i)) throw new Error('holding costs: unexpected item')
      const row: HoldingItem = {
        cost_detail_code: reqStr(i, 'cost_detail_code', 'holding cost'),
        cost_detail_name: optStr(i.cost_detail_name) ?? reqStr(i, 'cost_detail_code', 'holding cost'),
        kind: oneOf(i, 'kind', ['OWNED', 'RENTAL'] as const, 'holding cost'),
        row_count: optNum(i.row_count) ?? 0,
      }
      if ('amount' in i) row.amount = optNum(i.amount)
      items.push(row)
    }
  }
  const h: HoldingSummary = { items }
  if ('owned_holding_total' in body) h.owned_total = optNum(body.owned_holding_total)
  if ('rental_total' in body) h.rental_total = optNum(body.rental_total)
  if ('holding_total' in body) h.total = optNum(body.holding_total)
  return h
}

export function parseCycles(body: unknown): CycleOption[] {
  if (!isObj(body) || !Array.isArray(body.items) || !body.items.every(isObj)) throw new Error('crop-cycles: unexpected response body')
  return (body.items as Obj[]).map((o) => ({ crop_cycle_id: reqStr(o, 'crop_cycle_id', 'crop cycle'), status: optStr(o.status) ?? '' }))
}
