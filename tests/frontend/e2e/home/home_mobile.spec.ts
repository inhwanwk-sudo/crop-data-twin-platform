// @trace FR-PLAN-03 FR-PLAN-04 FR-PLAN-06 FR-AUTH-04
// SCR-HOME-M-01 모바일 홈/오늘 할 일 (route /m/home, PD-35). MOCK MODE: the work-plan API, /auth/me and /nav-menu-items are
// faked at the network boundary (e2e/work_plan/support/fakePlan.ts). "Today" = 2027-05-10 (page.clock.setFixedTime).
// The specs run in both Playwright projects (390x844 touch and 1280x800); the screen is a single-column card layout.
// MOCK ONLY for the work-log link target: /m/work/new belongs to WO-223 (not built yet), so the specs check the link, not the page.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { login } from '../menu/support/helpers'
import { C1, installFakePlan, ME, P1, P2, P4, TODAY, type RoleCode } from '../work_plan/support/fakePlan'

const HOME = '/m/home'
/** WO-428: quick input label -> mobile screen (SCR-GROW-M-01, SCR-PEST-M-01, SCR-DISASTER-M-01, SCR-STORE-M-01) and the create permission that opens it. */
const QUICK_LINKS: Array<[string, string]> = [
  ['생육 기록', '/m/growth/new'],
  ['병해충 기록', '/m/pest/new'],
  ['재해 기록', '/m/disaster/new'],
  ['폐기 기록', '/m/storage/disposal/new'],
]
const region = (page: Page, name: string) => page.getByRole('region', { name })
const todayList = (page: Page) => region(page, '오늘 예정된 작업')
const overdueList = (page: Page) => region(page, '지연된 작업')

/** FIELD_WORKER specs: the user owns P1 (today), P2 (7 days overdue) and P4 (completed, dated today). */
async function enterAsWorker(page: Page, opts: { permissions?: string[]; role?: RoleCode } = {}) {
  const fake = await installFakePlan(page, { role: opts.role ?? 'FIELD_WORKER', meOwnsPlans: true, permissions: opts.permissions })
  fake.plans.find((p) => p.work_plan_id === P4)!.planned_date = TODAY
  await login(page, HOME)
  return fake
}

