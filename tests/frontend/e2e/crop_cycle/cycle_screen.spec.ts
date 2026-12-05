// @trace FR-CYCLE-01 FR-CYCLE-02 FR-CYCLE-03 FR-CYCLE-04 FR-CYCLE-05 FR-CYCLE-06 FR-CYCLE-07 FR-CYCLE-08
// SCR-CYCLE-01 (작형 목록) and SCR-CYCLE-02 (작형 등록/상세). MOCK MODE: the crop-cycle API and the master/field reads are
// faked at the network boundary (support/fakeCycle.ts, behaviour of the real backend WO-201); login uses the in-repo
// mock auth adapter. Case ids are the FE cases of docs/traceability/test_cases.csv (PD-17 re-targeted SCREEN/ROLE
// skeletons). The real-backend smoke is real/cycle_real.real.ts.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, openSidebar, sidebar, SHELL_LANDING } from '../menu/support/helpers'
import {
  CROP_ONION,
  CROP_RICE,
  C_CANCELLED,
  C_FAILED,
  C_ONION_HARV,
  C_RICE_RUN,
  F_A01,
  F_A02,
  F_A03,
  P_A,
  P_B,
  V_HIPUM,
  V_ONION,
  V_SINDONGJIN,
  installFakeCycle,
  type RoleCode,
} from './support/fakeCycle'

const LIST = '/crop-cycles'
const NEW = '/crop-cycles/new'
const detailUrl = (id: string) => `/crop-cycles/${id}`
const RICE_2026 = '2026 · 벼 · 신동진 · 일반이앙'

const panel = (page: Page) => page.getByRole('region', { name: '작형 상세' })
/** A full page load drops the in-memory session (tokens are never persisted), so a direct visit = login with redirect. */
const go = (page: Page, url: string) => login(page, url)
const escapeRe = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** Opens the detail panel of the (n-th) row whose title button has this name. */
async function selectRow(page: Page, title: string, n = 0) {
  await page.getByRole('button', { name: title, exact: true }).nth(n).click()
  await expect(panel(page).getByRole('heading', { level: 2, name: title })).toBeVisible()
}

interface Pick {
  year?: string
  field?: string
  plot?: string
  crop?: string
  variety?: string
  cultivation?: string
}
/** The five choices of the registration (재배연도·필지·작물·품종·재배방식) plus the optional 재배구획. */
async function fillFive(page: Page, p: Pick = {}) {
  await page.getByLabel('재배연도').fill(p.year ?? '2027')
  if (p.field !== '') await page.getByLabel('필지', { exact: true }).selectOption(p.field ?? F_A01)
  if (p.plot) await page.getByLabel('재배구획').selectOption(p.plot)
  await page.getByLabel('작물').selectOption(p.crop ?? CROP_RICE)
  await page.getByLabel('품종').selectOption(p.variety ?? V_SINDONGJIN)
  await page.getByLabel('재배방식').selectOption(p.cultivation ?? 'TRANSPLANT_GENERAL')
}
const submitCreate = (page: Page) => page.getByRole('button', { name: '작형 만들기', exact: true }).click()

async function register(page: Page, p: Pick = {}) {
  await go(page, NEW)
  await fillFive(page, p)
  await submitCreate(page)
  await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
}

const ALL_ROLES_WITH_VIEW: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT']

