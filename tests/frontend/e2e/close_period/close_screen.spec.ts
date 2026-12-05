// @trace FR-AUTH-20 FR-AUTH-21 FR-AUTH-22 FR-WORK-09 FR-AUTH-04
// SCR-CLOSE-01 (월마감/시즌마감 처리) and SCR-CLOSE-02 (마감 재오픈 요청/승인), PC. MOCK MODE: the close API, /auth/me and /nav-menu-items are faked at the network
// boundary (support/fakeClose.ts, shaped after the real backend of WO-310 and ADR-0177/0178); login uses the in-repo mock auth adapter. Case ids are the FE
// cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted): SCREEN AUTH-20-06 / 21-04 / 22-14, ROLE AUTH-20-07 / 21-05 / 22-15 (one role per
// test, QA-D-063). "Today" is fixed to 2027-05-10 (Asia/Seoul). The real-backend run is real/close_period.real.ts.
// The WORK-09 cases (closed-period refusal on SCR-WORK-01/02/M-01) live in work09_closed.spec.ts.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, sidebar } from '../menu/support/helpers'
import { C1, C2, C3, C4, FARM, MP_FEB, MP_JAN, MP_MAR, SP3, err, installFakeClose, type FakeClose, type RoleCode } from './support/fakeClose'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
const CLOSE = '/close'
const REOPEN = '/close/reopen'
const region = (page: Page, name: string) => page.getByRole('region', { name })
const monthBox = (page: Page) => region(page, '월 마감')
const seasonBox = (page: Page) => region(page, '시즌 마감')
const flash = (page: Page, text: string | RegExp) => page.getByRole('status').filter({ hasText: text })
const keysOf = (fake: FakeClose, key: string) => fake.keys[key] ?? []
const closeWrites = (fake: FakeClose) => fake.calls.filter((c) => /^POST /.test(c))
const closeCalls = (fake: FakeClose) => fake.calls.filter((c) => /close-|reopen/.test(c))

async function enter(page: Page, role: RoleCode, opts: { permissions?: string[]; url?: string; prep?: boolean } = {}) {
  const fake = await installFakeClose(page, { role, permissions: opts.permissions, prep: opts.prep })
  await login(page, opts.url ?? CLOSE)
  return fake
}
async function showMonth(page: Page, month: string) {
  await page.getByLabel('마감연월', { exact: true }).fill(month)
  await monthBox(page).getByRole('button', { name: '조회' }).click()
  await expect(monthBox(page).getByText(`${month} 월 마감 상태`)).toBeVisible()
}
const seasonRow = (page: Page, cycle: string) => seasonBox(page).getByRole('row').filter({ hasText: cycle })