test.describe('SCR-HOME-M-01 모바일 홈/오늘 할 일', () => {
  test('TC-FR-PLAN-04-04-E2E: 화면 흐름 — SCR-HOME-M-01 오늘 할 일·지연 계획·KPI 요약, 카드의 작업 완료 기록은 계획을 선택한 입력으로 연결', async ({ page }) => {
    const fake = await enterAsWorker(page)
    await expect(page.getByRole('heading', { level: 1, name: '오늘 할 일' })).toBeVisible()
    await expect(page.locator('#main-content').getByText('무안 영농조합 1농장')).toBeVisible() // 맥락 헤더: 계정명만

    // Today's plans of the user (GET /work-plans?planned_date=&assignee_id=): the open one with the Primary Action, the done one checked.
    expect(fake.urls.some((u) => u.startsWith('/api/v1/work-plans?') && u.includes(`planned_date=${TODAY}`) && u.includes(`assignee_id=${ME}`))).toBe(true)
    const open = todayList(page).getByRole('article', { name: /파종/ })
    await expect(open).toBeVisible()
    const rec = open.getByRole('link', { name: '작업 완료 기록' })
    await expect(rec).toHaveAttribute('href', `/m/work/new?plan_id=${P1}`)
    const done = todayList(page).getByRole('article', { name: /밑거름/ })
    await expect(done).toContainText('완료')
    await expect(done.getByRole('button', { name: '작업 완료 기록' })).toBeDisabled()

    // Overdue plans (GET /work-plans/overdue) with the orange 지연 badge and the days.
    const late = overdueList(page).getByRole('article', { name: /시비/ })
    await expect(late).toContainText('지연')
    await expect(late).toContainText('7일')
    await expect(late.getByRole('link', { name: '작업 완료 기록' })).toHaveAttribute('href', `/m/work/new?plan_id=${P2}`)

    // KPI summary of the cycle (own plans only): 3 own live plans -> 1 completed / 1 delayed / 1 on time.
    const kpi = region(page, '내 계획 이행 현황')
    await expect(kpi.locator('[data-kpi="completion"]')).toHaveText('33.3%')
    await expect(kpi.locator('[data-kpi="delay"]')).toHaveText('33.3%')
    await expect(kpi.locator('[data-kpi="on_time"]')).toHaveText('33.3%')
    expect(fake.urls.some((u) => u.startsWith(`/api/v1/work-plans/kpi?crop_cycle_id=${C1}`))).toBe(true)

    // Card tap = detail (expands in place); the planned cost never appears.
    await open.getByRole('button', { name: /상세/ }).click()
    await expect(open).toContainText('100')
    await expect(open).toContainText(C1)
    // WO-428: the Extended quick inputs are links to their mobile screens when the user holds the create permission (FIELD_WORKER holds all four).
    const ext = region(page, 'MVP-Extended 기능')
    for (const [n, href] of QUICK_LINKS) await expect(ext.getByRole('link', { name: n })).toHaveAttribute('href', href)
    await expect(ext.getByRole('button')).toHaveCount(0)
    // The fixed bottom action opens the work-log entry without a plan.
    await expect(page.getByRole('link', { name: '계획 없이 작업 기록' })).toHaveAttribute('href', '/m/work/new')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-04-04-E2E (empty): 오늘 계획이 없으면 안내 문구', async ({ page }) => {
    const fake = await installFakePlan(page, { role: 'FIELD_WORKER', meOwnsPlans: false })
    await login(page, HOME)
    await expect(page.getByText('오늘 예정된 작업이 없습니다')).toBeVisible()
    expect(fake.urls.some((u) => u.includes('/work-plans/overdue'))).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-04-04-E2E (WO-428 quick input): 생육·병해충·재해·폐기 빠른 입력은 해당 생성 권한이 있을 때만 링크, 없으면 사유와 함께 비활성', async ({ page }) => {
    const base = ['WORK_PLAN_VIEW', 'CROP_CYCLE_VIEW']
    const cases: Array<[string[], string[]]> = [
      [[], []],
      [['PEST_DISEASE_CREATE'], ['병해충 기록']],
      [['GROWTH_CREATE', 'DISASTER_CREATE'], ['생육 기록', '재해 기록']],
      [['STORAGE_CREATE'], ['폐기 기록']],
      [['GROWTH_VIEW', 'PEST_DISEASE_VIEW', 'DISASTER_VIEW', 'STORAGE_VIEW'], []], // view alone never opens an input screen
    ]
    for (const [extra, enabled] of cases) {
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      await installFakePlan(page, { role: 'FIELD_WORKER', meOwnsPlans: true, permissions: [...base, ...extra] })
      await login(page, HOME)
      const ext = region(page, 'MVP-Extended 기능')
      await expect(ext).toBeVisible()
      for (const [n, href] of QUICK_LINKS) {
        if (enabled.includes(n)) {
          await expect(ext.getByRole('link', { name: n })).toHaveAttribute('href', href)
        } else {
          await expect(ext.getByRole('link', { name: n })).toHaveCount(0)
          const b = ext.getByRole('button', { name: n })
          await expect(b).toBeDisabled()
          await expect(b).toHaveAttribute('title', /권한/)
        }
      }
    }
  })

  test('TC-FR-PLAN-04-04-E2E (WO-428 quick input): 빠른 입력 링크를 누르면 각 모바일 입력 화면으로 이동', async ({ page }) => {
    await enterAsWorker(page)
    const ext = region(page, 'MVP-Extended 기능')
    for (const [n, href] of QUICK_LINKS) {
      await ext.getByRole('link', { name: n }).click()
      await expect(page).toHaveURL((u) => u.pathname === href)
      await page.goBack()
    }
  })

  test('TC-FR-PLAN-04-05-E2E: 화면 권한 — FIELD_WORKER 는 본인 계획만, 예상비용·판매단가·손익은 요청도 표시도 없음, 권한 없는 역할은 차단', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await enterAsWorker(page)
    await expect(todayList(page).getByRole('article', { name: /파종/ })).toBeVisible()
    expect(fake.urls.filter((u) => /sales|settlement|profit|payment/.test(u))).toEqual([])
    const text = await page.locator('body').innerText()
    expect(text).not.toMatch(/판매\s*단가|입금액|순이익|수익률|예상비용|50,?000/)

    // FARM_MANAGER may use the screen too (보조 역할); SALES_MANAGER/ACCOUNT_MANAGER/CONSULTANT hold no WORK_PLAN_VIEW: blocked.
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await installFakePlan(page, { role: 'FARM_MANAGER' })
    await login(page, HOME)
    await expect(page.getByRole('heading', { level: 1, name: '오늘 할 일' })).toBeVisible()
    for (const role of ['SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT'] as RoleCode[]) {
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      await installFakePlan(page, { role })
      await login(page, HOME)
      await expect(page).toHaveURL(/\/forbidden/)
    }
  })

  test('TC-FR-PLAN-03-05-E2E: 화면 권한 — WORK_LOG_CREATE 가 없으면 작업 기록 버튼은 비노출', async ({ page }) => {
    await enterAsWorker(page)
    await expect(page.getByRole('link', { name: '계획 없이 작업 기록' })).toBeVisible()
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    const viewOnly = ['WORK_PLAN_VIEW', 'CROP_CYCLE_VIEW']
    const fake = await installFakePlan(page, { role: 'FIELD_WORKER', meOwnsPlans: true, permissions: viewOnly })
    await login(page, HOME)
    await expect(todayList(page).getByRole('article', { name: /파종/ })).toBeVisible()
    await expect(page.getByRole('link', { name: '계획 없이 작업 기록' })).toHaveCount(0)
    await expect(page.getByRole('link', { name: '작업 완료 기록' })).toHaveCount(0)
    expect(fake.calls.length).toBeGreaterThan(0)
  })

  test('TC-FR-PLAN-03-04-E2E: 화면 흐름 — SCR-HOME-M-01 에서 계획 없는 작업 기록 진입(/m/work/new, 계획 연결 없음)', async ({ page }) => {
    await enterAsWorker(page)
    await page.getByRole('link', { name: '계획 없이 작업 기록' }).click()
    await expect(page).toHaveURL(/\/m\/work\/new$/) // WO-223 renders SCR-WORK-M-01 here; this WO only owns the entry
    await page.goBack()
    await todayList(page).getByRole('article', { name: /파종/ }).getByRole('link', { name: '작업 완료 기록' }).click()
    await expect(page).toHaveURL(new RegExp(`/m/work/new\\?plan_id=${P1}$`))
  })

  test('TC-FR-PLAN-03-06-E2E: 모바일 — 네트워크 단절에도 작업 기록 진입 버튼은 동작하고 받아 둔 계획이 유지되며, 복구 후 다시 불러와도 중복이 없다', async ({ page }) => {
    const fake = await enterAsWorker(page)
    await expect(todayList(page).getByRole('article', { name: /파종/ })).toBeVisible()
    fake.offline = true
    await page.getByRole('button', { name: '다시 불러오기' }).click()
    await expect(page.getByRole('status').filter({ hasText: '마지막으로 받은 계획' })).toBeVisible()
    await expect(todayList(page).getByRole('article', { name: /파종/ })).toBeVisible() // nothing lost
    await expect(page.getByRole('link', { name: '계획 없이 작업 기록' })).toBeVisible()
    await todayList(page).getByRole('article', { name: /파종/ }).getByRole('link', { name: '작업 완료 기록' }).click() // client-side route, no network needed
    await expect(page).toHaveURL(new RegExp(`/m/work/new\\?plan_id=${P1}$`))
    await page.goBack()
    fake.offline = false
    await page.getByRole('button', { name: '다시 불러오기' }).click()
    await expect(page.getByRole('status').filter({ hasText: '마지막으로 받은 계획' })).toHaveCount(0)
    await expect(todayList(page).getByRole('article', { name: /파종/ })).toHaveCount(1)
    await expect(overdueList(page).getByRole('article', { name: /시비/ })).toHaveCount(1)
  })

  test('TC-FR-PLAN-04-06-E2E: 모바일 — 계획·KPI 조회 중 네트워크 오류가 나도 화면의 계획이 유실되지 않고 재시도로 갱신된다', async ({ page }) => {
    const fake = await enterAsWorker(page)
    await expect(region(page, '내 계획 이행 현황').locator('[data-kpi="completion"]')).toHaveText('33.3%')
    fake.offline = true
    await page.getByRole('button', { name: '다시 불러오기' }).click()
    await expect(page.getByRole('status').filter({ hasText: '마지막으로 받은 계획' })).toBeVisible()
    await expect(region(page, '내 계획 이행 현황').locator('[data-kpi="completion"]')).toHaveText('33.3%')
    fake.offline = false
    await page.getByRole('button', { name: '다시 불러오기' }).click()
    await expect(page.getByRole('status').filter({ hasText: '마지막으로 받은 계획' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-04-04-E2E (touch targets): 모바일 터치 영역은 44px 이상, 본문 글자는 16px 이상', async ({ page }) => {
    await enterAsWorker(page)
    const open = todayList(page).getByRole('article', { name: /파종/ })
    for (const el of [open.getByRole('link', { name: '작업 완료 기록' }), page.getByRole('link', { name: '계획 없이 작업 기록' }), page.getByRole('button', { name: '다시 불러오기' })]) {
      const box = await el.boundingBox()
      expect(box!.height).toBeGreaterThanOrEqual(44)
    }
    const size = await open.evaluate((n) => parseFloat(getComputedStyle(n).fontSize))
    expect(size).toBeGreaterThanOrEqual(16)
  })
})
