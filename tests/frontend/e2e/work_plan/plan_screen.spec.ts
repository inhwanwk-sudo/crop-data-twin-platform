// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-03 FR-PLAN-04 FR-PLAN-05
// SCR-PLAN-01 (작업계획 목록/캘린더) and SCR-PLAN-02 (등록/수정/재할당). MOCK MODE: the work-plan API, /auth/me and
// /nav-menu-items are faked at the network boundary (support/fakePlan.ts); login uses the in-repo mock auth adapter.
// Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted). "Today" is fixed to
// 2027-05-10 (Asia/Seoul) with page.clock.setFixedTime so overdue/delay rules are stable.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, openSidebar, sidebar } from '../menu/support/helpers'
import { C1, C2, installFakePlan, P1, P2, P3, P4, P7, W1, W2, type RoleCode } from './support/fakePlan'

const LIST = '/work-plans'
const region = (page: Page, name: string) => page.getByRole('region', { name })
const detail = (page: Page) => region(page, '작업계획 상세')
const listRegion = (page: Page) => region(page, '작업계획 목록')

async function enter(page: Page, role: RoleCode, opts: { permissions?: string[]; url?: string } = {}) {
  const fake = await installFakePlan(page, { role, permissions: opts.permissions })
  await login(page, opts.url ?? LIST)
  return fake
}
async function pickCycle(page: Page, cycle: string) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await page.getByRole('button', { name: '조회' }).click()
}
async function selectPlan(page: Page, name: string) {
  await listRegion(page).getByRole('button', { name, exact: true }).click()
  await expect(detail(page).getByRole('heading', { level: 2, name })).toBeVisible()
}