// ---- SCR-CLOSE-01 month close ---------------------------------------------------------------------------------------------------------------
test.describe('SCR-CLOSE-01 월 마감', () => {
  test('TC-FR-AUTH-20-06-E2E: 화면 흐름 — SCR-CLOSE-01 (Sidebar → 조회 → 확인 창 → 마감 실행 → 마감됨·재오픈 요청 링크)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: '/forbidden' })
    await expandAllGroups(page)
    await sidebar(page).getByRole('link', { name: '마감 관리' }).click()
    await expect(page).toHaveURL(/\/close$/)
    await expect(page.getByRole('heading', { level: 1, name: '월마감·시즌마감' })).toBeVisible()
    // account name until a cycle is chosen (ADR-0062), the default month is the current month in Korea
    await expect(page.getByLabel('작형 맥락')).toContainText('무안 영농조합 1농장')
    await expect(page.getByLabel('마감연월', { exact: true })).toHaveValue('2027-05')
    await expect(monthBox(page).getByText('2027-05 월 마감 상태')).toBeVisible()
    await expect(monthBox(page).getByText('열림', { exact: true })).toBeVisible()
    expect(fake.urls.some((u) => u.startsWith(`/api/v1/farm-businesses/${FARM}/close-status?`) && u.includes('month=2027-05'))).toBe(true)
    // what gets locked is explained before anything is sent
    await expect(monthBox(page).getByRole('list', { name: '마감 시 잠기는 기록' })).toContainText('작업일지')
    await expect(monthBox(page).getByRole('list', { name: '마감 시 잠기는 기록' })).toContainText('판매')

    // the order rule of the server (an earlier month is closed, 2027-04 is not): the server answer is shown, nothing is closed
    await monthBox(page).getByRole('button', { name: '월 마감 실행' }).click()
    await page.getByRole('form', { name: '월 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '이전 월(2027-04)이 마감되지 않아' })).toBeVisible()
    expect(fake.periods.some((p) => p.period_year_month === '2027-05')).toBe(false)

    await showMonth(page, '2027-04')
    await expect(monthBox(page).getByText('열림', { exact: true })).toBeVisible()
    await monthBox(page).getByRole('button', { name: '월 마감 실행' }).click()
    const confirm = page.getByRole('form', { name: '월 마감 확인' })
    await expect(confirm).toContainText('2027-04')
    // closing the dialog sends nothing
    const before = closeWrites(fake).length
    await confirm.getByRole('button', { name: '닫기' }).click()
    await expect(confirm).toHaveCount(0)
    expect(closeWrites(fake)).toHaveLength(before)
    await monthBox(page).getByRole('button', { name: '월 마감 실행' }).click()
    await page.getByRole('form', { name: '월 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
    await expect(flash(page, '2027-04 월을 마감했습니다')).toBeVisible()
    await expect(monthBox(page).getByText('마감됨', { exact: true })).toBeVisible()
    expect(fake.bodies['POST /farm-businesses/farm-1/close-monthly']).toEqual({ period_year_month: '2027-04' })
    const keys = keysOf(fake, `POST /farm-businesses/${FARM}/close-monthly`)
    expect(keys).toHaveLength(2) // the refused 2027-05 attempt and this one: one key per intent
    expect(keys[1]).toMatch(UUID_V4)
    expect(keys[1]).not.toBe(keys[0])
    // a closed month: execute stays visible but disabled with the reason, the reopen request is offered with the period it concerns
    const run = monthBox(page).getByRole('button', { name: '월 마감 실행' })
    await expect(run).toBeDisabled()
    await expect(monthBox(page).getByText('이미 마감된 기간입니다')).toBeVisible()
    const link = monthBox(page).getByRole('link', { name: '재오픈 요청' })
    await expect(link).toHaveAttribute('href', /\/close\/reopen\?close_period_id=c0000000-[0-9a-f-]+&month=2027-04$/)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-20-06-E2E: 연월 검증은 서버로 보내기 전에 막는다 / 마감된 달은 조회만으로 마감됨·재오픈 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await expect(monthBox(page).getByText('2027-05 월 마감 상태')).toBeVisible()
    const statusReads = () => fake.calls.filter((c) => /close-status/.test(c)).length
    const n = statusReads()
    await page.getByLabel('마감연월', { exact: true }).fill('2027-13')
    await monthBox(page).getByRole('button', { name: '조회' }).click()
    await expect(monthBox(page).getByText('연·월을 YYYY-MM 형식으로 입력해 주세요.')).toBeVisible()
    expect(statusReads()).toBe(n)
    await showMonth(page, '2027-03')
    await expect(monthBox(page).getByText('마감됨', { exact: true })).toBeVisible()
    await expect(monthBox(page).getByRole('button', { name: '월 마감 실행' })).toBeDisabled()
    await expect(monthBox(page).getByRole('link', { name: '재오픈 요청' })).toHaveAttribute('href', new RegExp(`close_period_id=${MP_MAR}&month=2027-03$`))
    expect(closeWrites(fake)).toEqual([])
  })

  test('TC-FR-AUTH-20-06-E2E: 화면이 낡아 이미 마감된 달을 마감하면 409 CLOSED_PERIOD — 일반 오류가 아니라 재오픈 요청 안내(링크)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await showMonth(page, '2027-04')
    // somebody else closes 2027-04 meanwhile
    fake.periods.push({ ...fake.periods[0], close_period_id: 'c0000000-0000-4000-8000-0000000000aa', period_year_month: '2027-04' })
    await monthBox(page).getByRole('button', { name: '월 마감 실행' }).click()
    await page.getByRole('form', { name: '월 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
    const guide = page.getByRole('alert').filter({ hasText: '마감된 기간입니다' })
    await expect(guide).toBeVisible()
    await expect(guide).toContainText('재오픈 요청')
    await expect(guide.getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', /\/close\/reopen\?month=2027-04$/)
    await expect(page.getByText(/저장에 실패|권한이 없습니다/)).toHaveCount(0)
    // the screen re-reads the month and now shows it closed
    await expect(monthBox(page).getByText('마감됨', { exact: true })).toBeVisible()
    await expect(monthBox(page).getByRole('button', { name: '월 마감 실행' })).toBeDisabled()
  })

  test('TC-FR-AUTH-20-06-E2E: 응답을 못 받고 다시 누르면 같은 Idempotency-Key로 한 번만 마감 / 두 번 누르기는 한 번만 전송', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await showMonth(page, '2027-04')
    await monthBox(page).getByRole('button', { name: '월 마감 실행' }).click()
    const confirm = page.getByRole('form', { name: '월 마감 확인' })
    fake.dropResponseNext = true // the server closes the month, the answer is lost
    await confirm.getByRole('button', { name: '마감 실행', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있습니다' })).toBeVisible()
    await expect(confirm).toBeVisible() // the dialog stays: the same button can be pressed again
    await confirm.getByRole('button', { name: '마감 실행', exact: true }).click()
    await expect(flash(page, '2027-04 월을 마감했습니다')).toBeVisible()
    const keys = keysOf(fake, `POST /farm-businesses/${FARM}/close-monthly`)
    expect(keys).toHaveLength(2)
    expect(keys[0]).toMatch(UUID_V4)
    expect(keys[1]).toBe(keys[0])
    expect(fake.periods.filter((p) => p.period_year_month === '2027-04')).toHaveLength(1)
    expect(fake.processed).toBe(1) // the replay did not process again
  })

  test('TC-FR-AUTH-20-06-E2E: 더블클릭은 한 번만 전송(진행 중 버튼 비활성)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await showMonth(page, '2027-04')
    await monthBox(page).getByRole('button', { name: '월 마감 실행' }).click()
    const go = page.getByRole('form', { name: '월 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true })
    fake.writeDelayMs = 400
    await go.dblclick()
    await expect(flash(page, '2027-04 월을 마감했습니다')).toBeVisible()
    expect(keysOf(fake, `POST /farm-businesses/${FARM}/close-monthly`)).toHaveLength(1)
  })

  test('TC-FR-AUTH-20-06-E2E: 준비 계정은 월 마감 실행이 사유와 함께 비활성(전송 없음)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { prep: true })
    await expect(monthBox(page).getByText('2027-05 월 마감 상태')).toBeVisible()
    await expect(monthBox(page).getByRole('button', { name: '월 마감 실행' })).toBeDisabled()
    await expect(monthBox(page).getByText('준비 계정에서는 마감을 처리할 수 없습니다')).toBeVisible()
    expect(closeWrites(fake)).toEqual([])
  })
})

// ---- SCR-CLOSE-01 season close --------------------------------------------------------------------------------------------------------------
test.describe('SCR-CLOSE-01 시즌 마감', () => {
  test('TC-FR-AUTH-21-04-E2E: 화면 흐름 — SCR-CLOSE-01 시즌 마감 (작형 목록 → 확인 창에 대상 작형·상태 → 마감 실행 → 시즌 마감됨)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    const rows = seasonBox(page).getByRole('table', { name: '작형 목록' })
    await expect(rows).toBeVisible()
    // only a SETTLED cycle can be closed: the others stay visible but disabled with the reason
    await expect(seasonRow(page, C1).getByRole('button', { name: '시즌 마감' })).toBeEnabled()
    await expect(seasonRow(page, C4).getByRole('button', { name: '시즌 마감' })).toBeEnabled()
    await expect(seasonRow(page, C2).getByRole('button', { name: '시즌 마감' })).toBeDisabled()
    await expect(seasonRow(page, C2)).toContainText('정산완료')
    // a closed season is shown as such and offers the reopen request instead
    await expect(seasonRow(page, C3)).toContainText('시즌 마감됨')
    await expect(seasonRow(page, C3).getByRole('button', { name: '시즌 마감' })).toHaveCount(0)
    await expect(seasonRow(page, C3).getByRole('link', { name: '재오픈 요청' })).toHaveAttribute('href', new RegExp(`close_period_id=${SP3}&crop_cycle_id=${C3}$`))

    await seasonRow(page, C1).getByRole('button', { name: '시즌 마감' }).click()
    const confirm = page.getByRole('form', { name: '시즌 마감 확인' })
    await expect(confirm).toContainText(C1)
    await expect(confirm).toContainText('정산완료')
    // the cycle context header appears once a cycle is chosen (ADR-0062 4th)
    await expect(page.getByLabel('작형 맥락')).toContainText(C1)
    await confirm.getByRole('button', { name: '마감 실행', exact: true }).click()
    await expect(flash(page, `작형 ${C1} 시즌을 마감했습니다`)).toBeVisible()
    await expect(seasonRow(page, C1)).toContainText('시즌 마감됨')
    expect(fake.calls).toContain(`POST /crop-cycles/${C1}/close-season`)
    expect(keysOf(fake, `POST /crop-cycles/${C1}/close-season`)[0]).toMatch(UUID_V4)
    expect(fake.cycles.find((c) => c.crop_cycle_id === C1)?.status).toBe('CLOSED')
    await expect(page.getByLabel('작형 맥락')).toContainText('무안 영농조합 1농장')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-21-04-E2E: 낡은 화면에서 상태가 바뀐 작형 마감은 서버 안내를 보여 주고 목록을 새로 읽는다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await seasonRow(page, C4).getByRole('button', { name: '시즌 마감' }).click()
    fake.cycles.find((c) => c.crop_cycle_id === C4)!.status = 'HARVESTED' // changed behind the screen
    await page.getByRole('form', { name: '시즌 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '정산 완료(SETTLED) 상태의 작형만 시즌 마감할 수 있습니다' })).toBeVisible()
    await expect(seasonRow(page, C4).getByRole('button', { name: '시즌 마감' })).toBeDisabled()
    expect(fake.periods.some((p) => p.crop_cycle_id === C4)).toBe(false)
  })

  test('TC-FR-AUTH-21-04-E2E: 이미 시즌 마감된 작형을 다시 마감하면 CLOSED_PERIOD — 재오픈 요청 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await seasonRow(page, C1).getByRole('button', { name: '시즌 마감' }).click()
    // another session closes it first
    fake.periods.push({ ...fake.periods[3], close_period_id: 'c0000000-0000-4000-8000-0000000000bb', crop_cycle_id: C1 })
    await page.getByRole('form', { name: '시즌 마감 확인' }).getByRole('button', { name: '마감 실행', exact: true }).click()
    const guide = page.getByRole('alert').filter({ hasText: '마감된 기간입니다' })
    await expect(guide).toBeVisible()
    await expect(guide.getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', new RegExp(`crop_cycle_id=${C1}$`))
  })

  test('TC-FR-AUTH-21-04-E2E: 준비 계정은 시즌 마감이 사유와 함께 비활성(전송 없음)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { prep: true })
    await expect(seasonRow(page, C1).getByRole('button', { name: '시즌 마감' })).toBeDisabled()
    await expect(seasonRow(page, C1)).toContainText('준비 계정에서는 마감을 처리할 수 없습니다')
    expect(closeWrites(fake)).toEqual([])
  })
})

// ---- ROLE cases SCR-CLOSE-01 ----------------------------------------------------------------------------------------------------------------
test.describe('SCR-CLOSE-01 역할별 노출', () => {
  test('TC-FR-AUTH-20-07-E2E: FARM_MANAGER — 메뉴·화면은 보이지만 월 마감 실행은 숨김(대표자 안내), 마감된 달은 재오픈 요청 가능', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: '/forbidden' })
    await expandAllGroups(page)
    await sidebar(page).getByRole('link', { name: '마감 관리' }).click()
    await expect(page.getByRole('heading', { level: 1, name: '월마감·시즌마감' })).toBeVisible()
    await expect(monthBox(page).getByText('2027-05 월 마감 상태')).toBeVisible()
    await expect(page.getByRole('button', { name: '월 마감 실행' })).toHaveCount(0)
    await expect(monthBox(page).getByText('월 마감은 농장 대표자(FARM_OWNER)만 실행할 수 있습니다')).toBeVisible()
    await showMonth(page, '2027-03')
    await expect(monthBox(page).getByRole('link', { name: '재오픈 요청' })).toBeVisible()
    expect(closeWrites(fake)).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  for (const role of ['FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN'] as RoleCode[]) {
    test(`TC-FR-AUTH-20-07-E2E: ${role} — 메뉴 비노출, 직접 URL 진입 차단, 마감 API 요청 0`, async ({ page }) => {
      const fake = await enter(page, role, { url: '/forbidden' })
      await expandAllGroups(page)
      await expect(sidebar(page).getByRole('link', { name: '마감 관리' })).toHaveCount(0)
      await expect(sidebar(page).getByText('마감 관리')).toHaveCount(0)
      // direct URL entry (in-app navigation keeps the in-memory session)
      await page.evaluate((to) => {
        history.pushState({}, '', to)
        window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
      }, CLOSE)
      await expect(page).toHaveURL(/\/forbidden/)
      expect(closeCalls(fake)).toEqual([])
      expect(fake.calls.filter((c) => /crop-cycles/.test(c))).toEqual([])
    })
  }

  test('TC-FR-AUTH-21-05-E2E: FARM_MANAGER — 시즌 마감 실행은 숨김, 시즌 마감된 작형의 재오픈 요청만 가능', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await expect(seasonBox(page).getByRole('table', { name: '작형 목록' })).toBeVisible()
    await expect(seasonBox(page).getByRole('button', { name: '시즌 마감' })).toHaveCount(0)
    await expect(seasonBox(page).getByText('시즌 마감은 농장 대표자(FARM_OWNER)만 실행할 수 있습니다')).toBeVisible()
    await expect(seasonRow(page, C3).getByRole('link', { name: '재오픈 요청' })).toBeVisible()
    await expect(seasonRow(page, C1).getByRole('link', { name: '재오픈 요청' })).toHaveCount(0)
    expect(closeWrites(fake)).toEqual([])
  })

  test('TC-FR-AUTH-21-05-E2E: 권한 목록에 CLOSE_PERIOD_CLOSE 가 없으면(대표자 역할이라도) 시즌 마감 버튼이 없다 — UI 는 서버 권한을 따른다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { permissions: ['CLOSE_PERIOD_REOPEN_REQUEST', 'CROP_CYCLE_VIEW'] })
    await expect(seasonBox(page).getByRole('table', { name: '작형 목록' })).toBeVisible()
    await expect(page.getByRole('button', { name: /시즌 마감|월 마감 실행/ })).toHaveCount(0)
    expect(closeWrites(fake)).toEqual([])
  })
})

// ---- SCR-CLOSE-02 ---------------------------------------------------------------------------------------------------------------------------
const listBox = (page: Page) => region(page, '재오픈 요청 목록')
const detailBox = (page: Page) => region(page, '재오픈 요청 상세')
const requestForm = (page: Page) => page.getByRole('form', { name: '재오픈 요청 작성' })
const pick = async (page: Page, label: string) => {
  await listBox(page).getByRole('button', { name: label, exact: true }).click()
  await expect(detailBox(page).getByRole('heading', { level: 2, name: new RegExp(label) })).toBeVisible()
}

test.describe('SCR-CLOSE-02 재오픈 요청/승인', () => {
  test('TC-FR-AUTH-22-14-E2E: 화면 흐름 — SCR-CLOSE-02 승인 (목록 → 상세 → 사유 필수 → 재오픈 승인 → 목록에서 사라짐, 반려·취소 버튼 없음)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: REOPEN })
    await expect(page.getByRole('heading', { level: 1, name: '마감 재오픈 요청·승인' })).toBeVisible()
    await expect(listBox(page).getByRole('row')).toHaveCount(3) // header + 2 waiting requests
    expect(fake.urls.some((u) => u.startsWith('/api/v1/close-periods/reopen-requests?') && u.includes(`farm_business_id=${FARM}`) && u.includes('status=REQUESTED'))).toBe(true)
    await pick(page, '2027-02')
    await expect(detailBox(page)).toContainText('2월 매출 정정 필요')
    await expect(detailBox(page)).toContainText('월 마감')
    // no reject / cancel of a request exists (decision 2026-09-30)
    await expect(page.getByRole('button', { name: /반려|거절|요청 취소|삭제/ })).toHaveCount(0)
    // the approval needs a reason: refused on the client, nothing sent
    await detailBox(page).getByRole('button', { name: '재오픈 승인' }).click()
    await expect(detailBox(page).getByText('승인 사유를 입력해 주세요.')).toBeVisible()
    expect(closeWrites(fake)).toEqual([])
    await detailBox(page).getByLabel('승인 사유').fill('2월 매출 정정 승인')
    await detailBox(page).getByRole('button', { name: '재오픈 승인' }).click()
    await expect(flash(page, '재오픈을 승인했습니다')).toBeVisible()
    await expect(flash(page, '재오픈을 승인했습니다').getByRole('link', { name: '작업일지 정정 화면으로 이동' })).toHaveAttribute('href', '/work-logs')
    expect(fake.bodies[`POST /close-periods/${MP_FEB}/reopen`]).toEqual({ reason: '2월 매출 정정 승인' })
    expect(keysOf(fake, `POST /close-periods/${MP_FEB}/reopen`)).toHaveLength(1)
    expect(keysOf(fake, `POST /close-periods/${MP_FEB}/reopen`)[0]).toMatch(UUID_V4)
    await expect(listBox(page).getByRole('row')).toHaveCount(2)
    await expect(listBox(page).getByRole('button', { name: '2027-02', exact: true })).toHaveCount(0)
    expect(fake.periods.find((p) => p.close_period_id === MP_FEB)?.is_active).toBe(false)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-22-14-E2E: 본인이 올린 요청은 상세 패널의 재오픈 승인이 사유와 함께 비활성(ADR-0102)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: REOPEN })
    await pick(page, '2027-01')
    const approve = detailBox(page).getByRole('button', { name: '재오픈 승인' })
    await expect(approve).toBeDisabled()
    await expect(detailBox(page).getByText('요청자 본인은 같은 요청을 승인할 수 없습니다')).toBeVisible()
    expect(closeWrites(fake)).toEqual([])
  })

  test('TC-FR-AUTH-22-14-E2E: 승인 응답을 못 받고 다시 누르면 같은 Idempotency-Key, 새 승인은 새 키', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: REOPEN })
    await pick(page, '2027-02')
    await detailBox(page).getByLabel('승인 사유').fill('승인')
    fake.dropResponseNext = true
    await detailBox(page).getByRole('button', { name: '재오픈 승인' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있습니다' })).toBeVisible()
    await expect(detailBox(page).getByLabel('승인 사유')).toHaveValue('승인')
    await detailBox(page).getByRole('button', { name: '재오픈 승인' }).click()
    await expect(flash(page, '재오픈을 승인했습니다')).toBeVisible()
    const keys = keysOf(fake, `POST /close-periods/${MP_FEB}/reopen`)
    expect(keys).toHaveLength(2)
    expect(keys[1]).toBe(keys[0])
    expect(fake.processed).toBe(1)
  })

  test('TC-FR-AUTH-22-14-E2E: 이미 승인된 요청은 409 안내 후 목록을 새로 읽는다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: REOPEN })
    await pick(page, '2027-02')
    // approved by someone else meanwhile
    const p = fake.periods.find((x) => x.close_period_id === MP_FEB)!
    p.is_active = false
    await detailBox(page).getByLabel('승인 사유').fill('승인')
    await detailBox(page).getByRole('button', { name: '재오픈 승인' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '승인할 재오픈 요청이 없습니다' })).toBeVisible()
    await expect(listBox(page).getByRole('button', { name: '2027-02', exact: true })).toHaveCount(0)
  })

  test('TC-FR-AUTH-22-14-E2E: 재오픈 요청 작성 — SCR-CLOSE-01 링크로 들어오면 대상 기간은 읽기 전용, 사유 필수, 등록 후 목록에 나타남(FARM_MANAGER)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await showMonth(page, '2027-03')
    await monthBox(page).getByRole('link', { name: '재오픈 요청' }).click()
    await expect(page).toHaveURL(/\/close\/reopen\?/)
    const form = requestForm(page)
    await expect(form).toBeVisible()
    await expect(form.getByText('2027-03 월 마감')).toBeVisible()
    await expect(form.getByLabel('대상 연월')).toHaveCount(0) // read-only: decided at the entry point
    await form.getByRole('button', { name: '요청 등록' }).click()
    await expect(form.getByText('재오픈 사유를 입력해 주세요.')).toBeVisible()
    expect(closeWrites(fake)).toEqual([])
    await form.getByLabel('재오픈 사유').fill('3월 인건비 누락 입력')
    await form.getByRole('button', { name: '요청 등록' }).click()
    await expect(flash(page, '재오픈 요청을 등록했습니다')).toBeVisible()
    expect(fake.bodies[`POST /close-periods/${MP_MAR}/reopen-requests`]).toEqual({ reason: '3월 인건비 누락 입력' })
    expect(keysOf(fake, `POST /close-periods/${MP_MAR}/reopen-requests`)[0]).toMatch(UUID_V4)
    await expect(listBox(page).getByRole('button', { name: '2027-03', exact: true })).toBeVisible()
    // the manager sees the request but has no approve button (approval = FARM_OWNER / SYS_ADMIN)
    await pick(page, '2027-03')
    await expect(detailBox(page).getByRole('button', { name: '재오픈 승인' })).toHaveCount(0)
    await expect(detailBox(page).getByText('재오픈 승인은 농장 대표자(FARM_OWNER)만 할 수 있습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-22-14-E2E: 이미 요청된 기간에 다시 요청하면 서버 안내(대기 중인 요청 있음)를 보여 준다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: `${REOPEN}?close_period_id=${MP_FEB}&month=2027-02` })
    const form = requestForm(page)
    await expect(form.getByText('2027-02 월 마감')).toBeVisible()
    await form.getByLabel('재오픈 사유').fill('다시 요청')
    await form.getByRole('button', { name: '요청 등록' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '이미 승인 대기 중인 재오픈 요청이 있습니다' })).toBeVisible()
    await expect(form.getByLabel('재오픈 사유')).toHaveValue('다시 요청')
    expect(fake.periods.find((p) => p.close_period_id === MP_FEB)?.reopen_requested_by).not.toBe(undefined)
  })

  test('TC-FR-AUTH-22-14-E2E: 대상 없이 들어오면 마감 유형·대상을 고르고 확인한 뒤 요청한다(시즌 마감 재오픈)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: REOPEN })
    await page.getByRole('button', { name: '재오픈 요청 작성' }).click()
    const form = requestForm(page)
    await form.getByLabel('마감 유형').selectOption('SEASON_CLOSE')
    await form.getByLabel('대상 작형').selectOption(C3)
    await form.getByRole('button', { name: '대상 확인' }).click()
    await expect(form.getByText(`${C3} 시즌 마감`)).toBeVisible()
    await form.getByLabel('재오픈 사유').fill('2026 시즌 수확량 정정')
    await form.getByRole('button', { name: '요청 등록' }).click()
    await expect(flash(page, '재오픈 요청을 등록했습니다')).toBeVisible()
    expect(fake.bodies[`POST /close-periods/${SP3}/reopen-requests`]).toEqual({ reason: '2026 시즌 수확량 정정' })
    // a month that is not closed cannot be requested: said before anything is sent
    await page.getByRole('button', { name: '재오픈 요청 작성' }).click()
    const f2 = requestForm(page)
    await f2.getByLabel('마감 유형').selectOption('MONTHLY_CLOSE')
    await f2.getByLabel('대상 연월').fill('2027-04')
    await f2.getByRole('button', { name: '대상 확인' }).click()
    await expect(f2.getByText('마감되지 않은 기간입니다')).toBeVisible()
    await expect(f2.getByRole('button', { name: '요청 등록' })).toHaveCount(0)
  })

  test('TC-FR-AUTH-22-14-E2E: 재오픈한 시즌 마감은 작형이 정산 완료로 돌아와 SCR-CLOSE-01 에서 다시 시즌 마감할 수 있다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: REOPEN })
    // a request on the season close of C3 by another user
    const sp = fake.periods.find((p) => p.close_period_id === SP3)!
    sp.reopen_requested_at = '2027-04-07T01:00:00+00:00'
    sp.reopen_requested_by = '00000000-0000-4000-8000-0000000000f2'
    sp.reopen_request_reason = '시즌 수확량 정정'
    await page.reload()
    await login(page, REOPEN)
    await pick(page, C3)
    await detailBox(page).getByLabel('승인 사유').fill('정정 승인')
    await detailBox(page).getByRole('button', { name: '재오픈 승인' }).click()
    await expect(flash(page, '재오픈을 승인했습니다')).toBeVisible()
    expect(fake.cycles.find((c) => c.crop_cycle_id === C3)?.status).toBe('SETTLED')
  })
})

