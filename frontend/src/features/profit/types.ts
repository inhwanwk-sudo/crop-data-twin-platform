// @trace FR-PROFIT-01 FR-PROFIT-02 FR-PROFIT-04 FR-PROFIT-06 FR-PROFIT-07 FR-PROFIT-08 FR-PROFIT-09 FR-COST-04
// Response shape of GET/POST /crop-cycles/{id}/profit-summary (API spec Core v1.26 section 13, backend WO-308, qa-checked in WO-316). Parsed strictly at the
// boundary: a body of another shape is a load error, never an empty screen. Field names are the API field names. Numbers arrive as JSON numbers (Decimal ->
// float on the server); a numeric string is accepted too. Nothing here is calculated: the screen shows the server's figures as received.

type Obj = Record<string, unknown>
export const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export function obj(v: unknown, what: string): Obj {
  if (!isObj(v)) throw new Error(`Unexpected ${what}`)
  return v
}
export function str(o: Obj, k: string, what: string): string {
  const v = o[k]
  if (typeof v !== 'string') throw new Error(`Unexpected ${what}.${k}`)
  return v
}
export const optStr = (v: unknown): string | null => (typeof v === 'string' ? v : null)
function toNum(v: unknown): number {
  return typeof v === 'number' ? v : typeof v === 'string' && v.trim() !== '' ? Number(v) : Number.NaN
}
export function num(o: Obj, k: string, what: string): number {
  const n = toNum(o[k])
  if (!Number.isFinite(n)) throw new Error(`Unexpected ${what}.${k}`)
  return n
}
/** A number that may be null (not computable, not set) or absent; anything else that is not a number is an error. */
export function numOrNull(o: Obj, k: string, what: string): number | null {
  const v = o[k]
  if (v === null || v === undefined) return null
  const n = toNum(v)
  if (!Number.isFinite(n)) throw new Error(`Unexpected ${what}.${k}`)
  return n
}

export interface SubsidyBreakdown {
  /** 운영비 보전형: deducted from the cost. */
  operating_offset_amount: number
  /** 소득 보전형: other income, added to the profit. */
  income_offset_amount: number
  /** 자산성 투자 지원: outside the profit, shown separately. */
  asset_investment_amount: number
}
export interface HarvestGap {
  target_qty_kg: number | null
  actual_qty_kg: number | null
  gap_qty_kg: number | null
  gap_pct: number | null
}
export interface ProfitGap {
  target_amount: number | null
  actual_amount: number | null
  gap_amount: number | null
  gap_pct: number | null
}
export interface TargetGap {
  /** SET, or TARGET_NOT_SET ("목표 미설정"). */
  status: string
  harvest: HarvestGap
  profit: ProfitGap
  message: string | null
}
export interface BasisComparison {
  /** Management basis cost minus cash basis cost. */
  cost_difference_amount: number
  /** Cash basis profit minus management basis profit. */
  net_profit_difference_amount: number
}
export interface DataNotice {
  code: string
  message: string
}
/** Extended (ADR-0055): displayed only, never subtracted again. */
export interface LossFactor {
  label: string
  /** The figure; its unit is `unit` (default: won). null = not computable (the server sent null). */
  amount: number | null
  /** 'kg' for a quantity, 'won_per_kg' for a unit cost; absent = won. */
  unit?: 'kg' | 'won_per_kg'
  /** Small remark next to the figure, e.g. '추정값'. */
  note?: string
  /** The server sent null for a figure it could not compute (no marketable quantity): shown as '산출 불가'. */
  unavailable?: true
}
export interface ProfitSummary {
  crop_cycle_id: string
  basis: string
  total_cost_amount: number
  total_sales_amount: number
  other_income_amount: number
  asset_investment_amount: number
  net_profit_amount: number
  profit_rate_pct: number | null
  profit_rate_reason: string | null
  breakeven_qty_kg: number | null
  breakeven_price_per_kg: number | null
  realized_unit_price: number | null
  breakeven_unavailable_reason: string | null
  breakeven_unavailable_message: string | null
  target_gap: TargetGap
  subsidy_breakdown: SubsidyBreakdown
  confirmation_status: string
  confirmation_label: string
  sales_count: number
  confirmed_sales_count: number
  settled_sales_count: number
  settled_amount: number
  received_amount: number
  outstanding_amount: number
  data_notice: DataNotice | null
  loss_factors: LossFactor[]
  basis_comparison: BasisComparison
  calculated_at: string
}

function parseTarget(v: unknown): TargetGap {
  const o = obj(v, 'target_gap')
  const h = obj(o.harvest, 'target_gap.harvest')
  const p = obj(o.profit, 'target_gap.profit')
  return {
    status: str(o, 'status', 'target_gap'),
    harvest: {
      target_qty_kg: numOrNull(h, 'target_qty_kg', 'harvest'),
      actual_qty_kg: numOrNull(h, 'actual_qty_kg', 'harvest'),
      gap_qty_kg: numOrNull(h, 'gap_qty_kg', 'harvest'),
      gap_pct: numOrNull(h, 'gap_pct', 'harvest'),
    },
    profit: {
      target_amount: numOrNull(p, 'target_amount', 'profit'),
      actual_amount: numOrNull(p, 'actual_amount', 'profit'),
      gap_amount: numOrNull(p, 'gap_amount', 'profit'),
      gap_pct: numOrNull(p, 'gap_pct', 'profit'),
    },
    message: optStr(o.message),
  }
}

