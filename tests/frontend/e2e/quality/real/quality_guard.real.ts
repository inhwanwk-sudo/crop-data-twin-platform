// @trace FR-QUAL-01 FR-QUAL-04 FR-AUTH-04
// WO-424 (second spec file, run apart: login throttling): the guards on the REAL backend. A field worker never reaches the quality screens (no QUALITY_* right: nothing requested), a consultant
// reads but cannot write or approve (UI hidden + the server's 403), a measured-value correction and a cancel with reason work, a cancel with a pending change request is refused with the server's
// 409 message, and a pending change in a closed month answers 409 CLOSED_PERIOD with the reopen guidance. Driver seeds (E2E_USERS_JSON): users OWNER, MANAGER, WORKER, CONSULT; ids {farm, cycle,
// harvest, test_date, test_free (a test row without any request), test_pending (a test row with a PENDING request by OWNER), closed_history (PENDING request by OWNER on a test in a closed month)}.
import { test, expect, type Page } from '@playwright/test'
import { apiAs, loginAs, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
test.describe.configure({ mode: 'serial' })

test('real: 현장작업자는 품질 화면에 들어갈 수 없고 품질 요청이 한 건도 없다', async ({ page }) => {
  const calls: string[] = []
  page.on('request', (r) => {
    if (/\/api\/v1\/(quality|crop-cycles\/[^/]+\/quality)/.test(r.url())) calls.push(r.url())
  })
  await loginAs(page, 'WORKER', '/quality')
  await expect(page).toHaveURL(/\/forbidden/)
  await page.goto('/quality/grade-changes').catch(() => undefined)
  expect(calls).toEqual([])
})

test('real: 조회 전용 컨설턴트는 목록을 읽고, 등록 폼·승인 버튼은 없고, 서버도 쓰기·승인을 403으로 막는다', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'CONSULT', '/quality')
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await expect(region(page, '품질검사 목록')).toBeVisible()
  await expect(region(page, '품질검사 등록')).toHaveCount(0)
  expect(seen.filter((x) => !x.includes('/auth/'))).toEqual([]) // reading sends no write (the login itself is not one)
  const write = await apiAs(request, 'CONSULT', 'POST', `/quality-tests?farm_business_id=${ids.farm}`, { harvest_log_id: ids.harvest, crop_cycle_id: ids.cycle, test_date: ids.test_date, moisture_percent: 10 })
  expect(write.status).toBe(403)
  const approve = await apiAs(request, 'CONSULT', 'POST', `/quality-grade-changes/${ids.closed_history}/approve?farm_business_id=${ids.farm}`, {}, { 'Idempotency-Key': globalThis.crypto.randomUUID() })
  expect(approve.status).toBe(403)
})

test('real: 측정값 정정(사유 필수)과 품질검사 취소(사유)가 서버에 반영되고, 대기 요청이 있는 검사의 취소는 서버 409 안내가 보인다', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/quality?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  await expect(region(page, '품질검사 목록')).toBeVisible()
  const free = region(page, '품질검사 목록').getByRole('row').filter({ hasText: ids.test_free })
  await free.getByRole('button', { name: ids.test_free, exact: true }).click()
  await region(page, '품질검사 상세').getByRole('button', { name: '측정값 정정', exact: true }).click()
  const fix = region(page, '측정값 정정')
  await fix.getByLabel('수분율(%)', { exact: true }).fill('13.1')
  await fix.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(fix.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
  await fix.getByLabel('정정 사유', { exact: true }).fill('재측정')
  await fix.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '측정값을 정정했습니다.' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual(['PATCH /quality-tests/:id 200'])
  const one = await apiAs(request, 'OWNER', 'GET', `/quality-tests/${ids.test_free_id}?farm_business_id=${ids.farm}`)
  expect(one.body.moisture_percent).toBe(13.1)

  // pending request: the screen blocks the cancel up front; the server says the same when asked directly
  const blocked = await apiAs(request, 'OWNER', 'POST', `/quality-tests/${ids.test_pending_id}/cancel?farm_business_id=${ids.farm}`, { reason: 'x' })
  expect(blocked.status).toBe(409)
  const pend = region(page, '품질검사 목록').getByRole('row').filter({ hasText: ids.test_pending })
  await pend.getByRole('button', { name: ids.test_pending, exact: true }).click()
  await expect(region(page, '품질검사 상세').getByRole('button', { name: '품질검사 취소', exact: true })).toBeDisabled()

  await free.getByRole('button', { name: ids.test_free, exact: true }).click()
  await region(page, '품질검사 상세').getByRole('button', { name: '품질검사 취소', exact: true }).click()
  const cancel = region(page, '품질검사 취소')
  await cancel.getByLabel('취소 사유', { exact: true }).fill('중복 등록')
  await cancel.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '품질검사를 취소했습니다.' })).toBeVisible()
  expect(seen.filter((s) => s.includes('/cancel'))).toEqual(['POST /quality-tests/:id/cancel 200'])
})

test('real: 마감 월의 등급 변경 요청 승인은 서버 409 CLOSED_PERIOD — 마감 안내와 재오픈 요청 링크, 요청은 대기로 남는다', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'MANAGER', '/quality/grade-changes')
  await expect(region(page, '승인 대기 목록')).toBeVisible()
  const row = region(page, '승인 대기 목록').getByRole('row').filter({ hasText: ids.closed_test_date })
  await row.getByRole('button', { name: ids.closed_test_date, exact: true }).click()
  await region(page, '등급 변경 상세').getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByText(/마감된 월의 기록이라 변경할 수 없습니다/)).toBeVisible()
  await expect(page.getByRole('link', { name: '재오픈 요청 작성' })).toBeVisible()
  const pending = await apiAs(request, 'MANAGER', 'GET', `/quality-grade-changes?status=PENDING&farm_business_id=${ids.farm}`)
  expect(pending.body.items.some((h: { history_id: string }) => h.history_id === ids.closed_history)).toBe(true)
})
