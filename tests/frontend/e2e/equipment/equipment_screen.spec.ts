// @trace FR-EQUIP-01 FR-EQUIP-02 FR-EQUIP-05 FR-EQUIP-06 FR-EQUIP-07
// SCR-EQUIP-01 (장비 사용이력·비용 현황, PC). MOCK MODE: the equipment API, master codes, work logs, /auth/me and /nav-menu-items are
// faked at the network boundary (support/fakeEquipment.ts); login uses the in-repo mock auth adapter.
// Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted by WO-216). Several cases point to
// screens owned by other WOs (SCR-WORK-M-01 = WO-223, SCR-WORK-01 = WO-224, SCR-MASTER-01 = WO-103/W1); this file proves the
// SCR-EQUIP-01 half of them (RESULT-WO-228 section 4-5).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, openSidebar, sidebar } from '../menu/support/helpers'
import { C1, C2, L1, SEVEN_CODES, U1, U2, U3, err, installFakeEquipment, type FakeEquipment, type RoleCode } from './support/fakeEquipment'

const URL_EQ = '/equipment'
const region = (page: Page, name: string) => page.getByRole('region', { name })
const summary = (page: Page) => region(page, '장비비 현황')
const byEquipment = (page: Page) => region(page, '장비 종류별 사용')
const history = (page: Page) => region(page, '장비 사용 이력')
const detail = (page: Page) => region(page, '장비 사용 상세')
const correction = (page: Page) => page.getByRole('form', { name: '장비 사용 정정' })

async function enter(page: Page, role: RoleCode, opts: { permissions?: string[]; url?: string } = {}) {
  const fake = await installFakeEquipment(page, { role, permissions: opts.permissions })
  await login(page, opts.url ?? URL_EQ)
  return fake
}
async function pickCycle(page: Page, cycle: string = C1) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await page.getByRole('button', { name: '조회' }).click()
}
async function openLog(page: Page, label: string | RegExp) {
  await history(page).getByLabel('작업일지').selectOption({ label: typeof label === 'string' ? label : (await history(page).getByLabel('작업일지').locator('option').allTextContents()).find((t) => label.test(t))! })
}
const usageRow = (page: Page, name: string | RegExp, nth = 0) => history(page).getByRole('row', { name }).nth(nth)
const apiCalls = (fake: FakeEquipment) => fake.calls.filter((c) => /equipment|work-logs|code-/.test(c))