test.describe('SCR-PLAN-01 작업계획 목록/캘린더', () => {
  test('TC-FR-PLAN-01-04-E2E: 화면 흐름 — SCR-PLAN-01, SCR-PLAN-02 (Sidebar → 목록·캘린더 → 계획 등록 진입 → 복귀)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: '/forbidden' })
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '영농계획' }).click()
    await expect(page).toHaveURL(/\/work-plans$/)
    await expect(page.getByRole('heading', { level: 1, name: '작업계획' })).toBeVisible()

    // List: farm is passed from the active farm, cancelled plans are hidden by default.
    for (const h of ['예정일', '작업', '작형', '담당자', '목표작업량', '상태']) await expect(page.getByRole('columnheader', { name: h, exact: true })).toBeAttached()
    await expect(listRegion(page).getByRole('button', { name: '파종', exact: true })).toBeVisible()
    await expect(listRegion(page).getByRole('button', { name: '병해충 예찰' })).toHaveCount(0)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/work-plans?') && u.includes('farm_business_id=farm-1'))).toBe(true)
    // Assignees are shown by name (from the cycle's assignments), not by id.
    await expect(listRegion(page).getByText('이작업').first()).toBeVisible()

    // Calendar: month grid of the period; chips open the same detail panel.
    await page.getByRole('button', { name: '캘린더' }).click()
    await expect(page.getByRole('button', { name: '캘린더' })).toHaveAttribute('aria-pressed', 'true')
    const cal = region(page, '작업계획 캘린더')
    await expect(cal.getByRole('heading', { name: '2027년 5월' })).toBeVisible()
    await expect(cal.getByRole('button', { name: /파종/ }).first()).toBeVisible()
    await cal.getByRole('button', { name: /시비/ }).click()
    await expect(detail(page).getByRole('heading', { level: 2, name: '시비' })).toBeVisible()
    await cal.getByRole('button', { name: '다음 달' }).click()
    await expect(cal.getByRole('heading', { name: '2027년 6월' })).toBeVisible()
    await cal.getByRole('button', { name: '오늘' }).click()
    await expect(cal.getByRole('heading', { name: '2027년 5월' })).toBeVisible()
    // The calendar asks for the visible grid range (G4: from/to).
    expect(fake.urls.some((u) => u.includes('from=2027-04-25') && u.includes('to=2027-06-05'))).toBe(true)
    await page.getByRole('button', { name: '목록' }).click()

    // Filters: status and assignee.
    await pickCycle(page, C1)
    await page.getByLabel('담당자', { exact: true }).selectOption(W2)
    await page.getByRole('button', { name: '조회' }).click()
    await expect(listRegion(page).getByRole('button', { name: '시비' })).toBeVisible()
    await expect(listRegion(page).getByRole('button', { name: '파종', exact: true })).toHaveCount(0)
    await page.getByRole('button', { name: '초기화' }).click()
    await page.getByLabel('상태', { exact: true }).selectOption('CANCELLED')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(listRegion(page).getByRole('button', { name: '병해충 예찰' })).toBeVisible()
    await page.getByRole('button', { name: '초기화' }).click()

    // Register entry (Primary Action of the list header) and return.
    await page.getByRole('link', { name: '계획 등록' }).click()
    await expect(page).toHaveURL(/\/work-plans\/new/)
    await expect(page.getByRole('heading', { level: 1, name: '작업계획 등록' })).toBeVisible()
    await page.getByRole('link', { name: '목록으로' }).click()
    await expect(page).toHaveURL(/\/work-plans(\?.*)?$/)
  })

  test('TC-FR-PLAN-01-04-E2E (a11y): SCR-PLAN-01 목록·캘린더·상세 axe 위반 0', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await selectPlan(page, '시비')
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.getByRole('button', { name: '캘린더' }).click()
    await expect(region(page, '작업계획 캘린더')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-04-04-E2E: 화면 흐름 — SCR-PLAN-01 KPI(완료율·지연율·적기 준수율)와 지연 계획 강조', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    // Without a cycle there is no KPI (the API needs crop_cycle_id): a hint instead of numbers.
    await expect(region(page, '계획 대비 실적').getByText('작형을 선택하면')).toBeVisible()
    await pickCycle(page, C1)
    const kpi = region(page, '계획 대비 실적')
    await expect(kpi.getByText('완료율')).toBeVisible()
    await expect(kpi.getByText('지연율')).toBeVisible()
    await expect(kpi.getByText('적기 준수율')).toBeVisible()
    // 5 live plans (cancelled excluded): 1 completed, 1 delayed, 1 on time -> 20.0% each.
    await expect(kpi.locator('[data-kpi="completion"]')).toHaveText('20.0%')
    await expect(kpi.locator('[data-kpi="delay"]')).toHaveText('20.0%')
    await expect(kpi.locator('[data-kpi="on_time"]')).toHaveText('20.0%')
    await expect(kpi.getByText('취소 제외 5건')).toBeVisible()
    await expect(kpi.getByText('완료 1건')).toBeVisible()
    expect(fake.urls.some((u) => u.startsWith('/api/v1/work-plans/kpi?crop_cycle_id='))).toBe(true)
    // Delayed plans are emphasised: badge text, not colour alone.
    const delayed = listRegion(page).getByRole('row', { name: /시비/ })
    await expect(delayed).toContainText('지연')
    await expect(delayed).toHaveClass(/is-delayed/)
    await expect(listRegion(page).getByRole('row', { name: /파종/ })).not.toHaveClass(/is-delayed/)
    // Another cycle without plans of its own shows its own numbers.
    await pickCycle(page, C2)
    await expect(kpi.locator('[data-kpi="completion"]')).toHaveText('0.0%')
  })

  test('TC-FR-PLAN-04-04-E2E (empty KPI): 계획이 없는 작형은 비율 대신 - 로 표시한다', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await page.route('**/api/v1/work-plans/kpi*', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ crop_cycle_id: C2, scope: 'ALL_PLANS', total_plans: 0, completed_count: 0, delayed_count: 0, on_time_count: 0, cancelled_excluded: 0, completion_rate_pct: null, delay_rate_pct: null, on_time_rate_pct: null }) }),
    )
    await pickCycle(page, C2)
    await expect(region(page, '계획 대비 실적').locator('[data-kpi="completion"]')).toHaveText('-')
  })

  test('TC-FR-PLAN-03-04-E2E: 화면 흐름 — SCR-PLAN-01 상세의 작업 완료 기록은 계획을 선택한 작업일지 입력(/m/work/new?plan_id=)으로 보낸다', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await selectPlan(page, '파종')
    const link = detail(page).getByRole('link', { name: '작업 완료 기록' })
    await expect(link).toHaveAttribute('href', `/m/work/new?plan_id=${P1}`)
    // Completed plan: the action stays visible, disabled, with the reason.
    await page.getByLabel('상태', { exact: true }).selectOption('COMPLETED')
    await page.getByRole('button', { name: '조회' }).click()
    await selectPlan(page, '밑거름')
    await expect(detail(page).getByRole('button', { name: '작업 완료 기록' })).toBeDisabled()
    await expect(detail(page).getByText('완료됨')).toBeVisible()
  })

  test('TC-FR-PLAN-01-05-E2E: 화면 권한 — 작업계획 관리 권한이 없는 역할은 메뉴 비노출·직접 URL 차단, 관리 역할은 계획 등록 노출', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    // FARM_OWNER and FARM_MANAGER: entry and the register action.
    for (const role of ['FARM_OWNER', 'FARM_MANAGER'] as RoleCode[]) {
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      await installFakePlan(page, { role })
      await login(page, LIST)
      await expect(page.getByRole('heading', { level: 1, name: '작업계획' })).toBeVisible()
      await expect(page.getByRole('link', { name: '계획 등록' })).toBeVisible()
    }
    // FIELD_WORKER (plans live on SCR-HOME-M-01), SALES_MANAGER, ACCOUNT_MANAGER, CONSULTANT: no menu entry, URL blocked.
    for (const role of ['FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT'] as RoleCode[]) {
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      await page.context().clearCookies()
      await installFakePlan(page, { role })
      await page.goto('/login')
      await login(page, '/forbidden')
      await openSidebar(page)
      await expandAllGroups(page)
      await expect(sidebar(page).getByRole('link', { name: '영농계획' })).toHaveCount(0)
      await login(page, LIST)
      await expect(page).toHaveURL(/\/forbidden/)
    }
  })
})

