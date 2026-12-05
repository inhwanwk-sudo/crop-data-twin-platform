// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02
// Pure rules of SCR-RISK-01 / SCR-RISK-M-01 (WO-427): the client check of a registration (required fields, price source mandatory, positive market price), the request bodies
// (numbers, optional fields left out, no field the API does not know), the correction body (changed fields only, an emptied optional field is sent as null), the before/after rows
// of the reason dialog, the alert hint, the reference-gap preview (same formula as the server: (cost - market) / market x 100, half up, 2 decimals) and what a data source
// offers in the pick list (PROHIBITED not selectable, RESTRICTED_USE warns). The server stays the judge (RESULT-WO-411, RESULT-WO-410).
import {
  DECISIONS,
  DECISION_LABEL,
  RISK_LEVELS,
  RISK_LEVEL_LABEL,
  RISK_TYPES,
  RISK_TYPE_LABEL,
  alertsOnSave,
  blankForm,
  changeRows,
  correctionPatch,
  createBody,
  fmtPct,
  fmtWon,
  parseAmount,
  previewGap,
  sourceChoice,
  todayKst,
  validateCreate,
  type RiskForm,
} from '@/features/market_risk/rules'
import type { MarketRisk } from '@/features/market_risk/types'

const TODAY = '2027-10-20'
const CYCLE = '2027-A01-RICE-KOS-TG-0001'
const CROP = '20000000-0000-4000-8000-000000000001'
const SRC = '30000000-0000-4000-8000-000000000001'
const ok = (p: Partial<RiskForm> = {}): RiskForm => ({ ...blankForm(TODAY), crop_id: CROP, market_price: '1,200', price_source_id: SRC, price_source: '농협 도매시세', risk_type: 'PRICE_DROP', risk_level: 'MEDIUM', ...p })

const risk = (p: Partial<MarketRisk> = {}): MarketRisk => ({
  risk_id: 'r1',
  crop_cycle_id: CYCLE,
  crop_id: CROP,
  observed_date: '2027-10-10',
  market_price: 1200,
  price_source: '농협 도매시세',
  price_source_id: SRC,
  internal_cost_per_kg: 1500,
  target_price: 1800,
  risk_type: 'PRICE_DROP',
  risk_level: 'MEDIUM',
  decision_action: null,
  note: null,
  created_by: 'u1',
  created_at: '2027-10-10T01:00:00+00:00',
  updated_at: null,
  cancelled_at: null,
  cancel_reason: null,
  source: { source_id: SRC, source_name: '도매시세', license_type: '공공누리 1유형', review_status: 'APPROVED' },
  reference_gap: null,
  ...p,
})

describe('closed value sets are the API values', () => {
  it('risk types, levels and the four decisions (PARTIAL_SALE is the split sale)', () => {
    expect(RISK_TYPES).toEqual(['PRICE_DROP', 'PRICE_SURGE', 'STORAGE_LOSS', 'MARKET_SHORTAGE'])
    expect(RISK_LEVELS).toEqual(['LOW', 'MEDIUM', 'HIGH'])
    expect(DECISIONS).toEqual(['SELL_NOW', 'HOLD_STORAGE', 'PARTIAL_SALE', 'REVIEW_CONTRACT'])
    expect(DECISIONS.map((d) => DECISION_LABEL[d])).toEqual(['즉시판매', '저장유지', '분할판매', '계약검토'])
    expect(RISK_LEVELS.map((l) => RISK_LEVEL_LABEL[l])).toEqual(['낮음', '보통', '높음'])
    expect(RISK_TYPES.map((t) => RISK_TYPE_LABEL[t])).toEqual(['가격 하락', '가격 급등', '저장 손실', '판로 부족'])
  })
})

describe('today (Asia/Seoul) is computed at call time', () => {
  it('rolls over at 15:00 UTC', () => {
    expect(todayKst(new Date('2027-10-20T14:59:00Z'))).toBe('2027-10-20')
    expect(todayKst(new Date('2027-10-20T15:00:00Z'))).toBe('2027-10-21')
  })
})

describe('parseAmount', () => {
  it('reads plain and comma-grouped numbers, rejects anything else', () => {
    expect(parseAmount('1200')).toBe(1200)
    expect(parseAmount(' 1,200.5 ')).toBe(1200.5)
    expect(parseAmount('0')).toBe(0)
    expect(parseAmount('')).toBeNull()
    expect(parseAmount('abc')).toBeNull()
    expect(parseAmount('12a')).toBeNull()
    expect(parseAmount('1e3')).toBeNull()
    expect(parseAmount('-5')).toBe(-5)
  })
})

