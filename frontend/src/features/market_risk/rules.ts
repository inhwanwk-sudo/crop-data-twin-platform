// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02
// Pure rules of SCR-RISK-01 / SCR-RISK-M-01 (screen design Extended v1.15, API Extended v1.10 section 8; RESULT-WO-411): the closed value sets and their labels, the client check of a
// registration (required fields, a price source is mandatory - HG-17, a market price is positive), the request bodies (numbers, optional fields left out), the correction body (changed
// fields only), the before/after rows of the reason dialog, the alert hint, the reference-gap preview and what a data source offers in the pick list. The server stays the judge.
import type { Decision, MarketRisk, ReviewStatus, RiskLevel, RiskType } from './types'

export const RISK_TYPES: RiskType[] = ['PRICE_DROP', 'PRICE_SURGE', 'STORAGE_LOSS', 'MARKET_SHORTAGE']
export const RISK_TYPE_LABEL: Record<RiskType, string> = { PRICE_DROP: '가격 하락', PRICE_SURGE: '가격 급등', STORAGE_LOSS: '저장 손실', MARKET_SHORTAGE: '판로 부족' }
export const RISK_LEVELS: RiskLevel[] = ['LOW', 'MEDIUM', 'HIGH']
export const RISK_LEVEL_LABEL: Record<RiskLevel, string> = { LOW: '낮음', MEDIUM: '보통', HIGH: '높음' }
/** PARTIAL_SALE is the split sale (the stored value, DDL); the case text's SPLIT_SALE is not an API value (RESULT-WO-411 5-3). */
export const DECISIONS: Decision[] = ['SELL_NOW', 'HOLD_STORAGE', 'PARTIAL_SALE', 'REVIEW_CONTRACT']
export const DECISION_LABEL: Record<Decision, string> = { SELL_NOW: '즉시판매', HOLD_STORAGE: '저장유지', PARTIAL_SALE: '분할판매', REVIEW_CONTRACT: '계약검토' }

/** Review status labels and icons of the source badge (screen design Extended v1.15 section 0.7: 시계 / 주의 / 체크 / 금지). The text is the label; the icon and colour are second cues. */
export const SOURCE_STATUS_LABEL: Record<ReviewStatus, string> = { PENDING_REVIEW: '검토 대기', RESTRICTED_USE: '제한 사용', APPROVED: '사용 가능', PROHIBITED: '사용 금지' }
export const SOURCE_STATUS_ICON: Record<ReviewStatus, string> = { PENDING_REVIEW: '◷', RESTRICTED_USE: '△', APPROVED: '✓', PROHIBITED: '⊘' }

export const MAX_SOURCE_MEMO = 200
export const MAX_NOTE = 2000

const KST_MS = 9 * 3_600_000
/** `YYYY-MM-DD` of an instant in Asia/Seoul, computed at call time. */
export const todayKst = (now: Date = new Date()): string => new Date(now.getTime() + KST_MS).toISOString().slice(0, 10)

const blank = (v: string): boolean => v.trim() === ''

/** A plain or comma-grouped decimal number; anything else (letters, exponent, empty) is null. */
export function parseAmount(text: string): number | null {
  const t = text.trim().replace(/,/g, '')
  if (!/^-?\d+(\.\d+)?$/.test(t)) return null
  const n = Number(t)
  return Number.isFinite(n) ? n : null
}

export interface RiskForm {
  crop_id: string
  crop_cycle_id: string
  observed_date: string
  market_price: string
  price_source_id: string
  price_source: string
  internal_cost_per_kg: string
  target_price: string
  risk_type: string
  risk_level: string
  decision_action: string
  note: string
}
export const blankForm = (today: string): RiskForm => ({
  crop_id: '',
  crop_cycle_id: '',
  observed_date: today,
  market_price: '',
  price_source_id: '',
  price_source: '',
  internal_cost_per_kg: '',
  target_price: '',
  risk_type: '',
  risk_level: '',
  decision_action: '',
  note: '',
})

export type FormErrors = Record<string, string>