test.describe('SCR-CLOSE-02 역할별 노출', () => {
  test('TC-FR-AUTH-22-15-E2E: FARM_MANAGER — 요청 작성·목록은 보이고 승인은 숨김(대표자 안내), 반려·취소 버튼 없음', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: REOPEN })
    await expect(page.getByRole('button', { name: '재오픈 요청 작성' })).toBeVisible()
    await pick(page, '2027-02')
    await expect(detailBox(page).getByRole('button', { name: '재오픈 승인' })).toHaveCount(0)
    await expect(detailBox(page).getByText('재오픈 승인은 농장 대표자(FARM_OWNER)만 할 수 있습니다')).toBeVisible()
    await expect(page.getByRole('button', { name: /반려|거절|요청 취소|삭제/ })).toHaveCount(0)
    expect(closeWrites(fake)).toEqual([])
  })

  test('TC-FR-AUTH-22-15-E2E: SYS_ADMIN — 화면은 열리지만 요청 목록 조회 권한이 없어 목록을 요청하지 않고 안내만 보인다(승인 가능 역할)', async ({ page }) => {
    const fake = await enter(page, 'SYS_ADMIN', { url: '/forbidden' })
    await page.evaluate((to) => {
      history.pushState({}, '', to)
      window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
    }, REOPEN)
    await expect(page.getByRole('heading', { level: 1, name: '마감 재오픈 요청·승인' })).toBeVisible()
    await expect(page.getByText('재오픈 요청 목록은 요청 권한')).toBeVisible()
    await expect(page.getByRole('button', { name: '재오픈 요청 작성' })).toHaveCount(0)
    expect(fake.calls.filter((c) => /reopen-requests/.test(c))).toEqual([])
  })

  for (const role of ['FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT'] as RoleCode[]) {
    test(`TC-FR-AUTH-22-15-E2E: ${role} — 직접 URL 진입 차단, 마감 API 요청 0`, async ({ page }) => {
      const fake = await enter(page, role, { url: '/forbidden' })
      await page.evaluate((to) => {
        history.pushState({}, '', to)
        window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
      }, `${REOPEN}?month=2027-03`)
      await expect(page).toHaveURL(/\/forbidden/)
      expect(closeCalls(fake)).toEqual([])
    })
  }

  test('TC-FR-AUTH-22-15-E2E: 서버가 403(승인 권한 없음)을 돌려주면 일반 오류가 아니라 권한 안내 문구를 보여 준다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: REOPEN })
    await pick(page, '2027-02')
    await detailBox(page).getByLabel('승인 사유').fill('승인')
    fake.failNext = err(403, 'PERMISSION_DENIED', '이 작업을 할 권한이 없습니다.')
    await detailBox(page).getByRole('button', { name: '재오픈 승인' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '이 작업을 할 권한이 없습니다' })).toBeVisible()
    await expect(listBox(page).getByRole('button', { name: '2027-02', exact: true })).toBeVisible()
  })
})