test.describe('SCR-CYCLE-01 작형 목록 / SCR-CYCLE-02 작형 등록·상세', () => {
  test('TC-FR-CYCLE-01-04-E2E: 화면 흐름 — SCR-CYCLE-01, SCR-CYCLE-02 (Sidebar 진입 → 목록 → 상세 패널 → 상세 보기, 표준 오류 메시지)', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FARM_OWNER' })
    await login(page, SHELL_LANDING)
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '작형 관리' }).click()
    await expect(page).toHaveURL(/\/crop-cycles$/)
    await expect(page.getByRole('heading', { level: 1, name: '작형 관리' })).toBeVisible()
    // The account is named on the list call; the 4 seeded cycles incl. the failed and cancelled ones are listed (no delete, FR-CYCLE-06).
    expect(fake.urls.some((u) => u.startsWith('/api/v1/crop-cycles?') && u.includes('farm_business_id=farm-1'))).toBe(true)
    for (const h of ['작형', '필지', '구획', '상태', '목표수확량(kg)']) await expect(page.getByRole('columnheader', { name: h })).toBeAttached()
    await expect(page.getByRole('button', { name: RICE_2026, exact: true })).toBeVisible()
    await expect(page.getByRole('row', { name: /실패/ })).toBeVisible()
    await expect(page.getByRole('row', { name: /취소/ })).toBeVisible()
    // The identifier is shown in the panel only (ADR-0050), never in a row.
    await expect(page.getByRole('region', { name: '작형 목록' }).getByText(C_RICE_RUN)).toHaveCount(0)
    await expect(panel(page)).toHaveCount(0)

    await selectRow(page, RICE_2026)
    await expect(panel(page).getByText(C_RICE_RUN)).toBeVisible()
    await expect(panel(page).getByRole('button', { name: '수확 완료' })).toBeEnabled()
    await expect(panel(page).getByRole('link', { name: '상세 보기' })).toBeVisible()

    // A failing call shows the standard error message, never a bare "save failed".
    await panel(page).getByRole('button', { name: '수확 완료' }).click()
    await panel(page).getByLabel('사유').fill('벼 수확 끝')
    fake.failNext = { status: 500, body: { error_code: 'INTERNAL_ERROR', message: '서버에서 요청을 처리하지 못했습니다', field_errors: [], correlation_id: 'c-1' } }
    await panel(page).getByRole('button', { name: '수확 완료 확정' }).click()
    await expect(page.getByRole('alert')).toContainText('서버에서 요청을 처리하지 못했습니다')
    expect(await seriousA11yViolations(page)).toEqual([])

    await panel(page).getByRole('button', { name: '돌아가기' }).click()
    await panel(page).getByRole('link', { name: '상세 보기' }).click()
    await expect(page).toHaveURL(new RegExp(`/crop-cycles/${escapeRe(C_RICE_RUN)}$`))
    await expect(page.getByRole('heading', { level: 1, name: '작형 상세' })).toBeVisible()
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText('앞논')
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText(RICE_2026)
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.getByRole('link', { name: '목록으로' }).click()
    await expect(page.getByRole('heading', { level: 1, name: '작형 관리' })).toBeVisible()
  })

  test('TC-FR-CYCLE-01-05-E2E: 화면 권한 — 권한 없는 역할은 메뉴·버튼이 숨겨지거나 사유와 함께 비활성, 직접 URL 진입 차단, FIELD_WORKER에 목표수익 미노출', async ({ page, browser }) => {
    test.slow() // several browser contexts (one per role) in one case
    // Owner and manager: create is offered. Consultant: visible but disabled with the reason. Others: not offered.
    for (const role of ['FARM_OWNER', 'FARM_MANAGER'] as RoleCode[]) {
      const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined })
      const p = await ctx.newPage()
      await installFakeCycle(p, { role })
      await login(p, LIST)
      await expect(p.getByRole('link', { name: '작형 만들기' })).toBeVisible()
      await ctx.close()
    }
    await installFakeCycle(page, { role: 'CONSULTANT' })
    await login(page, LIST)
    await expect(page.getByRole('heading', { level: 1, name: '작형 관리' })).toBeVisible()
    const create = page.getByRole('button', { name: '작형 만들기' })
    await expect(create).toBeDisabled()
    await expect(page.getByText('조회 전용 역할은 작형을 등록·수정할 수 없습니다.').first()).toBeVisible()
    await selectRow(page, RICE_2026)
    await expect(panel(page).getByRole('button', { name: '수확 완료' })).toBeDisabled()
    await expect(panel(page).getByRole('button', { name: '작형 중단' })).toBeDisabled()
    // Direct entry of the registration URL is blocked.
    await go(page, NEW)
    await expect(page).toHaveURL(/\/forbidden/)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-01-07-E2E: 작형 등록 화면 — SCR-CYCLE-01에서 5개 항목 선택 후 저장하면 계획 단계 작형이 목록에 표시된다', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FARM_MANAGER' })
    await login(page, LIST)
    await page.getByRole('link', { name: '작형 만들기' }).click()
    await expect(page).toHaveURL(/\/crop-cycles\/new$/)
    await expect(page.getByRole('heading', { level: 1, name: '작형 등록' })).toBeVisible()
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText('신규 작형')

    // Required choices missing -> one error per item, no request.
    await submitCreate(page)
    for (const l of ['재배연도', '필지', '작물', '품종', '재배방식']) await expect(page.getByLabel(l, { exact: true })).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls).not.toContain('POST /crop-cycles')

    await fillFive(page)
    await submitCreate(page)
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    expect(fake.bodies['POST /crop-cycles']).toEqual({ field_id: F_A01, season_year: 2027, crop_id: CROP_RICE, variety_id: V_SINDONGJIN, cultivation_type: 'TRANSPLANT_GENERAL' })
    expect(fake.urls.some((u) => u.startsWith('/api/v1/crop-cycles?farm_business_id=farm-1'))).toBe(true)
    // The server composed id is shown read-only, not typed.
    const newId = '2027-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001'
    await expect(page).toHaveURL(new RegExp(`/crop-cycles/${escapeRe(newId)}`))
    await expect(page.getByRole('region', { name: '작형 식별자' })).toContainText(newId)
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText('계획')
    expect(await seriousA11yViolations(page)).toEqual([])

    await page.getByRole('link', { name: '목록으로' }).click()
    await selectRow(page, '2027 · 벼 · 신동진 · 일반이앙')
    await expect(panel(page).getByText(newId)).toBeVisible()
    await expect(page.getByRole('row', { name: /2027 · 벼 · 신동진/ })).toContainText('계획')
  })

  test('TC-FR-CYCLE-02-04-E2E: 화면 흐름 — SCR-CYCLE-02 (같은 연도·필지·작물·품종·재배방식은 순번으로 구분, 식별자는 입력란 없이 읽기 전용)', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FARM_MANAGER' })
    await login(page, NEW)
    await expect(page.getByRole('textbox', { name: /식별자/ })).toHaveCount(0) // no input for the id
    await expect(page.getByRole('region', { name: '작형 식별자' })).toContainText('서버가 부여')
    await fillFive(page, { year: '2028' })
    await submitCreate(page)
    await expect(page.getByRole('region', { name: '작형 식별자' })).toContainText('2028-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001')
    // Same combination again: not refused, the server gives the next sequence.
    await go(page, NEW)
    await fillFive(page, { year: '2028' })
    await expect(page.getByText('같은 조합은 작형 순번으로 구분됩니다').first()).toBeVisible()
    await submitCreate(page)
    await expect(page.getByRole('region', { name: '작형 식별자' })).toContainText('2028-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0002')
    expect(JSON.stringify(fake.bodies['POST /crop-cycles'])).not.toMatch(/crop_cycle_id|cycle_seq/)
    await page.getByRole('link', { name: '목록으로' }).click()
    await expect(page.getByRole('button', { name: '2028 · 벼 · 신동진 · 일반이앙', exact: true })).toHaveCount(2)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-02-05-E2E: 화면 권한 — 등록 화면은 CROP_CYCLE_CREATE 역할만, 나머지는 직접 URL도 차단', async ({ page, browser }) => {
    test.slow() // several browser contexts (one per role) in one case
    for (const role of ['FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN'] as RoleCode[]) {
      const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined })
      const p = await ctx.newPage()
      const fake = await installFakeCycle(p, { role })
      await login(p, NEW)
      await expect(p).toHaveURL(/\/forbidden/)
      expect(fake.calls).not.toContain('POST /crop-cycles')
      await ctx.close()
    }
    await installFakeCycle(page, { role: 'FARM_OWNER' })
    await login(page, NEW)
    await expect(page.getByRole('heading', { level: 1, name: '작형 등록' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-03-06-E2E: 화면 흐름 — SCR-CYCLE-02 (계획→진행→수확완료 전이, 사유 필수, 이력 표, 상태 불일치 409 안내, 마감 기간 안내)', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FARM_MANAGER' })
    await register(page, { year: '2029' })
    const id = '2029-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001'
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText('계획')
    await expect(page.getByRole('region', { name: '작형 식별자' })).toContainText(id)

    // 계획 -> 진행: the reason is required, the confirm box explains the effect.
    await page.getByRole('button', { name: '작업 시작' }).click()
    await expect(page.getByText(/작업계획이 활성화/)).toBeVisible()
    await page.getByRole('button', { name: '작업 시작 확정' }).click()
    await expect(page.getByLabel('사유')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls).not.toContain(`POST /crop-cycles/${id}/transitions`)
    await page.getByLabel('사유').fill('모내기 시작')
    await page.getByRole('button', { name: '작업 시작 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '진행' })).toBeVisible()
    expect(fake.bodies[`POST /crop-cycles/${id}/transitions`]).toEqual({ new_status: 'IN_PROGRESS', reason: '모내기 시작' })
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText('진행')

    // Another user already changed the state: 409 -> the spec message and a refresh action.
    fake.cycles.find((c) => c.crop_cycle_id === id)!.status = 'HARVESTED'
    await page.getByRole('button', { name: '수확 완료' }).click()
    await page.getByLabel('사유').fill('수확 끝')
    await page.getByRole('button', { name: '수확 완료 확정' }).click()
    await expect(page.getByRole('alert')).toContainText('상태가 바뀌었습니다. 새로고침 후 다시 시도')
    await page.getByRole('button', { name: '새로고침' }).click()
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText('수확완료')
    await expect(page.getByRole('button', { name: '수확 완료', exact: true })).toHaveCount(0)
    await expect(page.getByText('정산 대기')).toBeVisible()

    // The history keeps every transition with its reason.
    await page.getByRole('button', { name: '상태 전이 이력' }).click()
    const hist = page.getByRole('region', { name: '상태 전이 이력' })
    await expect(hist.getByRole('row', { name: /계획.*진행.*모내기 시작/ })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-03-07-E2E: 화면 권한 — 전이 버튼은 CROP_CYCLE_UPDATE 역할만, 조회 전용은 사유와 함께 비활성, 그 밖의 역할은 숨김', async ({ page, browser }) => {
    test.slow() // several browser contexts (one per role) in one case
    for (const role of ['FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER'] as RoleCode[]) {
      const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined })
      const p = await ctx.newPage()
      await installFakeCycle(p, { role, assignedCycleIds: [C_RICE_RUN] })
      await login(p, LIST)
      await selectRow(p, RICE_2026)
      await expect(panel(p).getByRole('button', { name: '수확 완료' })).toHaveCount(0)
      await expect(panel(p).getByRole('button', { name: '작형 중단' })).toHaveCount(0)
      await expect(panel(p).getByRole('link', { name: '상세 보기' })).toBeVisible()
      await ctx.close()
    }
    await installFakeCycle(page, { role: 'CONSULTANT' })
    await login(page, detailUrl(C_RICE_RUN))
    await expect(page.getByRole('heading', { level: 1, name: '작형 상세' })).toBeVisible()
    await expect(page.getByRole('button', { name: '수확 완료' })).toBeDisabled()
    await expect(page.getByText('조회 전용 역할은 작형을 등록·수정할 수 없습니다.').first()).toBeVisible()
    await page.getByRole('button', { name: '더보기' }).click()
    await expect(page.getByRole('button', { name: '정보 수정' })).toBeDisabled()
    await expect(page.getByRole('button', { name: '작형 중단' })).toBeDisabled()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-04-04-E2E: 화면 흐름 — SCR-FIELD-01, SCR-CYCLE-02 (한 필지에 여러 작형: 구획별 등록, 필지 화면의 사용 종료는 진행 중 작형이 있으면 비활성)', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FARM_OWNER' })
    // Entry from SCR-FIELD-01 with the field preselected.
    await login(page, `${NEW}?field_id=${F_A01}`)
    await expect(page.getByLabel('필지', { exact: true })).toHaveValue(F_A01)
    await page.getByLabel('재배연도').fill('2027')
    await expect(page.getByLabel('재배구획')).toBeEnabled()
    await page.getByLabel('재배구획').selectOption(P_A)
    await page.getByLabel('작물').selectOption(CROP_RICE)
    await page.getByLabel('품종').selectOption(V_SINDONGJIN)
    await page.getByLabel('재배방식').selectOption('TRANSPLANT_GENERAL')
    await submitCreate(page)
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    expect(fake.bodies['POST /crop-cycles']).toMatchObject({ field_id: F_A01, field_plot_id: P_A })

    // A second cycle on the same field, another plot and another crop.
    await go(page, `${NEW}?field_id=${F_A01}`)
    await fillFive(page, { year: '2027', plot: P_B, crop: CROP_ONION, variety: V_ONION, cultivation: 'DIRECT_DRY' })
    await submitCreate(page)
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()

    // The list filtered by the field shows all its cycles (2 new + 2026 rice + 2025 failed).
    await go(page, LIST)
    await page.getByLabel('필지', { exact: true }).selectOption(F_A01)
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByRole('region', { name: '작형 목록' }).getByRole('row')).toHaveCount(1 + 4)

    // SCR-FIELD-01 runs on the real list answer: the field with a running cycle cannot be ended.
    await go(page, '/fields')
    await page.getByRole('row', { name: /앞논/ }).getByRole('button', { name: '앞논', exact: true }).click()
    await expect(page.getByRole('region', { name: '필지 상세' }).getByRole('button', { name: '사용 종료' })).toBeDisabled()
    expect(fake.urls.some((u) => u.startsWith('/api/v1/crop-cycles?field_id=' + F_A01))).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-04-05-E2E: 화면 권한 — FIELD_WORKER는 배정된 작형만 보이고 등록·전이 버튼이 없다', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FIELD_WORKER', assignedCycleIds: [C_RICE_RUN] })
    await login(page, LIST)
    await expect(page.getByRole('heading', { level: 1, name: '작형 관리' })).toBeVisible()
    await expect(page.getByRole('button', { name: RICE_2026, exact: true })).toBeVisible()
    await expect(page.getByRole('region', { name: '작형 목록' }).getByRole('row')).toHaveCount(1 + 1)
    await expect(page.getByRole('link', { name: '작형 만들기' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '작형 만들기' })).toHaveCount(0)
    await selectRow(page, RICE_2026)
    await expect(panel(page).getByRole('button', { name: /수확 완료|작업 시작|작형 중단/ })).toHaveCount(0)
    await expect(panel(page)).not.toContainText('목표수익')
    expect(fake.urls.every((u) => !/profit|price|payment|sales/.test(u))).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-05-04-E2E: 화면 흐름 — SCR-CYCLE-01, SCR-CYCLE-02 (기간·면적 중복 409, 면적 초과 422, 구획 안에서 검증)', async ({ page }) => {
    await installFakeCycle(page, { role: 'FARM_MANAGER' })
    await login(page, NEW)
    // First cycle on the whole field: 2027-04-01..2027-10-31, 12,000 of 12,345 m2.
    await fillFive(page, { year: '2027' })
    await page.getByLabel('계획 시작일').fill('2027-04-01')
    await page.getByLabel('종료 예정일').fill('2027-10-31')
    await page.getByLabel('재배면적(㎡)').fill('12000')
    await submitCreate(page)
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()

    // Overlapping period and the area sum above the field: 409 under the period and area fields + the server message.
    await go(page, NEW)
    await fillFive(page, { year: '2027', crop: CROP_ONION, variety: V_ONION, cultivation: 'DIRECT_DRY' })
    await page.getByLabel('계획 시작일').fill('2027-09-01')
    await page.getByLabel('종료 예정일').fill('2028-03-31')
    await page.getByLabel('재배면적(㎡)').fill('1000')
    await submitCreate(page)
    await expect(page.getByRole('alert')).toContainText('겹치')
    await expect(page.getByLabel('계획 시작일')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByLabel('재배면적(㎡)')).toHaveAttribute('aria-invalid', 'true')
    await expect(page).toHaveURL(/\/crop-cycles\/new/) // nothing registered, the form keeps the input
    await expect(page.getByLabel('재배면적(㎡)')).toHaveValue('1000')

    // The same crop after the first one ends: allowed (half-open period).
    await page.getByLabel('계획 시작일').fill('2027-10-31')
    await page.getByLabel('종료 예정일').fill('2028-03-31')
    await submitCreate(page)
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()

    // An area above the plot (6,000 m2 of plot A) is 422 on the area field.
    await go(page, NEW)
    await fillFive(page, { year: '2030', plot: P_A })
    await page.getByLabel('재배면적(㎡)').fill('7000')
    await submitCreate(page)
    await expect(page.getByLabel('재배면적(㎡)')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText(/구획 면적/).first()).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-05-05-E2E: 화면 권한 — 중복 검증이 일어나는 등록 화면은 CROP_CYCLE_CREATE 역할만 열 수 있다', async ({ page, browser }) => {
    test.slow() // several browser contexts (one per role) in one case
    for (const role of ['FIELD_WORKER', 'CONSULTANT'] as RoleCode[]) {
      const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined })
      const p = await ctx.newPage()
      const fake = await installFakeCycle(p, { role, assignedCycleIds: [C_RICE_RUN] })
      await login(p, NEW)
      await expect(p).toHaveURL(/\/forbidden/)
      await expect(p.getByLabel('계획 시작일')).toHaveCount(0)
      expect(fake.calls).not.toContain('POST /crop-cycles')
      await ctx.close()
    }
    await installFakeCycle(page, { role: 'FARM_MANAGER' })
    await login(page, NEW)
    await expect(page.getByLabel('계획 시작일')).toBeVisible()
    await expect(page.getByLabel('재배면적(㎡)')).toBeVisible()
  })

  test('TC-FR-CYCLE-06-03-E2E: 화면 흐름 — SCR-CYCLE-01 (실패·중단 작형은 삭제 없이 상태값으로 조회, 읽기 전용·사유 표시)', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FARM_MANAGER' })
    await login(page, LIST)
    await expect(page.getByRole('region', { name: '작형 목록' }).getByRole('row')).toHaveCount(1 + 4)
    await page.getByLabel('상태', { exact: true }).selectOption('FAILED')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByRole('region', { name: '작형 목록' }).getByRole('row')).toHaveCount(1 + 1)
    expect(fake.urls.some((u) => u.includes('status=FAILED'))).toBe(true)
    await selectRow(page, '2025 · 벼 · 히토메보레 · 친환경이앙')
    await expect(panel(page)).toContainText('실패')
    await expect(panel(page)).toContainText('냉해로 전량 폐작') // the reason of the last transition
    await expect(panel(page).getByRole('button', { name: '작형 중단' })).toBeDisabled()
    await expect(panel(page).getByText(/읽기 전용/).first()).toBeVisible()
    await expect(panel(page).getByRole('button', { name: /작업 시작|수확 완료/ })).toHaveCount(0)
    await expect(panel(page).locator('dd', { hasText: '히토메보레' })).toBeVisible()
    await expect(panel(page).getByText('잠정').first()).toBeVisible() // DRAFT variety/cultivation type (PD-15)

    await page.getByLabel('상태', { exact: true }).selectOption('CANCELLED')
    await page.getByRole('button', { name: '조회' }).click()
    await selectRow(page, '2025 · 양파 · 창녕대서 · 건답직파')
    await expect(panel(page)).toContainText('종자 확보 실패로 중단')
    await page.getByRole('button', { name: '초기화' }).click()
    await expect(page.getByRole('region', { name: '작형 목록' }).getByRole('row')).toHaveCount(1 + 4)
    expect(await seriousA11yViolations(page)).toEqual([])
    void C_FAILED
    void C_CANCELLED
  })

  test('TC-FR-CYCLE-06-04-E2E: 화면 권한 — 실패·중단 작형 조회는 CROP_CYCLE_VIEW 역할 모두(읽기 전용), 취소 버튼은 UPDATE 역할만', async ({ page, browser }) => {
    test.slow() // several browser contexts (one per role) in one case
    for (const role of ['CONSULTANT', 'SALES_MANAGER', 'ACCOUNT_MANAGER'] as RoleCode[]) {
      const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined })
      const p = await ctx.newPage()
      await installFakeCycle(p, { role })
      await login(p, LIST)
      await p.getByLabel('상태', { exact: true }).selectOption('FAILED')
      await p.getByRole('button', { name: '조회' }).click()
      await expect(p.getByRole('button', { name: '2025 · 벼 · 히토메보레 · 친환경이앙', exact: true })).toBeVisible()
      await ctx.close()
    }
    await installFakeCycle(page, { role: 'FIELD_WORKER', assignedCycleIds: [C_RICE_RUN] })
    await login(page, LIST)
    await page.getByLabel('상태', { exact: true }).selectOption('FAILED')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByText('조건에 맞는 작형이 없습니다')).toBeVisible() // not assigned = not visible
  })

  test('TC-FR-CYCLE-07-06-E2E: 화면 흐름 — SCR-CYCLE-02 (목표값은 선택 입력, 계획 단계에서만 수정, 진행 후 비활성 안내)', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FARM_MANAGER' })
    await go(page, NEW)
    await fillFive(page, { year: '2031' })
    await expect(page.getByLabel('목표수확량(kg)')).toHaveValue('')
    await expect(page.getByLabel('목표수익(원)')).toHaveValue('')
    await page.getByLabel('목표수확량(kg)').fill('0')
    await submitCreate(page)
    await expect(page.getByLabel('목표수확량(kg)')).toHaveAttribute('aria-invalid', 'true') // > 0
    await page.getByLabel('목표수확량(kg)').fill('6,500')
    await page.getByLabel('목표수익(원)').fill('13000000')
    await submitCreate(page)
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    const id = '2031-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001'
    expect(fake.bodies['POST /crop-cycles']).toMatchObject({ target_harvest_qty: 6500, target_revenue_amount: 13000000 })
    await expect(page.getByLabel('목표수확량(kg)')).toHaveValue('6500')
    await expect(page.getByLabel('목표수확량(kg)')).toHaveAttribute('readonly', '')

    // 더보기 > 정보 수정: only the changed target + the reason are sent.
    await page.getByRole('button', { name: '더보기' }).click()
    await page.getByRole('button', { name: '정보 수정' }).click()
    await page.getByLabel('목표수확량(kg)').fill('7000')
    await page.getByLabel('수정 사유').fill('작황 반영')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '수정했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /crop-cycles/${id}`]).toEqual({ target_harvest_qty: 7000, reason: '작황 반영' })
    await expect(page.getByLabel('목표수확량(kg)')).toHaveValue('7000')
    // Clearing a target sends an explicit null ("목표 미설정").
    await page.getByRole('button', { name: '더보기' }).click()
    await page.getByRole('button', { name: '정보 수정' }).click()
    await page.getByLabel('목표수익(원)').fill('')
    // WO-437 (ADR-0182): the reason is required; an empty one is stopped before the request.
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByText('수정 사유를 입력해 주세요.')).toBeVisible()
    await expect(page.getByLabel('수정 사유')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.bodies[`PATCH /crop-cycles/${id}`]).toEqual({ target_harvest_qty: 7000, reason: '작황 반영' }) // still the previous request
    await page.getByLabel('수정 사유').fill('목표 미설정으로 전환')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '수정했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /crop-cycles/${id}`]).toEqual({ target_revenue_amount: null, reason: '목표 미설정으로 전환' })

    // After the plan is confirmed (진행) the targets are locked with the spec's reason.
    await page.getByRole('button', { name: '작업 시작' }).click()
    await page.getByLabel('사유').fill('시작')
    await page.getByRole('button', { name: '작업 시작 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '진행' })).toBeVisible()
    await page.getByRole('button', { name: '더보기' }).click()
    await expect(page.getByRole('button', { name: '정보 수정' })).toBeDisabled()
    await expect(page.getByText('계획 확정 후 수정 불가').first()).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-07-07-E2E: 화면 권한 — 목표수익은 FIELD_WORKER에 미노출(요청 응답에도 없음), 수정은 UPDATE 역할만', async ({ page, browser }) => {
    test.slow() // several browser contexts (one per role) in one case
    const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined })
    const w = await ctx.newPage()
    const wf = await installFakeCycle(w, { role: 'FIELD_WORKER', assignedCycleIds: [C_RICE_RUN] })
    const seen: string[] = []
    w.on('response', async (r) => {
      if (r.url().includes('/api/v1/crop-cycles')) seen.push(await r.text())
    })
    await login(w, detailUrl(C_RICE_RUN))
    await expect(w.getByRole('heading', { level: 1, name: '작형 상세' })).toBeVisible()
    await expect(w.getByLabel('목표수확량(kg)')).toHaveValue('6000')
    await expect(w.getByLabel('목표수익(원)')).toHaveCount(0)
    await expect(w.locator('body')).not.toContainText('12000000')
    await expect(w.getByRole('button', { name: '더보기' })).toHaveCount(0)
    expect(seen.length).toBeGreaterThan(0)
    expect(seen.join('')).not.toContain('target_revenue_amount')
    expect(wf.calls).not.toContain('PATCH /crop-cycles/' + C_RICE_RUN)
    await ctx.close()

    await installFakeCycle(page, { role: 'ACCOUNT_MANAGER' })
    await login(page, detailUrl(C_RICE_RUN))
    await expect(page.getByLabel('목표수익(원)')).toHaveValue('12000000')
    await expect(page.getByRole('button', { name: '더보기' })).toHaveCount(0) // VIEW only: no update action is offered
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-08-04-E2E: 화면 흐름 — SCR-CYCLE-02 (crop_cycle_id 서버 합성·읽기 전용 표시, 하이픈 금지 안내, 핵심 속성은 등록 후 수정 불가)', async ({ page }) => {
    await installFakeCycle(page, { role: 'FARM_MANAGER', hyphenCultivationType: true })
    await go(page, NEW)
    // The format and the hyphen rule are explained before registering (ADR-0050/0159).
    const idBox = page.getByRole('region', { name: '작형 식별자' })
    await expect(idBox).toContainText('연도-필지코드-작물코드-품종코드-재배방식코드-순번')
    await expect(idBox).toContainText('하이픈(-)')
    // A cultivation-type code with a hyphen is refused by the server (400) and shown under its field.
    await fillFive(page, { year: '2032', cultivation: 'DIRECT-DRY' })
    await submitCreate(page)
    await expect(page.getByLabel('재배방식')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText('하이픈(-)을 쓸 수 없습니다').first()).toBeVisible()
    await page.getByLabel('재배방식').selectOption('TRANSPLANT_ECO')
    await submitCreate(page)
    const id = '2032-A01-RICE-SINDONGJIN-TRANSPLANT_ECO-0001'
    await expect(page.getByRole('region', { name: '작형 식별자' })).toContainText(id)
    // Core attributes are read-only after registration, with the guidance to make a new cycle instead.
    for (const l of ['재배연도', '필지', '재배구획', '작물', '품종', '재배방식']) {
      await expect(page.getByLabel(l, { exact: true })).toHaveAttribute('readonly', '')
    }
    await expect(page.getByText('핵심 속성은 등록 후 수정할 수 없습니다').first()).toBeVisible()
    await expect(page.getByText('바꾸려면 새 작형을 만드세요').first()).toBeVisible()
    await expect(page.getByRole('textbox', { name: /식별자/ })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-CYCLE-08-05-E2E: 화면 권한 — 식별자는 조회 권한이 있는 모든 역할에 읽기 전용으로 보이고, 어떤 역할도 수정할 수 없다', async ({ page, browser }) => {
    test.slow() // several browser contexts (one per role) in one case
    for (const role of ALL_ROLES_WITH_VIEW) {
      const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined })
      const p = await ctx.newPage()
      await installFakeCycle(p, { role, assignedCycleIds: [C_RICE_RUN] })
      await login(p, detailUrl(C_RICE_RUN))
      await expect(p.getByRole('region', { name: '작형 식별자' })).toContainText(C_RICE_RUN)
      await expect(p.getByLabel('재배연도')).toHaveAttribute('readonly', '')
      await expect(p.getByRole('textbox', { name: /식별자/ })).toHaveCount(0)
      await ctx.close()
    }
    // A role without CROP_CYCLE_VIEW (platform admin has no farm cycle permission) is turned away.
    await installFakeCycle(page, { role: 'SYS_ADMIN' })
    await login(page, detailUrl(C_RICE_RUN))
    await expect(page).toHaveURL(/\/forbidden/)
  })
})

