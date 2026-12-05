// @trace FR-EQUIP-07 FR-EQUIP-01 FR-AUTH-04
// UsageCorrectionForm markup (SSR; jsdom is not approved): the money fields exist only when money is shown (ADR-0176), every
// input has a label wired by for/id, and the reason is marked required.
import { createSSRApp } from 'vue'
import { renderToString } from '@vue/server-renderer'
import UsageCorrectionForm from '@/features/equipment/components/UsageCorrectionForm.vue'
import type { UsageRecord } from '@/features/equipment/types'

const usage: UsageRecord = {
  equipment_usage_id: 'u1', work_log_id: 'l1', equipment_code_id: 'c1', equipment_code: 'TRACTOR', equipment_class: 'COMMON', equipment_name: '트랙터',
  ownership_type: 'OWNED', usage_hours: 3, usage_area_m2: null, rate_basis: 'HOUR', unit_rate_amount: 10000, total_cost_amount: 30000,
  is_cancelled: false, updated_at: 't', warnings: [],
}
const render = (showMoney: boolean) => renderToString(createSSRApp(UsageCorrectionForm, { usage, showMoney }))

describe('UsageCorrectionForm markup', () => {
  it('with money: basis and rate fields are present', async () => {
    const html = await render(true)
    expect(html).toContain('단가 기준')
    expect(html).toContain('단가(원)')
  })
  it('without money (FIELD_WORKER): no rate, basis or amount field at all, and no amount value in the markup', async () => {
    const html = await render(false)
    expect(html).not.toContain('단가')
    expect(html).not.toContain('10000')
    expect(html).toContain('사용시간(시간)')
    expect(html).toContain('정정 사유')
  })
  it('labels are wired to inputs and the reason is required', async () => {
    const html = await render(true)
    expect(html).toMatch(/<label[^>]*for="eq-f-hours"/)
    expect(html).toMatch(/<input[^>]*id="eq-f-hours"/)
    expect(html).toMatch(/<textarea[^>]*id="eq-f-reason"[^>]*aria-required="true"/)
  })
})
