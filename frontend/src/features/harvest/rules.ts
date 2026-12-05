// @trace FR-HARV-01 FR-HARV-03 FR-HARV-04 FR-HARV-05
// Pure rules of the harvest screens (SCR-HARV-01 PC, SCR-HARV-M-01 mobile): the client check of a form, the request bodies and the unsent-input draft.
// The server judges every rule again (API spec Core v1.26 section 11; RESULT-WO-303 A-2): raw quantity > 0, moisture 0..100 (required on create),
// stage chain raw >= dried >= processed >= marketable + non-marketable. This file only gives the answer the user needs before a request is sent.
import { todayKst } from '@/features/work_plan/rules'
import type { HarvestRecord } from './types'

export { todayKst }

/** Form text of the nine inputs (one string each, as typed). */
export interface FormValues {
  harvest_date: string
  raw_harvest_qty: string
  moisture_percent: string
  dried_qty: string
  processed_qty: string
  marketable_qty: string
  non_marketable_qty: string
}
export type HarvestValues = Pick<HarvestRecord, 'harvest_date' | 'raw_harvest_qty' | 'dried_qty' | 'processed_qty' | 'marketable_qty' | 'non_marketable_qty' | 'moisture_percent'>

export const FIELDS = ['harvest_date', 'raw_harvest_qty', 'moisture_percent', 'dried_qty', 'processed_qty', 'marketable_qty', 'non_marketable_qty'] as const
export const STAGE_FIELDS = ['dried_qty', 'processed_qty', 'marketable_qty', 'non_marketable_qty'] as const
export const LABEL: Record<(typeof FIELDS)[number], string> = {
  harvest_date: '수확일',
  raw_harvest_qty: '원물수확량',
  moisture_percent: '수분율(%)',
  dried_qty: '건조후수량',
  processed_qty: '가공후수량',
  marketable_qty: '판매가능수량',
  non_marketable_qty: '비상품수량',
}

export const blankForm = (today: string): FormValues => ({ harvest_date: today, raw_harvest_qty: '', moisture_percent: '', dried_qty: '', processed_qty: '', marketable_qty: '', non_marketable_qty: '' })

const txt = (n: number | null): string => (n === null ? '' : String(n))
export const formFromRecord = (r: HarvestValues): FormValues => ({
  harvest_date: r.harvest_date,
  raw_harvest_qty: txt(r.raw_harvest_qty),
  moisture_percent: txt(r.moisture_percent),
  dried_qty: txt(r.dried_qty),
  processed_qty: txt(r.processed_qty),
  marketable_qty: txt(r.marketable_qty),
  non_marketable_qty: txt(r.non_marketable_qty),
})

/** '' -> null (not filled); a number; NaN when the text is not a finite number. Thousands separators are accepted. */
export function parseQty(text: string): number | null {
  const t = text.replace(/,/g, '').trim()
  if (t === '') return null
  if (!/^[+-]?(\d+\.?\d*|\.\d+)$/.test(t)) return Number.NaN
  const n = Number(t)
  return Number.isFinite(n) ? n : Number.NaN
}

export const formatQty = (n: number | null | undefined): string => (n === null || n === undefined ? '-' : new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 3 }).format(n))

const isDate = (s: string): boolean => /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(s))

