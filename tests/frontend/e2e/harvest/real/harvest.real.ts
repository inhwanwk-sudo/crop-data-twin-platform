// @trace FR-HARV-01 FR-HARV-02 FR-HARV-03 FR-HARV-04 FR-HARV-05 FR-AUTH-04
// WO-322: SCR-HARV-M-01 / SCR-HARV-01 against the REAL backend (WO-303) in a throwaway dev schema. Register (with stage quantities) -> list -> correct (reason
// required) -> cancel (reason required, grey row) -> server truth after each step; quantity 0 is refused on the screen without a request; a role without the
// permission is turned away. Supporting evidence, no TC-ID claimed (cases are proven in mock mode, harvest_screen.spec.ts / harvest_mobile.spec.ts).
// The driver (outside the repo) seeds users and one farm with one IN_PROGRESS cycle and passes them through E2E_USERS_JSON (no secret in any file).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

test.describe.configure({ mode: 'serial' })

test('real: 수확 등록(단계별 수량) → 목록 → 정정(사유 필수) → 수확 취소(사유 필수) (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/m/harvest/new?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  await expect(page.getByRole('heading', { level: 1, name: '수확 기록 입력' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true })).toHaveValue(ids.cycle)

  // quantity 0: refused beside the field, nothing is sent
  await page.getByLabel('원물수확량', { exact: true }).fill('0')
  await page.getByLabel('수분율(%)', { exact: true }).fill('21.5')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByText('원물수확량은 0보다 커야 합니다')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /harvest-logs'))).toEqual([])

  await page.getByLabel('원물수확량', { exact: true }).fill('5000')
  await page.getByRole('button', { name: '단계별 수량' }).click()
  await page.getByLabel('건조후수량', { exact: true }).fill('4200')
  await page.getByLabel('가공후수량', { exact: true }).fill('4000')
  await page.getByLabel('판매가능수량', { exact: true }).fill('3800')
  await page.getByLabel('비상품수량', { exact: true }).fill('200')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page).toHaveURL(/\/harvest\?/)
  await expect(page.getByRole('status').filter({ hasText: '저장했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /harvest-logs'))).toEqual(['POST /harvest-logs 201'])
  const rec = region(page, '수확 기록')
  await expect(rec.getByRole('row').filter({ hasText: '5,000' })).toHaveCount(1)
  await expect(region(page, '수확 요약')).toContainText('1건')

  const truth = await apiAs(request, 'OWNER', 'GET', `/harvest-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(truth.status).toBe(200)
  expect(truth.body.items).toHaveLength(1)
  expect(truth.body.items[0]).toMatchObject({ raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: 4000, marketable_qty: 3800, non_marketable_qty: 200, moisture_percent: 21.5 })
  expect(moneyKeys(truth.body)).toEqual([])
  const id = truth.body.items[0].harvest_log_id as string

  // correction needs a reason
  await rec.getByRole('button', { name: /^\d{4}-\d{2}-\d{2}$/ }).click()
  await region(page, '수확 기록 상세').getByRole('button', { name: '수정' }).click()
  const f = page.getByRole('form', { name: '수확 정정' })
  await f.getByLabel('원물수확량', { exact: true }).fill('4800')
  await f.getByRole('button', { name: '정정 저장' }).click()
  await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual([])
  await f.getByLabel('정정 사유').fill('계근표 재확인')
  await f.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual(['PATCH /harvest-logs/:id 200'])
  const after = await apiAs(request, 'OWNER', 'GET', `/harvest-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(after.body.items[0].raw_harvest_qty).toBe(4800)
  expect(after.body.totals.raw_harvest_qty).toBe(4800)

  // cancel needs a reason; the row stays grey and marked, the server leaves it out
  await region(page, '수확 기록 상세').getByRole('button', { name: '수확 취소' }).click()
  const c = page.getByRole('form', { name: '수확 취소' })
  await c.getByRole('button', { name: '취소 확정' }).click()
  await expect(c.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
  await c.getByLabel('취소 사유').fill('중복 등록')
  await c.getByRole('button', { name: '취소 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '수확을 취소했습니다' })).toBeVisible()
  await expect(rec.getByRole('row').filter({ hasText: '취소됨' })).toHaveCount(1)
  await expect(region(page, '수확 요약')).toContainText('0건')
  const gone = await apiAs(request, 'OWNER', 'GET', `/harvest-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(gone.body.items).toHaveLength(0)
  const again = await apiAs(request, 'OWNER', 'POST', `/harvest-logs/${id}/cancel`, { reason: '다시' })
  expect(again.status).toBe(409) // already cancelled
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 마감·상태 오류 안내와 권한 — 종료 상태가 아닌 작형에 0 이하 수량은 서버도 400, CONSULTANT 는 화면 차단', async ({ page, request }) => {
  const { ids } = payload()
  const bad = await apiAs(request, 'OWNER', 'POST', '/harvest-logs', { crop_cycle_id: ids.cycle, harvest_date: '2027-10-01', raw_harvest_qty: 0, moisture_percent: 20 })
  expect(bad.status).toBe(400)
  expect(JSON.stringify(bad.body.field_errors)).toContain('raw_harvest_qty')
  await loginAs(page, 'CONSULT', '/harvest')
  await expect(page).toHaveURL(/\/forbidden/)
  const denied = await apiAs(request, 'CONSULT', 'GET', `/harvest-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(denied.status).toBe(403)
})