/**
 * loss_factors (QA-D-088, WO-407): the server sends [] without storage/disaster rows and otherwise ONE object
 * {storage_loss_qty (kg), storage_loss_amount (won), unit_cost_per_kg (won/kg), disaster_estimated_loss_amount (won), disaster_is_estimate}
 * (numbers or Decimal strings). The object becomes Korean-labelled rows with their unit; a list of {label, amount} rows (the earlier shape) is still read.
 */
const LOSS_KEYS: Array<[string, string, LossFactor['unit']]> = [
  ['storage_loss_qty', '저장 손실 수량', 'kg'],
  ['storage_loss_amount', '저장 손실 금액', undefined],
  ['unit_cost_per_kg', 'kg당 생산원가', 'won_per_kg'],
  ['disaster_estimated_loss_amount', '재해 손실 추정액', undefined],
]
function lossAmount(o: Obj, k: string): number | null {
  const v = o[k]
  if (v === null || v === undefined) return null
  const n = toNum(v)
  if (!Number.isFinite(n)) throw new Error(`Unexpected loss_factors.${k}`)
  return n
}
function parseLoss(v: unknown): LossFactor[] {
  if (v === undefined || v === null) return []
  if (Array.isArray(v)) {
    return v.map((x) => {
      if (typeof x === 'string') return { label: x, amount: null }
      if (!isObj(x)) return { label: '항목', amount: null }
      const label = optStr(x.label) ?? optStr(x.name) ?? optStr(x.type) ?? '항목'
      const amount = toNum(x.amount ?? x.loss_amount)
      return { label, amount: Number.isFinite(amount) ? amount : null }
    })
  }
  if (isObj(v)) {
    const rows: LossFactor[] = []
    for (const [key, label, unit] of LOSS_KEYS) {
      if (!(key in v)) continue
      const row: LossFactor = { label, amount: lossAmount(v, key) }
      if (unit) row.unit = unit
      if (row.amount === null) row.unavailable = true
      if (key === 'disaster_estimated_loss_amount' && v.disaster_is_estimate === true) row.note = '추정값'
      rows.push(row)
    }
    return rows
  }
  throw new Error('Unexpected profit.loss_factors')
}

export function parseProfit(body: unknown): ProfitSummary {
  const o = obj(body, 'profit summary')
  const sub = obj(o.subsidy_breakdown, 'subsidy_breakdown')
  const cmp = obj(o.basis_comparison, 'basis_comparison')
  const notice = o.data_notice === null || o.data_notice === undefined ? null : obj(o.data_notice, 'data_notice')
  return {
    crop_cycle_id: str(o, 'crop_cycle_id', 'profit'),
    basis: typeof o.basis === 'string' ? o.basis : str(o, 'profit_basis', 'profit'),
    total_cost_amount: num(o, 'total_cost_amount', 'profit'),
    total_sales_amount: num(o, 'total_sales_amount', 'profit'),
    other_income_amount: num(o, 'other_income_amount', 'profit'),
    asset_investment_amount: num(o, 'asset_investment_amount', 'profit'),
    net_profit_amount: num(o, 'net_profit_amount', 'profit'),
    profit_rate_pct: numOrNull(o, 'profit_rate_pct', 'profit'),
    profit_rate_reason: optStr(o.profit_rate_reason),
    breakeven_qty_kg: numOrNull(o, 'breakeven_qty_kg', 'profit'),
    breakeven_price_per_kg: numOrNull(o, 'breakeven_price_per_kg', 'profit'),
    realized_unit_price: numOrNull(o, 'realized_unit_price', 'profit'),
    breakeven_unavailable_reason: optStr(o.breakeven_unavailable_reason),
    breakeven_unavailable_message: optStr(o.breakeven_unavailable_message),
    target_gap: parseTarget(o.target_gap),
    subsidy_breakdown: {
      operating_offset_amount: num(sub, 'operating_offset_amount', 'subsidy_breakdown'),
      income_offset_amount: num(sub, 'income_offset_amount', 'subsidy_breakdown'),
      asset_investment_amount: num(sub, 'asset_investment_amount', 'subsidy_breakdown'),
    },
    confirmation_status: str(o, 'confirmation_status', 'profit'),
    confirmation_label: optStr(o.confirmation_label) ?? '',
    sales_count: num(o, 'sales_count', 'profit'),
    confirmed_sales_count: num(o, 'confirmed_sales_count', 'profit'),
    settled_sales_count: num(o, 'settled_sales_count', 'profit'),
    settled_amount: num(o, 'settled_amount', 'profit'),
    received_amount: num(o, 'received_amount', 'profit'),
    outstanding_amount: num(o, 'outstanding_amount', 'profit'),
    data_notice: notice ? { code: str(notice, 'code', 'data_notice'), message: str(notice, 'message', 'data_notice') } : null,
    loss_factors: parseLoss(o.loss_factors),
    basis_comparison: {
      cost_difference_amount: num(cmp, 'cost_difference_amount', 'basis_comparison'),
      net_profit_difference_amount: num(cmp, 'net_profit_difference_amount', 'basis_comparison'),
    },
    calculated_at: optStr(o.calculated_at) ?? '',
  }
}

/** GET /crop-cycles (crop-cycle lookup for the selector): only the id and status are needed. */
export interface CycleOption {
  crop_cycle_id: string
  status: string
}
export function parseCycles(body: unknown): CycleOption[] {
  const o = obj(body, 'crop cycles')
  if (!Array.isArray(o.items)) throw new Error('Unexpected crop cycles.items')
  return o.items.map((raw) => {
    const c = obj(raw, 'crop cycle')
    return { crop_cycle_id: str(c, 'crop_cycle_id', 'crop cycle'), status: optStr(c.status) ?? '' }
  })
}
