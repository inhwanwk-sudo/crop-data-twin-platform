// @trace FR-SETTLE-01 FR-SETTLE-02 FR-SETTLE-03 FR-SETTLE-04 FR-SETTLE-05 FR-SETTLE-06 FR-AUTH-04
// SCR-SETTLE-01 (정산 확정 / 정산 취소) and SCR-SETTLE-02 (입금 기록 / 미수금 / 입금 정정·취소).
// MOCK MODE: the settlement API, the approval list, /auth/me and /nav-menu-items are faked at the network boundary (support/fakeSettle.ts, shaped after the real
// backend of WO-306/307); login uses the in-repo mock auth adapter. Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17
// re-targeted): SCREEN cases SETTLE-01-06 / 02-06 / 03-04 / 04-05 / 05-07 / 06-15 and ROLE cases SETTLE-01-07 / 02-07 / 03-05 / 04-06 / 05-08 / 06-16
// (one role per test, QA-D-063). "Today" is fixed to 2027-05-10 (Asia/Seoul). The real-backend run is real/settlement.real.ts.
import { test, expect, type Locator, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, sidebar } from '../menu/support/helpers'
import {
  C1, FARM, installFakeSettle, P1, P2, SALE_A, SALE_B, ST_APRIL, ST_CANCELLED, ST_EMPTY, ST_PAID, ST_PART, ST_PENDING, TODAY,
  type FakeSettle, type RoleCode,
} from './support/fakeSettle'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
const CONFIRM = '/settlements'
const PAYMENTS = '/settlements/payments'
const region = (page: Page, name: string) => page.getByRole('region', { name })
const list = (page: Page) => region(page, '정산 목록')
const detail = (page: Page) => region(page, '정산 상세')
const payList = (page: Page) => region(page, '정산별 미수금')
const payDetail = (page: Page) => region(page, '입금 상세')
const history = (page: Page) => region(page, '입금 이력')
const flash = (page: Page, text: string | RegExp) => page.getByRole('status').filter({ hasText: text })
const keysOf = (fake: FakeSettle, key: string) => fake.keys[key] ?? []
const money = (n: number) => n.toLocaleString('ko-KR')
const settleCalls = (fake: FakeSettle) => fake.calls.filter((c) => /\/(approvals|settlements|payments|sales-logs)/.test(c))
const writeCalls = (fake: FakeSettle) => fake.calls.filter((c) => !c.startsWith('GET'))

interface Entered {
  permissions?: string[]
  url?: string
  prep?: boolean
  /** The account type /auth/me reports when it differs from the server's (a session behind the server). */
  meType?: string
  /** Runs after the fake is installed and before the login (change the server state the first load sees). */
  setup?: (fake: FakeSettle) => void
}
async function enter(page: Page, role: RoleCode, opts: Entered = {}) {
  const fake = await installFakeSettle(page, { role, permissions: opts.permissions, prep: opts.prep, meType: opts.meType })
  opts.setup?.(fake)
  await login(page, opts.url ?? CONFIRM)
  return fake
}
const confirmUrl = (id: string) => `${CONFIRM}?settlement_id=${id}`
const payUrl = (id: string) => `${PAYMENTS}?settlement_id=${id}`
async function pickPending(page: Page, buyer: string) {
  await list(page).getByRole('button', { name: new RegExp(`정산 확정 대기 - ${buyer}`) }).click()
  await expect(detail(page).getByRole('heading', { level: 2, name: new RegExp(buyer) })).toBeVisible()
}
async function fillDeductions(form: Locator, v: { commission?: string; transport?: string; other?: string }) {
  if (v.commission !== undefined) await form.getByLabel('수수료(원)', { exact: true }).fill(v.commission)
  if (v.transport !== undefined) await form.getByLabel('운송비(원)', { exact: true }).fill(v.transport)
  if (v.other !== undefined) await form.getByLabel('기타공제액(원)', { exact: true }).fill(v.other)
}
async function openPaymentForm(page: Page) {
  await payDetail(page).getByRole('button', { name: '입금 기록', exact: true }).click()
  return page.getByRole('form', { name: '입금 기록' })
}
async function rowAction(page: Page, rowText: RegExp, action: string) {
  const row = history(page).getByRole('row', { name: rowText })
  await row.getByRole('button', { name: '더보기' }).click()
  await row.getByRole('button', { name: action, exact: true }).click()
}

