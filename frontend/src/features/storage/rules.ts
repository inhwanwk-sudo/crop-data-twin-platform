// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04 FR-AUTH-04
// Pure rules of SCR-STORE-01 / 02 / 03 / M-01: the client checks of a lot entry, a correction (lot_code and location only: the quantity is corrected by an ADJUSTMENT, ADR-0054),
// a stock event, a transfer and a disposal request (1..5 photos, ADR-0106), the request bodies (no money key can be built, nothing the server does not take), the photo limits
// (5 in total, PC 3, ADR-0104/0150), the offset ("상쇄 조정") of an event and the approve / reject blocks (requester != approver ADR-0056, preparation account FR-AUTH-06,
// shortage HG-14). Same rules as the server (RESULT-WO-407 / RESULT-WO-408); the server stays the judge of every one of them. The balance is never added up here (ADR-0003).
import type { Channel, Lot, Photo, Txn, TxnType } from './types'

export const MAX_PHOTOS = 5
export const MAX_PC_PHOTOS = 3
export const MAX_FILE_BYTES = 10 * 1024 * 1024
export const MAX_REASON = 500
/** The server requires a description for a PC photo although the screen spec has no such field: a short default keeps the upload quick (as the pest screens do). */
export const DEFAULT_PHOTO_DESCRIPTION = '폐기 증빙 사진'

export const TXN_LABEL: Record<TxnType, string> = { INBOUND: '입고', OUTBOUND: '출고', LOSS: '감모', DISPOSAL: '폐기', TRANSFER: '이동', ADJUSTMENT: '조정' }
export const APPROVAL_LABEL = { PENDING: '대기', APPROVED: '승인', REJECTED: '반려' } as const

/** Today in Korea (UTC+9), as YYYY-MM-DD. */
export function todayKst(now: Date = new Date()): string {
  return new Date(now.getTime() + 9 * 3600_000).toISOString().slice(0, 10)
}
const isDate = (s: string): boolean => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false
  const d = new Date(`${s}T00:00:00Z`)
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === s
}

/** A plain decimal (thousands separators and a sign allowed), or null. */
export function parseQty(text: string): number | null {
  const t = text.replace(/,/g, '').trim()
  if (!/^-?\d+(\.\d+)?$/.test(t)) return null
  const n = Number(t)
  return Number.isFinite(n) ? n : null
}
export const formatQty = (n: number): string => new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 3 }).format(n)
export const formatMoney = (n: number): string => new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2 }).format(n)
/** `+1,000` / `-300` for an effect on the balance. */
export const formatSigned = (n: number): string => (n > 0 ? `+${formatQty(n)}` : n < 0 ? `-${formatQty(-n)}` : '0')

export function validateReason(reason: string, label: string): string {
  if (reason.trim() === '') return `${label}를 입력해 주세요.`
  if (reason.trim().length > MAX_REASON) return `${label}는 ${MAX_REASON}자 이하여야 합니다.`
  return ''
}
const eventDateError = (value: string, today: string): string => {
  if (!value) return '일자를 입력해 주세요.'
  if (!isDate(value)) return '일자는 YYYY-MM-DD 날짜여야 합니다.'
  if (value > today) return '일자는 오늘 이후일 수 없습니다.'
  return ''
}

// ---- lot entry (SCR-STORE-01) ----------------------------------------------------------------------------------------
export interface LotForm {
  lot_code: string
  location: string
  initial_qty: string
  unit: string
  stored_at: string
}
export const LOT_FIELDS = ['lot_code', 'location', 'initial_qty', 'unit', 'stored_at'] as const
export const blankLotForm = (today: string): LotForm => ({ lot_code: '', location: '', initial_qty: '', unit: 'kg', stored_at: today })

export function validateLotForm(f: LotForm, today: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (f.initial_qty.trim() === '') e.initial_qty = '입고량을 입력해 주세요.'
  else {
    const n = parseQty(f.initial_qty)
    if (n === null) e.initial_qty = '입고량은 숫자로 입력해 주세요.'
    else if (n <= 0) e.initial_qty = '입고량은 0보다 커야 합니다.'
  }
  if (!f.stored_at) e.stored_at = '입고일을 입력해 주세요.'
  else if (!isDate(f.stored_at)) e.stored_at = '입고일은 YYYY-MM-DD 날짜여야 합니다.'
  else if (f.stored_at > today) e.stored_at = '입고일은 오늘 이후일 수 없습니다.'
  if (!f.unit.trim()) e.unit = '단위를 선택해 주세요.'
  return e
}

