// @trace FR-EQUIP-01 FR-EQUIP-02 FR-EQUIP-05 FR-EQUIP-06 FR-EQUIP-07
// Pure rules of SCR-EQUIP-01 (kept in .ts so tsc checks them). The server stays the final judge of every rule.
import type { EquipmentRow, Group, UsageRecord } from './types'

export const OWNERSHIP_LABEL: Record<string, string> = { OWNED: '보유', RENTED: '임차' }
export const ownershipLabel = (s: string): string => OWNERSHIP_LABEL[s] ?? s
export const BASIS_LABEL: Record<string, string> = { HOUR: '시간 기준', AREA: '면적 기준', FLAT: '정액' }
export const basisLabel = (s: string | null): string => (s ? (BASIS_LABEL[s] ?? s) : '단가 없음')
/** API Core section 8 / RESULT-WO-208 B-1: the amount per basis. */
export const BASIS_FORMULA: Record<string, string> = { HOUR: '사용시간 × 단가', AREA: '작업면적(㎡) × ㎡당 단가', FLAT: '단가 그대로(정액)' }

export function formatNumber(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(n)
}
export const shareOf = (part: number, total: number): number => (total > 0 ? Math.round((part / total) * 100) : 0)
export const isCancelledUsage = (u: Pick<UsageRecord, 'usage_hours' | 'usage_area_m2'>): boolean => u.usage_hours === 0 && u.usage_area_m2 === 0

// ---- class grouping (ADR-0076) -----------------------------------------------------------------------------------------
export interface TypeDetail {
  detail_id: string
  parent_detail_id: string | null
  detail_code: string
  detail_name: string
}
export interface ClassGroup extends Group {
  key: string
  name: string
  rows: EquipmentRow[]
}
export const UNKNOWN_CLASS = '분류 확인 불가'

export function groupByClass(rows: EquipmentRow[], details: TypeDetail[]): ClassGroup[] {
  const classes = details.filter((d) => d.parent_detail_id === null)
  const classOf = new Map<string, string>()
  for (const d of details) if (d.parent_detail_id) classOf.set(d.detail_code, d.parent_detail_id)
  const mk = (key: string, name: string, rs: EquipmentRow[]): ClassGroup => ({
    key,
    name,
    rows: rs,
    usage_count: rs.reduce((a, r) => a + r.usage_count, 0),
    usage_hours: rs.reduce((a, r) => a + r.usage_hours, 0),
    usage_area_m2: rs.reduce((a, r) => a + r.usage_area_m2, 0),
    total_cost_amount: Math.round(rs.reduce((a, r) => a + r.total_cost_amount, 0) * 100) / 100,
  })
  const out: ClassGroup[] = []
  for (const c of classes) {
    const rs = rows.filter((r) => r.equipment_code && classOf.get(r.equipment_code) === c.detail_id)
    if (rs.length > 0) out.push(mk(c.detail_id, c.detail_name, rs))
  }
  const known = new Set(out.flatMap((g) => g.rows))
  const rest = rows.filter((r) => !known.has(r))
  if (rest.length > 0) out.push(mk('unknown', UNKNOWN_CLASS, rest))
  return out
}

/** Filter value: '' all, 'class:<detail_id>' a class, 'code:<detail_code>' one equipment kind. */
export function matchesFilter(row: Pick<EquipmentRow, 'equipment_code'>, filter: string, details: TypeDetail[]): boolean {
  if (!filter) return true
  if (filter.startsWith('code:')) return row.equipment_code === filter.slice(5)
  if (filter.startsWith('class:')) {
    const cls = filter.slice(6)
    return details.some((d) => d.detail_code === row.equipment_code && d.parent_detail_id === cls)
  }
  return true
}

// ---- correction form (FR-EQUIP-07) -------------------------------------------------------------------------------------
export interface CorrectionForm {
  ownership_type: string
  usage_hours: string
  usage_area_m2: string
  rate_basis: string
  unit_rate_amount: string
  reason: string
}
const num = (v: number | null | undefined): string => (v === null || v === undefined ? '' : String(v))

/** `showMoney` false (FIELD_WORKER, ADR-0176): the rate fields stay empty and are never sent. */
export function formFromUsage(u: UsageRecord, showMoney: boolean): CorrectionForm {
  return {
    ownership_type: u.ownership_type,
    usage_hours: num(u.usage_hours),
    usage_area_m2: num(u.usage_area_m2),
    rate_basis: showMoney ? (u.rate_basis ?? '') : '',
    unit_rate_amount: showMoney ? num(u.unit_rate_amount) : '',
    reason: '',
  }
}
const parse = (s: string): number | null => (s.trim() === '' ? null : Number(s))
const bad = (s: string): boolean => {
  const n = parse(s)
  return n !== null && !Number.isFinite(n)
}
export const isZeroCorrection = (f: CorrectionForm): boolean => parse(f.usage_hours) === 0 && parse(f.usage_area_m2) === 0

