// @trace FR-FIELD-01 FR-FIELD-02 FR-FIELD-03 FR-FIELD-04 FR-FIELD-05
// Form rules of SCR-FIELD-01 (필지·구획·소유자 변경) and SCR-FIELD-02 (임대차 계약). Pure functions, no Vue.
// Field names are the API field names (screen spec = API spec Core v1.26 section 2). The client check is a convenience:
// the API validates again and its field_errors are shown under the same fields.
import type { AssignmentRecord, Drainage, FieldRecord, GeoPolygon, LeaseRecord, Ownership, PlotRecord } from './types'

export const DRAINAGE_LABEL: Record<Drainage, string> = { GOOD: '양호', FAIR: '보통', POOR: '불량' }
export const OWNERSHIP_LABEL: Record<Ownership, string> = { OWNED: '소유', LEASED: '임대' }

const opt = (v: string) => (v.trim() === '' ? undefined : v.trim())

/** "12,345.5" -> 12345.5; anything that is not a plain decimal number is NaN. */
export function parseNumber(v: string): number {
  const t = v.trim().replace(/,/g, '')
  if (!/^\d+(\.\d+)?$/.test(t)) return NaN
  const n = Number(t)
  return Number.isFinite(n) ? n : NaN
}

export function formatNumber(n: number | null | undefined): string {
  return n === null || n === undefined ? '-' : n.toLocaleString('ko-KR', { maximumFractionDigits: 2 })
}

// ---- location ---------------------------------------------------------------------------------------------------------

export type CoordResult = { ok: true; polygon: GeoPolygon } | { ok: false; message: string }

const COORD_LINE = /^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$/
const COORD_HELP = '좌표는 3개 이상, 한 줄에 "경도, 위도" 형식으로 입력해 주세요(예: 126.46, 34.99).'

/**
 * `location` is a GeoJSON Polygon (WGS84) in the API. There is no map component in the approved packages, so the
 * polygon is typed as one "longitude, latitude" line per corner; the ring is closed automatically.
 */
export function parseCoordinates(text: string): CoordResult {
  const lines = text.split(/\r?\n/).filter((l) => l.trim() !== '')
  const points: number[][] = []
  for (const line of lines) {
    const m = COORD_LINE.exec(line)
    if (!m) return { ok: false, message: COORD_HELP }
    const lng = Number(m[1])
    const lat = Number(m[2])
    if (!(lng >= -180 && lng <= 180 && lat >= -90 && lat <= 90)) return { ok: false, message: '경도는 -180~180, 위도는 -90~90 범위로 입력해 주세요.' }
    points.push([lng, lat])
  }
  const closed = points.length >= 2 && points[0][0] === points[points.length - 1][0] && points[0][1] === points[points.length - 1][1]
  const corners = closed ? points.length - 1 : points.length
  if (corners < 3) return { ok: false, message: COORD_HELP }
  const ring = closed ? points : [...points, points[0]]
  return { ok: true, polygon: { type: 'Polygon', coordinates: [ring] } }
}

export function polygonToText(p: GeoPolygon | null): string {
  const ring = p?.coordinates?.[0]
  if (!ring || ring.length < 2) return ''
  return ring
    .slice(0, -1)
    .map(([lng, lat]) => `${lng}, ${lat}`)
    .join('\n')
}

const samePolygon = (a: GeoPolygon | null, b: GeoPolygon): boolean => JSON.stringify(a?.coordinates ?? null) === JSON.stringify(b.coordinates)

// ---- field (SCR-FIELD-01) ---------------------------------------------------------------------------------------------

export interface FieldForm {
  name: string
  /** One "longitude, latitude" line per corner. */
  location_text: string
  address: string
  lot_number: string
  /** Text so that "" and "12,345.5" can be reported; converted on submit. */
  area_m2: string
  soil_type: string
  irrigation_type: string
  drainage_type: '' | Drainage
  ownership_type: Ownership
  /** Optional audit reason of an edit (API: reason is required only for an owner change). */
  reason: string
}
export type FieldFormErrors = Partial<Record<keyof FieldForm, string>>

/** There is deliberately no field_code: it is assigned by the server and shown read-only (FR-FIELD-05, PD-30). */
export function emptyFieldForm(): FieldForm {
  return { name: '', location_text: '', address: '', lot_number: '', area_m2: '', soil_type: '', irrigation_type: '', drainage_type: '', ownership_type: 'OWNED', reason: '' }
}

