// @trace FR-LABOR-01 FR-LABOR-02 FR-LABOR-03 FR-LABOR-04 FR-LABOR-05 FR-LABOR-06 FR-LABOR-07 FR-AUTH-04
// SCR-LABOR-01 (인력 표준단가 관리, PC, DOM-07). MOCK MODE: the labor API, GET/PATCH /farm-businesses/{id}, /auth/me and /nav-menu-items are faked at
// the network boundary (support/fakeLabor.ts); login uses the in-repo mock auth adapter. Case ids are the FE cases of
// docs/traceability/test_cases.csv (current rows, PD-17 re-targeted). SCR-LABOR-01 is the screen of the standard rate (FR-LABOR-04/06) and of
// the hours-per-day / DAY-JOB guidance (FR-LABOR-07); the labor input (SCR-WORK-M-01), correction (SCR-WORK-01) and summary (SCR-COST-01) belong
// to other screens, so the cases of those screens are only PARTIALLY proven here (see RESULT-WO-226). "Today" is fixed to 2027-05-10 (Asia/Seoul).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, openSidebar, sidebar } from '../menu/support/helpers'
import { FARM, installFakeLabor, R_FAMILY, R_SELF_OLD, TODAY, type FakeLabor, type RoleCode } from './support/fakeLabor'

const LIST = '/labor'
const region = (page: Page, name: string) => page.getByRole('region', { name })
const listRegion = (page: Page) => region(page, '표준단가 목록')
const detail = (page: Page) => region(page, '표준단가 상세')
const addForm = (page: Page) => region(page, '단가 추가')
const hoursRegion = (page: Page) => region(page, '하루 환산 시간')
const guide = (page: Page) => region(page, '일당·도급 입력 안내')
const row = (page: Page, name: string) => listRegion(page).getByRole('row').filter({ has: page.getByRole('button', { name, exact: true }) })
const pick = (page: Page, name: string) => listRegion(page).getByRole('button', { name, exact: true }).click()

