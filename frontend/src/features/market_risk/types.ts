// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02 FR-AUTH-04
// Response shapes of the market-risk API (API spec Extended v1.10 section 8; backend WO-411) and of the data-source registry (section 7, WO-410). Parsed strictly at the boundary: a body
// of another shape is an error (shown as a load failure), never "empty". A viewer without the money right never gets a price out of the parser, even if a (misbehaving) server sent
// one: the API is the real judge, this is defense in depth (FR-AUTH-04, ADR-0176 #2).
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

export type RiskType = 'PRICE_DROP' | 'PRICE_SURGE' | 'STORAGE_LOSS' | 'MARKET_SHORTAGE'
export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH'
export type Decision = 'SELL_NOW' | 'HOLD_STORAGE' | 'PARTIAL_SALE' | 'REVIEW_CONTRACT'
export type ReviewStatus = 'PENDING_REVIEW' | 'RESTRICTED_USE' | 'APPROVED' | 'PROHIBITED'

const TYPES: readonly string[] = ['PRICE_DROP', 'PRICE_SURGE', 'STORAGE_LOSS', 'MARKET_SHORTAGE']
const LEVELS: readonly string[] = ['LOW', 'MEDIUM', 'HIGH']
const DECISIONS: readonly string[] = ['SELL_NOW', 'HOLD_STORAGE', 'PARTIAL_SALE', 'REVIEW_CONTRACT']
const STATUSES: readonly string[] = ['PENDING_REVIEW', 'RESTRICTED_USE', 'APPROVED', 'PROHIBITED']

/** The four keys of `source` in a record answer (API spec section 7: source_name, license_type, review_status + its id). */
export interface SourceRef {
  source_id: string | null
  source_name: string
  license_type: string | null
  review_status: ReviewStatus
}
export interface ReferenceGap {
  cost_gap_pct: number | null
  target_gap_pct: number | null
  market_below_cost: boolean | null
  market_below_target: boolean | null
}
export interface MarketRisk {
  risk_id: string
  crop_cycle_id: string | null
  crop_id: string
  observed_date: string
  /** Money keys: null when the viewer has no money right (never shown, never kept). */
  market_price: number | null
  price_source: string | null
  price_source_id: string | null
  internal_cost_per_kg: number | null
  target_price: number | null
  risk_type: RiskType | null
  risk_level: RiskLevel | null
  decision_action: Decision | null
  note: string | null
  created_by: string | null
  created_at: string | null
  updated_at: string | null
  cancelled_at: string | null
  cancel_reason: string | null
  source: SourceRef | null
  reference_gap: ReferenceGap | null
}
export interface RiskList {
  items: MarketRisk[]
  total: number
}
/** One row of GET /data-sources (the registry), the columns the badge and the pick list need. */
export interface Source {
  source_id: string
  source_org: string
  source_name: string
  license_type: string | null
  review_status: ReviewStatus
  usage_scope: string | null
  restriction_note: string | null
  checked_at: string | null
}
export interface CycleCost {
  crop_cycle_id: string
  internal_cost_per_kg: number | null
  marketable_qty: number
}
export interface CropCost {
  crop_id: string
  internal_cost_per_kg: number | null
  included_cycle_count: number
  excluded_cycle_count: number
}
export interface CycleOption {
  crop_cycle_id: string
  crop_id: string
  status: string
}

function bad(what: string): never {
  throw new Error(`unexpected response: ${what}`)
}
const str = (r: Obj, k: string, what: string): string => (typeof r[k] === 'string' ? (r[k] as string) : bad(`${what}.${k}`))
const strOrNull = (r: Obj, k: string, what: string): string | null => {
  const v = r[k]
  if (v === null || v === undefined) return null
  return typeof v === 'string' ? v : bad(`${what}.${k}`)
}
/** A number or a numeric string (a NUMERIC column may be serialised either way); null/absent = null. */
function num(r: Obj, k: string, what: string): number | null {
  const v = r[k]
  if (v === null || v === undefined) return null
  if (typeof v === 'number' && Number.isFinite(v)) return v
  if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v)
  return bad(`${what}.${k}`)
}
function oneOf<T extends string>(r: Obj, k: string, allowed: readonly string[], what: string): T | null {
  const v = r[k]
  if (v === null || v === undefined) return null
  return typeof v === 'string' && allowed.includes(v) ? (v as T) : bad(`${what}.${k}`)
}
const boolOrNull = (v: unknown): boolean | null => (typeof v === 'boolean' ? v : null)

function parseSourceRef(raw: unknown): SourceRef | null {
  if (raw === null || raw === undefined) return null
  if (!isObj(raw)) bad('source')
  const status = raw.review_status
  if (typeof status !== 'string' || !STATUSES.includes(status)) bad('source.review_status')
  return {
    source_id: strOrNull(raw, 'source_id', 'source'),
    source_name: str(raw, 'source_name', 'source'),
    license_type: strOrNull(raw, 'license_type', 'source'),
    review_status: status as ReviewStatus,
  }
}
function parseGap(raw: unknown): ReferenceGap | null {
  if (!isObj(raw)) return null
  return {
    cost_gap_pct: num(raw, 'cost_gap_pct', 'reference_gap'),
    target_gap_pct: num(raw, 'target_gap_pct', 'reference_gap'),
    market_below_cost: boolOrNull(raw.market_below_cost),
    market_below_target: boolOrNull(raw.market_below_target),
  }
}

