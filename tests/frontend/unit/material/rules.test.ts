// @trace FR-MATERIAL-01 FR-MATERIAL-02 FR-MATERIAL-04 FR-MATERIAL-05 FR-MATERIAL-07 FR-MATERIAL-08 FR-AUTH-04
// Pure rules of SCR-MATERIAL-01 / SCR-WORK-M-01 material rows: fixed classes, item-name normalisation hint, form validation,
// request bodies (no money for FIELD_WORKER), correction diff and action availability. Written against the API field names.
import { describe, expect, it } from 'vitest'
import {
  MATERIAL_TYPES,
  adjustBody,
  correctBody,
  correctFormOf,
  correctIsEmpty,
  emptyAdjust,
  emptyInbound,
  emptySafety,
  emptyUsage,
  inboundBody,
  materialNameKey,
  parseNumber,
  safetyChangeBody,
  safetyCreateBody,
  safetyLabel,
  similarSpelling,
  todayKst,
  usageActions,
  usageBody,
  validateAdjust,
  validateCorrect,
  validateInbound,
  validateSafety,
  validateUsage,
} from '@/features/material/rules'
import { parseCostSummary, parseStock, parseUsageList } from '@/features/material/types'
import type { StockItem, UsageRow } from '@/features/material/types'

const TODAY = '2027-05-10'
const usage = (o: Partial<UsageRow> = {}): UsageRow => ({
  input_usage_id: 'u1', work_log_id: 'l1', material_type: 'FERTILIZER', material_name: '요소비료', quantity: 30, unit: 'kg', unit_price_type: 'ACTUAL',
  unit_price_amount: 1500, total_cost_amount: 45000, is_cancelled: false, fertilizer_detail: null, pesticide_detail: null, stock_qty: -30, updated_at: null, warnings: [], ...o,
})

describe('TC-FR-MATERIAL-05-FE: fixed classes and the normalised item key', () => {
  it('has exactly the four classes of ADR-0077', () => {
    expect(MATERIAL_TYPES.map(([v]) => v)).toEqual(['SEED', 'FERTILIZER', 'PESTICIDE', 'OTHER'])
  })
  it('normalises like the server (half-width, lower case, no spaces)', () => {
    expect(materialNameKey(' 요소 비료 ')).toBe('요소비료')
    expect(materialNameKey('ＮＰＫ 21')).toBe('npk21')
  })
  it('suggests the existing spelling only when the key matches and the spelling differs', () => {
    const items = [{ material_type: 'FERTILIZER', material_name: '요소비료', material_name_key: '요소비료' }] as StockItem[]
    expect(similarSpelling(items, 'FERTILIZER', '요소 비료')).toBe('요소비료')
    expect(similarSpelling(items, 'FERTILIZER', '요소비료')).toBeNull()
    expect(similarSpelling(items, 'SEED', '요소 비료')).toBeNull()
    expect(similarSpelling(items, 'FERTILIZER', '   ')).toBeNull()
  })
})

describe('TC-FR-MATERIAL-04-FE: stock forms', () => {
  it('validates the inbound form with API field names', () => {
    const f = emptyInbound(TODAY)
    expect(Object.keys(validateInbound(f, TODAY)).sort()).toEqual(['material_name', 'material_type', 'txn_qty', 'unit'])
    const ok = { ...f, material_type: 'SEED', material_name: '볍씨', txn_qty: '5', unit: 'kg' }
    expect(validateInbound(ok, TODAY)).toEqual({})
    expect(validateInbound({ ...ok, txn_qty: '0' }, TODAY).txn_qty).toBeTruthy()
    expect(validateInbound({ ...ok, txn_qty: '-1' }, TODAY).txn_qty).toBeTruthy()
    expect(validateInbound({ ...ok, txn_date: '2027-05-11' }, TODAY).txn_date).toBeTruthy()
    expect(validateInbound({ ...ok, unit_price_amount: 'abc' }, TODAY).unit_price_amount).toBeTruthy()
  })
  it('builds the body: price only for users who may enter one, the cycle only for a purchase', () => {
    const f = { ...emptyInbound(TODAY), material_type: 'SEED', material_name: ' 볍씨 ', txn_qty: '5', unit: 'kg', unit_price_amount: '1,200', crop_cycle_id: 'C1' }
    expect(inboundBody('farm-1', f, true)).toEqual({ farm_business_id: 'farm-1', material_type: 'SEED', material_name: '볍씨', txn_type: 'PURCHASE', txn_qty: 5, unit: 'kg', txn_date: TODAY, unit_price_amount: 1200, crop_cycle_id: 'C1' })
    expect(inboundBody('farm-1', f, false)).not.toHaveProperty('unit_price_amount')
    expect(inboundBody('farm-1', { ...f, txn_type: 'INBOUND' }, true)).not.toHaveProperty('crop_cycle_id')
  })
  it('adjustment: signed non-zero quantity and a reason', () => {
    expect(Object.keys(validateAdjust(emptyAdjust(TODAY), TODAY)).sort()).toEqual(['reason', 'txn_qty'])
    expect(validateAdjust({ txn_qty: '0', txn_date: TODAY, reason: 'x' }, TODAY).txn_qty).toBeTruthy()
    expect(validateAdjust({ txn_qty: '-5', txn_date: TODAY, reason: 'x' }, TODAY)).toEqual({})
    expect(adjustBody('f', { material_type: 'OTHER', material_name: '비닐', unit: '롤' }, { txn_qty: '-5', txn_date: TODAY, reason: ' 실사 ' })).toEqual({
      farm_business_id: 'f', material_type: 'OTHER', material_name: '비닐', txn_type: 'ADJUSTMENT', txn_qty: -5, unit: '롤', txn_date: TODAY, reason: '실사',
    })
  })
})

