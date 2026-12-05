// @trace FR-EQUIP-01 FR-EQUIP-02 FR-EQUIP-07 FR-AUTH-04
// WO-232 (qa): SCR-EQUIP-01 against the REAL backend (WO-207/209) in a throwaway dev schema - the carried-over WO-228 scenario: usage history of a work
// log, inline correction with a mandatory reason and the recalculated equipment cost, the summary, and the money rules by role (amounts only for
// COST_VIEW holders, FIELD_WORKER blocked and refused). Supporting evidence, no TC-ID claimed (cases are proven in mock mode, equipment_screen.spec.ts).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const summary = (page: Page) => region(page, '장비비 현황')
const history = (page: Page) => region(page, '장비 사용 이력')

test.describe.configure({ mode: 'serial' })

test('real: 작형 조회 -> 장비비 요약 -> 사용 정정(사유 필수) -> 장비비 재계산 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/equipment')
  await expect(page.getByRole('heading', { level: 1, name: '장비 사용이력·비용 현황' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await page.getByRole('button', { name: '조회' }).click()
  await expect(summary(page).getByText('90,000원').first()).toBeVisible() // 3 h x 30,000 of the seeded usage
  const sum = await apiAs(request, 'OWNER', 'GET', `/equipment/cost-summary?crop_cycle_id=${ids.cycle}`)
  expect(sum.status).toBe(200)
  expect(JSON.stringify(sum.body)).toContain('90000')

  // history of the seeded log
  const logSel = history(page).getByLabel('작업일지')
  await expect(logSel.locator('option')).not.toHaveCount(1)
  const label = (await logSel.locator('option').allTextContents()).find((t) => t.includes('2027-05-09'))
  expect(label, 'the seeded log is selectable').toBeTruthy()
  await logSel.selectOption({ label: label! })
  const tractor = history(page).getByRole('row', { name: /트랙터/ }).first()
  await expect(tractor).toContainText('90,000')
  await tractor.getByRole('button', { name: '정정' }).click()
  const f = page.getByRole('form', { name: '장비 사용 정정' })
  await f.getByLabel('사용시간(시간)').fill('4')
  await f.getByRole('button', { name: '정정 저장' }).click()
  await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible() // reason is mandatory, nothing sent
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual([])
  await f.getByLabel('정정 사유').fill('사용시간 오기입')
  await f.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH /equipment-usages/:id'))).toEqual(['PATCH /equipment-usages/:id 200'])
  await expect(history(page).getByRole('row', { name: /트랙터/ }).first()).toContainText('120,000') // 4 h x 30,000, recalculated by the server
  await expect(summary(page).getByText('120,000원').first()).toBeVisible() // the summary refreshed
  const after = await apiAs(request, 'OWNER', 'GET', `/equipment/cost-summary?crop_cycle_id=${ids.cycle}`)
  expect(JSON.stringify(after.body)).toContain('120000')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 금액은 COST_VIEW 보유자만 - FARM_MANAGER·ACCOUNT_MANAGER 는 요약을 보고, FIELD_WORKER 는 화면 차단·금액 요청 403', async ({ page, request }) => {
  const { ids } = payload()
  // ACCOUNT_MANAGER holds EQUIPMENT_VIEW + COST_VIEW (no WORK_LOG_VIEW): the summary is shown
  await loginAs(page, 'ACCOUNT', '/equipment')
  await expect(page.getByRole('heading', { level: 1, name: '장비 사용이력·비용 현황' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await page.getByRole('button', { name: '조회' }).click()
  await expect(summary(page).getByText('120,000원').first()).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])

  // FIELD_WORKER: no screen, no cost API, no price in a body
  const urls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/v1/equipment')) urls.push(u.pathname)
  })
  await page.context().clearCookies()
  await loginAs(page, 'WORKER', '/equipment')
  await expect(page).toHaveURL(/\/forbidden/)
  expect(urls).toEqual([])
  expect((await apiAs(request, 'WORKER', 'GET', `/equipment/cost-summary?crop_cycle_id=${ids.cycle}`)).status).toBe(403)
  const log = await apiAs(request, 'WORKER', 'POST', '/work-logs', { crop_cycle_id: ids.cycle, work_code_id: ids.wc_base, log_date: '2027-05-12' })
  expect(log.status).toBe(201)
  const body = { equipment_code_id: ids.tractor, ownership_type: 'OWNED', usage_hours: 2, rate_basis: 'HOUR' }
  expect((await apiAs(request, 'WORKER', 'POST', `/work-logs/${log.body.work_log_id}/equipment`, { ...body, unit_rate_amount: 99999 })).status).toBe(403)
  const ok = await apiAs(request, 'WORKER', 'POST', `/work-logs/${log.body.work_log_id}/equipment`, body)
  expect(ok.status).toBe(201)
  expect(moneyKeys(ok.body)).toEqual([])
})