describe('validateCreate', () => {
  it('a complete form has no error', () => {
    expect(validateCreate(ok(), TODAY)).toEqual({})
  })
  it('every required field is named when the form is blank (the price source is mandatory, HG-17)', () => {
    const e = validateCreate(blankForm(TODAY), TODAY)
    expect(Object.keys(e).sort()).toEqual(['crop_id', 'market_price', 'price_source', 'price_source_id', 'risk_level', 'risk_type'])
    expect(e.price_source_id).toBe('가격 출처를 선택해 주세요.')
    expect(e.price_source).toBe('가격 출처 메모를 입력해 주세요.')
  })
  it('a market price must be above 0, a cost and a target price may be 0 but not negative', () => {
    expect(validateCreate(ok({ market_price: '0' }), TODAY).market_price).toBe('시장가격은 0보다 커야 합니다.')
    expect(validateCreate(ok({ market_price: '-3' }), TODAY).market_price).toBe('시장가격은 0보다 커야 합니다.')
    expect(validateCreate(ok({ market_price: 'abc' }), TODAY).market_price).toBe('시장가격은 숫자로 입력해 주세요.')
    expect(validateCreate(ok({ internal_cost_per_kg: '0', target_price: '0' }), TODAY)).toEqual({})
    expect(validateCreate(ok({ internal_cost_per_kg: '-1' }), TODAY).internal_cost_per_kg).toBe('내부원가는 0 이상이어야 합니다.')
    expect(validateCreate(ok({ target_price: 'x' }), TODAY).target_price).toBe('목표가는 숫자로 입력해 주세요.')
  })
  it('the observation date is required and not in the future (PastOnly)', () => {
    expect(validateCreate(ok({ observed_date: '' }), TODAY).observed_date).toBe('관찰일을 입력해 주세요.')
    expect(validateCreate(ok({ observed_date: '2027-10-21' }), TODAY).observed_date).toBe('관찰일은 오늘 이후로 정할 수 없습니다.')
    expect(validateCreate(ok({ observed_date: TODAY }), TODAY)).toEqual({})
  })
  it('text lengths follow the server limits (memo 200, note 2000)', () => {
    expect(validateCreate(ok({ price_source: 'x'.repeat(201) }), TODAY).price_source).toBe('가격 출처 메모는 200자 이내로 입력해 주세요.')
    expect(validateCreate(ok({ note: 'x'.repeat(2001) }), TODAY).note).toBe('메모는 2000자 이내로 입력해 주세요.')
    expect(validateCreate(ok({ price_source: '   ' }), TODAY).price_source).toBe('가격 출처 메모를 입력해 주세요.')
  })
})

describe('createBody', () => {
  it('sends numbers, trims text and leaves empty optional fields out', () => {
    expect(createBody(ok())).toEqual({
      crop_id: CROP,
      observed_date: TODAY,
      market_price: 1200,
      price_source: '농협 도매시세',
      price_source_id: SRC,
      risk_type: 'PRICE_DROP',
      risk_level: 'MEDIUM',
    })
  })
  it('adds the cycle, cost, target, decision and note when given', () => {
    const body = createBody(ok({ crop_cycle_id: CYCLE, internal_cost_per_kg: '1,075', target_price: '1800', decision_action: 'HOLD_STORAGE', note: ' 저장 검토 ' }))
    expect(body).toMatchObject({ crop_cycle_id: CYCLE, internal_cost_per_kg: 1075, target_price: 1800, decision_action: 'HOLD_STORAGE', note: '저장 검토' })
  })
  it('never contains a key the API does not know', () => {
    const known = ['crop_cycle_id', 'crop_id', 'observed_date', 'market_price', 'price_source', 'price_source_id', 'internal_cost_per_kg', 'target_price', 'risk_type', 'risk_level', 'decision_action', 'note']
    const body = createBody(ok({ crop_cycle_id: CYCLE, internal_cost_per_kg: '1', target_price: '2', decision_action: 'SELL_NOW', note: 'n' }))
    expect(Object.keys(body).filter((k) => !known.includes(k))).toEqual([])
  })
})

describe('correctionPatch (only what changed; the API takes risk_level, decision_action, note, market_price, price_source_id)', () => {
  const same = { risk_level: 'MEDIUM', decision_action: '', note: '', market_price: '1200', price_source_id: SRC }
  it('nothing changed -> empty patch', () => {
    expect(correctionPatch(risk(), same)).toEqual({})
  })
  it('a changed level, decision and price are sent; the unchanged ones are not', () => {
    expect(correctionPatch(risk(), { ...same, risk_level: 'HIGH', decision_action: 'PARTIAL_SALE', market_price: '1,100' })).toEqual({ risk_level: 'HIGH', decision_action: 'PARTIAL_SALE', market_price: 1100 })
  })
  it('emptying a note or a decision that had a value sends null (the API clears them); an already empty one is not sent', () => {
    expect(correctionPatch(risk({ note: '기존', decision_action: 'SELL_NOW' }), { ...same, note: '', decision_action: '' })).toEqual({ note: null, decision_action: null })
    expect(correctionPatch(risk(), { ...same, note: '' })).toEqual({})
  })
  it('a new price source id is sent', () => {
    expect(correctionPatch(risk(), { ...same, price_source_id: 'other' })).toEqual({ price_source_id: 'other' })
  })
})