async function enter(page: Page, role: RoleCode, opts: { permissions?: string[]; url?: string; hours?: number | null; rates?: Parameters<typeof installFakeLabor>[1]['rates'] } = {}) {
  const fake = await installFakeLabor(page, { role, permissions: opts.permissions, hours: opts.hours, rates: opts.rates })
  await login(page, opts.url ?? LIST)
  return fake
}
/** Another role in the same page: fresh network fake, memory-only tokens dropped by a reload of /login. */
async function switchTo(page: Page, role: RoleCode, opts: { permissions?: string[]; url?: string } = {}) {
  await page.unrouteAll({ behavior: 'ignoreErrors' })
  await page.context().clearCookies()
  const fake = await installFakeLabor(page, { role, permissions: opts.permissions })
  await page.goto('/login')
  await login(page, opts.url ?? LIST)
  return fake
}
async function expectAllowed(page: Page, role: RoleCode, opts: { permissions?: string[] } = {}) {
  const fake = await switchTo(page, role, opts)
  await expect(page.getByRole('heading', { level: 1, name: '인력 표준단가 관리' })).toBeVisible()
  await expect(page.getByRole('button', { name: '단가 추가' }).first()).toBeVisible()
  return fake
}
/** No Sidebar entry, direct URL ends on /forbidden, and not a single labor / account request was made (nothing fetched for nothing). */
async function expectBlocked(page: Page, role: RoleCode, opts: { permissions?: string[] } = {}) {
  const fake = await switchTo(page, role, { ...opts, url: '/forbidden' })
  await openSidebar(page)
  await expandAllGroups(page)
  await expect(sidebar(page).getByRole('link', { name: '인력 관리' })).toHaveCount(0)
  await login(page, LIST)
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '인력 표준단가 관리' })).toHaveCount(0)
  expect(fake.urls.filter((u) => u.includes('/labor/') || u.includes('/farm-businesses/'))).toEqual([])
  return fake
}
const noRateWrites = (fake: FakeLabor) => fake.calls.filter((c) => /^(PATCH|PUT|DELETE) \/labor\//.test(c))

test.describe('SCR-LABOR-01 인력 표준단가 관리', () => {
  test('TC-FR-LABOR-04-05-E2E: 화면 흐름 — SCR-LABOR-01 (Sidebar → 목록·필터 → 상세, 기존 값 수정 UI 없음 → 단가 추가 진입)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: '/forbidden' })
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '생산관리' }).click()
    await sidebar(page).getByRole('link', { name: '인력 관리' }).click()
    await expect(page).toHaveURL(/\/labor$/)
    await expect(page.getByRole('heading', { level: 1, name: '인력 표준단가 관리' })).toBeVisible()

    // The account is the active farm; every version (also the ended ones) is listed with its period and state.
    for (const h of ['인력 유형', '표준일당', '적용시작일', '적용종료일', '상태']) await expect(page.getByRole('columnheader', { name: h, exact: true })).toBeAttached()
    expect(fake.urls.some((u) => u.startsWith('/api/v1/labor/standard-rates?') && u.includes(`farm_business_id=${FARM}`))).toBe(true)
    for (const n of ['자가 2027-01-01', '자가 2026-01-01', '가족 2027-01-01', '고용 2027-03-01', '고용 2027-09-01']) await expect(listRegion(page).getByRole('button', { name: n, exact: true })).toBeVisible()
    await expect(row(page, '자가 2027-01-01')).toContainText('적용 중')
    await expect(row(page, '자가 2027-01-01')).toContainText('100,000원')
    await expect(row(page, '자가 2026-01-01')).toContainText('2026-12-31')
    await expect(row(page, '고용 2027-03-01')).toContainText('종료 예정')
    await expect(row(page, '고용 2027-09-01')).toContainText('적용 예정')
    // An ended version is shown as ended, not as a current rate.
    await expect(row(page, '자가 2026-01-01').getByText('종료', { exact: true })).toBeVisible()

    // Filter by type (server side) and reset.
    await page.getByLabel('인력 유형', { exact: true }).selectOption('FAMILY')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(listRegion(page).getByRole('button', { name: '가족 2027-01-01', exact: true })).toBeVisible()
    await expect(listRegion(page).getByRole('button', { name: '자가 2027-01-01', exact: true })).toHaveCount(0)
    expect(fake.urls.some((u) => u.includes('labor_type=FAMILY'))).toBe(true)
    await page.getByRole('button', { name: '초기화' }).click()
    await expect(listRegion(page).getByRole('button', { name: '자가 2027-01-01', exact: true })).toBeVisible()

    // Detail panel: values are read-only (a rate is never edited, a new version is added instead, FR-LABOR-06).
    await pick(page, '자가 2027-01-01')
    await expect(detail(page).getByRole('heading', { level: 2, name: '자가 표준일당' })).toBeVisible()
    await expect(detail(page)).toContainText('100,000원')
    await expect(detail(page)).toContainText('2027-01-01')
    await expect(detail(page).getByRole('textbox')).toHaveCount(0)
    await expect(detail(page).getByRole('spinbutton')).toHaveCount(0)
    await expect(detail(page)).toContainText('기존 단가는 수정할 수 없습니다')

    // Primary action: 단가 추가 (3 rate types only, no 외주).
    await page.getByRole('button', { name: '단가 추가' }).first().click()
    await expect(addForm(page)).toBeVisible()
    await expect(addForm(page).getByRole('radio')).toHaveCount(3)
    for (const n of ['자가', '가족', '고용']) await expect(addForm(page).getByRole('radio', { name: n })).toBeVisible()
    await expect(addForm(page).getByRole('radio', { name: /외주|도급/ })).toHaveCount(0)
    await addForm(page).getByRole('button', { name: '돌아가기' }).click()
    await expect(addForm(page)).toHaveCount(0)
    expect(noRateWrites(fake)).toEqual([])
  })

  test('TC-FR-LABOR-04-05-E2E (empty): 표준 일당이 없으면 안내와 단가 추가를 보여 준다', async ({ page }) => {
    await enter(page, 'FARM_MANAGER', { rates: [] })
    await expect(listRegion(page)).toContainText('표준 일당이 없습니다')
    await expect(listRegion(page).getByRole('button', { name: '단가 추가' })).toBeVisible()
  })

  test('TC-FR-LABOR-04-05-E2E (a11y): SCR-LABOR-01 목록·상세·단가 추가·종료 입력 axe 위반 0', async ({ page }) => {
    await enter(page, 'FARM_OWNER')
    await expect(listRegion(page).getByRole('button', { name: '자가 2027-01-01', exact: true })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
    await pick(page, '가족 2027-01-01')
    await detail(page).getByRole('button', { name: '적용 종료' }).click()
    await page.getByRole('button', { name: '단가 추가' }).first().click()
    await expect(addForm(page)).toBeVisible()
    await expect(detail(page).getByLabel('종료 사유')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-LABOR-06-09-E2E: 새 적용시작일 단가 등록 — 직전 단가는 자동 종료·값은 보존, 같은 시작일은 거절, 종료는 사유 필수', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await page.getByRole('button', { name: '단가 추가' }).first().click()
    await addForm(page).getByRole('radio', { name: '자가' }).check()
    await addForm(page).getByLabel('표준일당(원)').fill('110000')
    await addForm(page).getByLabel('적용시작일').fill('2027-07-01')
    // Announced before saving: the previous open version ends the day before (ADR-0054 pattern C).
    await expect(addForm(page)).toContainText('2027-06-30')
    await expect(addForm(page)).toContainText('100,000원')
    await addForm(page).getByRole('button', { name: '등록' }).click()
    await expect(page.getByRole('status').filter({ hasText: '표준일당을 등록했습니다' })).toBeVisible()
    expect(fake.bodies['POST /labor/standard-rates']).toEqual({ farm_business_id: FARM, labor_type: 'SELF', standard_daily_rate: 110000, effective_start_date: '2027-07-01' })
    await expect(listRegion(page).getByRole('button', { name: '자가 2027-07-01', exact: true })).toBeVisible()
    // The previous version kept its rate, only its end date was set by the server.
    await expect(row(page, '자가 2027-01-01')).toContainText('100,000원')
    await expect(row(page, '자가 2027-01-01')).toContainText('2027-06-30')
    await expect(row(page, '자가 2027-07-01')).toContainText('110,000원')
    await expect(row(page, '자가 2027-07-01')).toContainText('적용 예정')

    // The same start date of the same type is refused (field error; no request).
    const posts = fake.calls.filter((c) => c === 'POST /labor/standard-rates').length
    await page.getByRole('button', { name: '단가 추가' }).first().click()
    await addForm(page).getByRole('radio', { name: '가족' }).check()
    await addForm(page).getByLabel('표준일당(원)').fill('85000')
    await addForm(page).getByLabel('적용시작일').fill('2027-01-01')
    await addForm(page).getByRole('button', { name: '등록' }).click()
    await expect(addForm(page).getByText(/이미 .*적용시작일|이미 있는 적용시작일/)).toBeVisible()
    expect(fake.calls.filter((c) => c === 'POST /labor/standard-rates').length).toBe(posts)
    await addForm(page).getByRole('button', { name: '돌아가기' }).click()

    // End: reason is mandatory (no request without it), then the row is ended with today as the end date.
    await pick(page, '가족 2027-01-01')
    await expect(row(page, '가족 2027-01-01')).toContainText('적용 중')
    await detail(page).getByRole('button', { name: '적용 종료' }).click()
    await detail(page).getByRole('button', { name: '적용 종료 확정' }).click()
    await expect(detail(page).getByText('사유를 입력해 주세요.')).toBeVisible()
    expect(fake.calls.some((c) => c.endsWith('/end'))).toBe(false)
    await detail(page).getByLabel('종료 사유').fill('단가 개정 예정')
    await detail(page).getByRole('button', { name: '적용 종료 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '적용을 종료했습니다' })).toBeVisible()
    expect(fake.bodies[`POST /labor/standard-rates/${R_FAMILY}/end`]).toEqual({ reason: '단가 개정 예정' })
    await expect(row(page, '가족 2027-01-01')).toContainText(TODAY)
    await expect(row(page, '가족 2027-01-01').getByText('종료', { exact: true })).toBeVisible()

    // An ended version stays visible, with its values, and cannot be ended again: disabled with the reason.
    await pick(page, '자가 2026-01-01')
    await expect(detail(page)).toContainText('90,000원')
    await expect(detail(page).getByRole('button', { name: '적용 종료' })).toBeDisabled()
    await expect(detail(page)).toContainText('과거 기록')
    await expect(detail(page).getByRole('button', { name: '적용 종료' })).toHaveAttribute('title', /과거 기록/)
    expect(fake.rates.find((r) => r.labor_rate_id === R_SELF_OLD)?.standard_daily_rate).toBe(90000)
    expect(noRateWrites(fake)).toEqual([])
  })

  test('TC-FR-LABOR-06-09-E2E (server answers): 서버 오류는 입력을 유지한 채 안내하고, 서버의 409(같은 시작일)는 적용시작일 칸 아래에 표시한다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await page.getByRole('button', { name: '단가 추가' }).first().click()
    await addForm(page).getByRole('radio', { name: '고용' }).check()
    await addForm(page).getByLabel('표준일당(원)').fill('140000')
    await addForm(page).getByLabel('적용시작일').fill('2027-12-01')
    fake.failNext = { status: 409, body: { error_code: 'CONFLICT', message: '같은 적용시작일의 표준일당이 이미 있습니다. 다른 적용시작일로 새 단가를 등록하세요.', field_errors: [], correlation_id: 'x' } }
    await addForm(page).getByRole('button', { name: '등록' }).click()
    await expect(addForm(page).getByText('같은 적용시작일의 표준일당이 이미 있습니다')).toBeVisible()
    await expect(addForm(page).getByLabel('표준일당(원)')).toHaveValue('140000')
    fake.failNext = { status: 400, body: { error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: [{ field: 'standard_daily_rate', code: 'out_of_range', message: '표준일당은 1조 미만이어야 합니다' }], correlation_id: 'x' } }
    await addForm(page).getByRole('button', { name: '등록' }).click()
    await expect(addForm(page).getByText('표준일당은 1조 미만이어야 합니다')).toBeVisible()
    fake.failNext = { status: 403, body: { error_code: 'PERMISSION_DENIED', message: '권한이 없습니다', field_errors: [], correlation_id: 'x' } }
    await addForm(page).getByRole('button', { name: '등록' }).click()
    await expect(addForm(page).getByText('이 작업을 할 권한이 없습니다.')).toBeVisible()
    await addForm(page).getByRole('button', { name: '등록' }).click()
    await expect(page.getByRole('status').filter({ hasText: '표준일당을 등록했습니다' })).toBeVisible()
    expect(fake.rates.filter((r) => r.labor_type === 'HIRED' && r.effective_start_date === '2027-12-01')).toHaveLength(1)
  })

  test('TC-FR-LABOR-07-03-E2E: 하루 환산 시간(1~24)과 일당·도급 안내 — 환산 예시가 설정값을 따르고, 도급은 표준일당 대상이 아니다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    // Guidance: DAY vs JOB, hours -> days with the farm's hours per day, job amount identical in both bases.
    await expect(guide(page)).toContainText('일당(DAY)')
    await expect(guide(page)).toContainText('도급(JOB)')
    await expect(guide(page)).toContainText('표준일당 대상이 아닙니다')
    await expect(guide(page)).toContainText('현금 기준과 경영원가 기준이 같은 금액')
    await expect(guide(page)).toContainText('4시간 = 0.5일')
    await expect(hoursRegion(page).getByLabel('하루 환산 시간(시간)')).toHaveValue('8')
    expect(fake.calls).toContain(`GET /farm-businesses/${FARM}`)

    // Save is mandatory-reason, 1..24 validated before any request.
    await hoursRegion(page).getByLabel('하루 환산 시간(시간)').fill('25')
    await hoursRegion(page).getByLabel('변경 사유', { exact: true }).fill('작업시간 기준 변경')
    await hoursRegion(page).getByRole('button', { name: '하루 환산 시간 저장' }).click()
    await expect(hoursRegion(page).getByText(/1 이상 24 이하/)).toBeVisible()
    expect(fake.calls).not.toContain(`PATCH /farm-businesses/${FARM}`)
    await hoursRegion(page).getByLabel('하루 환산 시간(시간)').fill('6')
    await hoursRegion(page).getByLabel('변경 사유', { exact: true }).fill('')
    await hoursRegion(page).getByRole('button', { name: '하루 환산 시간 저장' }).click()
    await expect(hoursRegion(page).getByText('사유를 입력해 주세요.')).toBeVisible()
    expect(fake.calls).not.toContain(`PATCH /farm-businesses/${FARM}`)
    await hoursRegion(page).getByLabel('변경 사유', { exact: true }).fill('작업시간 기준 변경')
    await hoursRegion(page).getByRole('button', { name: '하루 환산 시간 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '하루 환산 시간을 저장했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /farm-businesses/${FARM}`]).toEqual({ labor_hours_per_day: 6, reason: '작업시간 기준 변경' })
    await expect(guide(page)).toContainText('3시간 = 0.5일')
    await expect(page.getByRole('radio', { name: /외주|도급/ })).toHaveCount(0)
  })

  test('TC-FR-LABOR-07-03-E2E (not set): 하루 환산 시간이 아직 없으면 기본 8시간을 안내한다', async ({ page }) => {
    await enter(page, 'FARM_OWNER', { hours: null })
    await expect(hoursRegion(page)).toContainText('기본 8시간')
    await expect(guide(page)).toContainText('4시간 = 0.5일')
  })

  // ---- FE cases whose target screen is another screen: the SCR-LABOR-01 part only (PARTIAL, see RESULT-WO-226) -------------
  test('TC-FR-LABOR-01-04-E2E: 화면 흐름 — (SCR-WORK-M-01 입력 기준 안내, SCR-LABOR-01 부분) 인력 유형·시간/일수 입력 기준', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await expect(guide(page)).toContainText('자가·가족·고용')
    await expect(guide(page)).toContainText('외주(도급)')
    await expect(guide(page)).toContainText('작업시간 또는 작업일수 중 하나만 입력해도 됩니다')
    await expect(guide(page)).toContainText('유급 여부')
  })

  test('TC-FR-LABOR-02-04-E2E: 화면 흐름 — (SCR-COST-01 인건비 계산 기준 안내, SCR-LABOR-01 부분) 작업일수 × 표준일당과 적용 중 단가', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await expect(guide(page)).toContainText('인건비 = 작업일수 × 표준일당')
    await expect(guide(page)).toContainText('표준일당이 없으면')
    await expect(row(page, '가족 2027-01-01')).toContainText('적용 중')
    await expect(row(page, '가족 2027-01-01')).toContainText('80,000원')
  })

  test('TC-FR-LABOR-03-04-E2E: 화면 흐름 — (SCR-COST-01 현금/경영원가 병행, SCR-LABOR-01 부분) 무급 자가·가족은 현금 0원·경영원가는 표준일당', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await expect(guide(page)).toContainText('무급 자가·가족')
    await expect(guide(page)).toContainText('현금 기준 0원')
    await expect(guide(page)).toContainText('경영원가')
    await expect(guide(page)).toContainText('단가를 바꿔도 과거 작업일지의 인건비는 그대로')
    await expect(row(page, '자가 2027-01-01')).toContainText('100,000원')
  })

  test('TC-FR-LABOR-01-06-E2E: 모바일·불안정 네트워크 — 단가 등록 중 네트워크가 끊겨도 입력이 남고, 복구 후 한 번만 저장된다 (SCR-LABOR-01 부분)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await page.getByRole('button', { name: '단가 추가' }).first().click()
    await addForm(page).getByRole('radio', { name: '고용' }).check()
    await addForm(page).getByLabel('표준일당(원)').fill('150000')
    await addForm(page).getByLabel('적용시작일').fill('2027-12-01')
    fake.offline = true
    await addForm(page).getByRole('button', { name: '등록' }).click()
    await expect(addForm(page).getByText('네트워크 상태를 확인한 뒤 다시 시도해 주세요')).toBeVisible()
    // Nothing typed is lost, the loaded list stays, and nothing was stored.
    await expect(addForm(page).getByLabel('표준일당(원)')).toHaveValue('150000')
    await expect(addForm(page).getByLabel('적용시작일')).toHaveValue('2027-12-01')
    await expect(addForm(page).getByRole('radio', { name: '고용' })).toBeChecked()
    await expect(listRegion(page).getByRole('button', { name: '자가 2027-01-01', exact: true })).toBeVisible()
    expect(fake.rates.some((r) => r.effective_start_date === '2027-12-01')).toBe(false)
    fake.offline = false
    await addForm(page).getByRole('button', { name: '등록' }).click()
    await expect(page.getByRole('status').filter({ hasText: '표준일당을 등록했습니다' })).toBeVisible()
    expect(fake.rates.filter((r) => r.effective_start_date === '2027-12-01' && r.labor_type === 'HIRED')).toHaveLength(1)
    await expect(listRegion(page).getByRole('button', { name: '고용 2027-12-01', exact: true })).toBeVisible()
  })
})

test.describe('SCR-LABOR-01 권한 (ROLE)', () => {
  test('TC-FR-LABOR-01-05-E2E: 화면 권한 — 인력 투입만 하는 FIELD_WORKER는 표준단가 화면의 메뉴가 없고 직접 URL도 차단되며 단가·일당·금액을 요청하지 않는다', async ({ page }) => {
    await expectAllowed(page, 'FARM_OWNER')
    const fake = await expectBlocked(page, 'FIELD_WORKER')
    await expect(page.locator('body')).not.toContainText('100,000원')
    expect(fake.urls.some((u) => u.includes('standard-rates') || u.includes('cost-summary'))).toBe(false)
  })

  test('TC-FR-LABOR-02-05-E2E: 화면 권한 — 인건비 조회만 가능한 회계담당자·열람 전용 컨설턴트는 표준단가 화면에 접근하지 않는다', async ({ page }) => {
    test.slow()
    await expectAllowed(page, 'FARM_MANAGER')
    for (const role of ['ACCOUNT_MANAGER', 'CONSULTANT'] as RoleCode[]) await expectBlocked(page, role)
  })

  test('TC-FR-LABOR-03-05-E2E: 화면 권한 — 현금/경영원가 금액이 있는 화면은 FIELD_WORKER에게 열리지 않고 금액 문구가 화면에 나오지 않는다', async ({ page }) => {
    test.slow()
    await expectAllowed(page, 'FARM_OWNER')
    await expectBlocked(page, 'FIELD_WORKER')
    await expect(page.locator('body')).not.toContainText(/\d원/)
    await expectBlocked(page, 'SALES_MANAGER')
  })

  test('TC-FR-LABOR-04-06-E2E: 화면 권한 — LABOR_MANAGE가 없으면(권한 회수 포함) 메뉴 비노출·URL 차단, FARM_MANAGER는 단가 추가·종료와 하루 환산 시간 읽기·저장이 가능(ADR-0177 #5, QA-D-064)', async ({ page }) => {
    test.slow()
    const fm = await expectAllowed(page, 'FARM_MANAGER')
    await expect(listRegion(page).getByRole('button', { name: '자가 2027-01-01', exact: true })).toBeVisible()
    // FARM_MANAGER holds LABOR_MANAGE: the hours-per-day setting is read from GET /farm-businesses/{id}/labor-settings (never the ACCOUNT_MANAGE detail call)
    // and saved with PATCH labor_hours_per_day alone + reason + expected_updated_at.
    const save = hoursRegion(page).getByRole('button', { name: '하루 환산 시간 저장' })
    await expect(save).toBeEnabled()
    await expect(hoursRegion(page).getByLabel('하루 환산 시간(시간)')).toHaveValue('8')
    expect(fm.calls).toContain(`GET /farm-businesses/${FARM}/labor-settings`)
    expect(fm.calls).not.toContain(`GET /farm-businesses/${FARM}`)
    await hoursRegion(page).getByLabel('하루 환산 시간(시간)').fill('7')
    await hoursRegion(page).getByLabel('변경 사유', { exact: true }).fill('관리자 작업시간 기준')
    await save.click()
    await expect(page.getByRole('status').filter({ hasText: '하루 환산 시간을 저장했습니다' })).toBeVisible()
    expect(fm.bodies[`PATCH /farm-businesses/${FARM}`]).toEqual({ labor_hours_per_day: 7, reason: '관리자 작업시간 기준', expected_updated_at: '2027-01-01T00:00:00+00:00' })
    await expect(guide(page)).toContainText('3.5시간 = 0.5일')
    const perms = ['FIELD_VIEW', 'LABOR_VIEW', 'LABOR_CREATE', 'WORK_LOG_CREATE']
    await expectBlocked(page, 'FARM_MANAGER', { permissions: perms })
  })

  test('TC-FR-LABOR-05-07-E2E: 화면 권한 — 인력 투입 정정(LABOR_CREATE)만 가진 역할은 표준단가 화면이 없다, 관리 역할은 노출', async ({ page }) => {
    test.slow()
    await expectAllowed(page, 'FARM_OWNER')
    await expectAllowed(page, 'FARM_MANAGER')
    for (const role of ['SALES_MANAGER', 'FIELD_WORKER'] as RoleCode[]) await expectBlocked(page, role)
  })

  test('TC-FR-LABOR-06-10-E2E: 화면 권한 — 단가 추가·적용 종료는 LABOR_MANAGE 보유자만, 종료된 단가의 적용 종료는 사유와 함께 비활성', async ({ page }) => {
    test.slow()
    await expectAllowed(page, 'FARM_MANAGER')
    await pick(page, '자가 2027-01-01')
    await expect(detail(page).getByRole('button', { name: '적용 종료' })).toBeEnabled()
    await pick(page, '자가 2026-01-01')
    await expect(detail(page).getByRole('button', { name: '적용 종료' })).toBeDisabled()
    await expect(detail(page)).toContainText('과거 기록')
    await pick(page, '고용 2027-09-01')
    await expect(detail(page).getByRole('button', { name: '적용 종료' })).toBeDisabled()
    await expect(detail(page)).toContainText('시작 전')
    await expectBlocked(page, 'CONSULTANT')
  })

  test('TC-FR-LABOR-07-04-E2E: 화면 권한 — 하루 환산 시간·단가 입력 안내는 관리 역할(LABOR_MANAGE)만 — 대표자·FARM_MANAGER 모두 저장 가능(QA-D-064)', async ({ page }) => {
    test.slow()
    await expectAllowed(page, 'FARM_OWNER')
    await expect(hoursRegion(page).getByRole('button', { name: '하루 환산 시간 저장' })).toBeEnabled()
    await expectAllowed(page, 'FARM_MANAGER')
    await expect(hoursRegion(page).getByRole('button', { name: '하루 환산 시간 저장' })).toBeEnabled()
    await expectBlocked(page, 'FIELD_WORKER')
  })
})
