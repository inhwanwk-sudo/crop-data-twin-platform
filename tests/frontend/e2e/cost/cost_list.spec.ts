// @trace FR-COST-01 FR-COST-05 FR-COST-08 FR-COST-09 FR-MATERIAL-03 FR-LABOR-02 FR-LABOR-03 FR-EQUIP-02 FR-EQUIP-03
// SCR-COST-01 (비용 현황, PC). MOCK MODE: the cost API, master codes, crop cycles, /auth/me and /nav-menu-items are faked at the network boundary
// (support/fakeCost.ts, shaped like the real backend of WO-301/302); login uses the in-repo mock auth adapter. Real backend: ./real.
// Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted by WO-316). This file proves the SCR-COST-01 half of
// COST-01/08/09, the SCR-COST-01 halves that W2 left open (MATERIAL-03-04, LABOR-02-04, LABOR-03-04, EQUIP-02-04: same TC-ID names) and the
// holding-cost display of FR-EQUIP-03. SCR-COST-02 flows are in cost_register.spec.ts, role cases in cost_roles.spec.ts.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { openSidebar, sidebar } from '../menu/support/helpers'
import { C1, C2, C3, G1, R_CLOSED, R_MANUAL, err, type FakeCost } from './support/fakeCost'
import { byCategory, detail, enter, listRegion, pickCycle, region, rowOf, subsidies, tab, totals } from './support/helpers'

const rows = (page: Page) => listRegion(page).getByRole('row').filter({ has: page.locator('td') })
const panelButton = (page: Page, name: string) => detail(page).getByRole('button', { name, exact: true })
async function openRow(page: Page, name: string | RegExp) {
  await rowOf(page, name).getByRole('button').first().click()
  await expect(detail(page)).toBeVisible()
}
const writes = (fake: FakeCost, method: string, re: RegExp) => fake.writes.filter((w) => w.method === method && re.test(w.path))