function changedFields(f: CorrectionForm, u: UsageRecord, showMoney: boolean): Record<string, unknown> {
  const body: Record<string, unknown> = {}
  if (f.ownership_type !== u.ownership_type) body.ownership_type = f.ownership_type
  const h = parse(f.usage_hours)
  if (h !== u.usage_hours && h !== null) body.usage_hours = h
  const a = parse(f.usage_area_m2)
  if (a !== u.usage_area_m2 && a !== null) body.usage_area_m2 = a
  if (showMoney) {
    if (f.rate_basis !== (u.rate_basis ?? '') && f.rate_basis !== '') body.rate_basis = f.rate_basis
    const r = parse(f.unit_rate_amount)
    if (r !== (u.unit_rate_amount ?? null) && r !== null) body.unit_rate_amount = r
  }
  return body
}

export function validateCorrection(f: CorrectionForm, showMoney: boolean, u: UsageRecord): Record<string, string> {
  const e: Record<string, string> = {}
  if (f.reason.trim() === '') e.reason = '정정 사유를 입력해 주세요.'
  const qty = (key: 'usage_hours' | 'usage_area_m2', original: number | null) => {
    const raw = f[key]
    if (bad(raw)) e[key] = '숫자로 입력해 주세요.'
    else if ((parse(raw) ?? 0) < 0) e[key] = '0 이상의 숫자를 입력해 주세요.'
    else if (parse(raw) === null && original !== null) e[key] = '비우지 말고 0을 입력해 주세요(둘 다 0이면 취소 정정).'
  }
  qty('usage_hours', u.usage_hours)
  qty('usage_area_m2', u.usage_area_m2)
  if (parse(f.usage_hours) === null && parse(f.usage_area_m2) === null && !e.usage_hours) e.usage_hours = '사용시간 또는 작업면적을 입력해 주세요.'
  if (showMoney) {
    if (bad(f.unit_rate_amount)) e.unit_rate_amount = '숫자로 입력해 주세요.'
    else if ((parse(f.unit_rate_amount) ?? 0) < 0) e.unit_rate_amount = '0 이상의 숫자를 입력해 주세요.'
    if (parse(f.unit_rate_amount) !== null && f.rate_basis === '') e.rate_basis = '단가를 입력하면 단가 기준을 선택해 주세요.'
    if (!isZeroCorrection(f)) {
      if (f.rate_basis === 'HOUR' && !((parse(f.usage_hours) ?? 0) > 0)) e.usage_hours = e.usage_hours ?? '시간 기준에는 사용시간이 필요합니다.'
      if (f.rate_basis === 'AREA' && !((parse(f.usage_area_m2) ?? 0) > 0)) e.usage_area_m2 = e.usage_area_m2 ?? '면적 기준에는 작업면적이 필요합니다.'
    }
  }
  if (Object.keys(e).length === 0 && Object.keys(changedFields(f, u, showMoney)).length === 0) e._form = '변경된 값이 없습니다.'
  return e
}

/** Only changed fields + reason + the lock stamp. Rate/basis are never included when `showMoney` is false (ADR-0176). */
export function buildPatchBody(f: CorrectionForm, u: UsageRecord, showMoney: boolean): Record<string, unknown> {
  const body = changedFields(f, u, showMoney)
  body.reason = f.reason.trim()
  if (u.updated_at) body.expected_updated_at = u.updated_at
  return body
}

export interface ActionState {
  visible: boolean
  enabled: boolean
  reason: string
}
export function correctionAction(u: Pick<UsageRecord, 'is_cancelled'>, o: { canEdit: boolean; locked: boolean }): ActionState {
  if (!o.canEdit) return { visible: false, enabled: false, reason: '' }
  if (u.is_cancelled) return { visible: true, enabled: false, reason: '취소된(0으로 정정된) 사용은 다시 정정할 수 없습니다.' }
  if (o.locked) return { visible: true, enabled: false, reason: '마감된 월의 기록이라 정정할 수 없습니다. 재오픈을 요청한 뒤 정정하세요.' }
  return { visible: true, enabled: true, reason: '' }
}