describe('TC-FR-MATERIAL-08-FE: safety stock forms', () => {
  it('new baseline needs class, name, unit, minimum and start date; 0 is a valid minimum', () => {
    expect(Object.keys(validateSafety(emptySafety(TODAY), false)).sort()).toEqual(['material_name', 'material_type', 'min_qty', 'unit'])
    const f = { ...emptySafety(TODAY), material_type: 'OTHER', material_name: '비닐', unit: '롤', min_qty: '0' }
    expect(validateSafety(f, false)).toEqual({})
    expect(validateSafety({ ...f, min_qty: '-1' }, false).min_qty).toBeTruthy()
    expect(safetyCreateBody('farm-1', f)).toEqual({ farm_business_id: 'farm-1', material_type: 'OTHER', material_name: '비닐', unit: '롤', min_qty: 0, effective_start_date: TODAY })
  })
  it('a change needs a reason and sends only min_qty + reason', () => {
    const f = { ...emptySafety(TODAY), min_qty: '60' }
    expect(validateSafety(f, true)).toEqual({ reason: '변경 사유를 입력해 주세요.' })
    expect(safetyChangeBody({ ...f, reason: ' 계획 변경 ' })).toEqual({ min_qty: 60, reason: '계획 변경' })
  })
  it('labels the four states; UNIT_CHECK is not a verdict', () => {
    expect(['OK', 'LOW', 'UNIT_CHECK', 'NO_BASELINE'].map(safetyLabel)).toEqual(['정상', '부족', '단위 확인', '기준 없음'])
  })
})

describe('TC-FR-MATERIAL-01-FE / 02-FE: usage form and body (FIELD_WORKER never sends money)', () => {
  const base = { ...emptyUsage(), material_type: 'FERTILIZER', material_name: '복합비료', quantity: '3', unit: 'kg' }
  it('validates required fields and detail ranges', () => {
    expect(Object.keys(validateUsage(emptyUsage(), true)).sort()).toEqual(['material_name', 'material_type', 'quantity', 'unit'])
    expect(validateUsage({ ...base, quantity: '0' }, true).quantity).toBeTruthy()
    expect(validateUsage({ ...base, material_type: 'PESTICIDE', phi_days: '400' }, true).phi_days).toBeTruthy()
    expect(validateUsage({ ...base, material_type: 'PESTICIDE', phi_days: '14' }, true)).toEqual({})
    expect(validateUsage({ ...base, unit_price_amount: 'x' }, false)).toEqual({}) // a hidden field is not validated
  })
  it('FIELD_WORKER body has no price or amount, only the required non-money unit_price_type', () => {
    const body = usageBody({ ...base, unit_price_amount: '1500', unit_price_type: 'STANDARD' }, false)
    expect(Object.keys(body).sort()).toEqual(['material_name', 'material_type', 'quantity', 'unit', 'unit_price_type'])
    expect(body.unit_price_type).toBe('ACTUAL')
    expect(usageBody({ ...base, unit_price_amount: '1500', unit_price_type: 'STANDARD' }, true)).toMatchObject({ unit_price_type: 'STANDARD', unit_price_amount: 1500 })
  })
  it('sends only the detail block of the chosen class and only filled fields', () => {
    expect(usageBody({ ...base, npk_ratio: '21-0-0', target_pest: '벼멸구' }, true)).toMatchObject({ fertilizer_detail: { npk_ratio: '21-0-0' } })
    expect(usageBody({ ...base, npk_ratio: '21-0-0', target_pest: '벼멸구' }, true)).not.toHaveProperty('pesticide_detail')
    const p = usageBody({ ...base, material_type: 'PESTICIDE', target_pest: '벼멸구', phi_days: '14', dilution_ratio: '1000배' }, true)
    expect(p.pesticide_detail).toEqual({ target_pest: '벼멸구', phi_days: 14, dilution_ratio: '1000배' })
    expect(usageBody({ ...base, material_type: 'SEED' }, true)).not.toHaveProperty('fertilizer_detail')
  })
})

