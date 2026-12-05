// @trace FR-MATERIAL-01 FR-MATERIAL-02 FR-MATERIAL-03 FR-MATERIAL-04 FR-MATERIAL-05 FR-MATERIAL-07 FR-MATERIAL-08 FR-AUTH-04
// SCR-MATERIAL-01 (자재 재고 관리: 재고·안전재고·투입 이력·자재비 요약) and the material rows of SCR-WORK-M-01 (/m/work/:id/materials).
// MOCK MODE: the material API, /auth/me and /nav-menu-items are faked at the network boundary (support/fakeMaterial.ts); login uses
// the in-repo mock auth adapter. Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted).
// "Today" is fixed to 2027-05-10 (Asia/Seoul). Real-backend run: see RESULT-WO-225.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, sidebar } from '../menu/support/helpers'
import { C1, C3, installFakeMaterial, L1, L2, L3, U1, type RoleCode } from './support/fakeMaterial'

const PC = '/materials'
const mobileUrl = (log: string) => `/m/work/${log}/materials`
const region = (page: Page, name: string) => page.getByRole('region', { name })
const list = (page: Page) => region(page, '자재 재고 목록')
const detail = (page: Page) => region(page, '자재 상세')
const tab = (page: Page, name: string, exact = false) => page.getByRole('tab', { name, exact })

async function enter(page: Page, role: RoleCode, opts: { permissions?: string[]; url?: string } = {}) {
  const fake = await installFakeMaterial(page, { role, permissions: opts.permissions })
  await login(page, opts.url ?? PC)
  return fake
}
async function pickItem(page: Page, name: string) {
  await list(page).getByRole('button', { name, exact: true }).click()
  await expect(detail(page).getByRole('heading', { level: 2, name })).toBeVisible()
}
async function usageTab(page: Page, cycle = C1, log = '2027-05-09 시비') {
  await tab(page, '투입 이력·자재비').click()
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await page.getByLabel('작업일지', { exact: true }).selectOption({ label: log })
}

