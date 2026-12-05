// @trace FR-SETTLE-01 FR-SETTLE-03 FR-AUTH-13 FR-AUTH-06
// WO-330 (ADR-0179 decisions 2 and 3): the settlement screens read the server list GET /farm-businesses/{id}/settlements instead of a browser-local memory, and
// the account type of /auth/me (business_type) pre-disables the money and approval buttons of a preparation account on the sales, settlement and cost screens.
// MOCK MODE (network-boundary fakes shaped after RESULT-WO-314; the real run is real/settlement_list.real.ts). New case ids are proposals for qa:
// TC-FR-SETTLE-03-19-E2E..04 (settlement list), TC-FR-AUTH-06-09-E2E..04 (preparation account), one role per test.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { login } from '../menu/support/helpers'
import { installFakeSales, C1 as SALES_C1 } from '../sales/support/fakeSales'
import { installFakeCost, C1 as COST_C1 } from '../cost/support/fakeCost'
import { C1, FARM, installFakeSettle, ST_EMPTY, ST_PAID, ST_PART, type FakeSettle } from './support/fakeSettle'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const list = (page: Page) => region(page, '정산 목록')
const detail = (page: Page) => region(page, '정산 상세')
const payList = (page: Page) => region(page, '정산별 미수금')
const payDetail = (page: Page) => region(page, '입금 상세')
const LIST_URL = `/api/v1/farm-businesses/${FARM}/settlements`
const listUrls = (fake: FakeSettle) => fake.urls.filter((u) => u.startsWith(`${LIST_URL}?`) || u === LIST_URL)
const writeCalls = (fake: FakeSettle) => fake.calls.filter((c) => !c.startsWith('GET'))
const oneSettlementReads = (fake: FakeSettle) => fake.calls.filter((c) => /^GET \/settlements\/[^/]+$/.test(c))
// a role that cannot read the farm business record (no ACCOUNT_MANAGE): before ADR-0179 the screen could not know the account type
const NO_ACCOUNT_MANAGE = ['SALES_VIEW', 'SETTLEMENT_VIEW', 'SETTLEMENT_CONFIRM', 'SETTLEMENT_CREATE', 'CROP_CYCLE_VIEW']
const localKeys = (page: Page) => page.evaluate(() => Object.keys(window.localStorage).filter((k) => k.startsWith('settlement.')))

