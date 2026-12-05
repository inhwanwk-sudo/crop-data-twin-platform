// @trace FR-FIELD-01 FR-FIELD-02 FR-FIELD-04 FR-AUTH-02
// Response shapes of the field API (API spec Core v1.26 section 2; backend WO-107). List bodies are `{"items":[...]}`.
// Parsed strictly at the boundary: a body of another shape is an error (shown as a load failure), never "empty list".
// Field names are the API field names (screen spec = API spec).

export type Drainage = 'GOOD' | 'FAIR' | 'POOR'
export type Ownership = 'OWNED' | 'LEASED'

export interface GeoPolygon {
  type: 'Polygon'
  coordinates: number[][][]
}

export interface FieldRecord {
  field_id: string
  farm_business_id: string
  field_code: string
  name: string
  location: GeoPolygon | null
  address: string | null
  lot_number: string | null
  area_m2: number | null
  soil_type: string | null
  irrigation_type: string | null
  drainage_type: Drainage | null
  ownership_type: Ownership | null
  owner_id: string | null
  cancelled_at: string | null
  cancel_reason: string | null
}

export interface PlotRecord {
  plot_id: string
  field_id: string
  plot_code: string
  plot_name: string | null
  area_m2: number
  cancelled_at: string | null
}

export interface LeaseRecord {
  lease_contract_id: string
  field_id: string
  lessor_name: string
  contract_start_date: string
  contract_end_date: string | null
  rent_amount: number | null
  is_renewed: boolean
  cancelled_at: string | null
  cancel_reason: string | null
}

export interface AssignmentRecord {
  field_assignment_id: string
  field_id: string
  crop_cycle_id: string
  app_user_id: string
  user_id: string
  username: string
  assigned_at: string
  ended_at: string | null
  end_reason: string | null
  is_current: boolean
}

/** Only what SCR-FIELD-01 needs of a crop cycle (GET /crop-cycles?field_id=, backend WO-201; shape checked in WO-221). */
export interface CycleRef {
  crop_cycle_id: string
  field_id: string
  field_plot_id: string | null
  status: string
  /** Cultivation year (null when the answer carries none). */
  season_year: number | null
}

/** A crop cycle blocks cancelling its field/plot while it is in one of these states (API spec 409 rule). */
export const RUNNING_STATUSES = ['PLANNED', 'IN_PROGRESS', 'HARVESTED'] as const

type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v)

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

function polygon(v: unknown): GeoPolygon | null {
  if (!isObj(v) || v.type !== 'Polygon' || !Array.isArray(v.coordinates)) return null
  return v as unknown as GeoPolygon
}

export function parseFields(body: unknown): FieldRecord[] {
  return items(body, 'fields').map((o) => ({
    field_id: reqStr(o, 'field_id', 'field'),
    farm_business_id: optStr(o.farm_business_id) ?? '',
    field_code: reqStr(o, 'field_code', 'field'),
    name: reqStr(o, 'name', 'field'),
    location: polygon(o.location),
    address: optStr(o.address),
    lot_number: optStr(o.lot_number),
    area_m2: optNum(o.area_m2),
    soil_type: optStr(o.soil_type),
    irrigation_type: optStr(o.irrigation_type),
    drainage_type: o.drainage_type === 'GOOD' || o.drainage_type === 'FAIR' || o.drainage_type === 'POOR' ? o.drainage_type : null,
    ownership_type: o.ownership_type === 'OWNED' || o.ownership_type === 'LEASED' ? o.ownership_type : null,
    owner_id: optStr(o.owner_id),
    cancelled_at: optStr(o.cancelled_at),
    cancel_reason: optStr(o.cancel_reason),
  }))
}

export function parsePlots(body: unknown): PlotRecord[] {
  return items(body, 'plots').map((o) => ({
    plot_id: reqStr(o, 'plot_id', 'plot'),
    field_id: optStr(o.field_id) ?? '',
    plot_code: reqStr(o, 'plot_code', 'plot'),
    plot_name: optStr(o.plot_name),
    area_m2: optNum(o.area_m2) ?? 0,
    cancelled_at: optStr(o.cancelled_at),
  }))
}

export function parseLeases(body: unknown): LeaseRecord[] {
  return items(body, 'lease-contracts').map((o) => ({
    lease_contract_id: reqStr(o, 'lease_contract_id', 'lease'),
    field_id: optStr(o.field_id) ?? '',
    lessor_name: optStr(o.lessor_name) ?? '',
    contract_start_date: reqStr(o, 'contract_start_date', 'lease'),
    contract_end_date: optStr(o.contract_end_date),
    rent_amount: optNum(o.rent_amount),
    is_renewed: o.is_renewed === true,
    cancelled_at: optStr(o.cancelled_at),
    cancel_reason: optStr(o.cancel_reason),
  }))
}

export function parseAssignments(body: unknown): AssignmentRecord[] {
  return items(body, 'assignments').map((o) => ({
    field_assignment_id: reqStr(o, 'field_assignment_id', 'assignment'),
    field_id: optStr(o.field_id) ?? '',
    crop_cycle_id: reqStr(o, 'crop_cycle_id', 'assignment'),
    app_user_id: optStr(o.app_user_id) ?? '',
    user_id: reqStr(o, 'user_id', 'assignment'),
    username: optStr(o.username) ?? '',
    assigned_at: optStr(o.assigned_at) ?? '',
    ended_at: optStr(o.ended_at),
    end_reason: optStr(o.end_reason),
    is_current: o.is_current === true,
  }))
}

export function parseCycles(body: unknown): CycleRef[] {
  return items(body, 'crop-cycles').map((o) => ({
    crop_cycle_id: reqStr(o, 'crop_cycle_id', 'cycle'),
    field_id: optStr(o.field_id) ?? '',
    field_plot_id: optStr(o.field_plot_id),
    status: optStr(o.status) ?? '',
    season_year: typeof o.season_year === 'number' ? o.season_year : null,
  }))
}

export function runningCycles(cycles: CycleRef[]): CycleRef[] {
  return cycles.filter((c) => (RUNNING_STATUSES as readonly string[]).includes(c.status))
}