const MANAGERS: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER']
const NO_ACCESS: RoleCode[] = ['ACCOUNT_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'CONSULTANT', 'SYS_ADMIN']

test.describe('SCR-MATERIAL-01 재고', () => {
  test('TC-FR-MATERIAL-04-05-E2E: 화면 흐름 — SCR-MATERIAL-01 (Sidebar → 재고 목록 → 상세 → 입고 등록 → 재고 조정)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: '/forbidden' })
    await expandAllGroups(page)
    await sidebar(page).getByRole('link', { name: '자재 관리' }).click()
    await expect(page).toHaveURL(/\/materials$/)
    await expect(page.getByRole('heading', { level: 1, name: '자재 재고 관리' })).toBeVisible()
    expect(fake.urls.some((u) => u.startsWith('/api/v1/materials/stock?') && u.includes('farm_business_id=farm-1'))).toBe(true)

    for (const h of ['자재명', '대분류', '단위', '잔량', '기준 수량', '상태', '최근 거래일']) await expect(page.getByRole('columnheader', { name: h, exact: true })).toBeAttached()
    await expect(list(page).getByRole('button', { name: '요소비료', exact: true })).toBeVisible()
    await expect(list(page).getByRole('row', { name: /요소비료/ })).toContainText('70 kg')

    // Detail panel: balance, events of the item, the three secondary actions of the spec.
    await pickItem(page, '요소비료')
    await expect(detail(page)).toContainText('70 kg')
    await expect(detail(page).getByRole('row', { name: /사용 차감/ })).toBeVisible()
    for (const n of ['구매·입고 등록', '기준 수량 설정', '재고 조정']) await expect(detail(page).getByRole('button', { name: n })).toBeVisible()

    // 입고 등록 (header action): required fields are validated before sending.
    await page.getByRole('button', { name: '입고 등록', exact: true }).click()
    const form = page.getByRole('form', { name: '입고 등록' })
    await form.getByRole('button', { name: '저장' }).click()
    await expect(form.getByText('대분류를 선택해 주세요.')).toBeVisible()
    await expect(form.getByText('자재명을 입력해 주세요.')).toBeVisible()
    expect(fake.calls).not.toContain('POST /materials/stock')
    await form.getByLabel('거래구분').selectOption('INBOUND')
    await form.getByLabel('대분류').selectOption('FERTILIZER')
    await form.getByLabel('자재명').fill('요소비료')
    await form.getByLabel('수량').fill('50')
    await form.getByLabel('단위').fill('kg')
    await form.getByRole('button', { name: '저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '입고를 등록했습니다' })).toBeVisible()
    expect(fake.bodies['POST /materials/stock']).toMatchObject({ farm_business_id: 'farm-1', material_type: 'FERTILIZER', material_name: '요소비료', txn_type: 'INBOUND', txn_qty: 50, unit: 'kg', txn_date: '2027-05-10' })
    await expect(list(page).getByRole('row', { name: /요소비료/ })).toContainText('120 kg')
    await expect(list(page).getByRole('row', { name: /요소비료/ })).toContainText('정상')

    // 재고 조정: reason is mandatory, a signed quantity, the server answer (negative stock warning) is shown.
    await pickItem(page, '비닐')
    await detail(page).getByRole('button', { name: '재고 조정' }).click()
    const adj = page.getByRole('form', { name: '재고 조정' })
    await adj.getByLabel('증감 수량').fill('-5')
    await adj.getByRole('button', { name: '조정 저장' }).click()
    await expect(adj.getByText('조정 사유를 입력해 주세요.')).toBeVisible()
    await adj.getByLabel('조정 사유').fill('실사 차이')
    await adj.getByRole('button', { name: '조정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '재고를 조정했습니다' })).toBeVisible()
    await expect(page.getByRole('status').filter({ hasText: '재고가 부족합니다(음수 재고)' })).toBeVisible()
    expect(fake.bodies['POST /materials/stock']).toMatchObject({ txn_type: 'ADJUSTMENT', txn_qty: -5, unit: '롤', reason: '실사 차이', material_name: '비닐' })
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MATERIAL-04-05-E2E: 구매 입고는 작형을 고르면 비용 귀속, 없으면 경고 / 서버 오류는 표준 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await page.getByRole('button', { name: '입고 등록', exact: true }).click()
    const form = page.getByRole('form', { name: '입고 등록' })
    await form.getByLabel('대분류').selectOption('PESTICIDE')
    await form.getByLabel('자재명').fill('살균제B')
    await form.getByLabel('수량').fill('4')
    await form.getByLabel('단위').fill('L')
    await form.getByLabel('단가(원)').fill('9000')
    await form.getByRole('button', { name: '저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '구매를 등록했습니다' })).toBeVisible()
    await expect(page.getByRole('status').filter({ hasText: '구매 비용이 기록되지 않았습니다' })).toBeVisible()
    expect(fake.bodies['POST /materials/stock']).toMatchObject({ txn_type: 'PURCHASE', unit_price_amount: 9000 })
    expect(fake.bodies['POST /materials/stock']).not.toHaveProperty('crop_cycle_id')

    await page.getByRole('button', { name: '입고 등록', exact: true }).click()
    const f2 = page.getByRole('form', { name: '입고 등록' })
    await f2.getByLabel('대분류').selectOption('OTHER')
    await f2.getByLabel('자재명').fill('끈')
    await f2.getByLabel('수량').fill('2')
    await f2.getByLabel('단위').fill('개')
    await f2.getByLabel('비용 귀속 작형').selectOption(C1)
    await f2.getByRole('button', { name: '저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '단가가 없어 구매 비용이 0으로 기록되었습니다' })).toBeVisible()
    expect(fake.bodies['POST /materials/stock']).toMatchObject({ crop_cycle_id: C1 })

    // A server rejection with a field error lands under the field; a conflict lands in the banner.
    await page.getByRole('button', { name: '입고 등록', exact: true }).click()
    const f3 = page.getByRole('form', { name: '입고 등록' })
    await f3.getByLabel('대분류').selectOption('OTHER')
    await f3.getByLabel('자재명').fill('끈2')
    await f3.getByLabel('수량').fill('2')
    await f3.getByLabel('단위').fill('개')
    fake.failNext = { status: 400, body: { error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: [{ field: 'txn_qty', code: 'invalid_quantity', message: '구매·입고 수량은 0보다 커야 합니다' }], correlation_id: 'x' } }
    await f3.getByRole('button', { name: '저장' }).click()
    await expect(f3.getByText('구매·입고 수량은 0보다 커야 합니다')).toBeVisible()
  })

  test('TC-FR-MATERIAL-05-04-E2E: 화면 흐름 — SCR-MATERIAL-01 (대분류 고정 4종, 필터, 품목명 정규화 안내)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    // Fixed class list: exactly the four codes plus "전체"; the admin cannot edit them here.
    const filterType = page.getByRole('form', { name: '재고 조회 조건' }).getByLabel('대분류')
    await expect(filterType.locator('option')).toHaveText(['전체', '종자', '비료', '농약', '기타'])
    await expect(page.getByRole('button', { name: /대분류 (추가|편집|수정)/ })).toHaveCount(0)
    await filterType.selectOption('PESTICIDE')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(list(page).getByRole('button', { name: '살충제A', exact: true })).toBeVisible()
    await expect(list(page).getByRole('button', { name: '요소비료', exact: true })).toHaveCount(0)
    expect(fake.urls.some((u) => u.includes('/materials/stock?') && u.includes('material_type=PESTICIDE'))).toBe(true)
    await page.getByRole('button', { name: '초기화' }).click()
    await page.getByRole('form', { name: '재고 조회 조건' }).getByLabel('품목명').fill('요소 비료')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(list(page).getByRole('button', { name: '요소비료', exact: true })).toBeVisible()
    await expect(list(page).getByRole('button', { name: '볍씨', exact: true })).toHaveCount(0)
    expect(fake.urls.some((u) => u.includes('material_name_key='))).toBe(true)
    await page.getByRole('button', { name: '초기화' }).click()

    // Free-text name: a different spelling of an existing item gets a hint (not a block) and is saved as typed.
    await page.getByRole('button', { name: '입고 등록', exact: true }).click()
    const form = page.getByRole('form', { name: '입고 등록' })
    await form.getByLabel('대분류').selectOption('FERTILIZER')
    await form.getByLabel('자재명').fill('요소 비료')
    await expect(form.getByText("같은 품목으로 보이는 기존 표기가 있습니다: '요소비료'")).toBeVisible()
    await form.getByLabel('수량').fill('10')
    await form.getByLabel('단위').fill('kg')
    await form.getByRole('button', { name: '저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '구매를 등록했습니다' })).toBeVisible()
    expect(fake.bodies['POST /materials/stock']).toMatchObject({ material_name: '요소 비료', material_type: 'FERTILIZER' })
    // The server merges by the normalised key: still one item row.
    await expect(list(page).getByRole('button', { name: /요소\s?비료/ })).toHaveCount(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

test.describe('SCR-MATERIAL-01 안전재고 기준', () => {
  test('TC-FR-MATERIAL-08-09-E2E: 화면 흐름 — SCR-MATERIAL-01 (기준 미만 강조, 단위 확인, 기준 설정·변경 사유·이력, 중복 409)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    // 상태 매트릭스: LOW (강조) / OK / UNIT_CHECK (판정 안 함) / NO_BASELINE (기준 설정 안내).
    await expect(list(page).getByRole('row', { name: /요소비료/ })).toContainText('부족')
    await expect(list(page).getByRole('row', { name: /요소비료/ })).toHaveClass(/is-low/)
    await expect(list(page).getByRole('row', { name: /볍씨/ })).toContainText('정상')
    await expect(list(page).getByRole('row', { name: /살충제A/ })).toContainText('단위 확인')
    await expect(list(page).getByRole('row', { name: /비닐/ })).toContainText('기준 없음')
    await pickItem(page, '살충제A')
    await expect(detail(page)).toContainText('기준과 단위가 달라 부족 여부를 판정하지 않았습니다')
    await pickItem(page, '비닐')
    await expect(detail(page)).toContainText('기준 수량이 없습니다')

    // NO_BASELINE → 기준 설정 (new baseline: POST, start date defaults to today).
    await detail(page).getByRole('button', { name: '기준 수량 설정' }).click()
    const form = page.getByRole('form', { name: '기준 수량 설정' })
    await form.getByLabel('기준 수량').fill('-1')
    await form.getByRole('button', { name: '기준 저장' }).click()
    await expect(form.getByText('기준 수량은 0 이상의 숫자로 입력해 주세요.')).toBeVisible()
    await form.getByLabel('기준 수량').fill('2')
    await form.getByRole('button', { name: '기준 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '기준 수량을 설정했습니다' })).toBeVisible()
    expect(fake.bodies['POST /materials/safety-stocks']).toMatchObject({ farm_business_id: 'farm-1', material_type: 'OTHER', material_name: '비닐', unit: '롤', min_qty: 2, effective_start_date: '2027-05-10' })
    await expect(list(page).getByRole('row', { name: /비닐/ })).toContainText('정상')

    // Change of an existing baseline: reason mandatory, PATCH, old row closed (history in the safety tab).
    await pickItem(page, '요소비료')
    await detail(page).getByRole('button', { name: '기준 수량 설정' }).click()
    const change = page.getByRole('form', { name: '기준 수량 설정' })
    await change.getByLabel('기준 수량').fill('60')
    await change.getByRole('button', { name: '기준 저장' }).click()
    await expect(change.getByText('변경 사유를 입력해 주세요.')).toBeVisible()
    expect(fake.calls).not.toContain('PATCH /materials/safety-stocks/s1')
    await change.getByLabel('변경 사유').fill('시비 계획 변경')
    await change.getByRole('button', { name: '기준 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '기준 수량을 변경했습니다' })).toBeVisible()
    expect(fake.bodies['PATCH /materials/safety-stocks/s1']).toEqual({ min_qty: 60, reason: '시비 계획 변경' })
    await expect(list(page).getByRole('row', { name: /요소비료/ })).toContainText('정상')

    // 안전재고 기준 tab: list, duplicate registration answers 409 with the server reason.
    await tab(page, '안전재고 기준').click()
    const rows = region(page, '안전재고 기준 목록')
    await expect(rows.getByRole('row', { name: /요소비료/ })).toContainText('60')
    await expect(rows.getByRole('row', { name: /요소비료/ })).toContainText('시비 계획 변경')
    await page.getByRole('button', { name: '기준 등록' }).click()
    const reg = page.getByRole('form', { name: '기준 등록' })
    await reg.getByLabel('대분류').selectOption('SEED')
    await reg.getByLabel('자재명').fill('볍씨')
    await reg.getByLabel('단위').fill('kg')
    await reg.getByLabel('기준 수량').fill('30')
    await reg.getByLabel('적용 시작일').fill('2027-01-01')
    await reg.getByRole('button', { name: '기준 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '같은 시작일에 이미 있습니다' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

test.describe('SCR-MATERIAL-01 투입 이력·자재비', () => {
  test('TC-FR-MATERIAL-07-06-E2E: 화면 흐름 — SCR-MATERIAL-01 (투입 이력 → 수정 사유 필수 → 수량 0 정정=취소 → 마감 안내)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await usageTab(page)
    const table = region(page, '투입 이력')
    await expect(table.getByRole('row', { name: /요소비료/ })).toContainText('45,000')
    await expect(table.getByRole('row', { name: /볍씨/ })).toContainText('취소')

    await table.getByRole('button', { name: '요소비료', exact: true }).click()
    const panel = region(page, '투입 상세')
    await panel.getByRole('button', { name: '수정' }).click()
    const form = page.getByRole('form', { name: '투입 수정' })
    await expect(form).toContainText('수량을 0으로 정정하면 이 투입은 취소 처리됩니다')
    await form.getByLabel('수량').fill('25')
    await form.getByRole('button', { name: '정정 저장' }).click()
    await expect(form.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
    expect(fake.calls).not.toContain(`PATCH /material-usages/${U1}`)
    await form.getByLabel('정정 사유').fill('계량 오기입')
    await form.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '투입을 정정했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /material-usages/${U1}`]).toEqual({ quantity: 25, reason: '계량 오기입' })
    await expect(table.getByRole('row', { name: /요소비료/ })).toContainText('37,500')

    // Cancel = quantity 0 with its own wording (D is a business-named cancel, never "삭제").
    await table.getByRole('button', { name: '요소비료', exact: true }).click()
    await region(page, '투입 상세').getByRole('button', { name: '투입 취소' }).click()
    const cancel = page.getByRole('form', { name: '투입 취소' })
    await expect(cancel).toContainText('삭제가 아닙니다')
    await cancel.getByLabel('취소 사유').fill('잘못 입력한 행')
    await cancel.getByRole('button', { name: '투입 취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '투입을 취소했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /material-usages/${U1}`]).toEqual({ quantity: 0, reason: '잘못 입력한 행' })
    await expect(table.getByRole('row', { name: /요소비료/ })).toContainText('취소')
    // A cancelled row cannot be corrected again: visible but disabled, with the reason.
    await table.getByRole('button', { name: '요소비료', exact: true }).click()
    const again = region(page, '투입 상세').getByRole('button', { name: '수정' })
    await expect(again).toBeDisabled()
    await expect(region(page, '투입 상세')).toContainText('이미 취소된 투입입니다')

    // Closed month: the server's 409 CLOSED_PERIOD becomes the reopen guidance (not "저장 실패"), the row action is then disabled.
    fake.closedMonths.push('2027-05')
    await page.getByLabel('작업일지', { exact: true }).selectOption({ label: '2027-05-10 방제' })
    await page.getByRole('button', { name: '자재 투입 추가' }).click()
    const add = page.getByRole('form', { name: '자재 투입 추가' })
    await add.getByLabel('대분류').selectOption('SEED')
    await add.getByLabel('자재명').fill('볍씨')
    await add.getByLabel('사용량').fill('1')
    await add.getByLabel('단위').fill('kg')
    await add.getByRole('button', { name: '투입 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '재오픈을 요청한 뒤 다시 시도해 주세요' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MATERIAL-07-06-E2E: 시즌 마감된 작형의 투입은 수정 비활성+사유', async ({ page }) => {
    await enter(page, 'FARM_OWNER')
    await usageTab(page, C3, '2026-06-01 시비')
    const table = region(page, '투입 이력')
    await table.getByRole('button', { name: '요소비료', exact: true }).click()
    const panel = region(page, '투입 상세')
    await expect(panel.getByRole('button', { name: '수정' })).toBeDisabled()
    await expect(panel.getByRole('button', { name: '투입 취소' })).toBeDisabled()
    await expect(panel).toContainText('시즌 마감된 작형이라 수정할 수 없습니다')
    expect(L3).toBeTruthy()
  })

  test('TC-FR-MATERIAL-03-04-E2E: 화면 흐름 — SCR-MATERIAL-01 (자재비 요약: 실거래/표준 구분, 경영원가·현금 기준)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await tab(page, '투입 이력·자재비').click()
    await expect(region(page, '자재비 요약')).toContainText('작형을 선택하면')
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    const sum = region(page, '자재비 요약')
    await expect(sum).toContainText('경영원가(사용일 기준)')
    await expect(sum).toContainText('45,000')
    await expect(sum).toContainText('현금(구매일 기준)')
    await expect(sum).toContainText('100,000')
    await expect(sum.getByRole('row', { name: /실거래 단가/ })).toContainText('45,000')
    await expect(sum.getByRole('row', { name: /비료/ })).toBeVisible()
    await expect(sum.getByRole('row', { name: /2027-05/ })).toBeVisible()
    expect(fake.urls.some((u) => u.startsWith('/api/v1/materials/cost-summary?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    // The two sources disagreeing is surfaced, not hidden.
    await page.getByLabel('작형', { exact: true }).selectOption(C3)
    await expect(sum).toContainText('원가 기록과 투입 합계가 다릅니다')
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

test.describe('역할별 화면 권한 (ROLE)', () => {
  for (const [id, fr] of [['TC-FR-MATERIAL-04-06-E2E', 'FR-MATERIAL-04'], ['TC-FR-MATERIAL-05-05-E2E', 'FR-MATERIAL-05'], ['TC-FR-MATERIAL-08-10-E2E', 'FR-MATERIAL-08']] as const) {
    test(`${id}: 화면 권한 — 메뉴·직접 URL·버튼 (${fr})`, async ({ page }) => {
      test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
      // Allowed: FARM_OWNER sees every action.
      await enter(page, 'FARM_OWNER')
      await expect(page.getByRole('button', { name: '입고 등록', exact: true })).toBeVisible()
      await pickItem(page, '볍씨')
      for (const n of ['구매·입고 등록', '기준 수량 설정', '재고 조정']) await expect(detail(page).getByRole('button', { name: n })).toBeVisible()
    })
    for (const role of ['ACCOUNT_MANAGER', 'FIELD_WORKER', 'SYS_ADMIN'] as RoleCode[]) {
      test(`${id}: ${role}은 메뉴가 숨겨지고 직접 URL도 차단된다 (${fr})`, async ({ page }) => {
        const fake = await enter(page, role, { url: PC }) // direct URL entry
        await expect(page).toHaveURL(/\/forbidden/)
        await expandAllGroups(page)
        await expect(sidebar(page).getByText('자재 관리', { exact: true })).toHaveCount(0)
        expect(fake.calls.filter((c) => c.includes('/materials/'))).toEqual([])
      })
    }
  }
  test('TC-FR-MATERIAL-04-06-E2E: FARM_MANAGER와 FARM_OWNER는 Sidebar에 자재 관리가 보인다 / 그 밖의 역할은 안 보인다', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    for (const role of MANAGERS) {
      const p = await page.context().newPage()
      await installFakeMaterial(p, { role })
      await login(p, '/forbidden')
      await expandAllGroups(p)
      await expect(sidebar(p).getByText('자재 관리', { exact: true })).toHaveCount(1)
      await p.close()
    }
    for (const role of NO_ACCESS) {
      const p = await page.context().newPage()
      await installFakeMaterial(p, { role })
      await login(p, '/forbidden')
      await expandAllGroups(p)
      await expect(sidebar(p).getByText('자재 관리', { exact: true }), role).toHaveCount(0)
      await p.close()
    }
  })

  test('TC-FR-MATERIAL-07-07-E2E: 화면 권한 — 정정 권한(MATERIAL_CREATE)이 없으면 수정·취소 버튼이 보이지 않는다', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const { SEED_PERMISSIONS } = await import('../menu/support/seedPermissions')
    const perms = SEED_PERMISSIONS.FARM_MANAGER.filter((p) => p !== 'MATERIAL_CREATE')
    await enter(page, 'FARM_MANAGER', { permissions: perms })
    await usageTab(page)
    await region(page, '투입 이력').getByRole('button', { name: '요소비료', exact: true }).click()
    const panel = region(page, '투입 상세')
    await expect(panel.getByRole('heading', { level: 2, name: '요소비료' })).toBeVisible()
    await expect(panel.getByRole('button', { name: '수정' })).toHaveCount(0)
    await expect(panel.getByRole('button', { name: '투입 취소' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '자재 투입 추가' })).toHaveCount(0)
    // Allowed role: both available.
    const p2 = await page.context().newPage()
    await installFakeMaterial(p2, { role: 'FARM_OWNER' })
    await login(p2, PC)
    await usageTab(p2)
    await region(p2, '투입 이력').getByRole('button', { name: '요소비료', exact: true }).click()
    await expect(region(p2, '투입 상세').getByRole('button', { name: '수정' })).toBeEnabled()
    await p2.close()
  })

  test('TC-FR-MATERIAL-03-05-E2E: 화면 권한 — 자재비는 금액 열람 권한자에게만 (FIELD_WORKER·AM은 화면 차단, 모바일 화면에 단가·금액 없음)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await enter(page, 'FIELD_WORKER', { url: mobileUrl(L1) })
    await expect(page.getByRole('heading', { level: 1, name: '자재 사용 기록' })).toBeVisible()
    await expect(page.getByLabel(/단가/)).toHaveCount(0)
    await expect(page.locator('#main-content').getByText(/단가|금액|원가|자재비/)).toHaveCount(0)
    expect(fake.calls.filter((c) => c.includes('cost-summary') || c.includes('/materials/stock'))).toEqual([])
    const p1 = await page.context().newPage()
    const f1 = await installFakeMaterial(p1, { role: 'FIELD_WORKER' })
    await login(p1, PC) // direct URL entry
    await expect(p1).toHaveURL(/\/forbidden/)
    expect(f1.calls.filter((c) => c.includes('cost-summary') || c.includes('/materials/stock'))).toEqual([])
    await p1.close()
    // A user with MATERIAL_MANAGE but without COST_VIEW: the screen opens, no price field and no amount column.
    const { SEED_PERMISSIONS } = await import('../menu/support/seedPermissions')
    const p2 = await page.context().newPage()
    await installFakeMaterial(p2, { role: 'FARM_MANAGER', permissions: SEED_PERMISSIONS.FARM_MANAGER.filter((p) => p !== 'COST_VIEW') })
    await login(p2, PC)
    await p2.getByRole('button', { name: '입고 등록', exact: true }).click()
    await expect(p2.getByRole('form', { name: '입고 등록' }).getByLabel('단가(원)')).toHaveCount(0)
    await p2.close()
  })

  test('TC-FR-MATERIAL-02-05-E2E: 화면 권한 — 상세 입력은 MATERIAL_CREATE 권한자만 (AM·CO는 모바일 자재 행 차단)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    for (const role of ['ACCOUNT_MANAGER', 'CONSULTANT', 'SALES_MANAGER'] as RoleCode[]) {
      const p = await page.context().newPage()
      await installFakeMaterial(p, { role })
      await login(p, mobileUrl(L1))
      await expect(p, role).toHaveURL(/\/forbidden/)
      await p.close()
    }
    await enter(page, 'FIELD_WORKER', { url: mobileUrl(L1) })
    await page.getByLabel('대분류').selectOption('PESTICIDE')
    await expect(page.getByLabel('방제 대상')).toBeVisible()
    await expect(page.getByLabel('희석 배수')).toBeVisible()
  })

  test('TC-FR-MATERIAL-01-05-E2E: 화면 권한 — FIELD_WORKER는 단가·금액 입력란이 없고 요청에도 금액이 없다, 투입 목록은 요청하지 않는다', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await enter(page, 'FIELD_WORKER', { url: mobileUrl(L1) })
    await page.getByLabel('대분류').selectOption('FERTILIZER')
    await page.getByLabel('자재명').fill('복합비료')
    await page.getByLabel('사용량').fill('3')
    await page.getByLabel('단위').fill('kg')
    await expect(page.getByLabel(/단가/)).toHaveCount(0)
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '자재 행을 저장했습니다' })).toBeVisible()
    const body = fake.bodies[`POST /work-logs/${L1}/materials`] as Record<string, unknown>
    expect(Object.keys(body).filter((k) => /price|amount|cost/.test(k) && k !== 'unit_price_type')).toEqual([])
    // FIELD_WORKER has no MATERIAL_VIEW: the list endpoint (403 for him) is never called.
    expect(fake.calls).not.toContain(`GET /work-logs/${L1}/materials`)
    // The saved row is shown from the POST answer (no money in it).
    await expect(page.getByRole('region', { name: '이번에 저장한 자재' }).getByText('복합비료')).toBeVisible()
    await expect(page.getByText(/원$/)).toHaveCount(0)
    // A manager role (money allowed) sees the price field.
    const p2 = await page.context().newPage()
    await installFakeMaterial(p2, { role: 'FARM_MANAGER' })
    await login(p2, mobileUrl(L1))
    await expect(p2.getByLabel('단가(원)')).toBeVisible()
    await p2.close()
  })
})

test.describe('자재 투입 입력 (SCR-WORK-M-01 자재 행 / SCR-MATERIAL-01 투입 추가)', () => {
  test('TC-FR-MATERIAL-01-04-E2E: 화면 흐름 — SCR-MATERIAL-01, SCR-WORK-M-01 (PC에서 일지 선택 → 투입 추가 → 목록 반영 → 재고 차감)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await usageTab(page, C1, '2027-05-10 방제')
    await page.getByRole('button', { name: '자재 투입 추가' }).click()
    const add = page.getByRole('form', { name: '자재 투입 추가' })
    await add.getByLabel('대분류').selectOption('FERTILIZER')
    await add.getByLabel('자재명').fill('요소비료')
    await add.getByLabel('사용량').fill('90')
    await add.getByLabel('단위').fill('kg')
    await add.getByLabel('단가(원)').fill('1500')
    await add.getByRole('button', { name: '투입 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '투입을 저장했습니다' })).toBeVisible()
    // 재고 부족(음수 재고) warning from the server is shown with the saved message.
    await expect(page.getByRole('status').filter({ hasText: '재고가 부족합니다(음수 재고)' })).toBeVisible()
    expect(fake.bodies[`POST /work-logs/${L2}/materials`]).toMatchObject({ material_type: 'FERTILIZER', material_name: '요소비료', quantity: 90, unit: 'kg', unit_price_type: 'ACTUAL', unit_price_amount: 1500 })
    await expect(region(page, '투입 이력').getByRole('row', { name: /요소비료/ })).toContainText('135,000')
    // The stock tab shows the deduction.
    await tab(page, '재고', true).click()
    await expect(list(page).getByRole('row', { name: /요소비료/ })).toContainText('-20 kg')
    // Without a price the cost is 0 and the warning says so.
    await tab(page, '투입 이력·자재비').click()
    await page.getByRole('button', { name: '자재 투입 추가' }).click()
    const a2 = page.getByRole('form', { name: '자재 투입 추가' })
    await a2.getByLabel('대분류').selectOption('SEED')
    await a2.getByLabel('자재명').fill('볍씨')
    await a2.getByLabel('사용량').fill('1')
    await a2.getByLabel('단위').fill('kg')
    await a2.getByRole('button', { name: '투입 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '단가가 없어 자재비가 0으로 기록되었습니다' })).toBeVisible()
  })

  test('TC-FR-MATERIAL-01-08-E2E: 모바일에서 자재 행 추가 (SCR-WORK-M-01) — 저장 후 작업일지에 자재 행이 표시된다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: mobileUrl(L1) })
    await expect(page.getByRole('heading', { level: 1, name: '자재 사용 기록' })).toBeVisible()
    await expect(region(page, '작업일지의 자재 행').getByRole('row', { name: /요소비료/ })).toBeVisible() // already saved rows (MATERIAL_VIEW)
    await page.getByLabel('대분류').selectOption('SEED')
    await page.getByLabel('자재명').fill('찰벼 종자')
    await page.getByLabel('사용량').fill('12')
    await page.getByLabel('단위').fill('kg')
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '자재 행을 저장했습니다' })).toBeVisible()
    expect(fake.bodies[`POST /work-logs/${L1}/materials`]).toMatchObject({ material_type: 'SEED', material_name: '찰벼 종자', quantity: 12, unit: 'kg' })
    await expect(region(page, '작업일지의 자재 행').getByRole('row', { name: /찰벼 종자/ })).toBeVisible()
    // The form is cleared and ready for the next row; touch targets are at least 44px.
    await expect(page.getByLabel('자재명')).toHaveValue('')
    const box = await page.getByRole('button', { name: '자재 행 저장' }).boundingBox()
    expect(box!.height).toBeGreaterThanOrEqual(44)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MATERIAL-02-04-E2E: 화면 흐름 — SCR-WORK-M-01, SCR-MATERIAL-01 (비료·농약 상세정보가 투입 기록에 연결된다)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: mobileUrl(L1) })
    await page.getByLabel('대분류').selectOption('FERTILIZER')
    await expect(page.getByLabel('성분비(N-P-K)')).toBeVisible()
    await expect(page.getByLabel('방제 대상')).toHaveCount(0)
    await page.getByLabel('자재명').fill('복합비료')
    await page.getByLabel('사용량').fill('4')
    await page.getByLabel('단위').fill('kg')
    await page.getByLabel('성분비(N-P-K)').fill('21-17-17')
    await page.getByLabel('시용 방법').fill('살포')
    await page.getByLabel('면적당 시용량').fill('20')
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '자재 행을 저장했습니다' })).toBeVisible()
    expect(fake.allBodies[`POST /work-logs/${L1}/materials`][0]).toMatchObject({ fertilizer_detail: { npk_ratio: '21-17-17', application_method: '살포', application_amount_per_area: 20 } })
    await expect(region(page, '작업일지의 자재 행').getByRole('row', { name: /복합비료/ })).toContainText('21-17-17')

    await page.getByLabel('대분류').selectOption('PESTICIDE')
    await expect(page.getByLabel('성분비(N-P-K)')).toHaveCount(0)
    await page.getByLabel('자재명').fill('살충제A')
    await page.getByLabel('사용량').fill('1')
    await page.getByLabel('단위').fill('L')
    await page.getByLabel('방제 대상').fill('벼멸구')
    await page.getByLabel('안전사용기준(일)').fill('400')
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByText('0~365 사이 정수')).toBeVisible()
    await page.getByLabel('안전사용기준(일)').fill('14')
    await page.getByLabel('희석 배수').fill('1000배')
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '자재 행을 저장했습니다' })).toBeVisible()
    expect(fake.allBodies[`POST /work-logs/${L1}/materials`][1]).toMatchObject({ pesticide_detail: { target_pest: '벼멸구', phi_days: 14, dilution_ratio: '1000배' } })
    expect(fake.allBodies[`POST /work-logs/${L1}/materials`][1]).not.toHaveProperty('fertilizer_detail')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MATERIAL-01-06-E2E: 모바일 — 네트워크 불안정 시 입력 보존·재시도, 중복 등록 없음', async ({ page }) => {
    const fake = await enter(page, 'FIELD_WORKER', { url: mobileUrl(L1) })
    await page.getByLabel('대분류').selectOption('FERTILIZER')
    await page.getByLabel('자재명').fill('복합비료')
    await page.getByLabel('사용량').fill('3')
    await page.getByLabel('단위').fill('kg')
    fake.offline = true
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있으니' })).toBeVisible()
    // Nothing lost: every field keeps its value; no row was added.
    await expect(page.getByLabel('자재명')).toHaveValue('복합비료')
    await expect(page.getByLabel('사용량')).toHaveValue('3')
    await expect(page.getByLabel('단위')).toHaveValue('kg')
    await expect(page.getByRole('region', { name: '이번에 저장한 자재' }).getByText('복합비료')).toHaveCount(0)
    // A second failing attempt does not duplicate or clear anything.
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByLabel('자재명')).toHaveValue('복합비료')
    // Network back: retry sends the same content once.
    fake.offline = false
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '자재 행을 저장했습니다' })).toBeVisible()
    expect(fake.usages.filter((u) => u.work_log_id === L1 && u.material_name === '복합비료')).toHaveLength(1)
    await expect(page.getByLabel('자재명')).toHaveValue('')
    // Double tap while a request is in flight sends one request only.
    await page.getByLabel('대분류').selectOption('SEED')
    await page.getByLabel('자재명').fill('볍씨2')
    await page.getByLabel('사용량').fill('1')
    await page.getByLabel('단위').fill('kg')
    await page.getByRole('button', { name: '자재 행 저장' }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '자재 행을 저장했습니다' })).toBeVisible()
    expect(fake.usages.filter((u) => u.material_name === '볍씨2')).toHaveLength(1)
  })

  test('TC-FR-MATERIAL-01-06-E2E: 응답이 유실되어 재시도해도 서버 목록을 다시 확인해 중복 저장하지 않는다(MATERIAL_VIEW 보유자)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: mobileUrl(L1) })
    await page.getByLabel('대분류').selectOption('OTHER')
    await page.getByLabel('자재명').fill('멀칭 필름')
    await page.getByLabel('사용량').fill('2')
    await page.getByLabel('단위').fill('롤')
    fake.dropResponseNext = true // the server saves it, the answer is lost
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '입력한 내용은 그대로 남아 있으니' })).toBeVisible()
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '자재 행을 저장했습니다' })).toBeVisible()
    expect(fake.usages.filter((u) => u.material_name === '멀칭 필름')).toHaveLength(1)
    expect(fake.allBodies[`POST /work-logs/${L1}/materials`]).toHaveLength(1)
  })

  test('자재 사용 기록: 서버 오류 안내 (마감 409 · 분류 422 · 단가 403)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: mobileUrl(L3) })
    await page.getByLabel('대분류').selectOption('SEED')
    await page.getByLabel('자재명').fill('볍씨')
    await page.getByLabel('사용량').fill('1')
    await page.getByLabel('단위').fill('kg')
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '재오픈을 요청한 뒤 다시 시도해 주세요' })).toBeVisible()
    await expect(page.getByLabel('자재명')).toHaveValue('볍씨') // kept
    fake.failNext = { status: 422, body: { error_code: 'UNPROCESSABLE', message: '대분류는 4종만 허용됩니다', field_errors: [{ field: 'material_type', code: 'invalid_choice', message: '대분류는 4종 중 하나입니다' }], correlation_id: 'x' } }
    await page.getByRole('button', { name: '자재 행 저장' }).click()
    await expect(page.getByText('대분류는 4종 중 하나입니다')).toBeVisible()
  })
})