// ---- SCR-SETTLE-01 -----------------------------------------------------------------------------------------------------------------------------
test.describe('SCR-SETTLE-01 정산 확정', () => {
  test('TC-FR-SETTLE-01-06-E2E: 화면 흐름 — SCR-SETTLE-01 (Sidebar → 정산 대기 목록 → 상세 → 공제 입력 → 정산 확정, 같은 동작은 한 번만)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: '/forbidden' })
    await expandAllGroups(page)
    await sidebar(page).getByRole('link', { name: '정산 관리' }).click()
    await expect(page).toHaveURL(/\/settlements$/)
    await expect(page.getByRole('heading', { level: 1, name: '정산 확정' })).toBeVisible()
    // account context only before a cycle filter is picked (ADR-0062)
    await expect(page.getByLabel('작형 맥락')).toHaveText('무안 영농조합 1농장')
    expect(fake.urls.some((u) => u.startsWith('/api/v1/approvals/pending?') && u.includes('type=SETTLEMENT_CONFIRM'))).toBe(true)
    for (const h of ['작형', '대상 판매', '판매금액', '정산금액', '상태']) await expect(list(page).getByRole('columnheader', { name: h, exact: true })).toBeAttached()
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toContainText('2,000,000')
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toContainText('대기')
    await expect(list(page).getByRole('row', { name: /목포공판장/ })).toHaveCount(0) // the sale the user confirmed himself is not offered (BMD-0017)

    await pickPending(page, '대구청과')
    await expect(detail(page)).toContainText('2,000,000')
    await detail(page).getByRole('button', { name: '정산 확정', exact: true }).click()
    const form = page.getByRole('form', { name: '정산 확정' })
    // required deductions are checked before anything is sent
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(form.getByText('수수료를 입력해 주세요.')).toBeVisible()
    await expect(form.getByText('운송비를 입력해 주세요.')).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    await fillDeductions(form, { commission: '400,000', transport: '100,000' })
    await expect(form.getByText('예상 정산금액: 1,500,000원')).toBeVisible()
    fake.writeDelayMs = 500
    await form.getByRole('button', { name: '확정', exact: true }).dblclick()
    await expect(flash(page, '정산을 확정했습니다')).toBeVisible()
    expect(fake.calls.filter((c) => c === `POST /sales-logs/${SALE_A}/settlement`)).toHaveLength(1) // a double click is one request
    expect(fake.bodies[`POST /sales-logs/${SALE_A}/settlement`]).toEqual({ commission_amount: 400000, transport_cost_amount: 100000, other_deduction_amount: 0 })
    expect(keysOf(fake, `POST /sales-logs/${SALE_A}/settlement`)[0]).toMatch(UUID_V4)
    // the list now shows the confirmed settlement with the server's amount, the sale is no longer waiting
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toContainText('확정')
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toContainText('1,500,000')
    await expect(detail(page)).toContainText(/정산금액\s*1,500,000원/)
    await expect(detail(page)).toContainText(/미수금\s*1,500,000원/)
    await expect(detail(page).getByRole('button', { name: '정산 확정', exact: true })).toHaveCount(0)
    await expect(detail(page).getByRole('link', { name: '입금 기록' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SETTLE-01-06-E2E: 공제 합계가 판매금액을 넘으면 보내지 않고 안내 / 서버 422는 필드 아래에 표시', async ({ page }) => {
    const fake = await enter(page, 'ACCOUNT_MANAGER')
    await pickPending(page, '대구청과')
    await detail(page).getByRole('button', { name: '정산 확정', exact: true }).click()
    const form = page.getByRole('form', { name: '정산 확정' })
    await fillDeductions(form, { commission: '1,500,000', transport: '600,000' })
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(form.getByText('공제 합계가 판매금액을 넘을 수 없습니다.')).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    await fillDeductions(form, { commission: '-1', transport: 'abc' })
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(form.getByText('수수료는 0 이상의 숫자로 입력해 주세요.')).toBeVisible()
    await expect(form.getByText('운송비는 0 이상의 숫자로 입력해 주세요.')).toBeVisible()
    // the server still decides: its 422 lands under the field and the input stays
    await fillDeductions(form, { commission: '100,000', transport: '0' })
    fake.failNext = { status: 422, body: { error_code: 'UNPROCESSABLE', message: '공제 합계가 판매금액을 넘습니다', field_errors: [{ field: 'other_deduction_amount', code: 'exceeds_sales_amount', message: '서버: 공제 합계 초과' }], correlation_id: 'x' } }
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(form.getByText('서버: 공제 합계 초과')).toBeVisible()
    await expect(form.getByLabel('수수료(원)')).toHaveValue('100,000')
    expect(keysOf(fake, `POST /sales-logs/${SALE_A}/settlement`)).toHaveLength(1)
  })

  test('TC-FR-SETTLE-01-06-E2E: 응답을 못 받고 다시 누르면 같은 Idempotency-Key로 한 번만 확정 / 거절 뒤 새 시도는 새 키 / 마감 월은 재오픈 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickPending(page, '대구청과')
    await detail(page).getByRole('button', { name: '정산 확정', exact: true }).click()
    const form = page.getByRole('form', { name: '정산 확정' })
    await fillDeductions(form, { commission: '100,000', transport: '50,000', other: '0' })
    fake.dropResponseNext = true // the server stores the settlement, the answer is lost
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있습니다' })).toBeVisible()
    await expect(form.getByLabel('수수료(원)')).toHaveValue('100,000')
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(flash(page, '정산을 확정했습니다')).toBeVisible()
    const keys = keysOf(fake, `POST /sales-logs/${SALE_A}/settlement`)
    expect(keys).toHaveLength(2)
    expect(keys[0]).toMatch(UUID_V4)
    expect(keys[1]).toBe(keys[0])
    expect(fake.settlements.filter((s) => s.sales_log_id === SALE_A)).toHaveLength(1)

    // April is closed: the sale of 무안농협 was sold in April, the guide names the sold-date month and the reopen request
    fake.closedMonths.push('2027-04')
    await pickPending(page, '무안농협')
    await detail(page).getByRole('button', { name: '정산 확정', exact: true }).click()
    const f2 = page.getByRole('form', { name: '정산 확정' })
    await fillDeductions(f2, { commission: '10,000', transport: '0' })
    await f2.getByRole('button', { name: '확정', exact: true }).click()
    const closed = page.getByRole('alert').filter({ hasText: '마감된 기간' })
    await expect(closed).toBeVisible()
    await expect(closed).toContainText('판매일')
    await expect(closed).toContainText('재오픈')
    await expect(f2.getByLabel('수수료(원)')).toHaveValue('10,000')
    // the rejected action ended: the next try is a new action with a new key
    fake.closedMonths.length = 0
    await f2.getByRole('button', { name: '확정', exact: true }).click()
    await expect(flash(page, '정산을 확정했습니다')).toBeVisible()
    const k2 = keysOf(fake, `POST /sales-logs/${SALE_B}/settlement`)
    expect(k2).toHaveLength(2)
    expect(k2[1]).not.toBe(k2[0])
  })

  test('TC-FR-SETTLE-01-06-E2E: 필터(작형·정산 상태)·번호로 연 정산·빈 상태', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: confirmUrl(ST_PART) })
    // opened by number: the settlement is read from the server and shown with its server amounts
    await expect(detail(page)).toContainText('확정')
    await expect(detail(page)).toContainText(/정산금액\s*1,500,000원/)
    await expect(detail(page)).toContainText(/입금 합계\s*1,000,000원/)
    await expect(detail(page)).toContainText(/미수금\s*500,000원/)
    expect(fake.calls).toContain(`GET /settlements/${ST_PART}`)
    // status filter works on the loaded rows
    await page.getByLabel('정산 상태', { exact: true }).selectOption('PENDING')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toBeVisible()
    await expect(list(page).getByRole('row', { name: /청주농협/ })).toHaveCount(0)
    expect(fake.urls.some((u) => u.startsWith(`/api/v1/farm-businesses/${FARM}/settlements?`) && u.includes('status=PENDING'))).toBe(true) // the status filter is the server's
    await page.getByLabel('정산 상태', { exact: true }).selectOption('CONFIRMED')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(list(page).getByRole('row', { name: /대구청과/ })).toHaveCount(0)
    await expect(list(page).getByRole('row', { name: /청주농협/ })).toBeVisible()
    expect(fake.urls.some((u) => u.startsWith(`/api/v1/farm-businesses/${FARM}/settlements?`) && u.includes('status=CONFIRMED'))).toBe(true)
    // cycle filter: context header turns into the cycle
    await page.getByLabel('정산 상태', { exact: true }).selectOption('')
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(page.getByLabel('작형 맥락')).toContainText(C1)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/approvals/pending?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    expect(fake.urls.some((u) => u.startsWith(`/api/v1/farm-businesses/${FARM}/settlements?`) && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
  })

  test('TC-FR-SETTLE-01-06-E2E: 정산 대기 건이 없으면 빈 상태 안내', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER', { setup: (f) => { f.pending.length = 0; f.settlements.length = 0 } }) // nothing waits and the server list is empty too (WO-330: the list is the server's)
    await expect(page.getByText('정산 대기 건이 없습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SETTLE-01-06-E2E: 준비 계정은 정산 확정 비활성+사유(/auth/me 계정 유형) / 세션이 뒤처진 계정은 서버 403 사유', async ({ page }) => {
    const owner = await enter(page, 'FARM_OWNER', { prep: true })
    await pickPending(page, '대구청과')
    await expect(detail(page).getByRole('button', { name: '정산 확정', exact: true })).toBeDisabled()
    await expect(detail(page)).toContainText('준비 계정에서는 정산을 처리할 수 없습니다')
    expect(writeCalls(owner)).toEqual([])
  })

  test('TC-FR-SETTLE-01-06-E2E: 준비 계정 정보가 오래된 세션은 서버의 403 사유를 그대로 보여 준다', async ({ page }) => {
    // the session still says it is a formal account (meType) while the server already refuses: the server's reason is shown as it is
    const fake = await enter(page, 'ACCOUNT_MANAGER', { permissions: ['SALES_VIEW', 'SETTLEMENT_VIEW', 'SETTLEMENT_CONFIRM', 'SETTLEMENT_CREATE'], prep: true, meType: 'INDIVIDUAL_FARMER' })
    await pickPending(page, '대구청과')
    await detail(page).getByRole('button', { name: '정산 확정', exact: true }).click()
    const form = page.getByRole('form', { name: '정산 확정' })
    await fillDeductions(form, { commission: '1,000', transport: '0' })
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '준비 계정에서는 정산·입금을 처리할 수 없습니다' })).toBeVisible()
    expect(keysOf(fake, `POST /sales-logs/${SALE_A}/settlement`)).toHaveLength(1)
  })

  test('TC-FR-SETTLE-04-05-E2E: 화면 흐름 — SCR-SETTLE-01 (판매 확정자 본인은 정산 확정 비활성+사유, 서버 403은 사유 그대로, 정산 확정자 기록)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { setup: (f) => { f.listOwn = true } })
    // the sale the signed-in user confirmed is listed here only because the fake was told to (the real server leaves it out); the screen still refuses
    await pickPending(page, '목포공판장')
    await expect(detail(page)).toContainText('판매 확정자')
    await expect(detail(page)).toContainText('본인')
    await expect(detail(page).getByRole('button', { name: '정산 확정', exact: true })).toBeDisabled()
    await expect(detail(page)).toContainText('판매를 확정한 본인은 정산을 확정할 수 없습니다')
    expect(writeCalls(fake)).toEqual([])

    // somebody else's sale: enabled; settlement confirmer is recorded as the signed-in user, a different actor than the sale confirmer
    await pickPending(page, '대구청과')
    await expect(detail(page)).toContainText('다른 사용자')
    await detail(page).getByRole('button', { name: '정산 확정', exact: true }).click()
    const form = page.getByRole('form', { name: '정산 확정' })
    await fillDeductions(form, { commission: '0', transport: '0' })
    // the server still judges: a 403 of the separation rule (e.g. the sale was re-confirmed by this user on another screen) is shown as it is
    fake.failNext = { status: 403, body: { error_code: 'PERMISSION_DENIED', message: '판매 확정자와 정산 확정자는 같은 사람일 수 없습니다.', field_errors: [], correlation_id: 'x' } }
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '판매 확정자와 정산 확정자는 같은 사람일 수 없습니다' })).toBeVisible()
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(flash(page, '정산을 확정했습니다')).toBeVisible()
    await expect(detail(page)).toContainText('정산 확정자')
    await expect(detail(page)).toContainText('본인')
    expect(fake.settlements.find((s) => s.sales_log_id === SALE_A)?.approved_by).toBe('00000000-0000-4000-8000-0000000000f1')
    expect(fake.calls.filter((c) => c.endsWith('/confirm'))).toEqual([]) // this screen never confirms a sale
    // the 403 ended that action (a rejected attempt is not stored), so the second press carried its own new key
    const sentKeys = keysOf(fake, `POST /sales-logs/${SALE_A}/settlement`)
    expect(sentKeys).toHaveLength(2)
    expect(sentKeys[1]).not.toBe(sentKeys[0])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SETTLE-05-07-E2E: 화면 흐름 — SCR-SETTLE-01 (정산 취소: 사유 필수, 삭제 버튼 없음, 취소 건 읽기 전용, 같은 동작은 한 번만)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: confirmUrl(ST_EMPTY) })
    await expect(detail(page)).toContainText('확정')
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    await detail(page).getByRole('button', { name: '정산 취소', exact: true }).click()
    const form = page.getByRole('form', { name: '정산 취소' })
    await expect(form).toContainText('삭제가 아닙니다')
    await form.getByRole('button', { name: '정산 취소 실행' }).click()
    await expect(form.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    await form.getByLabel('취소 사유').fill('수수료 오기입')
    fake.writeDelayMs = 500
    await form.getByRole('button', { name: '정산 취소 실행' }).dblclick()
    await expect(flash(page, '정산을 취소했습니다')).toBeVisible()
    expect(fake.calls.filter((c) => c === `POST /settlements/${ST_EMPTY}/cancel`)).toHaveLength(1)
    expect(fake.bodies[`POST /settlements/${ST_EMPTY}/cancel`]).toEqual({ reason: '수수료 오기입' })
    expect(keysOf(fake, `POST /settlements/${ST_EMPTY}/cancel`)[0]).toMatch(UUID_V4)
    expect(fake.settlements.find((s) => s.settlement_log_id === ST_EMPTY)?.approval_status).toBe('CANCELLED')
    // cancelled = read only: no action buttons, status shown as text
    await expect(detail(page)).toContainText('취소')
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toHaveCount(0)
    await expect(detail(page).getByRole('button', { name: '정산 확정', exact: true })).toHaveCount(0)
    await expect(detail(page).getByRole('link', { name: '입금 기록' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SETTLE-05-07-E2E: 입금이 있으면 정산 취소 비활성+사유 / 그 사이 입금이 생기면 서버 409의 다음 행동 안내 / 이미 취소됨·마감 월', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: confirmUrl(ST_PART) })
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toBeDisabled()
    await expect(detail(page)).toContainText('입금 취소 후 가능')

    // a payment appears on another screen after this one loaded: the server's 409 CONFLICT names the next step and the panel reloads
    await login(page, confirmUrl(ST_EMPTY)) // a full reload ends the in-memory mock session, so sign in again
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toBeEnabled()
    fake.payments.push({ payment_log_id: 'c0000000-0000-4000-8000-0000000000e1', settlement_log_id: ST_EMPTY, paid_amount: 100_000, paid_at: '2027-05-09', payment_method: '현금', created_at: '2027-05-09T01:00:00+00:00', updated_at: '2027-05-09T01:00:00+00:00', cancelled_at: null, cancelled_by: null, cancel_reason: null })
    await detail(page).getByRole('button', { name: '정산 취소', exact: true }).click()
    const form = page.getByRole('form', { name: '정산 취소' })
    await form.getByLabel('취소 사유').fill('잘못 확정')
    await form.getByRole('button', { name: '정산 취소 실행' }).click()
    const alert = page.getByRole('alert').filter({ hasText: '입금' })
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('입금을 먼저 취소')
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toBeDisabled()
    expect(fake.settlements.find((s) => s.settlement_log_id === ST_EMPTY)?.approval_status).toBe('CONFIRMED')

    // closed month (the sale's sold_at month decides): reopen guidance, the reason stays
    await login(page, confirmUrl(ST_APRIL)) // a full reload ends the in-memory mock session, so sign in again
    fake.closedMonths.push('2027-04')
    await detail(page).getByRole('button', { name: '정산 취소', exact: true }).click()
    const f2 = page.getByRole('form', { name: '정산 취소' })
    await f2.getByLabel('취소 사유').fill('마감 확인')
    await f2.getByRole('button', { name: '정산 취소 실행' }).click()
    const closed = page.getByRole('alert').filter({ hasText: '마감된 기간' })
    await expect(closed).toBeVisible()
    await expect(closed).toContainText('판매일')
    await expect(closed).toContainText('재오픈')
    await expect(f2.getByLabel('취소 사유')).toHaveValue('마감 확인')

    // a settlement that is already cancelled on the server: 409 INVALID_STATE_TRANSITION refreshes the panel
    fake.closedMonths.length = 0
    fake.settlements.find((s) => s.settlement_log_id === ST_APRIL)!.approval_status = 'CANCELLED'
    await f2.getByRole('button', { name: '정산 취소 실행' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '이미 취소된 정산입니다' })).toBeVisible()
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toHaveCount(0)
  })

  test('TC-FR-SETTLE-05-07-E2E: 이미 취소된 정산은 읽기 전용 / 대기 정산은 정산 확정 권한으로 취소', async ({ page }) => {
    await enter(page, 'FARM_OWNER', { url: confirmUrl(ST_CANCELLED) })
    await expect(detail(page)).toContainText('취소')
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toHaveCount(0)
    await login(page, confirmUrl(ST_PENDING)) // a full reload ends the in-memory mock session, so sign in again
    await expect(detail(page)).toContainText('대기')
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toBeEnabled()
  })

  test('TC-FR-SETTLE-05-07-E2E: 준비 계정은 정산 취소 비활성+사유', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: confirmUrl(ST_EMPTY), prep: true })
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toBeDisabled()
    await expect(detail(page)).toContainText('준비 계정에서는 정산을 처리할 수 없습니다')
    expect(writeCalls(fake)).toEqual([])
  })
})