test.describe('정산 목록 API 연결 (ADR-0179 결정 1·3)', () => {
  test('TC-FR-SETTLE-03-19-E2E: SCR-SETTLE-01 목록은 서버 목록(브라우저 기억 없음) — 다른 사용자가 확정한 정산·서버 금액', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'ACCOUNT_MANAGER' })
    await login(page, '/settlements')
    const row = list(page).getByRole('row', { name: /청주농협/ })
    await expect(row).toBeVisible() // never opened or confirmed in this browser
    expect(listUrls(fake).length).toBeGreaterThan(0)
    await expect(row).toContainText('1,500,000')
    await expect(row).toContainText('2,000,000')
    await expect(row).toContainText('확정')
    expect(await localKeys(page)).toEqual([]) // no local stand-in any more
    // cancelled settlements are left out by default (server rule); the list is not read row by row
    await expect(list(page).getByRole('row', { name: /여수수협/ })).toHaveCount(0)
    expect(oneSettlementReads(fake)).toEqual([])
    // the detail of a row is read from the server when it is opened
    await list(page).getByRole('button', { name: /청주농협/ }).click()
    await expect(detail(page)).toContainText(/미수금\s*500,000원/)
    expect(fake.calls).toContain(`GET /settlements/${ST_PART}`)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SETTLE-03-20-E2E: 상태·작형 필터는 서버 필터(쿼리) / 취소 상태를 고르면 취소 정산이 보인다', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'FARM_OWNER' })
    await login(page, '/settlements')
    await expect(list(page).getByRole('row', { name: /청주농협/ })).toBeVisible()
    await page.getByLabel('정산 상태', { exact: true }).selectOption('CANCELLED')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(list(page).getByRole('row', { name: /여수수협/ })).toBeVisible()
    await expect(list(page).getByRole('row', { name: /청주농협/ })).toHaveCount(0)
    expect(listUrls(fake).some((u) => u.includes('status=CANCELLED'))).toBe(true)
    await page.getByLabel('정산 상태', { exact: true }).selectOption('')
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect.poll(() => listUrls(fake).some((u) => u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    await expect(list(page).getByRole('row', { name: /청주농협/ })).toBeVisible()
  })

  test('TC-FR-SETTLE-03-21-E2E: SCR-SETTLE-02 미수금 표는 서버 목록, 건수 요약과 서버 전체 건수, 정산 번호로 열기 없음', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'ACCOUNT_MANAGER' })
    await login(page, '/settlements/payments')
    const part = payList(page).getByRole('row', { name: /청주농협/ })
    await expect(part).toContainText('1,500,000')
    await expect(part).toContainText('1,000,000')
    await expect(part).toContainText('500,000')
    await expect(part).toContainText('미수')
    await expect(payList(page).getByRole('row', { name: /광주유통/ })).toContainText('완납')
    await expect(payList(page).getByRole('row', { name: /여수수협/ })).toContainText('취소') // 02 reads cancelled settlements too (include_cancelled)
    expect(listUrls(fake).some((u) => u.includes('include_cancelled=true'))).toBe(true)
    await expect(page.getByLabel('정산 번호', { exact: true })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '열기', exact: true })).toHaveCount(0)
    // counts only (no money sums on the client) plus the server's total of the list
    await expect(region(page, '미수금 요약')).toContainText('정산 5건')
    await expect(region(page, '미수금 요약')).toContainText('서버 전체 6건')
    expect(oneSettlementReads(fake)).toEqual([])
    await payList(page).getByRole('button', { name: /광주유통/ }).click()
    await expect(payDetail(page)).toContainText('완납')
    expect(fake.calls).toContain(`GET /settlements/${ST_PAID}`)
  })

  test('TC-FR-SETTLE-03-22-E2E: 목록 읽기 실패는 다시 시도 안내', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'ACCOUNT_MANAGER' })
    fake.offline = true
    await login(page, '/settlements')
    await expect(page.getByRole('alert').filter({ hasText: '정산 목록을 불러오지 못했습니다' })).toBeVisible()
    fake.offline = false
    await page.getByRole('button', { name: '다시 시도' }).click()
    await expect(list(page).getByRole('row', { name: /청주농협/ })).toBeVisible()
  })

  test('TC-FR-SETTLE-03-22-E2E: FARM_MANAGER는 정산 화면에 못 들어가고 목록을 요청하지 않는다', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'FARM_MANAGER' })
    await login(page, '/settlements')
    await expect(page).toHaveURL(/\/forbidden/)
    expect(listUrls(fake)).toEqual([])
    await expect(page.getByText('정산금액')).toHaveCount(0)
  })

  test('TC-FR-SETTLE-03-21-E2E: 확정 직후 목록에 새 정산이 서버 금액으로 나타난다(브라우저 기억 없이)', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'FARM_OWNER' })
    await login(page, '/settlements')
    await list(page).getByRole('button', { name: /정산 확정 대기 - 대구청과/ }).click()
    await detail(page).getByRole('button', { name: '정산 확정', exact: true }).click()
    const form = page.getByRole('form', { name: '정산 확정' })
    await form.getByLabel('수수료(원)', { exact: true }).fill('400,000')
    await form.getByLabel('운송비(원)', { exact: true }).fill('100,000')
    await form.getByRole('button', { name: '확정', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '정산을 확정했습니다' })).toBeVisible()
    await expect(list(page).getByRole('row', { name: /대구청과.*1,500,000/ })).toContainText('확정')
    expect(await localKeys(page)).toEqual([])
    expect(listUrls(fake).length).toBeGreaterThan(1) // read again after the write
    expect(writeCalls(fake)).toHaveLength(1)
  })
})

