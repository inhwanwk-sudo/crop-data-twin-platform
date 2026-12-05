// @trace FR-LABOR-01 FR-LABOR-02 FR-LABOR-03 FR-LABOR-05 FR-LABOR-07 FR-AUTH-04
// Reusable labor components for the screens that own the labor input/summary (SCR-WORK-M-01 / SCR-WORK-01 / SCR-COST-01).
// Checked by server-side rendering (jsdom/happy-dom are not approved packages).
import { describe, expect, it } from 'vitest'
import { createSSRApp, h } from 'vue'
import { renderToString } from '@vue/server-renderer'
import LaborCostSummary from '@/features/labor/components/LaborCostSummary.vue'
import LaborUsageCorrectForm from '@/features/labor/components/LaborUsageCorrectForm.vue'
import LaborUsageList from '@/features/labor/components/LaborUsageList.vue'
import type { UsageRecord } from '@/features/labor/types'

const render = (c: object, props: Record<string, unknown>) => renderToString(createSSRApp({ render: () => h(c, props) }))
const usage = (over: Partial<UsageRecord> = {}): UsageRecord => ({
  labor_usage_id: 'u1', work_log_id: 'w1', worker_id: null, labor_type: 'FAMILY', pay_basis: 'DAY', paid_yn: false, work_hours: 8, work_days: 1,
  unit_rate_amount: 80000, cash_cost_amount: 0, management_cost_amount: 80000, is_cancelled: false, warnings: [], updated_at: 'x', ...over,
})

describe('LaborUsageList', () => {
  it('manager: both cost bases side by side; unpaid family labour is 0원 (무급) in cash', async () => {
    const html = await render(LaborUsageList, { items: [usage()], canSeeAmounts: true })
    expect(html).toContain('현금 기준')
    expect(html).toContain('경영원가 기준')
    expect(html).toContain('0원 (무급)')
    expect(html).toContain('80,000원')
    expect(html).toContain('가족')
    expect(html).toContain('일당')
  })
  it('FIELD_WORKER: no money column, no money value (FR-AUTH-04)', async () => {
    const html = await render(LaborUsageList, { items: [usage({ unit_rate_amount: undefined, cash_cost_amount: undefined, management_cost_amount: undefined })], canSeeAmounts: false })
    expect(html).not.toContain('현금 기준')
    expect(html).not.toContain('경영원가')
    expect(html).not.toContain('원')
    expect(html).toContain('작업시간')
  })
  it('a job shows 도급; a cancelled correction row is marked', async () => {
    const html = await render(LaborUsageList, { items: [usage({ labor_type: 'CONTRACTED', pay_basis: 'JOB', paid_yn: true, is_cancelled: true, work_days: 0, work_hours: 0 })], canSeeAmounts: true })
    expect(html).toContain('도급')
    expect(html).toContain('취소 정정')
  })
  it('a missing unit rate warning is shown with its message', async () => {
    const html = await render(LaborUsageList, { items: [usage({ warnings: [{ code: 'UNIT_RATE_MISSING', message: '적용할 단가가 없어 인건비가 0으로 기록되었습니다.' }] })], canSeeAmounts: true })
    expect(html).toContain('적용할 단가가 없어')
  })
})

describe('LaborCostSummary', () => {
  const summary = { crop_cycle_id: 'c', usage_count: 3, cash_cost_amount: 800000, management_cost_amount: 1040000, difference_amount: 240000, by_labor_type: [{ labor_type: 'SELF', usage_count: 1, work_days: 1, cash_cost_amount: 0, management_cost_amount: 100000 }] }
  it('shows cash, management and the difference (management minus cash)', async () => {
    const html = await render(LaborCostSummary, { summary, canView: true })
    expect(html).toContain('800,000원')
    expect(html).toContain('1,040,000원')
    expect(html).toContain('240,000원')
    expect(html).toContain('자가')
  })
  it('renders nothing for a role without the right to see money', async () => {
    const html = await render(LaborCostSummary, { summary, canView: false })
    expect(html).not.toContain('원')
    expect(html).not.toContain('현금')
  })
})

describe('LaborUsageCorrectForm', () => {
  it('manager: rate field, reason required, hours conversion example from the farm setting', async () => {
    const html = await render(LaborUsageCorrectForm, { usage: usage({ labor_type: 'HIRED', paid_yn: true }), canSeeAmounts: true, hoursPerDay: 6 })
    expect(html).toContain('정정 사유')
    expect(html).toContain('3시간 = 0.5일')
    expect(html).toContain('lbc-rate')
  })
  it('FIELD_WORKER: no rate field at all (ADR-0176)', async () => {
    const html = await render(LaborUsageCorrectForm, { usage: usage({ unit_rate_amount: undefined }), canSeeAmounts: false, hoursPerDay: 8 })
    expect(html).not.toContain('lbc-rate')
    expect(html).not.toContain('단가(')
  })
})
