// @trace FR-AUTH-04 FR-WORK-03 FR-WORK-04
// QA-D-061 (WO-231): the mock server answers a FIELD_WORKER money input like the real backend (tests/qa/test_w2_gate.py
// test_field_worker_sending_money_is_refused): /work-logs/sync -> HTTP 200 with a per-item ERROR (status_code 403, PERMISSION_DENIED,
// field error code money_not_allowed) and no log stored; a direct call -> 403 PERMISSION_DENIED. FARM_OWNER sending the same is accepted.
import { test, expect, type Page } from '@playwright/test'
import { C1, WC1 } from './support/fakeWork'
import { NEW, enter } from './support/helpers'

async function post(page: Page, path: string, body: unknown): Promise<{ status: number; json: any }> {
  return page.evaluate(
    async ([p, b]) => {
      const r = await fetch('/api/v1' + p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) })
      return { status: r.status, json: await r.json() }
    },
    [path, body] as const,
  )
}
const item = (cycle: string, code: string) => ({
  client_temp_id: 'c0000000-0000-4000-8000-0000000000aa',
  crop_cycle_id: cycle,
  work_code_id: code,
  log_date: '2027-05-10',
  is_exception_work: true,
  complete_plan: false,
  materials: [{ client_temp_id: 'c0000000-0000-4000-8000-0000000000ab', material_type: 'SEED', material_name: '종자', quantity: 1, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 3000 }],
})

test.describe('QA-D-061 모의 서버 응답 형태 정렬', () => {
  test('QAD061-sync: FIELD_WORKER 금액 입력은 HTTP 200 + 항목별 ERROR 403 money_not_allowed 이고 일지는 저장되지 않는다', async ({ page }) => {
    const fake = await enter(page, NEW)
    const r = await post(page, '/work-logs/sync', { items: [item(C1, WC1)] })
    expect(r.status).toBe(200)
    expect(r.json.results[0]).toMatchObject({ status: 'ERROR', error: { status_code: 403, error_code: 'PERMISSION_DENIED' } })
    expect(r.json.results[0].error.field_errors).toEqual(expect.arrayContaining([expect.objectContaining({ code: 'money_not_allowed' })]))
    expect(r.json.summary).toMatchObject({ total: 1, synced: 0, error: 1 })
    expect(fake.logs).toHaveLength(0)
  })

  test('QAD061-direct: FIELD_WORKER 가 사용 기록 API 를 금액과 함께 직접 부르면 403 PERMISSION_DENIED', async ({ page }) => {
    const fake = await enter(page, NEW)
    fake.seedServerLog({ client_temp_id: 'x', content: { crop_cycle_id: C1, work_code_id: WC1, log_date: '2027-05-10' } })
    const id = fake.logs[0].work_log_id
    const r = await post(page, `/work-logs/${id}/materials`, { material_type: 'SEED', material_name: '종자', quantity: 1, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 3000 })
    expect(r.status).toBe(403)
    expect(r.json.error_code).toBe('PERMISSION_DENIED')
  })

  test('QAD061-owner: FARM_OWNER 가 같은 본문을 보내면 저장된다(대조군)', async ({ page }) => {
    const fake = await enter(page, NEW, { role: 'FARM_OWNER' })
    const r = await post(page, '/work-logs/sync', { items: [item(C1, WC1)] })
    expect(r.status).toBe(200)
    expect(r.json.results[0].status).toBe('SYNCED')
    expect(fake.logs).toHaveLength(1)
  })
})