// ---- SCR-SETTLE-02 -----------------------------------------------------------------------------------------------------------------------------
test.describe('SCR-SETTLE-02 입금 기록·미수금', () => {
  test('TC-FR-SETTLE-02-06-E2E: 화면 흐름 — SCR-SETTLE-02 (정산 열기 → 입금 기록 검증 → 저장 → 입금 이력·합계 갱신, 같은 동작은 한 번만)', async ({ page }) => {
    const fake = await enter(page, 'ACCOUNT_MANAGER', { url: payUrl(ST_PART) })
    await expect(page.getByRole('heading', { level: 1, name: '입금 기록·미수금' })).toBeVisible()
    await expect(page.getByLabel('농장 맥락')).toHaveText('무안 영농조합 1농장')
    await expect(payDetail(page)).toContainText(/미수금\s*500,000원/)
    expect(fake.urls.some((u) => u === `/api/v1/settlements/${ST_PART}?farm_business_id=${FARM}&include_cancelled=true` || u.startsWith(`/api/v1/settlements/${ST_PART}`))).toBe(true)
    await expect(history(page).getByRole('row', { name: /계좌이체/ })).toContainText('600,000')

    const form = await openPaymentForm(page)
    // required fields: amount above 0, a date that is not in the future, a payment method
    await form.getByRole('button', { name: '입금 저장' }).click()
    await expect(form.getByText('입금액을 입력해 주세요.')).toBeVisible()
    await expect(form.getByText('결제수단을 입력해 주세요.')).toBeVisible()
    await form.getByLabel('입금액(원)').fill('0')
    await form.getByLabel('결제수단').fill('계좌이체')
    await form.getByRole('button', { name: '입금 저장' }).click()
    await expect(form.getByText('입금액은 0보다 큰 숫자로 입력해 주세요.')).toBeVisible()
    await form.getByLabel('입금액(원)').fill('300,000')
    await form.getByLabel('입금일').fill('2027-05-11')
    await form.getByRole('button', { name: '입금 저장' }).click()
    await expect(form.getByText('입금일은 오늘 이전 날짜여야 합니다.')).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    await form.getByLabel('입금일').fill(TODAY)
    fake.writeDelayMs = 500
    await form.getByRole('button', { name: '입금 저장' }).dblclick()
    await expect(flash(page, '입금을 기록했습니다')).toBeVisible()
    expect(fake.calls.filter((c) => c === `POST /settlements/${ST_PART}/payments`)).toHaveLength(1)
    expect(fake.bodies[`POST /settlements/${ST_PART}/payments`]).toEqual({ paid_amount: 300000, paid_at: TODAY, payment_method: '계좌이체' })
    expect(keysOf(fake, `POST /settlements/${ST_PART}/payments`)[0]).toMatch(UUID_V4)
    // totals come from the server answer, not from the screen's own arithmetic
    await expect(history(page).getByRole('row', { name: new RegExp(TODAY) })).toContainText('300,000')
    await expect(payDetail(page)).toContainText(/입금 합계\s*1,300,000원/)
    await expect(payDetail(page)).toContainText(/미수금\s*200,000원/)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SETTLE-02-06-E2E: 응답을 못 받고 다시 누르면 같은 Idempotency-Key로 한 번만 기록 / 새 입금은 새 키 / 거절 뒤 새 시도는 새 키', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: payUrl(ST_PART) })
    const form = await openPaymentForm(page)
    await form.getByLabel('입금액(원)').fill('100,000')
    await form.getByLabel('결제수단').fill('현금')
    fake.dropResponseNext = true
    await form.getByRole('button', { name: '입금 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있습니다' })).toBeVisible()
    await expect(form.getByLabel('입금액(원)')).toHaveValue('100,000')
    await form.getByRole('button', { name: '입금 저장' }).click()
    await expect(flash(page, '입금을 기록했습니다')).toBeVisible()
    const keys = keysOf(fake, `POST /settlements/${ST_PART}/payments`)
    expect(keys).toHaveLength(2)
    expect(keys[1]).toBe(keys[0])
    expect(fake.payments.filter((p) => p.settlement_log_id === ST_PART && p.paid_amount === 100000)).toHaveLength(1)

    // the next payment is a new action: new key
    const f2 = await openPaymentForm(page)
    await f2.getByLabel('입금액(원)').fill('50,000')
    await f2.getByLabel('결제수단').fill('현금')
    await f2.getByRole('button', { name: '입금 저장' }).click()
    await expect(flash(page, '입금을 기록했습니다')).toBeVisible()
    const all = keysOf(fake, `POST /settlements/${ST_PART}/payments`)
    expect(all).toHaveLength(3)
    expect(all[2]).not.toBe(all[0])

    // an identical payment right after (new key, same content) is the server's 409 CONFLICT: the reason is shown, nothing is stored twice
    const f3 = await openPaymentForm(page)
    await f3.getByLabel('입금액(원)').fill('50,000')
    await f3.getByLabel('결제수단').fill('현금')
    await f3.getByRole('button', { name: '입금 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '같은 금액·입금일·방법의 입금이 방금 기록되었습니다' })).toBeVisible()
    expect(fake.payments.filter((p) => p.settlement_log_id === ST_PART && p.paid_amount === 50000)).toHaveLength(1)
    // a closed month names the paid_at month and the reopen request; the input stays
    fake.closedMonths.push('2027-05')
    await f3.getByLabel('입금액(원)').fill('10,000')
    await f3.getByRole('button', { name: '입금 저장' }).click()
    const closed = page.getByRole('alert').filter({ hasText: '마감된 기간' })
    await expect(closed).toBeVisible()
    await expect(closed).toContainText('입금일')
    await expect(closed).toContainText('재오픈')
    await expect(f3.getByLabel('입금액(원)')).toHaveValue('10,000')
  })

  test('TC-FR-SETTLE-02-06-E2E: 준비 계정은 입금 기록 비활성+사유 / 정산이 취소된 건은 읽기 전용', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: payUrl(ST_PART), prep: true })
    await expect(payDetail(page).getByRole('button', { name: '입금 기록', exact: true })).toBeDisabled()
    await expect(payDetail(page)).toContainText('준비 계정에서는 입금을 기록할 수 없습니다')
    expect(writeCalls(fake)).toEqual([])
  })

  test('TC-FR-SETTLE-02-06-E2E: 정산이 취소된 건은 입금 기록 비활성+사유(읽기 전용)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: payUrl(ST_CANCELLED) })
    await expect(payDetail(page).getByRole('button', { name: '입금 기록', exact: true })).toBeDisabled()
    await expect(payDetail(page)).toContainText('취소된 정산은 읽기 전용입니다')
    expect(writeCalls(fake)).toEqual([])
  })

  test('TC-FR-SETTLE-03-04-E2E: 화면 흐름 — SCR-SETTLE-02 (정산별 미수금 표: 정산금액·입금 합계·미수금은 서버 값, 완납 배지, 초과 표시, 입금 취소 뒤 재계산)', async ({ page }) => {
    const fake = await enter(page, 'ACCOUNT_MANAGER', { url: PAYMENTS, setup: (f) => { f.settlements = f.settlements.filter((s) => s.settlement_log_id !== ST_APRIL && s.settlement_log_id !== ST_PENDING) } })
    await expect(page.getByLabel('농장 맥락')).toHaveText('무안 영농조합 1농장')
    for (const h of ['작형', '대상 판매', '정산금액', '입금 합계', '미수금', '상태']) await expect(payList(page).getByRole('columnheader', { name: h, exact: true })).toBeAttached()
    const part = payList(page).getByRole('row', { name: /청주농협/ })
    await expect(part).toContainText('1,500,000')
    await expect(part).toContainText('1,000,000')
    await expect(part).toContainText('500,000')
    await expect(part).toContainText('미수')
    await expect(payList(page).getByRole('row', { name: /광주유통/ })).toContainText('완납')
    await expect(payList(page).getByRole('row', { name: /여수수협/ })).toContainText('취소')
    // summary counts (not money sums): cancelled settlements are left out
    await expect(region(page, '미수금 요약')).toContainText('정산 3건')
    await expect(region(page, '미수금 요약')).toContainText('미수 2건')
    await expect(region(page, '미수금 요약')).toContainText('완납 1건')

    await payList(page).getByRole('button', { name: /청주농협/ }).click()
    await expect(payDetail(page)).toContainText('미수금 = 정산금액 − 입금액')
    await expect(payDetail(page)).toContainText(/정산금액\s*1,500,000원/)
    await expect(payDetail(page)).toContainText(/입금 합계\s*1,000,000원/)
    await expect(payDetail(page)).toContainText(/미수금\s*500,000원/)
    await expect(payDetail(page)).toContainText(/수수료\s*400,000원/)
    // cancel one payment: the receivable is the server's new value
    await rowAction(page, /현금/, '입금 취소')
    const form = page.getByRole('form', { name: '입금 취소' })
    await form.getByLabel('취소 사유').fill('오기입')
    await form.getByRole('button', { name: '입금 취소 실행' }).click()
    await expect(flash(page, '입금을 취소했습니다')).toBeVisible()
    await expect(payDetail(page)).toContainText(/입금 합계\s*600,000원/)
    await expect(payDetail(page)).toContainText(/미수금\s*900,000원/)
    await expect(payList(page).getByRole('row', { name: /청주농협/ })).toContainText('900,000')

    // a fully paid settlement: badge, record button disabled with the reason
    await payList(page).getByRole('button', { name: /광주유통/ }).click()
    await expect(payDetail(page)).toContainText('완납')
    await expect(payDetail(page).getByRole('button', { name: '입금 기록', exact: true })).toBeDisabled()
    await expect(payDetail(page)).toContainText('완납된 정산입니다')
    expect(await seriousA11yViolations(page)).toEqual([])
    expect(fake.calls.filter((c) => c.startsWith('POST /settlements/') && c.endsWith('/payments'))).toEqual([])
  })

  test('TC-FR-SETTLE-03-04-E2E: 입금 합계가 정산금액을 넘으면 저장은 허용하고 경고·초과 상태를 표시', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: payUrl(ST_PART) })
    const form = await openPaymentForm(page)
    await form.getByLabel('입금액(원)').fill('700,000')
    await form.getByLabel('결제수단').fill('계좌이체')
    // before saving: a hint that the entry is above the receivable (500,000); saving stays possible (ADR-0054)
    await expect(form.getByText('미수금보다 200,000원 많습니다')).toBeVisible()
    await expect(form.getByRole('button', { name: '입금 저장' })).toBeEnabled()
    await form.getByRole('button', { name: '입금 저장' }).click()
    await expect(flash(page, '입금을 기록했습니다')).toBeVisible()
    await expect(page.getByRole('status').filter({ hasText: '정산금액을 200,000원 초과' })).toBeVisible()
    await expect(payDetail(page)).toContainText(/미수금\s*-200,000원/)
    await expect(payDetail(page)).toContainText('초과')
    expect(fake.payments.filter((p) => p.settlement_log_id === ST_PART && p.paid_amount === 700000)).toHaveLength(1)
    // fully paid or over: no further record
    await expect(payDetail(page).getByRole('button', { name: '입금 기록', exact: true })).toBeDisabled()
  })

  test('TC-FR-SETTLE-06-15-E2E: 화면 흐름 — SCR-SETTLE-02 (입금 정정: 더보기 → 입금 수정, 사유 필수·expected_updated_at, 합계 갱신·초과 경고)', async ({ page }) => {
    const fake = await enter(page, 'ACCOUNT_MANAGER', { url: payUrl(ST_PART) })
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    await rowAction(page, /계좌이체/, '입금 수정')
    const form = page.getByRole('form', { name: '입금 수정' })
    await expect(form.getByLabel('입금액(원)')).toHaveValue('600,000')
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(form.getByText('수정할 값을 바꿔 주세요.')).toBeVisible()
    await form.getByLabel('입금액(원)').fill('650,000')
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(form.getByText('수정 사유를 입력해 주세요.')).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    await form.getByLabel('수정 사유').fill('금액 오기입')
    fake.writeDelayMs = 500
    await form.getByRole('button', { name: '수정 저장' }).dblclick()
    await expect(flash(page, '입금을 정정했습니다')).toBeVisible()
    expect(fake.calls.filter((c) => c === `PATCH /payments/${P1}`)).toHaveLength(1)
    expect(fake.bodies[`PATCH /payments/${P1}`]).toEqual({ paid_amount: 650000, reason: '금액 오기입', expected_updated_at: '2027-05-05T02:00:00+00:00' })
    expect(keysOf(fake, `PATCH /payments/${P1}`)[0]).toMatch(UUID_V4)
    await expect(payDetail(page)).toContainText(/입금 합계\s*1,050,000원/)
    await expect(payDetail(page)).toContainText(/미수금\s*450,000원/)

    // a correction that pushes the total over the settlement amount is saved with the warning
    await rowAction(page, /현금/, '입금 수정')
    const f2 = page.getByRole('form', { name: '입금 수정' })
    await f2.getByLabel('입금액(원)').fill('900,000')
    await f2.getByLabel('수정 사유').fill('현금 추가 수령')
    await f2.getByRole('button', { name: '수정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정산금액을 50,000원 초과' })).toBeVisible()
  })

  test('TC-FR-SETTLE-06-15-E2E: 동시 수정·마감 월·응답 분실은 다음 행동 안내 / 같은 정정은 같은 키', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: payUrl(ST_PART) })
    await rowAction(page, /현금/, '입금 수정')
    const form = page.getByRole('form', { name: '입금 수정' })
    await form.getByLabel('입금액(원)').fill('350,000')
    await form.getByLabel('수정 사유').fill('계량 오기입')
    // somebody else corrected the same payment first: 409 CONCURRENT_UPDATE, the panel reloads and the edit form closes
    const p2 = fake.payments.find((p) => p.payment_log_id === P2)!
    p2.updated_at = '2027-05-09T09:00:00+00:00'
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '다른 곳에서 먼저 수정되었습니다' })).toBeVisible()
    await expect(page.getByRole('form', { name: '입금 수정' })).toHaveCount(0)

    // second try with the fresh data: lost response then retry = same key, one correction
    await rowAction(page, /현금/, '입금 수정')
    const f2 = page.getByRole('form', { name: '입금 수정' })
    await f2.getByLabel('입금액(원)').fill('350,000')
    await f2.getByLabel('수정 사유').fill('계량 오기입')
    fake.dropResponseNext = true
    await f2.getByRole('button', { name: '수정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있습니다' })).toBeVisible()
    await f2.getByRole('button', { name: '수정 저장' }).click()
    await expect(flash(page, '입금을 정정했습니다')).toBeVisible()
    const keys = keysOf(fake, `PATCH /payments/${P2}`)
    expect(keys).toHaveLength(3) // stale attempt (own key), lost response, retry
    expect(keys[2]).toBe(keys[1])
    expect(keys[1]).not.toBe(keys[0])

    // closed month: the guide names paid_at and the reopen request
    fake.closedMonths.push('2027-05')
    await rowAction(page, /계좌이체/, '입금 수정')
    const f3 = page.getByRole('form', { name: '입금 수정' })
    await f3.getByLabel('입금액(원)').fill('610,000')
    await f3.getByLabel('수정 사유').fill('마감 확인')
    await f3.getByRole('button', { name: '수정 저장' }).click()
    const closed = page.getByRole('alert').filter({ hasText: '마감된 기간' })
    await expect(closed).toBeVisible()
    await expect(closed).toContainText('입금일')
    await expect(closed).toContainText('재오픈')
  })

  test('TC-FR-SETTLE-06-15-E2E: 입금 취소(사유 필수·삭제 아님) 뒤 취소 입금은 읽기 전용으로 남고 합계에서 빠진다', async ({ page }) => {
    const fake = await enter(page, 'ACCOUNT_MANAGER', { url: payUrl(ST_PART) })
    await rowAction(page, /계좌이체/, '입금 취소')
    const form = page.getByRole('form', { name: '입금 취소' })
    await expect(form).toContainText('삭제가 아닙니다')
    await form.getByRole('button', { name: '입금 취소 실행' }).click()
    await expect(form.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    await form.getByLabel('취소 사유').fill('다른 정산 건 입금')
    await form.getByRole('button', { name: '입금 취소 실행' }).click()
    await expect(flash(page, '입금을 취소했습니다')).toBeVisible()
    expect(fake.bodies[`POST /payments/${P1}/cancel`]).toEqual({ reason: '다른 정산 건 입금' })
    const row = history(page).getByRole('row', { name: /600,000/ })
    await expect(row).toContainText('취소')
    await expect(row.getByRole('button', { name: '더보기' })).toHaveCount(0)
    await expect(payDetail(page)).toContainText(/입금 합계\s*400,000원/)
    await expect(payDetail(page)).toContainText(/미수금\s*1,100,000원/)
    // already cancelled on the server: 409 names the state and the panel reloads
    await rowAction(page, /현금/, '입금 취소')
    fake.payments.find((p) => p.payment_log_id === P2)!.cancelled_at = '2027-05-10T01:00:00+00:00'
    const f2 = page.getByRole('form', { name: '입금 취소' })
    await f2.getByLabel('취소 사유').fill('중복')
    await f2.getByRole('button', { name: '입금 취소 실행' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '이미 취소된 입금입니다' })).toBeVisible()
  })

  test('TC-FR-SETTLE-02-06-E2E: 정산 목록은 서버 목록 / 빈 상태 / 알 수 없는 정산 링크는 안내', async ({ page }) => {
    const fake = await enter(page, 'ACCOUNT_MANAGER', { url: PAYMENTS, setup: (f) => { f.settlements.length = 0 } })
    await expect(page.getByText('정산된 판매가 없습니다')).toBeVisible()
    expect(fake.urls.some((u) => u.startsWith(`/api/v1/farm-businesses/${FARM}/settlements?`))).toBe(true)
    await login(page, payUrl('b0000000-0000-4000-8000-0000000fffff'))
    await expect(page.getByRole('alert').filter({ hasText: '정산을 찾을 수 없습니다' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SETTLE-02-06-E2E: 목록에서 정산을 골라 입금 상세를 연다(다른 사용자가 확정한 정산도 새 브라우저에서 보인다)', async ({ page }) => {
    const fake = await enter(page, 'ACCOUNT_MANAGER', { url: PAYMENTS })
    await payList(page).getByRole('button', { name: /광주유통/ }).click()
    await expect(payDetail(page)).toContainText('완납')
    expect(fake.calls).toContain(`GET /settlements/${ST_PAID}`)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

// ---- ROLE cases (one role per test) ---------------------------------------------------------------------------------------------------------
const ALL: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'FIELD_WORKER', 'CONSULTANT', 'SYS_ADMIN']
// SETTLEMENT_VIEW (the route permission of both screens) is held by FARM_OWNER and ACCOUNT_MANAGER only; SALES_MANAGER holds SETTLEMENT_CONFIRM but no view
// (RESULT-WO-324 section 5); FARM_MANAGER, FIELD_WORKER, CONSULTANT, SYS_ADMIN hold no SETTLEMENT permission.
const VIEWERS: RoleCode[] = ['FARM_OWNER', 'ACCOUNT_MANAGER']

async function expectBlocked(page: Page, fake: FakeSettle) {
  await expect(page).toHaveURL(/\/forbidden/)
  expect(settleCalls(fake)).toEqual([]) // nothing about settlements was even requested
  await expect(page.getByText('정산금액')).toHaveCount(0)
  await expect(page.getByText('입금액')).toHaveCount(0)
}
async function expectNoMenu(page: Page) {
  await expandAllGroups(page)
  await expect(sidebar(page).getByRole('link', { name: '정산 관리' })).toHaveCount(0)
}
function recordMoneyBodies(page: Page): string[] {
  const bodies: string[] = []
  page.on('response', async (r) => {
    if (/\/api\/v1\/(settlements|payments|approvals)/.test(r.url())) bodies.push(await r.text().catch(() => ''))
  })
  return bodies
}

test.describe('ROLE SETTLE-01-07: 정산 확정 화면(SCR-SETTLE-01) 접근', () => {
  for (const role of ALL) {
    const view = VIEWERS.includes(role)
    test(`TC-FR-SETTLE-01-07-E2E: ${role} — ${view ? '화면 진입·정산 대기 목록' : '메뉴 없음·직접 URL 차단(요청·금액 0)'}`, async ({ page }) => {
      const bodies = recordMoneyBodies(page)
      const fake = await enter(page, role)
      if (view) {
        await expect(list(page).getByRole('row', { name: /대구청과/ })).toBeVisible()
        await expandAllGroups(page)
        await expect(sidebar(page).getByRole('link', { name: '정산 관리' })).toHaveCount(1)
      } else {
        await expectBlocked(page, fake)
        await expectNoMenu(page)
        expect(bodies.filter((t) => /amount|paid|receivable/.test(t))).toEqual([])
      }
    })
  }
})

test.describe('ROLE SETTLE-02-07: 입금 기록 화면(SCR-SETTLE-02) 접근·입금 기록 버튼', () => {
  for (const role of ALL) {
    const view = VIEWERS.includes(role)
    test(`TC-FR-SETTLE-02-07-E2E: ${role} — ${view ? '입금 기록 버튼 노출' : '직접 URL 차단(요청·금액 0)'}`, async ({ page }) => {
      const bodies = recordMoneyBodies(page)
      const fake = await enter(page, role, { url: payUrl(ST_PART) })
      if (view) {
        await expect(payDetail(page).getByRole('button', { name: '입금 기록', exact: true })).toBeEnabled()
      } else {
        await expectBlocked(page, fake)
        expect(bodies.filter((t) => /amount|paid|receivable/.test(t))).toEqual([])
        expect(writeCalls(fake)).toEqual([])
      }
    })
  }
})

test.describe('ROLE SETTLE-03-05: 미수금 조회(SCR-SETTLE-02)', () => {
  for (const role of ALL) {
    const view = VIEWERS.includes(role)
    test(`TC-FR-SETTLE-03-05-E2E: ${role} — ${view ? '정산금액·입금 합계·미수금 조회' : '금액 비노출(요청·응답 0)'}`, async ({ page }) => {
      const bodies = recordMoneyBodies(page)
      const fake = await enter(page, role, { url: payUrl(ST_PART) })
      if (view) {
        await expect(payDetail(page)).toContainText(/미수금\s*500,000원/)
        await expect(payDetail(page)).toContainText(/입금 합계\s*1,000,000원/)
      } else {
        await expectBlocked(page, fake)
        expect(bodies.filter((t) => /amount|paid|receivable/.test(t))).toEqual([])
        if (role === 'FIELD_WORKER') await expect(page.getByText(/\d{1,3}(,\d{3})+원/)).toHaveCount(0)
      }
    })
  }
})

test.describe('ROLE SETTLE-04-06: 정산 확정 버튼(분리 승인)', () => {
  for (const role of ALL) {
    const view = VIEWERS.includes(role)
    test(`TC-FR-SETTLE-04-06-E2E: ${role} — ${view ? '정산 확정 버튼 노출(판매 확정자 본인 제외)' : '메뉴 없음·직접 URL 차단'}`, async ({ page }) => {
      const fake = await enter(page, role)
      if (!view) {
        await expectBlocked(page, fake)
        await expectNoMenu(page)
        return
      }
      await pickPending(page, '대구청과')
      await expect(detail(page).getByRole('button', { name: '정산 확정', exact: true })).toBeEnabled()
      expect(writeCalls(fake)).toEqual([]) // looking at it never sends anything
    })
  }
})

test.describe('ROLE SETTLE-05-08: 정산 취소 버튼(대표자만)', () => {
  for (const role of ALL) {
    const view = VIEWERS.includes(role)
    test(`TC-FR-SETTLE-05-08-E2E: ${role} — ${role === 'FARM_OWNER' ? '정산 취소 버튼 노출' : view ? '조회만(취소는 농장 대표만 안내)' : '메뉴 없음·직접 URL 차단'}`, async ({ page }) => {
      const fake = await enter(page, role, { url: confirmUrl(ST_EMPTY) })
      if (!view) {
        await expectBlocked(page, fake)
        return
      }
      const cancel = detail(page).getByRole('button', { name: '정산 취소', exact: true })
      if (role === 'FARM_OWNER') await expect(cancel).toBeEnabled()
      else {
        await expect(cancel).toHaveCount(0)
        await expect(detail(page)).toContainText('농장 대표')
      }
    })
  }
})

test.describe('ROLE SETTLE-06-16: 입금 수정·취소(더보기)', () => {
  for (const role of ALL) {
    const view = VIEWERS.includes(role)
    test(`TC-FR-SETTLE-06-16-E2E: ${role} — ${view ? '더보기에 입금 수정·입금 취소' : '직접 URL 차단(요청 0)'}`, async ({ page }) => {
      const fake = await enter(page, role, { url: payUrl(ST_PART) })
      if (!view) {
        await expectBlocked(page, fake)
        expect(writeCalls(fake)).toEqual([])
        return
      }
      const row = history(page).getByRole('row', { name: /계좌이체/ })
      await row.getByRole('button', { name: '더보기' }).click()
      await expect(row.getByRole('button', { name: '입금 수정', exact: true })).toBeEnabled()
      await expect(row.getByRole('button', { name: '입금 취소', exact: true })).toBeEnabled()
    })
  }
})