test.describe('SCR-EQUIP-01 장비 사용이력·비용 현황', () => {
  test('TC-FR-EQUIP-02-04-E2E: 화면 흐름 — SCR-EQUIP-01, SCR-COST-01 (Sidebar → 작형 조회 → 장비비 현황·계산 기준 → 행 열기 → 비용 화면 안내)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: '/forbidden' })
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '생산관리' }).click()
    await sidebar(page).getByRole('link', { name: '장비 관리' }).click()
    await expect(page).toHaveURL(/\/equipment$/)
    await expect(page.getByRole('heading', { level: 1, name: '장비 사용이력·비용 현황' })).toBeVisible()
    await expect(page.getByText('작형을 선택하고 조회해 주세요.')).toBeVisible()

    await pickCycle(page)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/equipment/cost-summary?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    // Cards: live rows only (U1, U2, U3 in C1 -> the cancelled U4 is out; U5 has no rate). Total = 30000 + 50000 + 80000.
    const s = summary(page)
    await expect(s.getByRole('term').filter({ hasText: '사용 건수' })).toBeVisible()
    await expect(s.getByText('160,000원')).toBeVisible()
    // Calculation basis is shown (FR-EQUIP-02): the three formulas and the rounding rule.
    for (const t of ['사용시간 × 단가', '작업면적(㎡) × ㎡당 단가', '단가 그대로', '소수 둘째 자리']) await expect(s.getByText(t, { exact: false }).first()).toBeVisible()
    // 보유/임차 and per-basis tables.
    const own = s.getByRole('table', { name: '보유·임차 구분' })
    await expect(own.getByRole('row', { name: /보유/ })).toContainText('30,000')
    await expect(own.getByRole('row', { name: /임차/ })).toContainText('130,000')
    const basis = s.getByRole('table', { name: '단가 기준별' })
    await expect(basis.getByRole('row', { name: /시간 기준/ })).toContainText('30,000')
    await expect(basis.getByRole('row', { name: /면적 기준/ })).toContainText('50,000')
    await expect(basis.getByRole('row', { name: /정액/ })).toContainText('80,000')

    // Row open = the usage detail (read only).
    await byEquipment(page).getByRole('button', { name: '콤바인', exact: true }).click()
    await expect(detail(page).getByRole('heading', { level: 2, name: '콤바인' })).toBeVisible()
    await expect(detail(page)).toContainText('50,000')

    // FR-EQUIP-03 area is a placeholder only; the cost screens are not built yet (disabled with the reason, not hidden).
    await expect(region(page, '보유 장비 비용')).toContainText('후속 단계')
    const add = page.getByRole('button', { name: '비용 추가' })
    await expect(add).toBeDisabled()
    await expect(add).toHaveAttribute('title', /SCR-COST-02/)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  // QA-D-063 (WO-229/WO-231): the former single case with a per-role loop is split into one case per role; the assertions are unchanged.
  test('TC-FR-EQUIP-02-05-E2E [ACCOUNT_MANAGER]: 화면 권한 — 조회는 EQUIPMENT_VIEW(FO·FM·AM), 비용 추가는 COST_CREATE', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page)
    await expect(summary(page).getByText('160,000원')).toBeVisible()
    await expect(page.getByRole('button', { name: '비용 추가' })).toHaveCount(0) // AM has no COST_CREATE: hidden
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-EQUIP-02-05-E2E [FARM_OWNER]: 화면 권한 — 비용 추가는 COST_CREATE 보유 역할에게 보인다', async ({ page }) => {
    await enter(page, 'FARM_OWNER')
    await pickCycle(page)
    await expect(page.getByRole('button', { name: '비용 추가' })).toBeVisible()
  })

  for (const role of ['FIELD_WORKER', 'SALES_MANAGER', 'CONSULTANT'] as RoleCode[]) {
    test(`TC-FR-EQUIP-02-05-E2E [${role}]: 화면 권한 — 메뉴 비노출·직접 URL 차단`, async ({ page, browser }) => {
      const p = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
      await enter(p, role, { url: '/forbidden' })
      await expandAllGroups(p)
      await expect(sidebar(p).getByText('장비 관리', { exact: true }), role).toHaveCount(0)
      await p.close()
      const q = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
      const direct = await enter(q, role, { url: URL_EQ }) // direct URL entry (a reload would drop the in-memory session)
      await expect(q).toHaveURL(/\/forbidden/)
      expect(apiCalls(direct).filter((c) => /equipment/.test(c)), `${role} must not reach the equipment API`).toEqual([])
      await q.close()
    })
  }

  test('TC-FR-EQUIP-01-04-E2E: 화면 흐름 — SCR-EQUIP-01 쪽: 작업일지별 장비 사용 이력(보유/임차·사용시간·면적·단가·장비비), 취소·단가 없음 표시', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickCycle(page)
    const h = history(page)
    await expect(h.getByLabel('작업일지')).toBeVisible()
    await openLog(page, /2027-05-09/)
    expect(fake.urls.some((u) => u.startsWith(`/api/v1/work-logs/${L1}/equipment`))).toBe(true)
    for (const c of ['장비', '구분', '사용시간', '작업면적(㎡)', '단가 기준', '단가', '장비비', '상태']) await expect(h.getByRole('columnheader', { name: c, exact: true })).toBeAttached()
    const tractor = usageRow(page, /트랙터.*보유.*시간 기준/)
    await expect(tractor).toContainText('3')
    await expect(tractor).toContainText('10,000')
    await expect(tractor).toContainText('30,000')
    const combine = usageRow(page, /콤바인/)
    await expect(combine).toContainText('임차')
    await expect(combine).toContainText('1,000')
    await expect(combine).toContainText('면적 기준')
    // A row without a rate shows "단가 없음" instead of a made-up 0; a zero-corrected row is marked as cancelled.
    await expect(usageRow(page, /단가 없음/)).toContainText('보유')
    await expect(usageRow(page, /취소/)).toBeVisible()
    // Empty log of another cycle -> empty-state text.
    await page.getByLabel('작형', { exact: true }).selectOption(C2)
    await page.getByRole('button', { name: '조회' }).click()
    await h.getByLabel('작업일지').selectOption({ index: 1 })
    await expect(h.getByText('사용 이력이 없습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-EQUIP-01-05-E2E: 화면 권한 — 사용 정정 버튼은 EQUIPMENT_CREATE(FO·FM)만, 조회 전용(AM)은 비노출, 금액 열은 재무 조회 권한이 있을 때만', async ({ page, browser }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page)
    await expect(history(page).getByLabel('작업일지')).toBeDisabled() // AM lacks WORK_LOG_VIEW: reason shown, not an error page
    await expect(history(page)).toContainText('작업일지 조회 권한이 없어')
    await expect(page.getByRole('button', { name: '정정' })).toHaveCount(0)

    for (const role of ['FARM_OWNER', 'FARM_MANAGER'] as RoleCode[]) {
      const p = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
      await enter(p, role)
      await pickCycle(p)
      await openLog(p, /2027-05-09/)
      await expect(usageRow(p, /콤바인/).getByRole('button', { name: '정정' })).toBeVisible()
      await p.close()
    }
    // A manager whose EQUIPMENT_CREATE was withdrawn sees the history but no correction button.
    const p2 = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
    await enter(p2, 'FARM_MANAGER', { permissions: ['EQUIPMENT_VIEW', 'WORK_LOG_VIEW', 'CROP_CYCLE_VIEW', 'CODE_MASTER_VIEW', 'COST_VIEW'] })
    await pickCycle(p2)
    await openLog(p2, /2027-05-09/)
    await expect(usageRow(p2, /콤바인/)).toBeVisible()
    await expect(p2.getByRole('button', { name: '정정' })).toHaveCount(0)
    await p2.close()
  })

  test('TC-FR-EQUIP-01-06-E2E: 모바일·불안정 네트워크 — 정정 입력은 오류 후에도 보존되고 복구 후 다시 보내면 한 번만 반영된다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickCycle(page)
    await openLog(page, /2027-05-09/)
    await usageRow(page, /콤바인/).getByRole('button', { name: '정정' }).click()
    const f = correction(page)
    await f.getByLabel('작업면적(㎡)').fill('1200')
    await f.getByLabel('정정 사유').fill('면적 오기입')
    fake.offline = true
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('네트워크 상태를 확인한 뒤 다시 시도해 주세요')).toBeVisible()
    // Nothing is lost: the form is still open with the typed values and the row is unchanged.
    await expect(f.getByLabel('작업면적(㎡)')).toHaveValue('1200')
    await expect(f.getByLabel('정정 사유')).toHaveValue('면적 오기입')
    expect(fake.usages.find((u) => u.equipment_usage_id === U2)!.usage_area_m2).toBe(1000)
    fake.offline = false
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(fake.usages.find((u) => u.equipment_usage_id === U2)!.usage_area_m2).toBe(1200)
    expect(fake.calls.filter((c) => c === `PATCH /equipment-usages/${U2}`).length).toBe(2) // 1 dropped + 1 applied: never applied twice
    await expect(usageRow(page, /콤바인/)).toContainText('60,000')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-EQUIP-05-04-E2E: 화면 흐름 — SCR-EQUIP-01 장비를 대분류(공통·벼 전용)와 상세코드(종류)로 나누어 보고 분류로 거른다', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await pickCycle(page)
    const by = byEquipment(page)
    // Class totals come from the parent hierarchy of the master codes (ADR-0076).
    const common = by.getByRole('table', { name: /공통 장비/ })
    const rice = by.getByRole('table', { name: /벼 전용 장비/ })
    await expect(common.getByRole('button', { name: '트랙터', exact: true })).toBeVisible()
    await expect(common.getByRole('button', { name: '드론', exact: true })).toBeVisible()
    await expect(rice.getByRole('button', { name: '콤바인', exact: true })).toBeVisible()
    await expect(by.getByRole('heading', { level: 3, name: /공통 장비/ })).toContainText('110,000')
    await expect(by.getByRole('heading', { level: 3, name: /벼 전용 장비/ })).toContainText('50,000')
    // The class filter narrows the table (client side over the summary): a class, then a single code.
    const sel = page.getByLabel('장비 분류', { exact: true })
    await sel.selectOption({ label: '벼 전용 장비 (전체)' })
    await page.getByRole('button', { name: '조회' }).click()
    await expect(by.getByRole('button', { name: '콤바인', exact: true })).toBeVisible()
    await expect(by.getByRole('button', { name: '트랙터', exact: true })).toHaveCount(0)
    await sel.selectOption({ label: '드론' })
    await page.getByRole('button', { name: '조회' }).click()
    await expect(by.getByRole('button', { name: '드론', exact: true })).toBeVisible()
    await expect(by.getByRole('button', { name: '콤바인', exact: true })).toHaveCount(0)
    await page.getByRole('button', { name: '초기화' }).click()
    await expect(sel).toHaveValue('')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-EQUIP-05-05-E2E: 화면 권한 — 장비 분류 보기는 조회 권한자(FO·FM·AM)만, 현장작업자는 접근 불가', async ({ page, browser }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    for (const role of ['FARM_OWNER', 'FARM_MANAGER', 'ACCOUNT_MANAGER'] as RoleCode[]) {
      const p = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
      await enter(p, role)
      await expect(p.getByLabel('장비 분류', { exact: true })).toBeVisible()
      await p.close()
    }
    const fake = await enter(page, 'FIELD_WORKER', { url: URL_EQ })
    await expect(page).toHaveURL(/\/forbidden/)
    await expect(page.getByLabel('장비 분류', { exact: true })).toHaveCount(0)
    expect(apiCalls(fake).filter((c) => /equipment|code-/.test(c))).toEqual([])
  })

  test('TC-FR-EQUIP-06-04-E2E: 화면 흐름 — SCR-EQUIP-01 쪽: 장비 상세코드 7종이 대분류 2개 아래 선택지로 나온다', async ({ page }) => {
    await enter(page, 'FARM_OWNER')
    const sel = page.getByLabel('장비 분류', { exact: true })
    await expect(sel).toBeVisible()
    await expect(sel.locator('optgroup')).toHaveCount(2)
    const groups = await sel.locator('optgroup').evaluateAll((els) => els.map((e) => ({ label: e.getAttribute('label'), options: Array.from(e.querySelectorAll('option')).map((o) => o.textContent?.trim() ?? '') })))
    expect(groups.map((g) => g.label)).toEqual(['공통 장비', '벼 전용 장비'])
    const names = groups.flatMap((g) => g.options.filter((o) => !o.includes('(전체)')))
    expect(names).toEqual(['트랙터', '드론', '경운기', '화물차', '이앙기', '콤바인', '건조기'])
    expect(names).toHaveLength(SEVEN_CODES.length)
  })

  test('TC-FR-EQUIP-06-05-E2E: 화면 권한 — 분류 선택지는 기준정보 조회 권한자에게만, 없으면 사용 이력은 그대로 보이고 분류는 "분류 확인 불가"로 묶인다', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER', { permissions: ['EQUIPMENT_VIEW', 'CROP_CYCLE_VIEW', 'COST_VIEW'] })
    await pickCycle(page)
    await expect(page.getByLabel('장비 분류', { exact: true })).toBeDisabled()
    await expect(byEquipment(page).getByRole('heading', { level: 3, name: /분류 확인 불가/ })).toBeVisible()
    await expect(byEquipment(page).getByRole('button', { name: '트랙터', exact: true })).toBeVisible()
  })

  test('TC-FR-EQUIP-07-06-E2E: 화면 흐름 — SCR-EQUIP-01 쪽: 사용 정정(사유 필수)·장비비 재계산·0 정정=취소·마감 월 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickCycle(page)
    await openLog(page, /2027-05-09/)

    // 1) Reason is required, nothing is sent.
    await usageRow(page, /트랙터.*시간 기준/).getByRole('button', { name: '정정' }).click()
    const f = correction(page)
    await f.getByLabel('사용시간(시간)').fill('4')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
    expect(fake.patches).toHaveLength(0)

    // 2) Correct 3h -> 4h: only changed fields + reason + lock stamp; cost recalculated by the server (4 x 10,000).
    await f.getByLabel('정정 사유').fill('사용시간 오기입')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /equipment-usages/${U1}`]).toEqual({ usage_hours: 4, reason: '사용시간 오기입', expected_updated_at: '2027-05-09T01:00:00+00:00' })
    await expect(usageRow(page, /트랙터.*시간 기준/)).toContainText('40,000')
    await expect(summary(page).getByText('170,000원')).toBeVisible() // summary refreshed

    // 3) A missing rate warning from the server is shown.
    await usageRow(page, /단가 없음/).getByRole('button', { name: '정정' }).click()
    await correction(page).getByLabel('사용시간(시간)').fill('3')
    await correction(page).getByLabel('정정 사유').fill('시간 정정')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('단가가 없어 장비비가 0으로 기록되었습니다.')).toBeVisible()

    // 4) 0 correction = cancel: the button says so, the effect is explained, the row is then final (disabled with the reason).
    await usageRow(page, /콤바인/).getByRole('button', { name: '정정' }).click()
    const c = correction(page)
    await c.getByLabel('사용시간(시간)').fill('0')
    await c.getByLabel('작업면적(㎡)').fill('0')
    await expect(c.getByText('사용시간과 면적을 모두 0으로 하면 이 사용이 취소로 처리되며 다시 정정할 수 없습니다')).toBeVisible()
    await c.getByLabel('정정 사유').fill('장비 잘못 선택')
    await c.getByRole('button', { name: '사용 취소(0 정정)' }).click()
    await expect(page.getByRole('status').filter({ hasText: '취소' })).toBeVisible()
    const cancelled = usageRow(page, /콤바인/)
    await expect(cancelled).toContainText('취소')
    const redo = cancelled.getByRole('button', { name: '정정' })
    await expect(redo).toBeDisabled()
    await expect(redo).toHaveAttribute('title', /다시 정정할 수 없습니다/)
    await expect(history(page)).toContainText('다시 정정할 수 없습니다')
    await expect(usageRow(page, /취소.*트랙터|트랙터.*취소/).getByRole('button', { name: '정정' })).toBeDisabled() // U4 (seeded zero row)

    // 5) Closed month (log 2027-04-20): the server's 409 CLOSED_PERIOD becomes the reopen guidance and locks that log's rows.
    await openLog(page, /2027-04-20/)
    await usageRow(page, /드론/).getByRole('button', { name: '정정' }).click()
    await correction(page).getByLabel('사용시간(시간)').fill('2')
    await correction(page).getByLabel('정정 사유').fill('마감 후 정정')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('재오픈을 요청한 뒤 다시 시도해 주세요')).toBeVisible()
    const locked = usageRow(page, /드론/).getByRole('button', { name: '정정' })
    await expect(locked).toBeDisabled()
    await expect(locked).toHaveAttribute('title', /마감/)
    expect(fake.usages.find((u) => u.equipment_usage_id === U3)!.usage_hours).toBe(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-EQUIP-07-07-E2E: 화면 권한 — 정정은 EQUIPMENT_CREATE 보유자만, 현장작업자 직접 URL 차단, 같은 권한이라도 서버 403은 안내 문구로 표시', async ({ page, browser }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page)
    await openLog(page, /2027-05-09/)
    await usageRow(page, /콤바인/).getByRole('button', { name: '정정' }).click()
    fake.failNext = err(403, 'PERMISSION_DENIED', '권한이 없습니다')
    await correction(page).getByLabel('정정 사유').fill('권한 확인')
    await correction(page).getByLabel('작업면적(㎡)').fill('900')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('이 작업을 할 권한이 없습니다.')).toBeVisible()
    await expect(correction(page).getByLabel('작업면적(㎡)')).toHaveValue('900')
    // The concurrent-update answer asks for a refresh and keeps the typed values.
    fake.failNext = err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('다른 곳에서 먼저 수정되었습니다')).toBeVisible()
    await expect(correction(page).getByLabel('작업면적(㎡)')).toHaveValue('900')
    const fw = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
    const fwFake = await enter(fw, 'FIELD_WORKER', { url: URL_EQ })
    await expect(fw).toHaveURL(/\/forbidden/)
    expect(apiCalls(fwFake).filter((c) => /equipment-usages|equipment\//.test(c))).toEqual([])
    await fw.close()
  })
})
