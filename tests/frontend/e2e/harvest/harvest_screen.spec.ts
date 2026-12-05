// @trace FR-HARV-01 FR-HARV-02 FR-HARV-03 FR-HARV-04 FR-HARV-05 FR-AUTH-04 FR-AUTH-25
// SCR-HARV-01 수확 현황 조회 (PC, route /harvest) and the role rules of SCR-HARV-M-01 (route /m/harvest/new). MOCK MODE: the harvest API, the crop-cycle
// list, /auth/me and /nav-menu-items are faked at the network boundary (support/fakeHarvest.ts, shaped like the real WO-303 backend); login uses the
// in-repo mock auth adapter. "Today" = 2027-10-20 (page.clock.setFixedTime). Both Playwright projects run every case (1280x800 and 390x844).
// Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted by WO-316). The mobile flows are in harvest_mobile.spec.ts.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, openSidebar, sidebar } from '../menu/support/helpers'
import { C1, C2, H1, H2, H3, H_SOLD, type RoleCode } from './support/fakeHarvest'
import { LIST, MONEY_KEY, NEW, enter, harvestCalls, harvestWrites, pickCycle, roleRegion } from './support/helpers'

const summary = (page: Page) => roleRegion(page, '수확 요약')
const records = (page: Page) => roleRegion(page, '수확 기록')
const detail = (page: Page) => roleRegion(page, '수확 기록 상세')
const correction = (page: Page) => page.getByRole('form', { name: '수확 정정' })
const cancelForm = (page: Page) => page.getByRole('form', { name: '수확 취소' })
const row = (page: Page, text: string | RegExp) => records(page).getByRole('row', { name: text })
const openRow = (page: Page, date: string) => records(page).getByRole('button', { name: date, exact: true }).click()

const ALLOWED: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER']
const DENIED: RoleCode[] = ['SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN']