/** POST /storage-lots: the cycle, the quantity, the unit and the date; the lot code and the location only when typed (a blank code is assigned by the server). */
export function lotCreateBody(cycle: string, f: LotForm): Record<string, unknown> {
  const body: Record<string, unknown> = { crop_cycle_id: cycle, initial_qty: parseQty(f.initial_qty) ?? f.initial_qty, unit: f.unit.trim(), stored_at: f.stored_at }
  if (f.lot_code.trim() !== '') body.lot_code = f.lot_code.trim()
  if (f.location.trim() !== '') body.location = f.location.trim()
  return body
}

// ---- lot correction -----------------------------------------------------------------------------------------------------
export interface LotFixForm {
  lot_code: string
  location: string
}
export const lotFixFormOf = (l: Lot): LotFixForm => ({ lot_code: l.lot_code, location: l.location ?? '' })
/** Changed fields only + the trimmed reason; null = nothing changed. The quantity is never in this body (ADR-0054 extension). */
export function lotPatchBody(l: Pick<Lot, 'lot_code' | 'location'>, f: LotFixForm, reason: string): Record<string, unknown> | null {
  const body: Record<string, unknown> = {}
  if (f.lot_code.trim() !== l.lot_code) body.lot_code = f.lot_code.trim()
  if (f.location.trim() !== (l.location ?? '')) body.location = f.location.trim()
  if (Object.keys(body).length === 0) return null
  body.reason = reason.trim()
  return body
}

// ---- stock events (SCR-STORE-02) -------------------------------------------------------------------------------------------
export type EventKind = 'INBOUND' | 'LOSS' | 'ADJUSTMENT'
export const EVENT_KINDS: ReadonlyArray<{ value: EventKind; label: string }> = [
  { value: 'INBOUND', label: '입고' },
  { value: 'LOSS', label: '감모' },
  { value: 'ADJUSTMENT', label: '조정' },
]
export interface EventForm {
  txn_type: EventKind | ''
  txn_qty: string
  txn_date: string
  reason: string
}
export const EVENT_FIELDS = ['txn_type', 'txn_qty', 'txn_date', 'reason'] as const
export const blankEventForm = (today: string): EventForm => ({ txn_type: '', txn_qty: '', txn_date: today, reason: '' })

export function validateEvent(f: EventForm, today: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (!f.txn_type) e.txn_type = '사건 유형을 선택해 주세요.'
  if (f.txn_qty.trim() === '') e.txn_qty = '수량을 입력해 주세요.'
  else {
    const n = parseQty(f.txn_qty)
    if (n === null) e.txn_qty = '수량은 숫자로 입력해 주세요.'
    else if (f.txn_type === 'ADJUSTMENT' && n === 0) e.txn_qty = '조정 수량은 0이 아닌 수여야 합니다.'
    else if (f.txn_type !== 'ADJUSTMENT' && n <= 0) e.txn_qty = '수량은 0보다 커야 합니다.'
  }
  const d = eventDateError(f.txn_date, today)
  if (d) e.txn_date = d
  const r = validateReason(f.reason, '사유')
  if (r) e.reason = r
  return e
}
/** POST /storage-lots/{id}/transactions: exactly the four fields of the API. */
export const eventBody = (f: EventForm): Record<string, unknown> => ({ txn_type: f.txn_type, txn_qty: parseQty(f.txn_qty) ?? f.txn_qty, txn_date: f.txn_date, reason: f.reason.trim() })

export interface TransferForm {
  target_storage_lot_id: string
  txn_qty: string
  txn_date: string
  reason: string
}
export const TRANSFER_FIELDS = ['target_storage_lot_id', 'txn_qty', 'txn_date', 'reason'] as const
export const blankTransferForm = (today: string): TransferForm => ({ target_storage_lot_id: '', txn_qty: '', txn_date: today, reason: '' })
export function validateTransfer(f: TransferForm, today: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (!f.target_storage_lot_id) e.target_storage_lot_id = '도착 로트를 선택해 주세요.'
  if (f.txn_qty.trim() === '') e.txn_qty = '이동 수량을 입력해 주세요.'
  else {
    const n = parseQty(f.txn_qty)
    if (n === null) e.txn_qty = '이동 수량은 숫자로 입력해 주세요.'
    else if (n <= 0) e.txn_qty = '이동 수량은 0보다 커야 합니다.'
  }
  if (!f.txn_date) e.txn_date = '이동일을 입력해 주세요.'
  else if (!isDate(f.txn_date)) e.txn_date = '이동일은 YYYY-MM-DD 날짜여야 합니다.'
  else if (f.txn_date > today) e.txn_date = '이동일은 오늘 이후일 수 없습니다.'
  const r = validateReason(f.reason, '이동 사유')
  if (r) e.reason = r
  return e
}
export const transferBody = (f: TransferForm): Record<string, unknown> => ({
  target_storage_lot_id: f.target_storage_lot_id,
  txn_qty: parseQty(f.txn_qty) ?? f.txn_qty,
  txn_date: f.txn_date,
  reason: f.reason.trim(),
})