describe('TC-FR-MATERIAL-07-FE: correction', () => {
  it('sends only what changed plus the reason; quantity 0 is the cancel correction', () => {
    const u = usage()
    const f = { ...correctFormOf(u), quantity: '25', reason: ' 계량 오기입 ' }
    expect(correctBody(u, f, true)).toEqual({ quantity: 25, reason: '계량 오기입' })
    expect(correctBody(u, { ...correctFormOf(u), quantity: '0', reason: '취소' }, true)).toEqual({ quantity: 0, reason: '취소' })
    expect(correctBody(u, { ...correctFormOf(u), unit_price_amount: '', reason: 'r' }, true)).toEqual({ unit_price_amount: null, reason: 'r' })
    expect(correctIsEmpty(correctBody(u, { ...correctFormOf(u), reason: 'r' }, true))).toBe(true)
  })
  it('a FIELD_WORKER correction never carries a price', () => {
    const u = usage({ unit_price_amount: undefined, total_cost_amount: undefined })
    const body = correctBody(u, { ...correctFormOf(u), quantity: '2', unit_price_amount: '999', reason: 'r' }, false)
    expect(body).toEqual({ quantity: 2, reason: 'r' })
  })
  it('requires a reason and a non-negative quantity', () => {
    const u = usage()
    expect(validateCorrect({ ...correctFormOf(u) }, true)).toEqual({ reason: '정정 사유를 입력해 주세요.' })
    expect(validateCorrect({ ...correctFormOf(u), quantity: '-1', reason: 'r' }, true).quantity).toBeTruthy()
    expect(validateCorrect({ ...correctFormOf(u), quantity: '0', reason: 'r' }, true)).toEqual({})
  })
  it('actions: hidden without permission; disabled with a reason when cancelled or closed', () => {
    const ok = { canCorrect: true, cycleClosed: false, periodClosed: false }
    expect(usageActions(usage(), ok).correct).toEqual({ visible: true, enabled: true, reason: '' })
    expect(usageActions(usage(), { ...ok, canCorrect: false }).correct.visible).toBe(false)
    const cancelled = usageActions(usage({ is_cancelled: true, quantity: 0 }), ok).correct
    expect(cancelled.visible && !cancelled.enabled).toBe(true)
    expect(cancelled.reason).toContain('이미 취소된 투입')
    expect(usageActions(usage(), { ...ok, cycleClosed: true }).cancel.reason).toContain('시즌 마감')
    expect(usageActions(usage(), { ...ok, periodClosed: true }).cancel.reason).toContain('마감된 기간')
  })
})

describe('helpers and strict parsing', () => {
  it('parses plain decimals only', () => {
    expect(parseNumber('1,200.5')).toBe(1200.5)
    expect(parseNumber('-5')).toBe(-5)
    expect(parseNumber('1e3')).toBeNaN()
    expect(parseNumber('')).toBeNaN()
  })
  it('today is the Asia/Seoul day', () => {
    expect(todayKst(new Date('2027-05-09T16:00:00Z'))).toBe('2027-05-10')
  })
  it('a money field the server left out stays undefined (never 0)', () => {
    const rows = parseUsageList({ items: [{ input_usage_id: 'u', material_type: 'SEED', quantity: 1, unit: 'kg' }] })
    expect(rows[0].unit_price_amount).toBeUndefined()
    expect(rows[0].total_cost_amount).toBeUndefined()
  })
  it('rejects bodies of another shape instead of showing an empty list', () => {
    expect(() => parseStock({ items: [] })).toThrow()
    expect(() => parseUsageList({ rows: [] })).toThrow()
    expect(() => parseCostSummary({})).toThrow()
  })
  it('parses the cost summary of both bases', () => {
    const s = parseCostSummary({
      crop_cycle_id: 'C1',
      management_basis: { total_amount: 45000, usage_count: 1, by_price_source: { ACTUAL: { amount: 45000, count: 1 } }, by_material_type: { FERTILIZER: 45000 }, by_month: { '2027-05': 45000 }, source_check: { cost_log_total: 45000, input_usage_total: 45000, matches: true } },
      cash_basis: { total_amount: 100000, purchase_count: 1, by_month: { '2027-04': 100000 } },
    })
    expect(s.management.by_price_source.ACTUAL).toEqual({ amount: 45000, count: 1 })
    expect(s.cash.total_amount).toBe(100000)
    expect(s.management.matches).toBe(true)
  })
})