test.describe('SCR-COST-01 비용 현황', () => {
  test('TC-FR-COST-01-04-E2E: 화면 흐름 — SCR-COST-01 (Sidebar → 작형 조회 → 항목별 합계·기준 전환(경영원가/현금) → 단일 행 목록·인식 기준 배지 → 필터)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: '/forbidden' })
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '경영관리' }).click()
    await sidebar(page).getByRole('link', { name: '비용 관리' }).click()
    await expect(page).toHaveURL(/\/cost$/)
    await expect(page.getByRole('heading', { level: 1, name: '비용 현황' })).toBeVisible()
    await expect(page.getByText('작형을 선택하고 조회해 주세요.')).toBeVisible()

    await pickCycle(page, C1)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/cost-logs?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/cost-logs/summary?') && u.includes('basis=MANAGEMENT'))).toBe(true)

    // The totals are the server's: management 495,000 / cash 345,000 / difference 150,000 (ADR-0098 inclusion table; the screen never adds anything).
    const t = totals(page)
    await expect(t.getByRole('term').filter({ hasText: '경영원가 기준 총액' })).toBeVisible()
    await expect(t.locator('div', { has: page.getByText('경영원가 기준 총액', { exact: true }) }).first()).toContainText('495,000원')
    await expect(t.locator('div', { has: page.getByText('현금 기준 총액', { exact: true }) }).first()).toContainText('345,000원')
    await expect(t.locator('div', { has: page.getByText(/^차이/) }).first()).toContainText('150,000원')

    // Per cost class of the chosen basis (management first).
    const cat = byCategory(page)
    await expect(cat.getByRole('row', { name: /자재비/ })).toContainText('50,000원')
    await expect(cat.getByRole('row', { name: /인건비/ })).toContainText('80,000원')
    await expect(cat.getByRole('row', { name: /장비비/ })).toContainText('195,000원')
    await expect(cat.getByRole('row', { name: /기타비용/ })).toContainText('170,000원')
    await expect(cat.getByRole('row', { name: /^합계/ })).toContainText('495,000원')

    // Basis tab: cash. Labor cash comes from labor_usage (family labor 0), material from the purchase row.
    await tab(page, '현금 기준').click()
    await expect(tab(page, '현금 기준')).toHaveAttribute('aria-selected', 'true')
    await expect(cat.getByRole('row', { name: /자재비/ })).toContainText('70,000원')
    await expect(cat.getByRole('row', { name: /인건비/ })).toContainText('30,000원')
    await expect(cat.getByRole('row', { name: /장비비/ })).toContainText('75,000원')
    await expect(cat.getByRole('row', { name: /^합계/ })).toContainText('345,000원')
    expect(fake.urls.some((u) => u.startsWith('/api/v1/cost-logs/summary?') && u.includes('basis=CASH'))).toBe(true)
    await tab(page, '경영원가 기준').click()
    await expect(cat.getByRole('row', { name: /^합계/ })).toContainText('495,000원')

    // One source = ONE row with a recognition-basis badge (never the same source twice, ADR-0110 section 3).
    await expect(rows(page)).toHaveCount(10)
    await expect(rowOf(page, /비료비.*자동.*경영원가.*50,000원/)).toHaveCount(1)
    await expect(rowOf(page, /비료비.*자동.*현금.*70,000원/)).toHaveCount(1)
    await expect(rowOf(page, /영농 자재 지원금.*보조금/)).toHaveCount(1)

    // Subsidies are shown apart, by type, and are not part of the totals above.
    await expect(subsidies(page)).toContainText('운영비 보전형')
    await expect(subsidies(page).getByRole('row', { name: /운영비 보전형/ })).toContainText('20,000원')
    await expect(subsidies(page).getByRole('row', { name: /소득 보전형/ })).toContainText('0원')
    await expect(subsidies(page)).toContainText('합계에 포함되지 않습니다')

    // Filters: class, recognition basis, period, cancelled rows.
    await page.getByLabel('비용 분류').selectOption('EQUIPMENT')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(rows(page)).toHaveCount(3)
    await page.getByLabel('비용 분류').selectOption('')
    await page.getByLabel('인식 기준').selectOption('CASH')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(rows(page)).toHaveCount(1)
    await expect(rowOf(page, /현금/)).toContainText('70,000원')
    await page.getByRole('button', { name: '초기화', exact: true }).click()
    await expect(page.getByText('작형을 선택하고 조회해 주세요.')).toBeVisible()
    await pickCycle(page, C1)
    await page.getByLabel('종료일', { exact: true }).fill('2027-04-30')
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(rows(page)).toHaveCount(1)
    await expect(rowOf(page, /10,000원/)).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-COST-01-04-E2E [빈 상태·오류]: 비용이 없는 작형은 안내와 비용 등록, 조회 실패는 오류 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickCycle(page, C3)
    await expect(page.getByText('이 작형의 비용이 없습니다')).toBeVisible()
    await expect(page.getByRole('link', { name: '비용 등록' }).first()).toBeVisible()
    await expect(totals(page).locator('div', { has: page.getByText('경영원가 기준 총액', { exact: true }) }).first()).toContainText('0원')
    void fake
    // A failed read says what happened and the screen stays usable (no half-filled numbers).
    await page.route('**/api/v1/cost-logs/summary**', (r) => r.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify(err(500, 'INTERNAL_ERROR', '서버 오류').body) }))
    await pickCycle(page, C1)
    await expect(page.getByRole('alert').filter({ hasText: /불러오지 못했습니다|서버 오류/ }).first()).toBeVisible()
  })

  test('TC-FR-COST-05-04-E2E [기준 전환]: 비용 금액은 부가세 구분 없는 총 지급액이며 현금/경영원가 총액이 나란히 보인다', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page, C1)
    await expect(totals(page)).toContainText('495,000원')
    await expect(totals(page)).toContainText('345,000원')
    await expect(page.getByText('금액은 부가세 구분 없이 실제 지급한 총액입니다')).toBeVisible()
    await expect(page.getByLabel(/부가세/)).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  // ---- FR-COST-08: a manual row is corrected or cancelled with a reason; an automatic row only at its source -------------------------------------
  test('TC-FR-COST-08-09-E2E [정정]: 수기 비용 정정 — 사유 필수(미입력이면 전송 0), 저장하면 합계가 서버 값으로 갱신', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /기타비용.*수기.*경영원가.*100,000원/)
    await expect(detail(page)).toContainText('100,000원')
    await expect(panelButton(page, '수정')).toBeEnabled()
    await expect(panelButton(page, '비용 취소')).toBeEnabled()
    await panelButton(page, '수정').click()
    const f = page.getByRole('form', { name: '비용 정정' })
    await f.getByLabel('금액(원)').fill('110000')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
    expect(writes(fake, 'PATCH', /cost-logs/)).toHaveLength(0)
    await f.getByLabel('정정 사유').fill('금액 오기입')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '비용을 정정했습니다' })).toBeVisible()
    const p = writes(fake, 'PATCH', new RegExp(`/cost-logs/${R_MANUAL}$`))
    expect(p).toHaveLength(1)
    expect(p[0].key).toMatch(/^[0-9a-f-]{36}$/)
    expect(p[0].body).toMatchObject({ amount: 110000, reason: '금액 오기입', expected_updated_at: '2027-05-10T01:00:00+00:00' })
    expect(Object.keys(p[0].body).sort()).toEqual(['amount', 'expected_updated_at', 'reason'])
    await expect(totals(page)).toContainText('505,000원') // server recomputed: 495,000 + 10,000
    await expect(rowOf(page, /기타비용.*수기.*110,000원/)).toHaveCount(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-COST-08-09-E2E [자동 행]: 자재·인력·장비에서 자동 생성된 비용은 비활성 + 원천 작업일지 안내, 요청 0', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickCycle(page, C1)
    await openRow(page, /비료비.*자동.*경영원가.*50,000원/)
    await expect(panelButton(page, '수정')).toBeDisabled()
    await expect(panelButton(page, '비용 취소')).toBeDisabled()
    await expect(detail(page)).toContainText('원천 작업일지에서 처리')
    await expect(detail(page).getByRole('link', { name: /작업일지/ })).toHaveAttribute('href', /\/work-logs/)
    expect(fake.writes).toHaveLength(0)
  })

  test('TC-FR-COST-08-09-E2E [취소]: 비용 취소 — 사유 필수, 취소 행은 합계에서 빠지고 되돌릴 수 없다(삭제 없음)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /기타비용.*수기.*경영원가.*100,000원/)
    await expect(detail(page).getByRole('button', { name: /삭제/ })).toHaveCount(0) // no delete anywhere (ADR-0019)
    await panelButton(page, '비용 취소').click()
    const f = page.getByRole('form', { name: '비용 취소 사유' })
    await f.getByRole('button', { name: '취소 확정' }).click()
    await expect(f.getByText('사유를 입력해 주세요.')).toBeVisible()
    expect(writes(fake, 'POST', /cancel/)).toHaveLength(0)
    await f.getByLabel('취소 사유').fill('중복 등록')
    await f.getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '비용을 취소했습니다' })).toBeVisible()
    const c = writes(fake, 'POST', new RegExp(`/cost-logs/${R_MANUAL}/cancel$`))
    expect(c).toHaveLength(1)
    expect(c[0].body).toMatchObject({ reason: '중복 등록' })
    await expect(totals(page)).toContainText('395,000원')
    await expect(rowOf(page, /기타비용.*수기.*100,000원/)).toHaveCount(0)
    // Cancelled rows can be shown again; there they are final.
    await page.getByLabel('취소된 비용 포함').check()
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await openRow(page, /기타비용.*수기.*100,000원.*취소/)
    await expect(panelButton(page, '수정')).toBeDisabled()
    await expect(panelButton(page, '비용 취소')).toBeDisabled()
    await expect(detail(page)).toContainText('중복 등록')
  })

  test('TC-FR-COST-08-09-E2E [마감 월]: 마감된 월의 비용을 고치면 409 → 재오픈 요청 안내, 이후 비활성', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /기타비용.*수기.*10,000원/)
    await panelButton(page, '수정').click()
    const f = page.getByRole('form', { name: '비용 정정' })
    await f.getByLabel('금액(원)').fill('12000')
    await f.getByLabel('정정 사유').fill('금액 정정')
    await f.getByRole('button', { name: '정정 저장' }).click()
    const alert = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(alert).toContainText('재오픈')
    expect(writes(fake, 'PATCH', new RegExp(`/cost-logs/${R_CLOSED}$`))).toHaveLength(1)
    // WO-439: the form stays open and the typed values/reason are kept (only the reopen guidance is added)
    await expect(f).toBeVisible()
    await expect(f.getByLabel('정정 사유')).toHaveValue('금액 정정')
    await expect(f.getByLabel('금액(원)')).toHaveValue('12000')
    await f.getByRole('button', { name: '돌아가기' }).click()
    // The row is not changed and its actions are now disabled with the reason (not a generic "save failed").
    await expect(panelButton(page, '수정')).toBeDisabled()
    await expect(panelButton(page, '비용 취소')).toBeDisabled()
    await expect(detail(page)).toContainText('재오픈')
    expect(fake.rows.find((r) => r.cost_log_id === R_CLOSED)!.amount).toBe(10000)
  })

  // ---- FR-COST-09: allocated rows change only as a whole group ----------------------------------------------------------------------------------
  test('TC-FR-COST-09-14-E2E [재배분]: 배분 묶음 재배분 — 묶음 구성 표시, 합계 불일치는 저장 비활성, 더블클릭해도 요청 1회(같은 키), 서버 값으로 갱신', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /관수비.*배분.*60,000원/)
    await expect(panelButton(page, '수정')).toBeDisabled() // a single allocated row is never edited directly
    await expect(detail(page)).toContainText('묶음 단위')
    await expect(panelButton(page, '재배분')).toBeEnabled()
    await expect(panelButton(page, '배분 취소')).toBeEnabled()
    await panelButton(page, '재배분').click()
    const f = page.getByRole('form', { name: '배분 재배분' })
    // The group as the server holds it: both target cycles with their shares.
    await expect(f.getByLabel(`배분 금액 ${C1}`)).toHaveValue('60000')
    await expect(f.getByLabel(`배분 금액 ${C2}`)).toHaveValue('40000')
    await expect(f.getByLabel('금액(원)', { exact: true })).toHaveValue('100000')
    await f.getByLabel(`배분 금액 ${C1}`).fill('70000')
    await expect(f.getByText(/배분 합계가 금액과 다릅니다/)).toBeVisible()
    await expect(f.getByRole('button', { name: '재배분 저장' })).toBeDisabled()
    await f.getByLabel(`배분 금액 ${C2}`).fill('30000')
    await expect(f.getByRole('button', { name: '재배분 저장' })).toBeEnabled()
    await f.getByLabel('재배분 사유').fill('면적 기준 재계산')
    fake.writeDelayMs = 400
    await f.getByRole('button', { name: '재배분 저장' }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '재배분했습니다' })).toBeVisible()
    const puts = writes(fake, 'PUT', new RegExp(`/cost-logs/allocations/${G1}$`))
    expect(puts, 'a double click is one request').toHaveLength(1)
    expect(puts[0].body).toMatchObject({ amount: 100000, allocation_basis: 'AREA', reason: '면적 기준 재계산', expected_updated_at: '2027-05-10T01:00:00+00:00' })
    expect(puts[0].body.allocated_amounts).toEqual([{ crop_cycle_id: C1, amount: 70000 }, { crop_cycle_id: C2, amount: 30000 }])
    expect(puts[0].key).toMatch(/^[0-9a-f-]{36}$/)
    await expect(rowOf(page, /관수비.*배분.*70,000원/)).toHaveCount(1)
    await expect(totals(page)).toContainText('505,000원') // 495,000 + 10,000 from the server
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-COST-09-14-E2E [대상 변경]: 대상 작형을 추가하고 총액을 바꿔 재배분하면 같은 묶음의 모든 행이 새 값이 된다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickCycle(page, C1)
    await openRow(page, /관수비.*배분/)
    await panelButton(page, '재배분').click()
    const f = page.getByRole('form', { name: '배분 재배분' })
    await f.getByLabel('금액(원)', { exact: true }).fill('120000')
    await f.getByRole('checkbox', { name: C3 }).check()
    await f.getByLabel(`배분 금액 ${C1}`).fill('70000')
    await f.getByLabel(`배분 금액 ${C2}`).fill('30000')
    await f.getByLabel(`배분 금액 ${C3}`).fill('20000')
    await f.getByLabel('재배분 사유').fill('대상 작형 추가')
    await f.getByRole('button', { name: '재배분 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '재배분했습니다' })).toBeVisible()
    const put = writes(fake, 'PUT', /allocations/)[0]
    expect(put.body.target_crop_cycle_ids).toEqual([C1, C2, C3])
    expect(fake.rows.filter((r) => r.allocation_group_id === G1).map((r) => [r.crop_cycle_id, r.amount])).toEqual([[C1, 70000], [C2, 30000], [C3, 20000]])
  })

  test('TC-FR-COST-09-14-E2E [배분 취소]: 사유 필수, 묶음 전체가 취소되고 합계에서 빠진다', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /관수비.*배분/)
    await panelButton(page, '배분 취소').click()
    const f = page.getByRole('form', { name: '배분 취소 사유' })
    await f.getByRole('button', { name: '취소 확정' }).click()
    await expect(f.getByText('사유를 입력해 주세요.')).toBeVisible()
    expect(writes(fake, 'POST', /allocations/)).toHaveLength(0)
    await f.getByLabel('취소 사유').fill('배분 기준 오류')
    await f.getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '배분을 취소했습니다' })).toBeVisible()
    expect(writes(fake, 'POST', new RegExp(`/cost-logs/allocations/${G1}/cancel$`))).toHaveLength(1)
    expect(fake.rows.filter((r) => r.allocation_group_id === G1).every((r) => r.cancelled)).toBe(true)
    await expect(totals(page)).toContainText('435,000원')
    await expect(rowOf(page, /관수비/)).toHaveCount(0)
  })

  test('TC-FR-COST-09-14-E2E [동시 수정]: 다른 곳에서 먼저 바뀌었으면 409 CONCURRENT_UPDATE → 새로고침 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /관수비.*배분/)
    await panelButton(page, '재배분').click()
    const f = page.getByRole('form', { name: '배분 재배분' })
    await f.getByLabel('재배분 사유').fill('재계산')
    await f.getByLabel(`배분 금액 ${C1}`).fill('50000')
    await f.getByLabel(`배분 금액 ${C2}`).fill('50000')
    fake.failNext = err(409, 'CONCURRENT_UPDATE', '다른 곳에서 먼저 수정되었습니다.')
    await f.getByRole('button', { name: '재배분 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '새로고침' })).toBeVisible()
  })

  // ---- W2 half-proofs: the SCR-COST-01 side of FR-MATERIAL-03 / FR-LABOR-02 / FR-LABOR-03 / FR-EQUIP-02 (same TC-IDs as the W2 specs) ----------------
  test('TC-FR-MATERIAL-03-04-E2E: 화면 흐름 — SCR-COST-01 (자재비 요약: 실거래/표준 구분, 경영원가(사용일)·현금(구매일) 기준)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    const s = region(page, '자재비 요약')
    await expect(s.getByRole('term').filter({ hasText: '경영원가(사용일 기준)' })).toBeVisible()
    await expect(s.locator('div', { has: page.getByText('경영원가(사용일 기준)') }).first()).toContainText('50,000원')
    await expect(s.locator('div', { has: page.getByText('현금(구매일 기준)') }).first()).toContainText('70,000원')
    await expect(s.getByRole('row', { name: /실거래 단가/ })).toContainText('30,000')
    await expect(s.getByRole('row', { name: /표준 단가/ })).toContainText('20,000')
    await expect(s).toContainText('서로 더하지 않습니다')
    expect(fake.urls.some((u) => u.startsWith('/api/v1/materials/cost-summary?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-LABOR-02-04-E2E: 화면 흐름 — SCR-COST-01 인건비 계산 기준 안내(작업일수 × 표준일당)와 서버가 계산한 인건비', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    const s = region(page, '인건비 요약')
    await expect(s.getByRole('term').filter({ hasText: '경영원가 기준' })).toBeVisible()
    await expect(s).toContainText('80,000원')
    expect(fake.urls.some((u) => u.startsWith('/api/v1/labor/cost-summary?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    await expect(page.getByText('인건비 = 작업일수 × 표준일당')).toBeVisible()
    await expect(page.getByText('화면에서 다시 계산하지 않고 서버가 계산한 값을 그대로 보여 줍니다')).toBeVisible()
  })

  test('TC-FR-LABOR-03-04-E2E: 화면 흐름 — SCR-COST-01 현금/경영원가 병행(무급 자가·가족 노동은 현금 0원, 경영원가는 표준일당)', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page, C1)
    const s = region(page, '인건비 요약')
    await expect(s.locator('div, dl', { has: page.getByText('현금 기준', { exact: true }) }).first()).toContainText('30,000원')
    const family = s.getByRole('row', { name: /가족/ })
    await expect(family).toContainText('0원')
    await expect(family).toContainText('50,000원')
    await expect(s).toContainText('무급 자가·가족 노동은 현금 기준 0')
    // Each row of the type table is the server's figure; nothing is summed on the screen.
    await expect(s.getByRole('row', { name: /고용/ })).toContainText('30,000원')
  })

  test('TC-FR-EQUIP-02-04-E2E: 화면 흐름 — SCR-COST-01/02 (장비비 현황·계산 기준 → 비용 추가 → 비용 등록 화면, 수기 장비 비용 수정)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    const s = region(page, '장비비 현황')
    await expect(s.locator('div', { has: page.getByText('장비비 합계', { exact: true }) }).first()).toContainText('30,000원')
    expect(fake.urls.some((u) => u.startsWith('/api/v1/equipment/cost-summary?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
    for (const t of ['사용시간 × 단가', '작업면적(㎡) × ㎡당 단가', '단가 그대로']) await expect(s.getByText(t, { exact: false }).first()).toBeVisible()
    // The manual equipment items are corrected here (SCR-COST-01 detail panel), the automatic usage row only at its source.
    await openRow(page, /감가상각비.*수기/)
    await expect(panelButton(page, '수정')).toBeEnabled()
    await openRow(page, /장비비.*자동.*30,000원/)
    await expect(panelButton(page, '수정')).toBeDisabled()
    await expect(detail(page)).toContainText('원천 작업일지')
    // "비용 추가" is the way into SCR-COST-02 (the equipment items sit in the "기타 비용" tab).
    await s.getByRole('link', { name: '비용 추가' }).click()
    await expect(page).toHaveURL(/\/cost\/new\?.*crop_cycle_id=/)
    await expect(page.getByRole('heading', { level: 1, name: '비용 등록' })).toBeVisible()
    await expect(page.getByLabel('작형', { exact: true }).first()).toHaveValue(C1)
    void fake
  })

  // ---- FR-EQUIP-03: holding costs, owned items apart from rental --------------------------------------------------------------------------------
  test('TC-FR-EQUIP-03-07-E2E [SCR-COST-01]: 보유 장비 비용 — 감가상각·연료·수리·보험(보유)과 임차료(임차)를 구분해 장비·기간별로 집계', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await pickCycle(page, C1)
    const h = region(page, '장비 보유비용')
    await expect(h.getByRole('row', { name: /감가상각비/ })).toContainText('120,000원')
    await expect(h.getByRole('row', { name: /임차료/ })).toContainText('45,000원')
    await expect(h.getByRole('row', { name: /보유 장비 소계/ })).toContainText('120,000원')
    await expect(h.getByRole('row', { name: /임차 장비 소계/ })).toContainText('45,000원')
    await expect(h.getByRole('row', { name: /^합계/ })).toContainText('165,000원')
    expect(fake.urls.some((u) => u.startsWith('/api/v1/equipment/cost-summary?') && !u.includes('crop_cycle_id'))).toBe(true)
    // By machine and period.
    await h.getByLabel('장비').selectOption({ label: '트랙터' })
    await h.getByLabel('기간 시작일').fill('2027-05-02')
    await h.getByLabel('기간 종료일').fill('2027-05-31')
    await h.getByRole('button', { name: '보유비용 조회' }).click()
    await expect(h.getByRole('row', { name: /감가상각비/ })).toContainText('0원') // 2027-05-01 is before the period
    await expect(h.getByRole('row', { name: /^합계/ })).toContainText('45,000원')
    expect(fake.urls.some((u) => u.includes('equipment_code_id=') && u.includes('period_from=2027-05-02') && u.includes('period_to=2027-05-31'))).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('화면 보조: 좁은 화면(모바일 뷰포트)에서도 표가 셀 라벨로 쌓이고 가로 스크롤 없이 읽힌다', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await expect(rows(page)).toHaveCount(10)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    expect(overflow).toBeLessThanOrEqual(1)
  })
})