/** Client check of a registration (screen design field table + HG-17: the price source is mandatory; the API requires the memo too). */
export function validateCreate(f: RiskForm, today: string): FormErrors {
  const e: FormErrors = {}
  if (blank(f.crop_id)) e.crop_id = '작물을 선택해 주세요.'
  if (blank(f.observed_date)) e.observed_date = '관찰일을 입력해 주세요.'
  else if (f.observed_date > today) e.observed_date = '관찰일은 오늘 이후로 정할 수 없습니다.'
  if (blank(f.market_price)) e.market_price = '시장가격을 입력해 주세요.'
  else {
    const p = parseAmount(f.market_price)
    if (p === null) e.market_price = '시장가격은 숫자로 입력해 주세요.'
    else if (p <= 0) e.market_price = '시장가격은 0보다 커야 합니다.'
  }
  if (blank(f.price_source_id)) e.price_source_id = '가격 출처를 선택해 주세요.'
  if (blank(f.price_source)) e.price_source = '가격 출처 메모를 입력해 주세요.'
  else if (f.price_source.trim().length > MAX_SOURCE_MEMO) e.price_source = `가격 출처 메모는 ${MAX_SOURCE_MEMO}자 이내로 입력해 주세요.`
  if (!blank(f.internal_cost_per_kg)) {
    const c = parseAmount(f.internal_cost_per_kg)
    if (c === null) e.internal_cost_per_kg = '내부원가는 숫자로 입력해 주세요.'
    else if (c < 0) e.internal_cost_per_kg = '내부원가는 0 이상이어야 합니다.'
  }
  if (!blank(f.target_price)) {
    const t = parseAmount(f.target_price)
    if (t === null) e.target_price = '목표가는 숫자로 입력해 주세요.'
    else if (t < 0) e.target_price = '목표가는 0 이상이어야 합니다.'
  }
  if (blank(f.risk_type)) e.risk_type = '위험유형을 선택해 주세요.'
  if (blank(f.risk_level)) e.risk_level = '위험등급을 선택해 주세요.'
  if (f.note.trim().length > MAX_NOTE) e.note = `메모는 ${MAX_NOTE}자 이내로 입력해 주세요.`
  return e
}

/** POST /market-risks body: numbers, trimmed text, optional fields left out (the API forbids unknown keys). */
export function createBody(f: RiskForm): Record<string, unknown> {
  const b: Record<string, unknown> = {
    crop_id: f.crop_id,
    observed_date: f.observed_date,
    market_price: parseAmount(f.market_price),
    price_source: f.price_source.trim(),
    price_source_id: f.price_source_id,
    risk_type: f.risk_type,
    risk_level: f.risk_level,
  }
  if (!blank(f.crop_cycle_id)) b.crop_cycle_id = f.crop_cycle_id
  if (!blank(f.internal_cost_per_kg)) b.internal_cost_per_kg = parseAmount(f.internal_cost_per_kg)
  if (!blank(f.target_price)) b.target_price = parseAmount(f.target_price)
  if (!blank(f.decision_action)) b.decision_action = f.decision_action
  if (!blank(f.note)) b.note = f.note.trim()
  return b
}

/** What the correction form edits (the API's PATCH takes exactly these + the reason). */
export interface CorrectForm {
  risk_level: string
  decision_action: string
  note: string
  market_price: string
  price_source_id: string
}
export const correctFormOf = (r: MarketRisk): CorrectForm => ({
  risk_level: r.risk_level ?? '',
  decision_action: r.decision_action ?? '',
  note: r.note ?? '',
  market_price: r.market_price === null ? '' : String(r.market_price),
  price_source_id: r.price_source_id ?? '',
})

/** The fields that really changed: an emptied optional field that had a value is sent as null (the API clears it); an already empty one is not sent. */
export function correctionPatch(before: MarketRisk, f: CorrectForm): Record<string, unknown> {
  const p: Record<string, unknown> = {}
  if (f.risk_level !== '' && f.risk_level !== before.risk_level) p.risk_level = f.risk_level
  if (f.decision_action !== (before.decision_action ?? '')) p.decision_action = f.decision_action === '' ? null : f.decision_action
  if (f.note.trim() !== (before.note ?? '')) p.note = f.note.trim() === '' ? null : f.note.trim()
  const price = parseAmount(f.market_price)
  if (price !== null && price !== before.market_price) p.market_price = price
  if (f.price_source_id !== '' && f.price_source_id !== (before.price_source_id ?? '')) p.price_source_id = f.price_source_id
  return p
}

/** Client check of the correction form (before the dialog): a price must stay positive. */
export function validateCorrection(f: CorrectForm): FormErrors {
  const e: FormErrors = {}
  if (blank(f.market_price)) e.market_price = '시장가격을 입력해 주세요.'
  else {
    const p = parseAmount(f.market_price)
    if (p === null) e.market_price = '시장가격은 숫자로 입력해 주세요.'
    else if (p <= 0) e.market_price = '시장가격은 0보다 커야 합니다.'
  }
  if (blank(f.risk_level)) e.risk_level = '위험등급을 선택해 주세요.'
  if (f.note.trim().length > MAX_NOTE) e.note = `메모는 ${MAX_NOTE}자 이내로 입력해 주세요.`
  return e
}