describe('changeRows (the before/after table of the reason dialog)', () => {
  it('labels, shows decision names and "없음" for an empty value', () => {
    const rows = changeRows(risk(), { risk_level: 'HIGH', decision_action: 'PARTIAL_SALE', market_price: 1100 }, () => '새 출처')
    expect(rows).toEqual([
      { field: 'risk_level', label: '위험등급', before: '보통', after: '높음' },
      { field: 'decision_action', label: '의사결정', before: '없음', after: '분할판매' },
      { field: 'market_price', label: '시장가격', before: '1,200원', after: '1,100원' },
    ])
  })
  it('a changed source shows both names and a cleared note shows 없음', () => {
    const rows = changeRows(risk({ note: '기존 메모' }), { note: null, price_source_id: 'other' }, (id) => (id === 'other' ? '새 출처' : '도매시세'))
    expect(rows).toEqual([
      { field: 'note', label: '메모', before: '기존 메모', after: '없음' },
      { field: 'price_source_id', label: '가격 출처', before: '도매시세', after: '새 출처' },
    ])
  })
})

describe('alertsOnSave (a record that turns HIGH raises the alert; HIGH to HIGH does not)', () => {
  it('truth table', () => {
    expect(alertsOnSave(null, 'HIGH')).toBe(true)
    expect(alertsOnSave('LOW', 'HIGH')).toBe(true)
    expect(alertsOnSave('MEDIUM', 'HIGH')).toBe(true)
    expect(alertsOnSave('HIGH', 'HIGH')).toBe(false)
    expect(alertsOnSave('HIGH', 'LOW')).toBe(false)
    expect(alertsOnSave('LOW', 'MEDIUM')).toBe(false)
    expect(alertsOnSave('LOW', undefined)).toBe(false)
  })
})

describe('previewGap = (reference - market) / market x 100, half up, 2 decimals (reference only)', () => {
  it('cost above the market price is positive', () => {
    expect(previewGap(1200, 1500, 1800)).toEqual({ cost_gap_pct: 25, target_gap_pct: 50, market_below_cost: true, market_below_target: true })
  })
  it('rounds half up to 2 decimals', () => {
    expect(previewGap(3, 4, null).cost_gap_pct).toBe(33.33)
    expect(previewGap(3, 5, null).cost_gap_pct).toBe(66.67)
    expect(previewGap(200, 1, null).cost_gap_pct).toBe(-99.5)
    expect(previewGap(8, 8.01, null).cost_gap_pct).toBe(0.13) // 0.125 -> 0.13
  })
  it('unknown without a positive market price or without the reference', () => {
    expect(previewGap(0, 1500, 1800)).toEqual({ cost_gap_pct: null, target_gap_pct: null, market_below_cost: null, market_below_target: null })
    expect(previewGap(1200, null, null)).toEqual({ cost_gap_pct: null, target_gap_pct: null, market_below_cost: null, market_below_target: null })
  })
})

describe('formatting', () => {
  it('won and percent', () => {
    expect(fmtWon(1075)).toBe('1,075원')
    expect(fmtWon(1075.5)).toBe('1,075.5원')
    expect(fmtWon(null)).toBe('-')
    expect(fmtPct(25)).toBe('+25%')
    expect(fmtPct(-3.5)).toBe('-3.5%')
    expect(fmtPct(0)).toBe('0%')
    expect(fmtPct(null)).toBe('-')
  })
})

describe('sourceChoice (what the price-source pick list offers, NFR-DATASRC-01 / ADR-0002)', () => {
  const s = (review_status: string, restriction_note: string | null = null) => ({ source_id: 'x', source_name: '시세', license_type: '공공누리', review_status, restriction_note }) as never
  it('PROHIBITED cannot be chosen and says why', () => {
    const c = sourceChoice(s('PROHIBITED'))
    expect(c.selectable).toBe(false)
    expect(c.tone).toBe('blocked')
    expect(c.message).toContain('사용 금지')
  })
  it('RESTRICTED_USE can be chosen with a warning that carries the restriction', () => {
    const c = sourceChoice(s('RESTRICTED_USE', '비영리 목적만'))
    expect(c.selectable).toBe(true)
    expect(c.tone).toBe('warn')
    expect(c.message).toContain('비영리 목적만')
  })
  it('PENDING_REVIEW can be chosen with an information note, APPROVED plainly', () => {
    expect(sourceChoice(s('PENDING_REVIEW'))).toMatchObject({ selectable: true, tone: 'info' })
    expect(sourceChoice(s('APPROVED'))).toMatchObject({ selectable: true, tone: 'ok', message: '' })
  })
})
