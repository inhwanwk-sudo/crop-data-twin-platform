// @trace FR-HARV-01 FR-HARV-02 FR-HARV-03 FR-HARV-04 FR-HARV-05 FR-AUTH-04
// SCR-HARV-M-01 수확 기록 입력 (mobile, route /m/harvest/new, PD-35) and the OFFLINE/ACCEPT cases of the harvest screens. MOCK MODE (support/fakeHarvest.ts).
// Harvest is ONLINE-ONLY (ADR-0065, API 0.5.5): no outbox. Offline the Save button is disabled with a reason and the typed input is kept; after a dead
// network / lost answer the user retries and the record is never created twice. Both Playwright projects run every case (390x844 touch and 1280x800).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { openSidebar, sidebar } from '../menu/support/helpers'
import { C1, H1, err } from './support/fakeHarvest'
import { LIST, MONEY_KEY, NEW, TODAY, enter, fillRequired, formReady, harvestWrites, openStages, pickCycle, roleRegion } from './support/helpers'

const save = (page: Page) => page.getByRole('button', { name: '저장', exact: true })
const raw = (page: Page) => page.getByLabel('원물수확량', { exact: true })
const posts = <T extends { key: string }>(w: T[]) => w.filter((x) => x.key === 'POST /harvest-logs')