test.describe('SCR-PLAN-02 작업계획 등록/수정/재할당', () => {
  test('TC-FR-PLAN-01-07-E2E: 작업계획 등록 화면 — 작업코드·예정일·담당자 입력 후 저장하면 목록과 캘린더에 표시된다', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await page.getByRole('link', { name: '계획 등록' }).click()
    await expect(page).toHaveURL(/\/work-plans\/new\?crop_cycle_id=/)
    await expect(page.getByText('작형: ' + C1)).toBeVisible() // 작형 맥락 헤더 (preselected from the list)

    // Required fields: client-side messages under the fields, nothing is sent.
    await page.getByRole('button', { name: '계획 등록', exact: true }).click()
    for (const m of ['작업코드를 선택해 주세요.', '예정일을 입력해 주세요.', '목표작업량을 입력해 주세요.', '담당자를 선택해 주세요.']) await expect(page.getByText(m)).toBeVisible()
    expect(fake.calls.filter((c) => c === 'POST /work-plans')).toHaveLength(0)

    await page.getByLabel('작업코드').selectOption({ label: '방제' })
    await page.getByLabel('예정일').fill('2027-06-01')
    await page.getByLabel('목표작업량').fill('40')
    await page.getByLabel('단위').fill('kg')
    await page.getByLabel('예상비용').fill('15000')
    // Candidates are the assignments of the cycle (server-side rule decides on save).
    const assignee = page.getByLabel('담당자', { exact: true })
    await expect(assignee.locator('option')).toHaveText(['선택', '이작업 (worker01)', '박작업 (worker02)'])
    await assignee.selectOption(W1)
    await page.getByRole('button', { name: '계획 등록', exact: true }).click()

    await expect(page).toHaveURL(/\/work-plans(\?.*)?$/)
    await expect(page.getByRole('status').filter({ hasText: '계획을 등록했습니다' })).toBeVisible()
    expect(fake.bodies['POST /work-plans']).toEqual({ crop_cycle_id: C1, work_code_id: '40000000-0000-4000-8000-000000000003', planned_date: '2027-06-01', target_quantity: 40, target_unit: 'kg', expected_cost_amount: 15000, assignee_id: W1 })
    await expect(listRegion(page).getByRole('row', { name: /2027-06-01/ })).toContainText('방제')
    // Calendar of June shows it too.
    await page.getByRole('button', { name: '캘린더' }).click()
    await region(page, '작업계획 캘린더').getByRole('button', { name: '다음 달' }).click()
    await expect(region(page, '작업계획 캘린더').getByRole('button', { name: /방제/ })).toBeVisible()
  })

  test('TC-FR-PLAN-01-04-E2E (register errors): 서버 검증·후보 아님(422)·마감(409)은 필드 아래 또는 안내로 표시한다', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: `/work-plans/new?crop_cycle_id=${C1}` })
    await page.getByLabel('작업코드').selectOption({ label: '시비' })
    await page.getByLabel('예정일').fill('2027-06-02')
    await page.getByLabel('목표작업량').fill('10')
    await page.getByLabel('담당자', { exact: true }).selectOption(W1)
    // 422: the server says the assignee is not a candidate -> message under 담당자, the form keeps its values.
    fake.failNext = { status: 422, body: { error_code: 'UNPROCESSABLE', message: '담당자는 후보여야 합니다', field_errors: [{ field: 'assignee_id', code: 'not_a_candidate', message: '담당자 후보가 아닙니다' }], correlation_id: 'c1' } }
    await page.getByRole('button', { name: '계획 등록', exact: true }).click()
    await expect(page.getByText('담당자 후보가 아닙니다')).toBeVisible()
    await expect(page.getByLabel('목표작업량')).toHaveValue('10')
    // 409 CLOSED_PERIOD: guides to the reopen request instead of a generic failure.
    fake.failNext = { status: 409, body: { error_code: 'CLOSED_PERIOD', message: '마감된 기간입니다', field_errors: [], correlation_id: 'c2' } }
    await page.getByRole('button', { name: '계획 등록', exact: true }).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
  })

  test('TC-FR-PLAN-02-09-E2E: 화면 흐름 — 일정 변경(수정 모드: 예정일·목표량·사유만)·변경 이력·계획 취소', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await selectPlan(page, '시비') // DELAYED, 2027-05-03
    await expect(detail(page).getByText('2027-05-03')).toBeVisible()
    await detail(page).getByRole('link', { name: '일정 변경' }).click()
    await expect(page).toHaveURL(new RegExp(`/work-plans/${P2}/edit`))
    await expect(page.getByRole('heading', { level: 1, name: '작업계획 수정(일정 변경)' })).toBeVisible()

    // formMode=edit: only date, quantity and reason are editable; the rest is read-only text.
    await expect(page.getByLabel('예정일')).toBeEditable()
    await expect(page.getByLabel('목표작업량')).toBeEditable()
    await expect(page.getByLabel('변경 사유')).toBeEditable()
    for (const l of ['작형', '작업코드', '담당자', '예상비용', '단위']) await expect(page.getByLabel(l, { exact: true })).toHaveCount(0)
    await expect(region(page, '변경 이력')).toBeVisible()

    // The reason is required (no request without it).
    await page.getByLabel('예정일').fill('2027-05-14')
    await page.getByRole('button', { name: '일정 변경 저장' }).click()
    await expect(page.getByText('변경 사유를 입력해 주세요')).toBeVisible()
    expect(fake.calls.filter((c) => c.startsWith('PATCH'))).toHaveLength(0)
    await page.getByLabel('변경 사유').fill('우천으로 연기')
    await page.getByRole('button', { name: '일정 변경 저장' }).click()
    await expect(page).toHaveURL(/\/work-plans(\?.*)?$/)
    await expect(page.getByRole('status').filter({ hasText: '일정을 변경했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /work-plans/${P2}`]).toEqual({ planned_date: '2027-05-14', reason: '우천으로 연기' })
    // Moving a DELAYED plan to the future brings it back to 예정 (backend rule); the history shows the change.
    await selectPlan(page, '시비')
    await expect(detail(page).getByText('예정', { exact: true }).first()).toBeVisible()
    const hist = detail(page).getByRole('region', { name: '변경 이력' })
    await expect(hist).toContainText('예정일')
    await expect(hist).toContainText('우천으로 연기')

    // Cancel: reason required, 409 for an executed plan keeps the plan and explains.
    await selectPlan(page, '보식')
    await detail(page).getByRole('button', { name: '계획 취소' }).click()
    await detail(page).getByRole('button', { name: '계획 취소 확정' }).click()
    await expect(detail(page).getByText('사유를 입력해 주세요')).toBeVisible()
    await detail(page).getByLabel('취소 사유').fill('불필요')
    fake.failNext = { status: 409, body: { error_code: 'INVALID_STATE_TRANSITION', message: '실적이 있는 계획은 취소할 수 없습니다', field_errors: [], correlation_id: 'c3' } }
    await detail(page).getByRole('button', { name: '계획 취소 확정' }).click()
    await expect(detail(page).getByRole('alert')).toContainText('실적이 있는 계획은 취소할 수 없습니다')
    await detail(page).getByRole('button', { name: '계획 취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '계획을 취소했습니다' })).toBeVisible()
    expect(fake.bodies[`POST /work-plans/${P7}/cancel`]).toEqual({ reason: '불필요' })
    await expect(listRegion(page).getByRole('button', { name: '보식' })).toHaveCount(0)
  })

  test('TC-FR-PLAN-02-09-E2E (closed period): 마감 기간 일정 변경은 재오픈 요청 절차를 안내한다', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: `/work-plans/${P1}/edit?crop_cycle_id=${C1}` })
    await page.getByLabel('예정일').fill('2027-05-15')
    await page.getByLabel('변경 사유').fill('조정')
    fake.failNext = { status: 409, body: { error_code: 'CLOSED_PERIOD', message: '마감된 기간입니다', field_errors: [], correlation_id: 'c4' } }
    await page.getByRole('button', { name: '일정 변경 저장' }).click()
    await expect(page.getByRole('alert')).toContainText('재오픈')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-02-10-E2E: 화면 권한 — WORK_PLAN_UPDATE 가 없으면 일정 변경·계획 취소는 비노출, 완료된 계획은 비활성+사유', async ({ page }) => {
    const base = ['WORK_PLAN_VIEW', 'WORK_PLAN_CREATE', 'WORK_PLAN_REASSIGN', 'CROP_CYCLE_VIEW', 'CODE_MASTER_VIEW', 'FIELD_ASSIGN', 'WORK_LOG_CREATE']
    await enter(page, 'FARM_MANAGER', { permissions: base })
    await selectPlan(page, '파종')
    await expect(detail(page).getByRole('link', { name: '일정 변경' })).toHaveCount(0)
    await expect(detail(page).getByRole('button', { name: '계획 취소' })).toHaveCount(0)
    await expect(detail(page).getByRole('link', { name: '담당 바꾸기' })).toBeVisible()
    // Direct URL of the edit screen is blocked too.
    await login(page, `/work-plans/${P1}/edit`)
    await expect(page).toHaveURL(/\/forbidden/)

    // A role that may do everything: completed plans keep the buttons but disabled with the reason.
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await installFakePlan(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await page.getByLabel('상태', { exact: true }).selectOption('COMPLETED')
    await page.getByRole('button', { name: '조회' }).click()
    await selectPlan(page, '밑거름')
    for (const n of ['일정 변경', '담당 바꾸기', '계획 취소']) {
      await expect(detail(page).getByRole('button', { name: n })).toBeDisabled()
    }
    await expect(detail(page).getByText('완료된 계획은 수정할 수 없습니다')).toBeVisible()
  })

  test('TC-FR-PLAN-05-06-E2E: 화면 흐름 — 담당 바꾸기(재할당 모드: 새 담당자·사유만, 모달 없음) → 목록 담당자 갱신·이력', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickCycle(page, C1)
    await selectPlan(page, '파종') // assignee W1 이작업
    await expect(detail(page).getByText('이작업')).toBeVisible()
    await detail(page).getByRole('link', { name: '담당 바꾸기' }).click()
    await expect(page).toHaveURL(new RegExp(`/work-plans/${P1}/reassign`))
    await expect(page.getByRole('heading', { level: 1, name: '담당자 재할당' })).toBeVisible()
    await expect(page.getByRole('dialog')).toHaveCount(0) // no modal in this project (ADR-0142)

    // formMode=reassign: only the new assignee and the reason are inputs; everything else is read-only text.
    await expect(page.getByLabel('새 담당자')).toBeEditable()
    await expect(page.getByLabel('재할당 사유')).toBeEditable()
    for (const l of ['예정일', '목표작업량', '작업코드', '작형', '예상비용']) await expect(page.getByLabel(l, { exact: true })).toHaveCount(0)
    await expect(page.getByText('현재 담당자')).toBeVisible()
    await expect(page.getByText('이작업').first()).toBeVisible()
    // The previous assignee is not a valid choice.
    await expect(page.getByLabel('새 담당자').locator('option')).toHaveText(['선택', '박작업 (worker02)'])

    await page.getByRole('button', { name: '담당자 변경 확정' }).click()
    await expect(page.getByText('새 담당자를 선택해 주세요')).toBeVisible()
    await expect(page.getByText('재할당 사유를 입력해 주세요')).toBeVisible()
    await page.getByLabel('새 담당자').selectOption(W2)
    await page.getByLabel('재할당 사유').fill('이작업 휴가')
    await page.getByRole('button', { name: '담당자 변경 확정' }).click()
    await expect(page).toHaveURL(/\/work-plans(\?.*)?$/)
    await expect(page.getByRole('status').filter({ hasText: '담당자를 변경했습니다' })).toBeVisible()
    expect(fake.bodies[`POST /work-plans/${P1}/reassign`]).toEqual({ new_assignee_id: W2, reason: '이작업 휴가' })
    await expect(listRegion(page).getByRole('row', { name: /파종/ })).toContainText('박작업')
    await selectPlan(page, '파종')
    await expect(detail(page).getByRole('region', { name: '변경 이력' })).toContainText('이작업 휴가')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-05-06-E2E (rejections): 실행된 계획 409·후보 아님 422 는 서버 안내를 그대로 보여 주고 입력을 보존한다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: `/work-plans/${P7}/reassign?crop_cycle_id=${C1}` })
    await page.getByLabel('새 담당자').selectOption(W2)
    await page.getByLabel('재할당 사유').fill('교체')
    await page.getByRole('button', { name: '담당자 변경 확정' }).click()
    await expect(page.getByRole('alert')).toContainText('이미 실행된 계획')
    await expect(page.getByLabel('재할당 사유')).toHaveValue('교체')
    // 422 on another plan.
    await login(page, `/work-plans/${P3}/reassign?crop_cycle_id=${C1}`)
    await page.getByLabel('새 담당자').selectOption(W2)
    await page.getByLabel('재할당 사유').fill('교체')
    fake.failNext = { status: 422, body: { error_code: 'UNPROCESSABLE', message: '후보가 아닙니다', field_errors: [{ field: 'new_assignee_id', code: 'not_a_candidate', message: '담당자 후보가 아닙니다' }], correlation_id: 'c5' } }
    await page.getByRole('button', { name: '담당자 변경 확정' }).click()
    await expect(page.getByText('담당자 후보가 아닙니다')).toBeVisible()
  })

  test('TC-FR-PLAN-05-07-E2E: 화면 권한 — WORK_PLAN_REASSIGN 이 없으면 담당 바꾸기 비노출·재할당 URL 차단, FARM_OWNER·FARM_MANAGER 는 노출', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const noReassign = ['WORK_PLAN_VIEW', 'WORK_PLAN_CREATE', 'WORK_PLAN_UPDATE', 'CROP_CYCLE_VIEW', 'CODE_MASTER_VIEW', 'FIELD_ASSIGN', 'WORK_LOG_CREATE']
    await enter(page, 'FARM_MANAGER', { permissions: noReassign })
    await selectPlan(page, '파종')
    await expect(detail(page).getByRole('link', { name: '담당 바꾸기' })).toHaveCount(0)
    await expect(detail(page).getByRole('link', { name: '일정 변경' })).toBeVisible()
    await login(page, `/work-plans/${P1}/reassign`)
    await expect(page).toHaveURL(/\/forbidden/)
    for (const role of ['FARM_OWNER', 'FARM_MANAGER'] as RoleCode[]) {
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      await installFakePlan(page, { role })
      await login(page, LIST)
      await selectPlan(page, '파종')
      await expect(detail(page).getByRole('link', { name: '담당 바꾸기' })).toBeVisible()
    }
  })

  test('TC-FR-PLAN-02-09-E2E (history): 변경 이력은 변경 필드·전후 값·사유를 읽기 전용으로 보여 준다(SCR-PLAN-02 이력 패널)', async ({ page }) => {
    await enter(page, 'FARM_MANAGER', { url: `/work-plans/${P1}/edit?crop_cycle_id=${C1}` })
    const hist = region(page, '변경 이력')
    await expect(hist.getByRole('columnheader', { name: '변경 항목' })).toBeAttached()
    await expect(hist).toContainText('2027-05-08')
    await expect(hist).toContainText('2027-05-10')
    await expect(hist).toContainText('우천 연기')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-04-04-E2E (not-new): 완료된 계획의 수정 화면은 읽기 전용 안내', async ({ page }) => {
    await enter(page, 'FARM_MANAGER', { url: `/work-plans/${P4}/edit?crop_cycle_id=${C1}` })
    await expect(page.getByText('완료된 계획은 수정할 수 없습니다')).toBeVisible()
    await expect(page.getByRole('button', { name: '일정 변경 저장' })).toHaveCount(0)
  })
})

test.describe('요소 범위 확인', () => {
  test('FR-PLAN: 이 화면은 판매단가·입금액·손익을 요청하거나 표시하지 않는다', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await selectPlan(page, '파종')
    expect(fake.urls.filter((u) => /sales|settlement|profit|payment/.test(u))).toEqual([])
    expect(await page.locator('body').innerText()).not.toMatch(/판매\s*단가|입금액|순이익|수익률/)
  })
})
