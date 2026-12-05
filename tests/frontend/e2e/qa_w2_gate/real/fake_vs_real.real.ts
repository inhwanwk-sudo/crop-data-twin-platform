// @trace FR-AUTH-04 FR-WORK-03
// WO-232 (qa): QA-D-061 - the mock server's FIELD_WORKER money answers (work_log_mobile/fake_alignment.spec.ts) must be the REAL backend's answers.
// The same three requests are sent to the real API; the asserted shapes are exactly the ones fake_alignment.spec.ts asserts on the fake.
import { test, expect } from '@playwright/test'
import { apiAs, payload } from '../support/realHelpers'

const item = (cycle: string, code: string) => ({
  client_temp_id: 'c0000000-0000-4000-8000-0000000000aa',
  crop_cycle_id: cycle,
  work_code_id: code,
  log_date: '2027-05-10',
  is_exception_work: true,
  complete_plan: false,
  materials: [{ client_temp_id: 'c0000000-0000-4000-8000-0000000000ab', material_type: 'SEED', material_name: '종자', quantity: 1, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 3000 }],
})

test.describe.configure({ mode: 'serial' })

test('real QAD061-sync: FIELD_WORKER 금액 입력은 HTTP 200 + 항목별 ERROR 403 PERMISSION_DENIED(money_not_allowed), 일지 미저장', async ({ request }) => {
  const { ids } = payload()
  const before = await apiAs(request, 'OWNER', 'GET', `/work-logs?farm_business_id=${ids.farm}`)
  const n = (Array.isArray(before.body) ? before.body : before.body.items).length
  const r = await apiAs(request, 'WORKER', 'POST', '/work-logs/sync', { items: [item(ids.cycle, ids.wc_sow)] })
  expect(r.status).toBe(200)
  expect(r.body.results[0]).toMatchObject({ status: 'ERROR', error: { status_code: 403, error_code: 'PERMISSION_DENIED' } })
  expect(r.body.results[0].error.field_errors).toEqual(expect.arrayContaining([expect.objectContaining({ code: 'money_not_allowed' })]))
  expect(r.body.summary).toMatchObject({ total: 1, synced: 0, error: 1 })
  const after = await apiAs(request, 'OWNER', 'GET', `/work-logs?farm_business_id=${ids.farm}`)
  expect((Array.isArray(after.body) ? after.body : after.body.items).length).toBe(n)
})

test('real QAD061-direct: FIELD_WORKER 가 사용 기록 API 를 금액과 함께 직접 부르면 403 PERMISSION_DENIED', async ({ request }) => {
  const { ids } = payload()
  const log = await apiAs(request, 'WORKER', 'POST', '/work-logs', { crop_cycle_id: ids.cycle, work_code_id: ids.wc_sow, log_date: '2027-05-14' })
  expect(log.status).toBe(201)
  const r = await apiAs(request, 'WORKER', 'POST', `/work-logs/${log.body.work_log_id}/materials`, { material_type: 'SEED', material_name: '종자', quantity: 1, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 3000 })
  expect(r.status).toBe(403)
  expect(r.body.error_code).toBe('PERMISSION_DENIED')
})

test('real QAD061-owner: FARM_OWNER 가 같은 본문을 보내면 SYNCED (대조군)', async ({ request }) => {
  const { ids } = payload()
  const r = await apiAs(request, 'OWNER', 'POST', '/work-logs/sync', { items: [item(ids.cycle, ids.wc_sow)] })
  expect(r.status).toBe(200)
  expect(r.body.results[0].status).toBe('SYNCED')
})