test.describe('SCR-HARV-M-01 수확 기록 입력', () => {
  test('TC-FR-HARV-01-04-E2E: 화면 흐름 — SCR-HARV-01 → 수확 기록 추가 → SCR-HARV-M-01 입력 → 저장 → 같은 작형 목록으로 복귀', async ({ page }) => {
    const fake = await enter(page, '/forbidden', 'FIELD_WORKER')
    await openSidebar(page) // narrow viewport: the Sidebar is a drawer
    await sidebar(page).getByRole('button', { name: '생산관리' }).click()
    await sidebar(page).getByRole('link', { name: '수확 관리' }).click()
    await pickCycle(page, C1)
    await page.getByRole('link', { name: '수확 기록 추가' }).click()
    await expect(page).toHaveURL(new RegExp(`/m/harvest/new\\?crop_cycle_id=${C1}`))
    await formReady(page)
    await expect(page.locator('#main-content').getByText('무안 영농조합 1농장')).toBeVisible() // 작형 맥락 헤더
    await expect(page.getByLabel('작형', { exact: true })).toHaveValue(C1)
    await expect(page.getByLabel('수확일')).toHaveValue(TODAY) // default = today
    await fillRequired(page, '4800', '20.5')
    await save(page).dblclick() // a double tap sends one request
    await expect(page).toHaveURL(new RegExp(`/harvest\\?crop_cycle_id=${C1}`))
    await expect(page.getByRole('status').filter({ hasText: '저장했습니다' })).toBeVisible()
    const w = harvestWrites(fake)
    expect(w).toHaveLength(1)
    expect(w[0].body).toEqual({ crop_cycle_id: C1, harvest_date: TODAY, raw_harvest_qty: 4800, moisture_percent: 20.5 })
    expect(JSON.stringify(w[0].body)).not.toMatch(MONEY_KEY)
    // Same cycle, one more date: it accumulates (FR-HARV-02) and the saved row is in the list.
    await expect(roleRegion(page, '수확 요약')).toContainText('4건')
    await expect(roleRegion(page, '수확 기록').getByRole('row', { name: new RegExp(TODAY) })).toContainText('4,800')
    // The last used cycle is pre-filled the next time the form is opened without a cycle.
    await page.getByRole('link', { name: '수확 기록 추가' }).click()
    await expect(page.getByLabel('작형', { exact: true })).toHaveValue(C1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-HARV-03-04-E2E: 화면 흐름 — 단계별 수량 펼치기(건조·가공·판매가능·비상품) → 같은 요청에 포함, 단계 불일치는 필드 옆 오류', async ({ page }) => {
    const fake = await enter(page, `${NEW}?crop_cycle_id=${C1}`, 'FARM_MANAGER')
    await formReady(page)
    const toggle = page.getByRole('button', { name: '단계별 수량' })
    await expect(toggle).toHaveAttribute('aria-expanded', 'false') // folded by default (optional section)
    await expect(page.getByLabel('건조후수량', { exact: true })).toBeHidden()
    await openStages(page)
    await expect(toggle).toHaveAttribute('aria-expanded', 'true')
    await fillRequired(page, '5000', '21.5')
    await page.getByLabel('건조후수량', { exact: true }).fill('4200')
    await page.getByLabel('가공후수량', { exact: true }).fill('4000')
    await page.getByLabel('판매가능수량', { exact: true }).fill('3900')
    await page.getByLabel('비상품수량', { exact: true }).fill('200')
    await save(page).click() // 3900 + 200 > 4000: refused on the screen, nothing sent
    for (const l of ['판매가능수량', '비상품수량']) await expect(page.getByLabel(l, { exact: true })).toHaveAttribute('aria-invalid', 'true')
    expect(harvestWrites(fake)).toEqual([])
    await page.getByLabel('판매가능수량', { exact: true }).fill('3800')
    await save(page).click()
    await expect(page).toHaveURL(/\/harvest\?/)
    expect(harvestWrites(fake)[0].body).toEqual({ crop_cycle_id: C1, harvest_date: TODAY, raw_harvest_qty: 5000, moisture_percent: 21.5, dried_qty: 4200, processed_qty: 4000, marketable_qty: 3800, non_marketable_qty: 200 })
    const saved = fake.rows.at(-1)!
    expect([saved.dried_qty, saved.processed_qty, saved.marketable_qty, saved.non_marketable_qty]).toEqual([4200, 4000, 3800, 200])
  })

  test('TC-FR-HARV-03-04-E2E (server): 서버 단계 오류(400 field_errors)는 해당 필드 옆에 표시된다', async ({ page }) => {
    const fake = await enter(page, `${NEW}?crop_cycle_id=${C1}`, 'FARM_OWNER')
    await formReady(page)
    await openStages(page)
    await fillRequired(page, '5000')
    await page.getByLabel('건조후수량', { exact: true }).fill('4200')
    fake.failNext = err(400, 'VALIDATION_FAILED', '단계별 수량이 맞지 않습니다', [{ field: 'dried_qty', code: 'invalid_value', message: '건조후수량이 서버 기준과 맞지 않습니다' }])
    await save(page).click()
    const input = page.getByLabel('건조후수량', { exact: true })
    await expect(input).toHaveAttribute('aria-invalid', 'true')
    await expect(page.locator(`[id="${await input.getAttribute('aria-describedby')}"]`)).toContainText('서버 기준')
    await expect(page).toHaveURL(/\/m\/harvest\/new/) // stays, input kept
    await expect(input).toHaveValue('4200')
  })

  test('TC-FR-HARV-04-02-E2E: 화면 흐름 — 원물수확량 0 이하는 입력 즉시 필드 아래 오류, 저장하면 요청 없이 막힘, 고치면 저장된다', async ({ page }) => {
    const fake = await enter(page, `${NEW}?crop_cycle_id=${C1}`, 'FIELD_WORKER')
    await formReady(page)
    for (const bad of ['0', '-1', '-0.5']) {
      await raw(page).fill(bad)
      await raw(page).blur()
      await expect(raw(page)).toHaveAttribute('aria-invalid', 'true') // immediate, before any save
      await expect(page.locator(`[id="${await raw(page).getAttribute('aria-describedby')}"]`)).toContainText('0보다 커야')
    }
    await page.getByLabel('수분율(%)', { exact: true }).fill('20')
    await save(page).click()
    expect(harvestWrites(fake)).toEqual([])
    await expect(page).toHaveURL(/\/m\/harvest\/new/)
    await raw(page).fill('0.5')
    await expect(raw(page)).not.toHaveAttribute('aria-invalid', 'true')
    await save(page).click()
    await expect(page).toHaveURL(/\/harvest\?/)
    expect(harvestWrites(fake)).toHaveLength(1)
    // Moisture outside 0..100 is refused the same way.
    await page.getByRole('link', { name: '수확 기록 추가' }).click()
    await formReady(page)
    await fillRequired(page, '100', '120')
    await save(page).click()
    await expect(page.getByLabel('수분율(%)', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    expect(harvestWrites(fake)).toHaveLength(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-HARV-04-06-E2E: 화면에서 오류 안내 — 수확량 0 저장 시 필드 옆 오류, 저장 안 됨 / 서버 400도 같은 자리(모바일 입력)', async ({ page }) => {
    const fake = await enter(page, `${NEW}?crop_cycle_id=${C1}`, 'FARM_OWNER')
    await formReady(page)
    await fillRequired(page, '0', '20')
    await save(page).click()
    await expect(raw(page)).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText('원물수확량은 0보다 커야 합니다')).toBeVisible()
    expect(harvestWrites(fake)).toEqual([])
    await raw(page).fill('10')
    fake.failNext = err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'raw_harvest_qty', code: 'invalid_value', message: '원물수확량은 0보다 커야 합니다' }])
    await save(page).click()
    await expect(raw(page)).toHaveAttribute('aria-invalid', 'true')
    await expect(page).toHaveURL(/\/m\/harvest\/new/)
    expect(fake.rows.some((r) => r.raw_harvest_qty === 10)).toBe(false)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-HARV-01-04-E2E (state): 종료된 작형은 선택지에 없고, 서버가 거절하면(409) 안내하며 입력을 유지한다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FARM_OWNER')
    await formReady(page)
    await expect(page.getByLabel('작형', { exact: true }).locator('option[value^="2026-A03"]')).toHaveCount(0) // SETTLED cycle is not offered
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillRequired(page, '700')
    fake.failNext = err(409, 'INVALID_STATE_TRANSITION', '종료된 작형에는 수확을 기록할 수 없습니다')
    await save(page).click()
    await expect(page.getByRole('alert')).toContainText('종료된 작형')
    await expect(raw(page)).toHaveValue('700')
  })

  test('TC-FR-HARV-01-04-E2E (closed): 마감 월 날짜로 저장하면 409 → 재오픈 요청 절차 안내, 입력 유지', async ({ page }) => {
    const fake = await enter(page, `${NEW}?crop_cycle_id=${C1}`, 'FARM_MANAGER')
    await formReady(page)
    await page.getByLabel('수확일').fill('2027-09-25')
    await fillRequired(page, '700')
    await save(page).click()
    await expect(page.getByRole('alert')).toContainText('재오픈')
    await expect(raw(page)).toHaveValue('700')
    expect(fake.rows.some((r) => r.harvest_date === '2027-09-25')).toBe(false)
  })
})