export function formFromField(f: FieldRecord): FieldForm {
  return {
    name: f.name,
    location_text: polygonToText(f.location),
    address: f.address ?? '',
    lot_number: f.lot_number ?? '',
    area_m2: f.area_m2 === null ? '' : String(f.area_m2),
    soil_type: f.soil_type ?? '',
    irrigation_type: f.irrigation_type ?? '',
    drainage_type: f.drainage_type ?? '',
    ownership_type: f.ownership_type ?? 'OWNED',
    reason: '',
  }
}

/**
 * create: name, location, area and soil type are required (API POST /fields; the screen table marks them optional,
 * the API wins: TC-FR-FIELD-01-03). edit: only what PATCH can change is checked (area, soil type and irrigation type
 * are not editable: API spec lists no path for them).
 */
/**
 * `before` (edit): the reason is required (ADR-0182 decision 1; API 400 VALIDATION_FAILED otherwise) whenever the form changes something;
 * an unchanged form sends nothing, so it asks for no reason.
 */
export function validateFieldForm(f: FieldForm, mode: 'create' | 'edit', before?: FieldRecord): FieldFormErrors {
  const e: FieldFormErrors = {}
  if (f.name.trim() === '') e.name = '필지명을 입력해 주세요.'
  if (f.location_text.trim() !== '') {
    const r = parseCoordinates(f.location_text)
    if (!r.ok) e.location_text = r.message
  } else if (mode === 'create') {
    e.location_text = '위치(좌표)를 입력해 주세요. ' + COORD_HELP
  }
  if (mode === 'create') {
    if (f.area_m2.trim() === '') e.area_m2 = '면적(㎡)을 입력해 주세요.'
    else if (!(parseNumber(f.area_m2) > 0)) e.area_m2 = '면적은 0보다 큰 숫자로 입력해 주세요.'
    if (f.soil_type.trim() === '') e.soil_type = '토양유형을 입력해 주세요.'
  } else if (f.reason.trim() === '') {
    const changed = before ? Object.keys(buildPatchBody(before, f)).some((k) => k !== 'reason') : true
    if (changed) e.reason = '변경 사유를 입력해 주세요.'
  }
  return e
}

export interface CreateFieldBody {
  name: string
  location: GeoPolygon
  area_m2: number
  soil_type: string
  ownership_type: Ownership
  address?: string
  lot_number?: string
  irrigation_type?: string
  drainage_type?: Drainage
}

/** Never carries field_code (the API answers 400 if it is named). Call only after validateFieldForm() is empty. */
export function buildCreateBody(f: FieldForm): CreateFieldBody {
  const loc = parseCoordinates(f.location_text)
  if (!loc.ok) throw new Error('location is invalid')
  const body: CreateFieldBody = {
    name: f.name.trim(),
    location: loc.polygon,
    area_m2: parseNumber(f.area_m2),
    soil_type: f.soil_type.trim(),
    ownership_type: f.ownership_type,
  }
  const address = opt(f.address)
  if (address) body.address = address
  const lot = opt(f.lot_number)
  if (lot) body.lot_number = lot
  const irr = opt(f.irrigation_type)
  if (irr) body.irrigation_type = irr
  if (f.drainage_type) body.drainage_type = f.drainage_type
  return body
}

export type FieldPatchBody = Partial<{
  name: string
  location: GeoPolygon
  address: string | null
  lot_number: string | null
  drainage_type: Drainage | null
  ownership_type: Ownership
  reason: string
}>

/** PATCH carries only changed fields; an emptied optional field becomes null; the reason rides along when set. */
export function buildPatchBody(before: FieldRecord, f: FieldForm): FieldPatchBody {
  const out: FieldPatchBody = {}
  if (f.name.trim() !== before.name) out.name = f.name.trim()
  if (f.location_text.trim() !== '') {
    const loc = parseCoordinates(f.location_text)
    if (loc.ok && !samePolygon(before.location, loc.polygon)) out.location = loc.polygon
  }
  const address = opt(f.address) ?? null
  if (address !== (before.address ?? null)) out.address = address
  const lot = opt(f.lot_number) ?? null
  if (lot !== (before.lot_number ?? null)) out.lot_number = lot
  const drain = f.drainage_type === '' ? null : f.drainage_type
  if (drain !== (before.drainage_type ?? null)) out.drainage_type = drain
  if (f.ownership_type !== before.ownership_type) out.ownership_type = f.ownership_type
  const reason = opt(f.reason)
  if (Object.keys(out).length > 0 && reason) out.reason = reason
  return out
}

