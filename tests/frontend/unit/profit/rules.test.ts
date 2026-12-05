// @trace FR-PROFIT-01 FR-PROFIT-02 FR-PROFIT-04 FR-PROFIT-07 FR-PROFIT-08 FR-PROFIT-09 FR-PROFIT-05
// Pure display rules of the profit detail (SCR-PROFIT-01) and the home dashboard (SCR-HOME-PC-01). The screens show the server's figures as received:
// these helpers only format (grouping, sign, KST time) and map codes to labels; nothing here calculates profit.
import { describe, expect, it } from 'vitest'
import { basisLabel, confirmationText, formatKst, formatMoney, formatNumber, formatPct, formatSigned, subsidyRows } from '@/features/profit/rules'
import { approvalTarget, barWidth, kstYear, widgetsFor, yearOptions } from '@/features/dashboard/rules'

describe('number formatting (server values shown as received)', () => {
  it('groups thousands and keeps up to two decimals, no trailing zeros', () => {
    expect(formatNumber(1777.78)).toBe('1,777.78')
    expect(formatNumber(3000)).toBe('3,000')
    expect(formatNumber(2250.5)).toBe('2,250.5')
    expect(formatNumber(0)).toBe('0')
    expect(formatNumber(-700000)).toBe('-700,000')
  })
  it('money gets the won sign, signed values always carry + or -', () => {
    expect(formatMoney(9_000_000)).toBe('9,000,000원')
    expect(formatSigned(800, 'kg')).toBe('+800 kg')
    expect(formatSigned(-1_200_000, '원')).toBe('-1,200,000원')
    expect(formatSigned(0, 'kg')).toBe('0 kg')
  })
  it('percent has one decimal and a sign for gaps', () => {
    expect(formatPct(58.9)).toBe('58.9%')
    expect(formatPct(6, true)).toBe('+6.0%')
    expect(formatPct(-26.7, true)).toBe('-26.7%')
    expect(formatPct(0, true)).toBe('0.0%')
  })
})

describe('labels', () => {
  it('basis labels', () => {
    expect(basisLabel('CASH')).toBe('현금 기준')
    expect(basisLabel('MANAGEMENT')).toBe('관리 기준')
  })
  it('confirmation text: the server label wins, the status is the fallback (FR-PROFIT-07)', () => {
    expect(confirmationText('PARTIALLY_CONFIRMED', '예상손익(부분확정)')).toBe('예상손익(부분확정)')
    expect(confirmationText('PROVISIONAL', '')).toBe('예상손익')
    expect(confirmationText('PARTIALLY_CONFIRMED', '')).toBe('예상손익(부분확정)')
    expect(confirmationText('CONFIRMED', '')).toBe('확정')
  })
  it('KST time from an ISO instant', () => {
    expect(formatKst('2027-05-10T01:00:10+00:00')).toBe('2027-05-10 10:00:10')
    expect(formatKst('2027-05-10T16:30:00+00:00')).toBe('2027-05-11 01:30:00')
    expect(formatKst('not a date')).toBe('')
  })
})

describe('subsidy rows (ADR-0156, FR-COST-04): three kinds, each with its own treatment', () => {
  it('lists only kinds that have an amount and says how each is treated', () => {
    const rows = subsidyRows({ operating_offset_amount: 200000, income_offset_amount: 300000, asset_investment_amount: 500000 })
    expect(rows.map((r) => r.label)).toEqual(['운영비 보전', '소득 보전(기타수익)', '자산성 투자 지원'])
    expect(rows[0].note).toContain('비용에서 차감')
    expect(rows[1].note).toContain('기타수익')
    expect(rows[2].note).toContain('손익에서 제외')
    expect(subsidyRows({ operating_offset_amount: 0, income_offset_amount: 0, asset_investment_amount: 0 })).toEqual([])
    expect(subsidyRows({ operating_offset_amount: 0, income_offset_amount: 0, asset_investment_amount: 5 }).map((r) => r.label)).toEqual(['자산성 투자 지원'])
  })
})

describe('dashboard rules', () => {
  it('season years offered: this year and the two before', () => {
    expect(yearOptions(2027)).toEqual([2027, 2026, 2025])
  })
  it('the current year is the Seoul year', () => {
    expect(kstYear(new Date('2026-12-31T16:00:00Z'))).toBe(2027)
    expect(kstYear(new Date('2027-05-10T01:00:00Z'))).toBe(2027)
  })
  it('widgets by the views the server granted (keys absent = not granted)', () => {
    expect(widgetsFor(['APPROVALS', 'COST', 'FINANCE', 'OPERATIONS'])).toEqual({ finance: true, cost: true, operations: true, approvals: true })
    expect(widgetsFor(['COST', 'OPERATIONS'])).toEqual({ finance: false, cost: true, operations: true, approvals: false })
    expect(widgetsFor(['COST', 'FINANCE'])).toEqual({ finance: true, cost: true, operations: false, approvals: false })
    expect(widgetsFor([])).toEqual({ finance: false, cost: false, operations: false, approvals: false })
  })
  it('approval items open their screen with the ids (sale -> SCR-SALE-02 with sales_log_id)', () => {
    expect(approvalTarget({ type: 'SALES_CONFIRM', target_id: 's1', crop_cycle_id: 'C1' })).toEqual({ prefix: 'SCR-SALE', query: { crop_cycle_id: 'C1', sales_log_id: 's1' }, screen: '판매 확정 화면' })
    expect(approvalTarget({ type: 'SETTLEMENT_CONFIRM', target_id: 's1', crop_cycle_id: 'C1' })?.prefix).toBe('SCR-SETTLE')
    expect(approvalTarget({ type: 'SETTLEMENT_CONFIRM', target_id: 's1', crop_cycle_id: 'C1' })?.query).toEqual({}) // /settlements reads no query (WO-324)
    // WO-327: the reopen card opens SCR-CLOSE-02 (/close/reopen) with the close_period_id (= target_id of the item)
    expect(approvalTarget({ type: 'CLOSE_PERIOD_REOPEN', target_id: 'p1', crop_cycle_id: 'C1' })).toMatchObject({ prefix: 'SCR-CLOSE-02', query: { close_period_id: 'p1' } })
    // WO-428: replaces `expect(approvalTarget({ type: 'QUALITY_APPROVE', ... })).toBeNull()` - SCR-QUAL-02 and SCR-STORE-03 exist now (WO-424, WO-425). Unknown types stay null.
    expect(approvalTarget({ type: 'QUALITY_APPROVE', target_id: 'q', crop_cycle_id: 'C1' })).toEqual({ prefix: 'SCR-QUAL-02', query: {}, screen: '품질 등급 변경 승인 화면' })
    expect(approvalTarget({ type: 'STORAGE_DISPOSAL', target_id: 't', crop_cycle_id: 'C1' })).toEqual({ prefix: 'SCR-STORE-03', query: {}, screen: '폐기 승인 화면' }) // ADR-0180 section 7
    expect(approvalTarget({ type: 'SOMETHING_ELSE', target_id: 'x', crop_cycle_id: 'C1' })).toBeNull()
  })
  it('bar width: share of the largest absolute value, at least 1 percent, never above 100', () => {
    expect(barWidth(50, 100)).toBe(50)
    expect(barWidth(-100, 100)).toBe(100)
    expect(barWidth(0, 100)).toBe(1)
    expect(barWidth(5, 0)).toBe(1)
  })
})