export const alertsOnSave = (oldLevel: string | null | undefined, newLevel: string | null | undefined): boolean => newLevel === 'HIGH' && oldLevel !== 'HIGH'

export function fmtWon(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  return `${n.toLocaleString('ko-KR', { maximumFractionDigits: 2 })}원`
}
export function fmtPct(n: number | null | undefined): string {
  if (n === null || n === undefined) return '-'
  if (n === 0) return '0%'
  return `${n > 0 ? '+' : ''}${n}%`
}

export interface ChangeRow {
  field: string
  label: string
  before: string
  after: string
}
const NONE = '없음'
/** The before/after table of the reason dialog ("정정 사유 모달": 변경 전/후 값 비교 + 사유). `sourceName` turns a source id into its name. */
export function changeRows(before: MarketRisk, patch: Record<string, unknown>, sourceName: (id: string) => string): ChangeRow[] {
  const rows: ChangeRow[] = []
  const lvl = (v: unknown) => (typeof v === 'string' && v in RISK_LEVEL_LABEL ? RISK_LEVEL_LABEL[v as RiskLevel] : NONE)
  const dec = (v: unknown) => (typeof v === 'string' && v in DECISION_LABEL ? DECISION_LABEL[v as Decision] : NONE)
  if ('risk_level' in patch) rows.push({ field: 'risk_level', label: '위험등급', before: lvl(before.risk_level), after: lvl(patch.risk_level) })
  if ('decision_action' in patch) rows.push({ field: 'decision_action', label: '의사결정', before: dec(before.decision_action), after: dec(patch.decision_action) })
  if ('note' in patch) rows.push({ field: 'note', label: '메모', before: before.note ?? NONE, after: typeof patch.note === 'string' ? patch.note : NONE })
  if ('market_price' in patch) rows.push({ field: 'market_price', label: '시장가격', before: fmtWon(before.market_price), after: fmtWon(patch.market_price as number) })
  if ('price_source_id' in patch)
    rows.push({ field: 'price_source_id', label: '가격 출처', before: before.price_source_id ? sourceName(before.price_source_id) : NONE, after: sourceName(patch.price_source_id as string) })
  return rows
}

/** (reference - market) / market x 100, half up to 2 decimals, exact on decimal input (the same formula as the server: RESULT-WO-411 A-3). Unknown without a positive market price. */
function gapPct(market: number, reference: number): number {
  const m = BigInt(Math.round(market * 1e6))
  const r = BigInt(Math.round(reference * 1e6))
  const num = (r - m) * 10_000n // percent x 100 (two decimals), still scaled by 1e6 in numerator and denominator
  const neg = num < 0n
  const a = neg ? -num : num
  let q = a / m
  if ((a % m) * 2n >= m) q += 1n // half up (away from zero)
  const signed = neg ? -q : q
  return Number(signed) / 100
}
export function previewGap(market: number | null, cost: number | null, target: number | null) {
  const known = market !== null && market > 0
  return {
    cost_gap_pct: known && cost !== null ? gapPct(market, cost) : null,
    target_gap_pct: known && target !== null ? gapPct(market, target) : null,
    market_below_cost: known && cost !== null ? market < cost : null,
    market_below_target: known && target !== null ? market < target : null,
  }
}

export type SourceTone = 'ok' | 'info' | 'warn' | 'blocked'
export interface SourceChoice {
  selectable: boolean
  tone: SourceTone
  message: string
}
interface SourceLike {
  review_status: string
  restriction_note?: string | null
}
/** What the price-source pick list offers for a source (ADR-0002, NFR-DATASRC-01): PROHIBITED is not selectable, RESTRICTED_USE warns with its restriction, PENDING_REVIEW is marked. */
export function sourceChoice(s: SourceLike): SourceChoice {
  switch (s.review_status) {
    case 'PROHIBITED':
      return { selectable: false, tone: 'blocked', message: '사용 금지 출처라 선택할 수 없습니다.' }
    case 'RESTRICTED_USE':
      return { selectable: true, tone: 'warn', message: `제한 사용 출처입니다.${s.restriction_note ? ` ${s.restriction_note}` : ''} 이용 조건을 지켜 사용하세요.` }
    case 'PENDING_REVIEW':
      return { selectable: true, tone: 'info', message: '검토 대기 출처입니다. 라이선스 검토가 끝나기 전에는 참고용으로만 사용하세요.' }
    default:
      return { selectable: true, tone: 'ok', message: '' }
  }
}