// ---- owner change (ADR-0156 section 3) -------------------------------------------------------------------------------

/** FIELD_UPDATE holders of these roles only; the API answers 403 for others. Not a new Permission code. */
export function canChangeOwner(roles: readonly string[]): boolean {
  return roles.includes('FARM_OWNER') || roles.includes('SYS_ADMIN')
}

export interface OwnerChangeForm {
  owner_id: string
  reason: string
}
export type OwnerChangeErrors = Partial<Record<keyof OwnerChangeForm, string>>

/** app_user.user_id format (ADR-0090): 4-20 lowercase letters/digits. */
export const LOGIN_ID_RE = /^[a-z0-9]{4,20}$/

export function validateOwnerChange(f: OwnerChangeForm, current: string | null): OwnerChangeErrors {
  const e: OwnerChangeErrors = {}
  const id = f.owner_id.trim()
  if (id === '') e.owner_id = '새 소유자의 로그인 ID를 입력해 주세요.'
  else if (!LOGIN_ID_RE.test(id)) e.owner_id = '로그인 ID는 영문 소문자와 숫자 4~20자입니다.'
  else if (id === current) e.owner_id = '현재 소유자와 같은 사용자입니다.'
  if (f.reason.trim() === '') e.reason = '변경 사유를 입력해 주세요.'
  return e
}

// ---- plots (FR-FIELD-02) --------------------------------------------------------------------------------------------

export interface PlotForm {
  plot_code: string
  plot_name: string
  area_m2: string
  reason: string
}
export type PlotFormErrors = Partial<Record<keyof PlotForm, string>>

export const emptyPlotForm = (): PlotForm => ({ plot_code: '', plot_name: '', area_m2: '', reason: '' })
export const formFromPlot = (p: PlotRecord): PlotForm => ({ plot_code: p.plot_code, plot_name: p.plot_name ?? '', area_m2: String(p.area_m2), reason: '' })

export function validatePlotForm(f: PlotForm, mode: 'create' | 'edit'): PlotFormErrors {
  const e: PlotFormErrors = {}
  if (mode === 'create' && f.plot_code.trim() === '') e.plot_code = '구획 코드를 입력해 주세요.'
  if (f.area_m2.trim() === '') e.area_m2 = '구획 면적(㎡)을 입력해 주세요.'
  else if (!(parseNumber(f.area_m2) > 0)) e.area_m2 = '구획 면적은 0보다 큰 숫자로 입력해 주세요.'
  if (mode === 'edit' && f.reason.trim() === '') e.reason = '변경 사유를 입력해 주세요.'
  return e
}

export function buildPlotCreateBody(f: PlotForm): { plot_code: string; plot_name?: string; area_m2: number } {
  const body: { plot_code: string; plot_name?: string; area_m2: number } = { plot_code: f.plot_code.trim(), area_m2: parseNumber(f.area_m2) }
  const name = opt(f.plot_name)
  if (name) body.plot_name = name
  return body
}

/** plot_code is never sent (not editable); reason is mandatory in the API. */
export function buildPlotPatchBody(before: PlotRecord, f: PlotForm): Partial<{ plot_name: string | null; area_m2: number; reason: string }> & { reason: string } {
  const out: Partial<{ plot_name: string | null; area_m2: number }> = {}
  const area = parseNumber(f.area_m2)
  if (area !== before.area_m2) out.area_m2 = area
  const name = opt(f.plot_name) ?? null
  if (name !== (before.plot_name ?? null)) out.plot_name = name
  return { ...out, reason: f.reason.trim() }
}

export const plotAreaSum = (plots: ReadonlyArray<{ area_m2: number }>): number => plots.reduce((s, p) => s + p.area_m2, 0)

// ---- lease contracts (SCR-FIELD-02) ---------------------------------------------------------------------------------