/** The effect of an event on the balance, with the sign the server stores (INBOUND +, OUTBOUND -, LOSS -, approved DISPOSAL -, ADJUSTMENT / TRANSFER signed). */
export function effectOf(t: Pick<Txn, 'txn_type' | 'txn_qty' | 'approval_status'>): number {
  switch (t.txn_type) {
    case 'INBOUND':
    case 'ADJUSTMENT':
    case 'TRANSFER':
      return t.txn_qty
    case 'OUTBOUND':
    case 'LOSS':
      return -t.txn_qty
    case 'DISPOSAL':
      return t.approval_status === 'APPROVED' ? -t.txn_qty : 0
  }
}
/** The offsetting ADJUSTMENT of an event (an event is immutable: it is corrected by an opposite ADJUSTMENT, ADR-0054 extension). */
export function offsetOf(t: Txn): { kind: 'ADJUSTMENT'; qty: number } | null {
  if (t.txn_type !== 'INBOUND' && t.txn_type !== 'LOSS' && t.txn_type !== 'ADJUSTMENT') return null
  return { kind: 'ADJUSTMENT', qty: -effectOf(t) }
}
/** Why an offset is not offered for this event ('' = it is). */
export function offsetBlock(t: Txn): string {
  if (offsetOf(t)) return ''
  switch (t.txn_type) {
    case 'OUTBOUND':
      return '출고는 판매 정정·취소로 바로잡습니다(판매 관리 화면).'
    case 'DISPOSAL':
      return '폐기는 승인 전에는 반려로, 승인 뒤에는 조정 사건으로 바로잡습니다.'
    default:
      return '이동은 반대 방향 이동으로 바로잡습니다.'
  }
}

// ---- disposal request (SCR-STORE-M-01) ----------------------------------------------------------------------------------------
export interface DisposalForm {
  storage_lot_id: string
  txn_qty: string
  txn_date: string
  reason: string
}
export const DISPOSAL_FIELDS = ['storage_lot_id', 'txn_qty', 'txn_date', 'reason'] as const
export const blankDisposalForm = (today: string): DisposalForm => ({ storage_lot_id: '', txn_qty: '', txn_date: today, reason: '' })

/** `balance` = the stock the screen read for the chosen lot (null = unknown: then only the server can refuse a quantity). */
export function validateDisposal(f: DisposalForm, balance: number | null, photoCount: number, today: string): Record<string, string> {
  const e: Record<string, string> = {}
  if (!f.storage_lot_id) e.storage_lot_id = '로트를 선택해 주세요.'
  if (f.txn_qty.trim() === '') e.txn_qty = '폐기수량을 입력해 주세요.'
  else {
    const n = parseQty(f.txn_qty)
    if (n === null) e.txn_qty = '폐기수량은 숫자로 입력해 주세요.'
    else if (n <= 0) e.txn_qty = '폐기수량은 0보다 커야 합니다.'
    else if (balance !== null && n > balance) e.txn_qty = `폐기수량은 잔량(${formatQty(balance)}kg) 이하여야 합니다.`
  }
  if (!f.txn_date) e.txn_date = '폐기일을 입력해 주세요.'
  else if (!isDate(f.txn_date)) e.txn_date = '폐기일은 YYYY-MM-DD 날짜여야 합니다.'
  else if (f.txn_date > today) e.txn_date = '폐기일은 오늘 이후일 수 없습니다.'
  if (f.reason.trim() === '') e.reason = '폐기사유를 입력해 주세요.'
  else if (f.reason.trim().length > MAX_REASON) e.reason = `폐기사유는 ${MAX_REASON}자 이하여야 합니다.`
  if (photoCount < 1) e.evidence_photos = '증빙사진을 1장 이상 첨부해 주세요.'
  else if (photoCount > MAX_PHOTOS) e.evidence_photos = `증빙사진은 최대 ${MAX_PHOTOS}장까지 첨부할 수 있습니다.`
  return e
}
/** POST /storage-lots/{id}/disposals is multipart: texts + `channel` + one `evidence_photos` part per photo. No money key exists in this body. */
export function toDisposalFormData(f: DisposalForm, files: File[], channel: Channel): FormData {
  const fd = new FormData()
  fd.append('txn_qty', String(parseQty(f.txn_qty) ?? f.txn_qty))
  fd.append('txn_date', f.txn_date)
  fd.append('reason', f.reason.trim())
  fd.append('channel', channel)
  for (const file of files) fd.append('evidence_photos', file, file.name)
  return fd
}