test.describe('준비 계정 사전 비활성 (ADR-0179 결정 2, /auth/me business_type)', () => {
  test('TC-FR-AUTH-06-09-E2E: 정산 확정·취소 — ACCOUNT_MANAGE 없는 역할도 준비 계정이면 비활성+사유, 농장 정보를 따로 읽지 않는다', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'ACCOUNT_MANAGER', permissions: NO_ACCOUNT_MANAGE, prep: true })
    await login(page, '/settlements')
    await list(page).getByRole('button', { name: /정산 확정 대기 - 대구청과/ }).click()
    await expect(detail(page).getByRole('button', { name: '정산 확정', exact: true })).toBeDisabled()
    await expect(detail(page)).toContainText('준비 계정에서는 정산을 처리할 수 없습니다')
    expect(fake.calls).not.toContain(`GET /farm-businesses/${FARM}`)
    expect(writeCalls(fake)).toEqual([])
    // the server refuses the settlement list of a preparation account (403): the screen says why and keeps the sales that wait for their settlement
    await expect(page.getByText('준비 계정에서는 정산 목록을 볼 수 없습니다')).toBeVisible()
    await expect(page.getByRole('alert').filter({ hasText: '정산 목록을 불러오지 못했습니다' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-06-09-E2E: 열려 있는 정산의 정산 취소도 준비 계정이면 비활성+사유', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'FARM_OWNER', prep: true })
    await login(page, `/settlements?settlement_id=${ST_EMPTY}`)
    await expect(detail(page).getByRole('button', { name: '정산 취소', exact: true })).toBeDisabled()
    await expect(detail(page)).toContainText('준비 계정에서는 정산을 처리할 수 없습니다')
    expect(writeCalls(fake)).toEqual([])
  })

  test('TC-FR-AUTH-06-10-E2E: 입금 기록 — 준비 계정이면 비활성+사유, 서버 요청 없음', async ({ page }) => {
    const fake = await installFakeSettle(page, { role: 'ACCOUNT_MANAGER', permissions: NO_ACCOUNT_MANAGE, prep: true })
    await login(page, `/settlements/payments?settlement_id=${ST_PART}`)
    await expect(payDetail(page).getByRole('button', { name: '입금 기록', exact: true })).toBeDisabled()
    await expect(payDetail(page)).toContainText('준비 계정에서는 입금을 기록할 수 없습니다')
    expect(fake.calls).not.toContain(`GET /farm-businesses/${FARM}`)
    expect(writeCalls(fake)).toEqual([])
  })

  test('TC-FR-AUTH-06-10-E2E: 정식 계정은 같은 권한에서 입금 기록 활성(사전 비활성은 준비 계정에만)', async ({ page }) => {
    await installFakeSettle(page, { role: 'ACCOUNT_MANAGER', permissions: NO_ACCOUNT_MANAGE })
    await login(page, `/settlements/payments?settlement_id=${ST_PART}`)
    await expect(payDetail(page).getByRole('button', { name: '입금 기록', exact: true })).toBeEnabled()
  })

  test('TC-FR-AUTH-06-11-E2E: 판매 등록 — FARM_MANAGER(농장 정보 조회 권한 없음)도 준비 계정이면 비활성+사유', async ({ page }) => {
    const fake = await installFakeSales(page, { role: 'FARM_MANAGER', prep: true })
    await login(page, '/sales/new')
    const form = page.getByRole('form', { name: '판매 등록' })
    await expect(form.getByRole('button', { name: '판매 등록' })).toBeDisabled()
    await expect(page.getByText('준비 계정에서는 판매를 등록할 수 없습니다')).toBeVisible()
    expect(fake.calls).not.toContain('GET /farm-businesses/farm-1')
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])
  })

  test('TC-FR-AUTH-06-11-E2E: 판매 목록 상세 — SALES_MANAGER 판매 확정 비활성+사유', async ({ page }) => {
    const fake = await installFakeSales(page, { role: 'SALES_MANAGER', prep: true })
    await login(page, '/sales')
    await page.getByLabel('작형', { exact: true }).selectOption(SALES_C1)
    await region(page, '판매 목록').getByRole('button', { name: '무안농협', exact: true }).click()
    const d = region(page, '판매 상세')
    await expect(d.getByRole('button', { name: '판매 확정' })).toBeDisabled()
    await expect(d).toContainText('준비 계정에서는 판매를 처리할 수 없습니다')
    expect(fake.calls).not.toContain('GET /farm-businesses/farm-1')
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])
  })

  test('TC-FR-AUTH-06-12-E2E: 비용 등록 저장 — 준비 계정이면 세 탭의 저장이 비활성+사유, 요청 없음', async ({ page }) => {
    const fake = await installFakeCost(page, { role: 'FARM_OWNER', businessType: 'FARM_STARTUP_PREP' })
    await login(page, '/cost/new')
    const other = page.getByRole('form', { name: '기타 비용 등록' })
    await expect(other.getByRole('button', { name: '저장', exact: true })).toBeDisabled()
    await expect(page.getByText('준비 계정에서는 비용을 등록할 수 없습니다')).toBeVisible()
    await page.getByRole('tab', { name: '보조금' }).click()
    await expect(page.getByRole('form', { name: '보조금 등록' }).getByRole('button', { name: '보조금 저장' })).toBeDisabled()
    await page.getByRole('tab', { name: '공동배분' }).click()
    await expect(page.getByRole('form', { name: '공동배분 등록' }).getByRole('button', { name: '배분 저장' })).toBeDisabled()
    expect(fake.writes).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-06-12-E2E: 비용 상세 수정·비용 취소 — 준비 계정이면 비활성+사유', async ({ page }) => {
    await installFakeCost(page, { role: 'FARM_OWNER', businessType: 'FARM_STARTUP_PREP' })
    await login(page, '/cost')
    await page.getByLabel('작형', { exact: true }).first().selectOption(COST_C1)
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await region(page, '비용 목록').getByRole('row', { name: /기타비용.*수기.*100,000원/ }).getByRole('button').first().click()
    const d = region(page, '비용 상세')
    await expect(d.getByRole('button', { name: '수정', exact: true })).toBeDisabled()
    await expect(d.getByRole('button', { name: '비용 취소', exact: true })).toBeDisabled()
    await expect(d).toContainText('준비 계정에서는 비용을 변경할 수 없습니다')
  })

  test('TC-FR-AUTH-06-12-E2E: 정식 계정 비용 등록은 저장 활성', async ({ page }) => {
    await installFakeCost(page, { role: 'FARM_OWNER' })
    await login(page, '/cost/new')
    await expect(page.getByRole('form', { name: '기타 비용 등록' }).getByRole('button', { name: '저장', exact: true })).toBeEnabled()
  })
})