export interface LeaseForm {
  lessor_name: string
  contract_start_date: string
  contract_end_date: string
  rent_amount: string
  is_renewed: boolean
  /** Correction reason (edit only; required by the API, ADR-0182). */
  reason: string
}
export type LeaseFormErrors = Partial<Record<keyof LeaseForm, string>>

export const emptyLeaseForm = (): LeaseForm => ({ lessor_name: '', contract_start_date: '', contract_end_date: '', rent_amount: '', is_renewed: false, reason: '' })
export const formFromLease = (l: LeaseRecord): LeaseForm => ({
  lessor_name: l.lessor_name,
  contract_start_date: l.contract_start_date,
  contract_end_date: l.contract_end_date ?? '',
  rent_amount: l.rent_amount === null ? '' : String(l.rent_amount),
  is_renewed: l.is_renewed,
  reason: '',
})

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/

/** create: all API fields are required (end date and rent are required by the API, TC-FR-FIELD-04-15). edit: only the end date. */
export function validateLeaseForm(f: LeaseForm, mode: 'create' | 'edit', before?: LeaseRecord): LeaseFormErrors {
  const e: LeaseFormErrors = {}
  if (mode === 'create') {
    if (f.lessor_name.trim() === '') e.lessor_name = '임대인을 입력해 주세요.'
    if (!DATE_RE.test(f.contract_start_date)) e.contract_start_date = '계약시작일을 입력해 주세요.'
    if (f.rent_amount.trim() === '') e.rent_amount = '임차료를 입력해 주세요.'
    else if (!(parseNumber(f.rent_amount) >= 0)) e.rent_amount = '임차료는 0 이상의 숫자로 입력해 주세요.'
  }
  if (!DATE_RE.test(f.contract_end_date)) e.contract_end_date = '계약종료일을 입력해 주세요.'
  else if (DATE_RE.test(f.contract_start_date) && f.contract_end_date < f.contract_start_date) e.contract_end_date = '계약종료일은 시작일 이후여야 합니다.'
  // ADR-0182 decision 1: a correction needs a reason (only when something changes; an unchanged form sends nothing).
  if (mode === 'edit' && f.reason.trim() === '' && (!before || Object.keys(buildLeasePatch(before, f)).some((k) => k !== 'reason'))) e.reason = '변경 사유를 입력해 주세요.'
  return e
}

export function buildLeaseBody(f: LeaseForm) {
  return {
    lessor_name: f.lessor_name.trim(),
    contract_start_date: f.contract_start_date,
    contract_end_date: f.contract_end_date,
    rent_amount: parseNumber(f.rent_amount),
    is_renewed: f.is_renewed,
  }
}

/** PATCH /lease-contracts/{id} accepts is_renewed, contract_end_date and the required reason (ADR-0182). */
export function buildLeasePatch(before: LeaseRecord, f: LeaseForm): Partial<{ is_renewed: boolean; contract_end_date: string; reason: string }> {
  const out: Partial<{ is_renewed: boolean; contract_end_date: string; reason: string }> = {}
  if (f.is_renewed !== before.is_renewed) out.is_renewed = f.is_renewed
  if (f.contract_end_date !== (before.contract_end_date ?? '')) out.contract_end_date = f.contract_end_date
  if (Object.keys(out).length > 0 && f.reason.trim() !== '') out.reason = f.reason.trim()
  return out
}

const pad = (n: number) => String(n).padStart(2, '0')
/** '기간 종료' badge: the end date is before today (local date). */
export function isPeriodOver(end: string | null, now: Date): boolean {
  if (!end) return false
  return end < `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

// ---- assignment (ADR-0108, ADR-0168: crop cycle + user) -----------------------------------------------------------------

export interface AssignForm {
  crop_cycle_id: string
  user_id: string
}
export type AssignErrors = Partial<Record<keyof AssignForm, string>>

export function validateAssign(f: AssignForm): AssignErrors {
  const e: AssignErrors = {}
  if (f.crop_cycle_id.trim() === '') e.crop_cycle_id = '작형을 선택해 주세요.'
  const id = f.user_id.trim()
  if (id === '') e.user_id = '담당자의 로그인 ID를 입력해 주세요.'
  else if (!LOGIN_ID_RE.test(id)) e.user_id = '로그인 ID는 영문 소문자와 숫자 4~20자입니다.'
  return e
}

export const currentAssignments = (a: AssignmentRecord[]) => a.filter((x) => x.is_current)