test.describe('SCR-HARV-01 수확 현황 조회', () => {
  test('TC-FR-HARV-02-04-E2E: 화면 흐름 — SCR-HARV-01 (Sidebar → 작형 조회 → 날짜순 목록·수확 기간·합계 → 행 열기 → 상세 패널)', async ({ page }) => {
    const fake = await enter(page, '/forbidden', 'FARM_MANAGER')
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '생산관리' }).click()
    await sidebar(page).getByRole('link', { name: '수확 관리' }).click()
    await expect(page).toHaveURL(/\/harvest$/)
    await expect(page.getByRole('heading', { level: 1, name: '수확 현황 조회' })).toBeVisible()
    await expect(page.getByText('작형을 선택하고 조회해 주세요.')).toBeVisible()

    await pickCycle(page, C1)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/harvest-logs?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    // Several dates in one cycle; the period is MIN..MAX of the live rows and the totals are the server's.
    await expect(summary(page)).toContainText('2027-09-20 ~ 2027-10-18')
    await expect(summary(page)).toContainText('3건')
    await expect(summary(page)).toContainText('9,000') // 5000 + 3000 + 1000 (server totals)
    const dates = await records(page).getByRole('row').locator('td:first-child').allTextContents()
    expect(dates.map((d) => d.trim())).toEqual(['2027-10-18', '2027-10-15', '2027-09-20']) // newest first (screen default), the server answers oldest first
    for (const c of ['수확일', '원물수확량', '건조후수량', '가공후수량', '판매가능수량', '비상품수량', '수분율(%)'])
      await expect(records(page).getByRole('columnheader', { name: c, exact: true })).toBeAttached()

    // Row open = read-only detail panel with the stage chain.
    await openRow(page, '2027-10-15')
    await expect(detail(page).getByRole('heading', { level: 2, name: '2027-10-15 수확' })).toBeVisible()
    await expect(detail(page)).toContainText('5,000')
    await expect(detail(page)).toContainText('3,800')
    await expect(detail(page)).toContainText('21.5')

    // Primary header action goes to the mobile input screen with the cycle; the Extended actions are visible but disabled with the reason (ADR-0075).
    const add = page.getByRole('link', { name: '수확 기록 추가' })
    await expect(add).toHaveAttribute('href', new RegExp(`/m/harvest/new\\?crop_cycle_id=${C1}`))
    for (const name of ['품질검사 등록', '저장 입고']) {
      const b = detail(page).getByRole('button', { name })
      await expect(b).toBeDisabled()
      await expect(b).toHaveAttribute('title', /Extended/)
    }
    await expect(detail(page)).toContainText('MVP-Extended 기능')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-HARV-02-04-E2E (empty): 기록이 없으면 안내와 추가 링크, 취소된 기록은 목록·합계에서 빠진다', async ({ page }) => {
    const fake = await enter(page, LIST)
    fake.rows.forEach((r) => (r.cancelled_at = '2027-10-19T00:00:00+00:00')) // the server leaves cancelled rows out of GET
    await pickCycle(page, C1)
    await expect(page.getByText('수확 기록이 없습니다')).toBeVisible()
    await expect(page.getByRole('link', { name: '수확 기록 추가' }).first()).toBeVisible()
    await expect(summary(page)).toContainText('0건')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-HARV-05-09-E2E: 화면 흐름 — 정정(사유 필수) 후 목록·합계 갱신, 수확 취소(사유 필수) 후 회색 표시·합계 제외', async ({ page }) => {
    const fake = await enter(page, LIST)
    await pickCycle(page, C1)
    await openRow(page, '2027-10-15')
    await detail(page).getByRole('button', { name: '수정' }).click()
    const f = correction(page)
    await expect(f).toBeVisible()
    await expect(f.getByLabel('원물수확량', { exact: true })).toHaveValue('5000')
    await f.getByLabel('원물수확량', { exact: true }).fill('4800')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible() // reason is mandatory: nothing sent
    expect(harvestWrites(fake)).toEqual([])
    await f.getByLabel('정정 사유').fill('계근표 확인 결과 오기입')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(harvestWrites(fake)).toHaveLength(1)
    expect(harvestWrites(fake)[0].key).toBe(`PATCH /harvest-logs/${H1}`)
    expect(harvestWrites(fake)[0].body).toEqual({ raw_harvest_qty: 4800, reason: '계근표 확인 결과 오기입' }) // only the changed field + reason
    await expect(row(page, /2027-10-15/)).toContainText('4,800')
    await expect(summary(page)).toContainText('8,800') // 4800 + 3000 + 1000, re-read from the server

    // Cancel with a reason; the label is the business name, never "삭제".
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    await openRow(page, '2027-10-18')
    await detail(page).getByRole('button', { name: '수확 취소' }).click()
    const c = cancelForm(page)
    await c.getByRole('button', { name: '취소 확정' }).click()
    await expect(c.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
    expect(harvestWrites(fake)).toHaveLength(1)
    await c.getByLabel('취소 사유').fill('중복 입력')
    await c.getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '수확을 취소했습니다' })).toBeVisible()
    expect(harvestWrites(fake)[1]).toMatchObject({ key: `POST /harvest-logs/${H2}/cancel`, body: { reason: '중복 입력' } })
    // The cancelled row stays visible but grey and marked, and is out of the totals.
    await expect(row(page, /2027-10-18/)).toContainText('취소됨')
    await expect(row(page, /2027-10-18/)).toHaveClass(/is-cancelled/)
    await expect(summary(page)).toContainText('2건')
    await expect(summary(page)).toContainText('5,800') // 4800 + 1000
    // A cancelled record offers no further correction.
    await openRow(page, '2027-10-18')
    await expect(detail(page).getByRole('button', { name: '수정' })).toBeDisabled()
    await expect(detail(page).getByRole('button', { name: '수확 취소' })).toBeDisabled()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-HARV-05-09-E2E (closed): 마감 월 기록 정정·취소는 409 → 재오픈 요청 절차 안내(일반 오류가 아님)', async ({ page }) => {
    const fake = await enter(page, LIST)
    await pickCycle(page, C1)
    await openRow(page, '2027-09-20')
    await detail(page).getByRole('button', { name: '수정' }).click()
    await correction(page).getByLabel('원물수확량', { exact: true }).fill('900')
    await correction(page).getByLabel('정정 사유').fill('오기입')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
    await expect(banner).not.toContainText('저장하지 못했습니다')
    expect(fake.rows.find((r) => r.harvest_log_id === H3)!.raw_harvest_qty).toBe(1000) // unchanged
    // The cancel path says the same.
    await detail(page).getByRole('button', { name: '수확 취소' }).click()
    await cancelForm(page).getByLabel('취소 사유').fill('오기입')
    await cancelForm(page).getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '재오픈' }).last()).toBeVisible()
    expect(fake.rows.find((r) => r.harvest_log_id === H3)!.cancelled_at).toBeNull()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-HARV-05-09-E2E (sold): 판매된 수량 아래로 줄이거나 취소하면 409 안내, 기록은 그대로', async ({ page }) => {
    const fake = await enter(page, LIST)
    await pickCycle(page, C2)
    await openRow(page, '2027-10-16')
    await detail(page).getByRole('button', { name: '수정' }).click()
    const f = correction(page)
    await f.getByLabel('판매가능수량').fill('2500')
    await f.getByLabel('정정 사유').fill('재계근')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('판매된 수량', { exact: false })).toBeVisible() // next to the field (field_errors[marketable_qty])
    await expect(page.getByRole('alert').filter({ hasText: '판매' })).toBeVisible()
    expect(fake.rows.find((r) => r.harvest_log_id === H_SOLD)!.marketable_qty).toBe(3800)
    await detail(page).getByRole('button', { name: '수확 취소' }).click()
    await cancelForm(page).getByLabel('취소 사유').fill('오기입')
    await cancelForm(page).getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '판매' }).last()).toBeVisible()
    expect(fake.rows.find((r) => r.harvest_log_id === H_SOLD)!.cancelled_at).toBeNull()
    // Raising the quantity is still fine.
    await detail(page).getByRole('button', { name: '수정' }).click()
    const g = correction(page)
    await g.getByLabel('판매가능수량').fill('3700')
    await g.getByLabel('정정 사유').fill('재계근')
    await g.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
  })

  test('TC-FR-HARV-04-06-E2E: 화면에서 오류 안내 — 정정 폼에서 수확량 0 입력 후 저장하면 필드 옆 오류, 저장 안 됨(PC)', async ({ page }) => {
    const fake = await enter(page, LIST)
    await pickCycle(page, C1)
    await openRow(page, '2027-10-15')
    await detail(page).getByRole('button', { name: '수정' }).click()
    const f = correction(page)
    for (const bad of ['0', '-1', '-0.5']) {
      await f.getByLabel('원물수확량', { exact: true }).fill(bad)
      await f.getByLabel('정정 사유').fill('오기입')
      await f.getByRole('button', { name: '정정 저장' }).click()
      const input = f.getByLabel('원물수확량', { exact: true })
      await expect(input).toHaveAttribute('aria-invalid', 'true')
      const msgId = await input.getAttribute('aria-describedby')
      await expect(page.locator(`[id="${msgId}"]`)).toContainText('0보다 커야')
    }
    expect(harvestWrites(fake)).toEqual([])
    // A server 400 for the same field is shown at the same place.
    await f.getByLabel('원물수확량', { exact: true }).fill('4900')
    fake.failNext = { status: 400, body: { error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: [{ field: 'raw_harvest_qty', code: 'invalid_value', message: '원물수확량은 0보다 커야 합니다' }], correlation_id: 'x' } }
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByLabel('원물수확량', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

// ---- role rules (QA-D-063: one role per case) ------------------------------------------------------------------------------------------------------------

async function leafVisible(page: Page, name: string): Promise<boolean> {
  await expandAllGroups(page)
  return (await sidebar(page).getByText(name, { exact: true }).count()) > 0
}

for (const role of ALLOWED) {
  test(`TC-FR-HARV-02-05-E2E [${role}]: 화면 권한 — HARVEST_VIEW 보유 역할은 메뉴와 목록 조회, 금액·단가 필드·요청 없음`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    expect(await leafVisible(page, '수확 관리')).toBe(true)
    await sidebar(page).getByRole('link', { name: '수확 관리' }).click() // in-app navigation keeps the session
    await expect(page.getByRole('heading', { level: 1, name: '수확 현황 조회' })).toBeVisible()
    await pickCycle(page, C1)
    await expect(summary(page)).toContainText('3건')
    for (const t of ['단가', '금액', '손익', '입금']) await expect(page.locator('#main-content')).not.toContainText(t)
    for (const w of harvestWrites(fake)) expect(JSON.stringify(w.body)).not.toMatch(MONEY_KEY)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

for (const role of DENIED) {
  test(`TC-FR-HARV-02-05-E2E [${role}]: 화면 권한 — HARVEST_VIEW 없는 역할은 메뉴 비노출·직접 URL 차단·수확 API 호출 0`, async ({ page, browser }) => {
    const p = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
    await enter(p, '/forbidden', role)
    expect(await leafVisible(p, '수확 관리'), role).toBe(false)
    await p.close()
    const q = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
    const direct = await enter(q, LIST, role) // direct URL entry
    await expect(q).toHaveURL(/\/forbidden/)
    expect(harvestCalls(direct), `${role} must not reach the harvest API`).toEqual([])
    await q.close()
  })
}

for (const role of ALLOWED) {
  test(`TC-FR-HARV-05-10-E2E [${role}]: 화면 권한 — 수정·수확 취소·추가는 HARVEST_CREATE 보유 역할에게 보이고 삭제 버튼은 없다`, async ({ page }) => {
    await enter(page, LIST, role)
    await pickCycle(page, C1)
    await openRow(page, '2027-10-15')
    await expect(detail(page).getByRole('button', { name: '수정' })).toBeEnabled()
    await expect(detail(page).getByRole('button', { name: '수확 취소' })).toBeEnabled()
    await expect(page.getByRole('link', { name: '수확 기록 추가' })).toBeVisible()
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

test('TC-FR-HARV-05-10-E2E [조회 전용]: HARVEST_VIEW만 있으면 목록은 보이고 수정·취소·추가는 숨겨진다(요청도 없음)', async ({ page }) => {
  const fake = await enter(page, LIST, 'CONSULTANT', ['HARVEST_VIEW', 'CROP_CYCLE_VIEW'])
  await pickCycle(page, C1)
  await openRow(page, '2027-10-15')
  await expect(detail(page)).toContainText('5,000')
  await expect(detail(page).getByRole('button', { name: '수정' })).toHaveCount(0)
  await expect(detail(page).getByRole('button', { name: '수확 취소' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: '수확 기록 추가' })).toHaveCount(0)
  expect(harvestWrites(fake)).toEqual([])
})

for (const role of ALLOWED) {
  test(`TC-FR-HARV-01-05-E2E [${role}]: 화면 권한 — 모바일 수확 입력(SCR-HARV-M-01)은 HARVEST_CREATE 보유 역할만 열린다`, async ({ page }) => {
    await enter(page, NEW, role)
    await expect(page.getByRole('heading', { level: 1, name: '수확 기록 입력' })).toBeVisible()
    await expect(page.getByRole('button', { name: '저장' })).toBeVisible()
    for (const t of ['단가', '금액', '손익', '입금']) await expect(page.locator('#main-content')).not.toContainText(t)
  })
}
for (const role of DENIED) {
  test(`TC-FR-HARV-01-05-E2E [${role}]: 화면 권한 — HARVEST_CREATE 없는 역할은 직접 URL 차단·수확 API 호출 0`, async ({ page }) => {
    const fake = await enter(page, NEW, role)
    await expect(page).toHaveURL(/\/forbidden/)
    expect(harvestCalls(fake)).toEqual([])
  })
}

for (const role of ALLOWED) {
  test(`TC-FR-HARV-03-05-E2E [${role}]: 화면 권한 — 단계별 수량 입력은 허용 역할에게만, 금액 필드는 어느 역할에도 없다`, async ({ page }) => {
    await enter(page, NEW, role)
    await page.getByRole('button', { name: '단계별 수량' }).click()
    for (const l of ['건조후수량', '가공후수량', '판매가능수량', '비상품수량']) await expect(page.getByLabel(l, { exact: true })).toBeVisible()
    await expect(page.getByLabel(/단가|금액|가격/)).toHaveCount(0)
  })
}
for (const role of DENIED) {
  test(`TC-FR-HARV-03-05-E2E [${role}]: 화면 권한 — 단계별 수량 입력 화면은 비허용 역할에게 열리지 않는다`, async ({ page }) => {
    await enter(page, NEW, role)
    await expect(page).toHaveURL(/\/forbidden/)
    await expect(page.getByRole('button', { name: '단계별 수량' })).toHaveCount(0)
  })
}

for (const role of ALLOWED) {
  test(`TC-FR-HARV-04-03-E2E [${role}]: 화면 권한 — 수확량 0 이하 오류 안내는 허용 역할의 입력 화면에서 동작한다`, async ({ page }) => {
    const fake = await enter(page, NEW, role)
    await page.getByLabel('원물수확량', { exact: true }).fill('0')
    await page.getByLabel('수분율(%)', { exact: true }).fill('20')
    await page.getByRole('button', { name: '저장' }).click()
    await expect(page.getByLabel('원물수확량', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    expect(harvestWrites(fake)).toEqual([])
  })
}
for (const role of DENIED) {
  test(`TC-FR-HARV-04-03-E2E [${role}]: 화면 권한 — 비허용 역할은 입력 화면에 들어갈 수 없다`, async ({ page }) => {
    const fake = await enter(page, NEW, role)
    await expect(page).toHaveURL(/\/forbidden/)
    expect(harvestWrites(fake)).toEqual([])
  })
}

for (const role of DENIED) {
  test(`TC-FR-HARV-05-10-E2E [${role}]: 화면 권한 — 정정·취소 화면은 비허용 역할에게 메뉴 비노출·직접 URL 차단`, async ({ page }) => {
    const fake = await enter(page, LIST, role)
    await expect(page).toHaveURL(/\/forbidden/)
    expect(harvestCalls(fake)).toEqual([])
  })
}