// ---- photos -------------------------------------------------------------------------------------------------------------------
export interface PhotoLimits {
  total: number
  pc: number
  canAdd: boolean
  reason: string
}
export function photoLimits(photos: Photo[]): PhotoLimits {
  const total = photos.length
  const pc = photos.filter((p) => p.upload_channel === 'PC').length
  if (total >= MAX_PHOTOS) return { total, pc, canAdd: false, reason: `이 폐기 건의 증빙사진은 ${MAX_PHOTOS}장이라 더 추가할 수 없습니다.` }
  if (pc >= MAX_PC_PHOTOS) return { total, pc, canAdd: false, reason: `PC에서는 기록당 ${MAX_PC_PHOTOS}장까지 추가할 수 있습니다.` }
  return { total, pc, canAdd: true, reason: '' }
}
const TYPES = ['image/jpeg', 'image/png', 'image/heic', 'image/heif']
const EXT = /\.(jpe?g|png|heic|heif)$/i
export function validatePhotoFile(f: File): string {
  if (f.size === 0) return '빈 파일은 추가할 수 없습니다.'
  if (!TYPES.includes(f.type) && !(f.type === '' && EXT.test(f.name))) return 'JPEG, PNG, HEIC 사진만 추가할 수 있습니다.'
  if (f.size > MAX_FILE_BYTES) return '사진은 10MB 이하여야 합니다.'
  return ''
}

// ---- approval (SCR-STORE-03) ---------------------------------------------------------------------------------------------------
export const OWN_REQUEST = '본인 등록 건은 승인할 수 없습니다.'
export const PREP_ACCOUNT = '준비 계정(FARM_STARTUP_PREP)에서는 폐기 승인·반려를 할 수 없습니다.'
export interface DecideInput {
  requestedBy: string | null
  meId: string | null
  prep: boolean
  /** The balance the screen read for the lot (null = unknown). */
  balance: number | null
  qty: number | null
}
const isOwn = (i: Pick<DecideInput, 'requestedBy' | 'meId'>) => i.requestedBy !== null && i.meId !== null && i.requestedBy === i.meId
/** Why the approval is not possible now ('' = it is). The server judges again (403 requester, 409 shortage, 403 preparation account). */
export function approveBlock(i: DecideInput): string {
  if (isOwn(i)) return OWN_REQUEST
  if (i.prep) return PREP_ACCOUNT
  if (i.balance !== null && i.qty !== null && i.qty > i.balance) {
    return `잔량 ${formatQty(i.balance)}kg이 폐기 수량 ${formatQty(i.qty)}kg보다 적어 승인할 수 없습니다(부족 ${formatQty(i.qty - i.balance)}kg). 반려해 주세요.`
  }
  return ''
}
/** A rejection frees the stock request: only the requester and a preparation account are blocked (a shortage is exactly why one rejects). */
export function rejectBlock(i: DecideInput): string {
  if (isOwn(i)) return OWN_REQUEST
  if (i.prep) return PREP_ACCOUNT
  return ''
}

/** The missing quantity named in a 409 stock message (`... 부족 수량 90`), or null. */
export function shortageOf(message: string): number | null {
  const m = /부족 수량\s*(\d+(?:\.\d+)?)/.exec(message)
  return m ? Number(m[1]) : null
}
/** `재고 폐기 승인 대기 - {lot_code} {qty}kg` (backend `pending_disposals`): the approval item carries no lot id, quantity, reason or photo, so the title is read for the list. */
export function parseTitle(title: string): { lotCode: string; qty: number | null } {
  const m = /-\s(.+?)\s(\d+(?:\.\d+)?)kg\s*$/.exec(title)
  return m ? { lotCode: m[1], qty: Number(m[2]) } : { lotCode: '', qty: null }
}