/** `showMoney` false (a viewer without the money right): price, cost, target and gap are dropped before anything can render them. */
export function parseRisk(raw: unknown, showMoney = true): MarketRisk {
  if (!isObj(raw)) bad('market risk')
  return {
    risk_id: str(raw, 'risk_id', 'risk'),
    crop_cycle_id: strOrNull(raw, 'crop_cycle_id', 'risk'),
    crop_id: str(raw, 'crop_id', 'risk'),
    observed_date: str(raw, 'observed_date', 'risk').slice(0, 10),
    market_price: showMoney ? num(raw, 'market_price', 'risk') : null,
    price_source: strOrNull(raw, 'price_source', 'risk'),
    price_source_id: strOrNull(raw, 'price_source_id', 'risk'),
    internal_cost_per_kg: showMoney ? num(raw, 'internal_cost_per_kg', 'risk') : null,
    target_price: showMoney ? num(raw, 'target_price', 'risk') : null,
    risk_type: oneOf<RiskType>(raw, 'risk_type', TYPES, 'risk'),
    risk_level: oneOf<RiskLevel>(raw, 'risk_level', LEVELS, 'risk'),
    decision_action: oneOf<Decision>(raw, 'decision_action', DECISIONS, 'risk'),
    note: strOrNull(raw, 'note', 'risk'),
    created_by: strOrNull(raw, 'created_by', 'risk'),
    created_at: strOrNull(raw, 'created_at', 'risk'),
    updated_at: strOrNull(raw, 'updated_at', 'risk'),
    cancelled_at: strOrNull(raw, 'cancelled_at', 'risk'),
    cancel_reason: strOrNull(raw, 'cancel_reason', 'risk'),
    source: parseSourceRef(raw.source),
    reference_gap: showMoney ? parseGap(raw.reference_gap) : null,
  }
}

export function parseRiskList(raw: unknown, showMoney = true): RiskList {
  if (!isObj(raw) || !Array.isArray(raw.items)) bad('market risk list')
  const total = raw.total
  if (typeof total !== 'number' || !Number.isFinite(total)) bad('market risk list.total')
  return { items: raw.items.map((x) => parseRisk(x, showMoney)), total }
}

export function parseSource(raw: unknown): Source {
  if (!isObj(raw)) bad('data source')
  const status = raw.review_status
  if (typeof status !== 'string' || !STATUSES.includes(status)) bad('data source.review_status')
  return {
    source_id: str(raw, 'source_id', 'source'),
    source_org: str(raw, 'source_org', 'source'),
    source_name: str(raw, 'source_name', 'source'),
    license_type: strOrNull(raw, 'license_type', 'source'),
    review_status: status as ReviewStatus,
    usage_scope: strOrNull(raw, 'usage_scope', 'source'),
    restriction_note: strOrNull(raw, 'restriction_note', 'source'),
    checked_at: strOrNull(raw, 'checked_at', 'source')?.slice(0, 10) ?? null,
  }
}
export function parseSources(raw: unknown): Source[] {
  if (!isObj(raw) || !Array.isArray(raw.items)) bad('data source list')
  return raw.items.map(parseSource)
}

export function parseCycleCost(raw: unknown): CycleCost {
  if (!isObj(raw)) bad('cycle unit cost')
  return { crop_cycle_id: str(raw, 'crop_cycle_id', 'unit-cost'), internal_cost_per_kg: num(raw, 'internal_cost_per_kg', 'unit-cost'), marketable_qty: num(raw, 'marketable_qty', 'unit-cost') ?? 0 }
}
export function parseCropCost(raw: unknown): CropCost {
  if (!isObj(raw)) bad('crop unit cost')
  const inc = raw.included_cycle_count
  const exc = raw.excluded_cycle_count
  if (typeof inc !== 'number' || typeof exc !== 'number') bad('crop unit cost counts')
  return { crop_id: str(raw, 'crop_id', 'unit-cost'), internal_cost_per_kg: num(raw, 'internal_cost_per_kg', 'unit-cost'), included_cycle_count: inc, excluded_cycle_count: exc }
}

/** GET /crop-cycles: only the id, the crop and the status are needed; a cancelled cycle is not offered for a new record. */
export function parseCycles(raw: unknown): CycleOption[] {
  if (!isObj(raw) || !Array.isArray(raw.items)) bad('crop cycle list')
  return raw.items
    .map((x) => {
      if (!isObj(x)) bad('crop cycle')
      return { crop_cycle_id: str(x, 'crop_cycle_id', 'cycle'), crop_id: str(x, 'crop_id', 'cycle'), status: str(x, 'status', 'cycle') }
    })
    .filter((c) => c.status !== 'CANCELLED')
}