test.describe('수확 — 오프라인·불안정 네트워크 (온라인 전용, ADR-0065: 저장 막기 + 입력 유지 + 재시도)', () => {
  test('TC-FR-HARV-01-06-E2E: 오프라인에서 입력해도 값은 유지되고 저장은 사유와 함께 막히며, 복구 후 한 번만 전송된다', async ({ page }) => {
    const fake = await enter(page, `${NEW}?crop_cycle_id=${C1}`, 'FIELD_WORKER')
    await formReady(page)
    await page.context().setOffline(true)
    await fillRequired(page, '4800', '20.5')
    await expect(save(page)).toBeDisabled()
    await expect(page.getByRole('status').filter({ hasText: '연결이 없어' })).toContainText('입력한 내용은 그대로')
    await expect(save(page)).toHaveAttribute('aria-describedby', /.+/) // the reason is wired to the disabled button
    await expect(raw(page)).toHaveValue('4800')
    expect(harvestWrites(fake)).toEqual([])
    await page.context().setOffline(false)
    await expect(save(page)).toBeEnabled()
    await expect(raw(page)).toHaveValue('4800')
    await save(page).click()
    await expect(page).toHaveURL(/\/harvest\?/)
    expect(posts(harvestWrites(fake))).toHaveLength(1)
    expect(fake.rows.filter((r) => r.harvest_date === TODAY && r.raw_harvest_qty === 4800)).toHaveLength(1) // no duplicate
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-HARV-02-06-E2E: 조회 중 네트워크가 끊기면 마지막 목록을 그대로 두고 안내 + 다시 조회, 복구 후 갱신된다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await pickCycle(page, C1)
    await expect(roleRegion(page, '수확 요약')).toContainText('3건')
    fake.offline = true
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByRole('alert')).toContainText('연결')
    await expect(roleRegion(page, '수확 요약')).toContainText('3건') // the last answer stays on screen
    await expect(roleRegion(page, '수확 기록').getByRole('row', { name: /2027-10-15/ })).toBeVisible()
    fake.offline = false
    fake.rows.push({ ...fake.rows[0], harvest_log_id: 'h-new', harvest_date: '2027-10-19', raw_harvest_qty: 100 })
    await page.getByRole('button', { name: '다시 조회' }).click()
    await expect(roleRegion(page, '수확 요약')).toContainText('4건')
    await expect(page.getByRole('alert')).toHaveCount(0)
  })

  test('TC-FR-HARV-03-06-E2E: 저장 중 네트워크 오류 → 단계별 수량 포함 입력 유지, 다시 시도 → 한 번만 등록(응답이 유실돼도 중복 없음)', async ({ page }) => {
    const fake = await enter(page, `${NEW}?crop_cycle_id=${C1}`, 'FARM_MANAGER')
    await formReady(page)
    await openStages(page)
    await fillRequired(page, '5000', '21.5')
    await page.getByLabel('건조후수량', { exact: true }).fill('4200')
    await page.getByLabel('판매가능수량', { exact: true }).fill('3800')
    const before = fake.rows.length
    // (1) dead network: the request never reaches the server.
    fake.offline = true
    await save(page).click()
    await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
    await expect(page.getByLabel('건조후수량', { exact: true })).toHaveValue('4200')
    await expect(page.getByLabel('판매가능수량', { exact: true })).toHaveValue('3800')
    await expect(raw(page)).toHaveValue('5000')
    expect(fake.rows).toHaveLength(before)
    // (2) the server stored the record but its answer was lost: the retry finds it instead of creating a second one.
    fake.offline = false
    fake.loseNextPostResponse = true
    await page.getByRole('button', { name: '다시 시도' }).click()
    await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
    expect(fake.rows).toHaveLength(before + 1)
    await page.getByRole('button', { name: '다시 시도' }).click()
    await expect(page).toHaveURL(/\/harvest\?/)
    expect(fake.rows).toHaveLength(before + 1) // still exactly one
    expect(fake.rows.filter((r) => r.raw_harvest_qty === 5000 && r.harvest_date === TODAY)).toHaveLength(1)
    expect(posts(harvestWrites(fake))).toHaveLength(2) // the dead one + the stored one; the retry sent nothing new
  })

  test('TC-FR-HARV-04-04-E2E: 오프라인에서도 수확량 0 오류는 즉시 안내(네트워크 오류와 구분), 고친 값은 복구 후 저장된다', async ({ page }) => {
    const fake = await enter(page, `${NEW}?crop_cycle_id=${C1}`, 'FIELD_WORKER')
    await formReady(page)
    await page.context().setOffline(true)
    await fillRequired(page, '0', '20')
    await raw(page).blur()
    await expect(raw(page)).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText('원물수확량은 0보다 커야 합니다')).toBeVisible()
    await expect(page.getByRole('status').filter({ hasText: '연결이 없어' })).toBeVisible() // a separate message
    await raw(page).fill('4800')
    await expect(raw(page)).not.toHaveAttribute('aria-invalid', 'true')
    await expect(save(page)).toBeDisabled()
    await page.context().setOffline(false)
    await save(page).click()
    await expect(page).toHaveURL(/\/harvest\?/)
    expect(posts(harvestWrites(fake))).toHaveLength(1)
    expect(posts(harvestWrites(fake))[0].body.raw_harvest_qty).toBe(4800)
  })

  test('TC-FR-HARV-05-11-E2E: 정정 저장 중 네트워크 오류 → 입력·사유 유지, 다시 저장하면 같은 정정이 한 번 반영된다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await pickCycle(page, C1)
    await roleRegion(page, '수확 기록').getByRole('button', { name: '2027-10-15', exact: true }).click()
    await roleRegion(page, '수확 기록 상세').getByRole('button', { name: '수정' }).click()
    const f = page.getByRole('form', { name: '수확 정정' })
    await f.getByLabel('원물수확량', { exact: true }).fill('4800')
    await f.getByLabel('정정 사유').fill('재계근')
    fake.offline = true
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '저장하지 못했습니다' })).toBeVisible()
    await expect(f.getByLabel('원물수확량', { exact: true })).toHaveValue('4800')
    await expect(f.getByLabel('정정 사유')).toHaveValue('재계근')
    expect(fake.rows.find((r) => r.harvest_log_id === H1)!.raw_harvest_qty).toBe(5000)
    fake.offline = false
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(fake.rows.find((r) => r.harvest_log_id === H1)!.raw_harvest_qty).toBe(4800)
    const patches = harvestWrites(fake).filter((w) => w.key.startsWith('PATCH'))
    expect(patches).toHaveLength(2)
    expect(patches[1].body).toEqual(patches[0].body) // the same correction, resent unchanged
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})