/** Messages per field name; an empty object = the form can be sent. `today` (optional) enforces the spec's past-only date (CMP-DAT-001/PastOnly). */
export function validateForm(v: FormValues, today?: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (!isDate(v.harvest_date)) e.harvest_date = '수확일을 입력해 주세요.'
  else if (today && v.harvest_date > today) e.harvest_date = '수확일은 오늘 이후로 선택할 수 없습니다.'

  const raw = parseQty(v.raw_harvest_qty)
  if (raw === null) e.raw_harvest_qty = '원물수확량을 입력해 주세요.'
  else if (Number.isNaN(raw)) e.raw_harvest_qty = '원물수확량은 숫자로 입력해 주세요.'
  else if (raw <= 0) e.raw_harvest_qty = '원물수확량은 0보다 커야 합니다.'

  const m = parseQty(v.moisture_percent)
  if (m === null) e.moisture_percent = '수분율을 입력해 주세요.'
  else if (Number.isNaN(m)) e.moisture_percent = '수분율은 숫자로 입력해 주세요.'
  else if (m < 0 || m > 100) e.moisture_percent = '수분율은 0~100 사이여야 합니다.'

  const q: Record<string, number | null> = {}
  for (const f of STAGE_FIELDS) {
    const n = parseQty(v[f])
    q[f] = n
    if (n !== null && Number.isNaN(n)) e[f] = `${LABEL[f]}은(는) 숫자로 입력해 주세요.`
    else if (n !== null && n < 0) e[f] = `${LABEL[f]}은(는) 0 이상이어야 합니다.`
  }
  const rawOk = raw !== null && !Number.isNaN(raw) && raw > 0
  if (rawOk) {
    const dried = q.dried_qty
    if (!e.dried_qty && dried !== null && dried > raw) e.dried_qty = '건조후수량은 원물수확량을 넘을 수 없습니다.'
    const processedCap = dried !== null && !Number.isNaN(dried) ? dried : raw
    const processed = q.processed_qty
    if (!e.processed_qty && processed !== null && processed > processedCap) e.processed_qty = `가공후수량은 ${dried !== null ? '건조후수량' : '원물수확량'}을 넘을 수 없습니다.`
    const cap = processed !== null && !Number.isNaN(processed) ? processed : processedCap
    const capName = processed !== null ? '가공후수량' : dried !== null ? '건조후수량' : '원물수확량'
    const mk = q.marketable_qty
    const nm = q.non_marketable_qty
    if (!e.marketable_qty && mk !== null && mk > cap) e.marketable_qty = `판매가능수량은 ${capName}을 넘을 수 없습니다.`
    if (!e.non_marketable_qty && nm !== null && nm > cap) e.non_marketable_qty = `비상품수량은 ${capName}을 넘을 수 없습니다.`
    if (!e.marketable_qty && !e.non_marketable_qty && (mk ?? 0) + (nm ?? 0) > cap) {
      const msg = `판매가능수량과 비상품수량의 합은 ${capName}을 넘을 수 없습니다.`
      e.marketable_qty = msg
      e.non_marketable_qty = msg
    }
  }
  return e
}

/** POST /harvest-logs body: every filled input as a number; no money field exists. */
export function toCreateBody(cropCycleId: string, v: FormValues): Record<string, unknown> {
  const body: Record<string, unknown> = {
    crop_cycle_id: cropCycleId,
    harvest_date: v.harvest_date,
    raw_harvest_qty: parseQty(v.raw_harvest_qty),
    moisture_percent: parseQty(v.moisture_percent),
  }
  for (const f of STAGE_FIELDS) {
    const n = parseQty(v[f])
    if (n !== null) body[f] = n
  }
  return body
}

/** PATCH body: the changed fields (a cleared stage is null) plus the reason; null = nothing changed. */
export function toPatchBody(orig: HarvestValues, v: FormValues, reason: string): Record<string, unknown> | null {
  const body: Record<string, unknown> = {}
  if (v.harvest_date !== orig.harvest_date) body.harvest_date = v.harvest_date
  for (const f of ['raw_harvest_qty', 'moisture_percent', ...STAGE_FIELDS] as const) {
    const now = parseQty(v[f])
    if (now !== orig[f]) body[f] = now
  }
  if (Object.keys(body).length === 0) return null
  body.reason = reason.trim()
  return body
}

/** Cycle states a harvest can be written for (the server decides the rest). */
export const harvestableCycle = (status: string): boolean => status === 'PLANNED' || status === 'IN_PROGRESS' || status === 'HARVESTED'

// ---- unsent input (kept across a dead network, a leave and a return) ---------------------------------------------------------------------------------

export interface Draft {
  crop_cycle_id: string
  form: FormValues
}
export interface StorageLike {
  getItem(k: string): string | null
  setItem(k: string, v: string): void
  removeItem(k: string): void
}
const draftKey = (userKey: string) => `harvest-draft:${userKey}`

export function loadDraft(storage: StorageLike | null, userKey: string): Draft | null {
  if (!storage) return null
  try {
    const raw = storage.getItem(draftKey(userKey))
    if (!raw) return null
    const d: unknown = JSON.parse(raw)
    if (typeof d !== 'object' || d === null) return null
    const o = d as Record<string, unknown>
    const f = o.form as Record<string, unknown> | undefined
    if (typeof o.crop_cycle_id !== 'string' || !f || typeof f !== 'object') return null
    const form = blankForm('')
    for (const k of FIELDS) {
      if (typeof f[k] !== 'string') return null
      form[k] = f[k] as string
    }
    return { crop_cycle_id: o.crop_cycle_id, form }
  } catch {
    return null
  }
}
export function saveDraft(storage: StorageLike | null, userKey: string, d: Draft): void {
  try {
    storage?.setItem(draftKey(userKey), JSON.stringify(d))
  } catch {
    /* storage full or blocked: the screen still works, only the keep-across-leave aid is lost */
  }
}
export function clearDraft(storage: StorageLike | null, userKey: string): void {
  try {
    storage?.removeItem(draftKey(userKey))
  } catch {
    /* ignore */
  }
}