test.describe('SCR-CYCLE-02 마감·상태 안내 (보조)', () => {
  test('시즌 마감된 작형의 변경은 재오픈 요청 절차 안내로 끝난다 (ADR-0043, 일반 실패 문구 아님)', async ({ page }) => {
    // C_RICE_RUN is IN_PROGRESS and its season is closed.
    await installFakeCycle(page, { role: 'FARM_MANAGER', closedCycleIds: [C_RICE_RUN] })
    await login(page, detailUrl(C_RICE_RUN))
    await page.getByRole('button', { name: '수확 완료' }).click()
    await page.getByLabel('사유').fill('수확')
    await page.getByRole('button', { name: '수확 완료 확정' }).click()
    await expect(page.getByRole('alert')).toContainText('시즌 마감되어')
    await expect(page.getByRole('alert')).toContainText('재오픈 요청')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('작형 중단은 중단(취소)·실패 중 선택하고 사유가 필수이며, 수확 완료된 작형은 사유와 함께 비활성', async ({ page }) => {
    const fake = await installFakeCycle(page, { role: 'FARM_OWNER' })
    await login(page, detailUrl(C_RICE_RUN))
    await page.getByRole('button', { name: '더보기' }).click()
    await page.getByRole('button', { name: '작형 중단' }).click()
    await page.getByRole('radio', { name: '실패' }).check()
    await page.getByRole('button', { name: '작형 중단 확정' }).click()
    await expect(page.getByLabel('사유')).toHaveAttribute('aria-invalid', 'true')
    await page.getByLabel('사유').fill('가뭄으로 실패')
    await page.getByRole('button', { name: '작형 중단 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '실패' })).toBeVisible()
    expect(fake.bodies[`POST /crop-cycles/${C_RICE_RUN}/transitions`]).toEqual({ new_status: 'FAILED', reason: '가뭄으로 실패' })
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText('실패')
    await expect(page.getByText(/읽기 전용/).first()).toBeVisible()

    await go(page, detailUrl(C_ONION_HARV))
    await page.getByRole('button', { name: '더보기' }).click()
    await expect(page.getByRole('button', { name: '작형 중단' })).toBeDisabled()
    await expect(page.getByText(/수확 완료된 작형은 중단할 수 없습니다/).first()).toBeVisible()
  })

  test('빈 목록은 안내와 [작형 만들기]를, 취소된 필지는 선택지에 없다', async ({ page }) => {
    await installFakeCycle(page, { role: 'FARM_MANAGER', cycles: [] })
    await login(page, LIST)
    await expect(page.getByText('등록된 작형이 없습니다')).toBeVisible()
    await expect(page.getByRole('link', { name: '작형 만들기' }).first()).toBeVisible()
    await go(page, NEW)
    const options = await page.getByLabel('필지', { exact: true }).locator('option').evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value))
    expect(options).toContain(F_A01)
    expect(options).toContain(F_A02)
    expect(options).not.toContain(F_A03)
    // The unusable variety is not offered; the provisional one is marked (PD-15).
    await page.getByLabel('작물').selectOption(CROP_RICE)
    const varieties = await page.getByLabel('품종').locator('option').allTextContents()
    expect(varieties.join('|')).toContain('히토메보레(잠정)')
    expect(varieties.join('|')).not.toContain('퇴출품종')
    expect(await page.getByLabel('품종').locator('option').evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value))).toContain(V_HIPUM)
    await expect(page.getByLabel('재배방식').locator('option', { hasText: '일반이앙(잠정)' })).toHaveCount(1)
  })
})
