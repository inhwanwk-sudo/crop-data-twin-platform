// @trace FR-COST-02 FR-COST-03 FR-COST-04 FR-COST-05 FR-COST-06 FR-COST-07 FR-EQUIP-03
// SCR-COST-02 (비용 등록, PC): other costs, shared-cost allocation and subsidies. MOCK MODE: see support/fakeCost.ts (shaped like the real backend of WO-301/302).
// Money requests carry an Idempotency-Key: one per user intent, the SAME key for a retry of the same content (lost answer), a new key once the content
// changed; a double click is one request. FIELD_WORKER / no-permission cases are in cost_roles.spec.ts.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, C2, C3, D, TRACTOR_ID, err, type FakeCost } from './support/fakeCost'
import { enter, rowOf, subsidies, tab, totals, URL_NEW } from './support/helpers'

const other = (page: Page) => page.getByRole('form', { name: '기타 비용 등록' })
const alloc = (page: Page) => page.getByRole('form', { name: '공동배분 등록' })
const subsidy = (page: Page) => page.getByRole('form', { name: '보조금 등록' })
const posts = (fake: FakeCost, re: RegExp) => fake.writes.filter((w) => w.method === 'POST' && re.test(w.path))

async function fillOther(page: Page, o: { cycle?: string; item: string; amount: string; date: string; equipment?: string }) {
  const f = other(page)
  if (o.cycle) await f.getByLabel('작형', { exact: true }).selectOption(o.cycle)
  await f.getByLabel('비용 항목').selectOption({ label: o.item })
  if (o.equipment) await f.getByLabel('장비', { exact: true }).selectOption({ label: o.equipment })
  await f.getByLabel('금액(원)').fill(o.amount)
  await f.getByLabel('발생일').fill(o.date)
}

test.describe('SCR-COST-02 비용 등록', () => {
  test('TC-FR-COST-02-02-E2E: 화면 흐름 — SCR-COST-01 → 비용 등록(기타 비용: 작형에 직접 귀속) → 저장 → SCR-COST-01 목록·합계 갱신', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await page.getByLabel('작형', { exact: true }).first().selectOption(C1)
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(totals(page)).toContainText('495,000원')
    await page.getByRole('link', { name: '비용 등록' }).first().click()
    await expect(page).toHaveURL(/\/cost\/new\?.*crop_cycle_id=/)
    await expect(page.getByRole('heading', { level: 1, name: '비용 등록' })).toBeVisible()
    await expect(tab(page, '기타 비용')).toHaveAttribute('aria-selected', 'true')
    await expect(other(page).getByLabel('작형', { exact: true })).toHaveValue(C1)

    // Labor and material costs are not entered here: they come from the work log (ADR-0067).
    const items = await other(page).getByLabel('비용 항목').locator('option').allTextContents()
    expect(items.join('|')).toContain('관수비')
    expect(items.join('|')).toContain('기타비용')
    expect(items.join('|')).not.toContain('비료비')
    expect(items.join('|')).not.toContain('인건비')
    await expect(page.getByText('인건비와 자재비는 작업일지에서 자동으로 생성됩니다')).toBeVisible()

    // Required fields: nothing is sent while they are empty.
    await other(page).getByLabel('발생일').fill('')
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(other(page).getByText('비용 항목을 선택해 주세요.')).toBeVisible()
    await expect(other(page).getByText('금액을 입력해 주세요.')).toBeVisible()
    await expect(other(page).getByText('발생일을 입력해 주세요.')).toBeVisible()
    expect(fake.writes).toHaveLength(0)

    await fillOther(page, { item: '관수비', amount: '55000', date: '2027-05-11' })
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(page).toHaveURL(/\/cost\?.*crop_cycle_id=/)
    await expect(page.getByRole('status').filter({ hasText: '비용을 등록했습니다' })).toBeVisible()
    const p = posts(fake, /^\/cost-logs$/)
    expect(p).toHaveLength(1)
    expect(p[0].key).toMatch(/^[0-9a-f-]{36}$/)
    expect(p[0].body).toEqual({ crop_cycle_id: C1, cost_category: 'ETC', cost_detail_code_id: D('WATER_COST'), amount: 55000, incurred_date: '2027-05-11' })
    await expect(totals(page)).toContainText('550,000원') // 495,000 + 55,000: the server's figure
    await expect(rowOf(page, /관수비.*수기.*경영원가.*55,000원/)).toHaveCount(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-COST-02-02-E2E [멱등]: 응답이 사라진 재시도는 같은 키(중복 등록 0), 값을 바꾸면 새 키, 더블클릭은 요청 1회', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    await fillOther(page, { item: '운송비', amount: '30000', date: '2027-05-11' })
    fake.failNext = 'lost' // the server books the cost, the answer never arrives
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '네트워크' })).toBeVisible()
    expect(fake.created).toBe(1)
    // Retry of the same content: the same Idempotency-Key, and the server replays instead of booking twice.
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(page).toHaveURL(/\/cost\?/)
    const p = posts(fake, /^\/cost-logs$/)
    expect(p).toHaveLength(2)
    expect(p[1].key).toBe(p[0].key)
    expect(fake.created, 'the retry did not create a second row').toBe(1)
    expect(fake.rows.filter((r) => r.cost_detail_code_id === D('TRANSPORT_COST') && r.amount === 30000)).toHaveLength(1)
  })

  test('TC-FR-COST-02-02-E2E [멱등·새 키]: 실패 뒤 값을 고치면 새 키로 보내고, 더블클릭해도 한 번만 보낸다', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    await fillOther(page, { item: '운송비', amount: '31000', date: '2027-05-11' })
    fake.failNext = err(503, 'SERVICE_UNAVAILABLE', '잠시 후 다시 시도해 주세요')
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('alert')).toBeVisible()
    await other(page).getByLabel('금액(원)').fill('32000')
    fake.writeDelayMs = 400
    await other(page).getByRole('button', { name: '저장', exact: true }).dblclick()
    await expect(page).toHaveURL(/\/cost\?/)
    const p = posts(fake, /^\/cost-logs$/)
    expect(p, 'one failed attempt + ONE request for the double click').toHaveLength(2)
    expect(p[1].key).not.toBe(p[0].key)
    expect(p[1].body.amount).toBe(32000)
    expect(fake.created).toBe(1)
  })

  test('TC-FR-COST-05-04-E2E: 화면 흐름 — SCR-COST-02 금액은 부가세 구분 없는 총 지급액(0 초과, 소수 2자리까지), 서버 검증 오류는 필드 아래에 표시', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    await expect(other(page).getByLabel(/부가세|세액/)).toHaveCount(0)
    await expect(other(page)).toContainText('부가세 구분 없이 실제 지급한 총액을 입력합니다')
    await fillOther(page, { item: '관수비', amount: '0', date: '2027-05-11' })
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(other(page).getByText('금액은 0보다 커야 합니다.')).toBeVisible()
    await other(page).getByLabel('금액(원)').fill('10.123')
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(other(page).getByText(/소수 둘째 자리/)).toBeVisible()
    expect(fake.writes).toHaveLength(0)
    await other(page).getByLabel('금액(원)').fill('10.5')
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(page).toHaveURL(/\/cost\?/)
    expect(posts(fake, /^\/cost-logs$/)[0].body.amount).toBe(10.5)
  })

  test('TC-FR-COST-06-04-E2E: 화면 흐름 — SCR-COST-02 임차료(농지) — 임대 필지 작형에만, 아니면 필드 아래 오류', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    await other(page).getByLabel('비용 항목').selectOption({ label: '임차료(농지)' })
    await expect(other(page)).toContainText('임대 필지의 작형에만')
    await fillOther(page, { item: '임차료(농지)', amount: '500000', date: '2027-05-11' })
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(other(page).getByText('임차료(LAND_RENT_COST)는 임대 필지의 작형에만 기록할 수 있습니다')).toBeVisible()
    await expect(page).toHaveURL(/\/cost\/new/)
    await fillOther(page, { cycle: C2, item: '임차료(농지)', amount: '500000', date: '2027-05-11' })
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(page).toHaveURL(/\/cost\?/)
    expect(fake.rows.some((r) => r.crop_cycle_id === C2 && r.amount === 500000 && r.cost_detail_code_id === D('LAND_RENT_COST'))).toBe(true)
    await expect(rowOf(page, /임차료\(농지\).*수기.*500,000원/)).toHaveCount(1)
  })

  test('TC-FR-EQUIP-03-07-E2E: 화면 흐름 — SCR-EQUIP-01 비용 추가 → SCR-COST-02 장비 세부비용(감가상각·연료·수리·보험·임차) 기타 탭에서 장비와 함께 등록', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: `${URL_NEW}?crop_cycle_id=${C1}&item=FUEL_COST` })
    // Coming from SCR-EQUIP-01: the equipment item is preselected and the machine can be chosen.
    await expect(other(page).getByLabel('비용 항목')).toHaveValue(D('FUEL_COST'))
    await expect(other(page).getByLabel('장비', { exact: true })).toBeVisible()
    const items = (await other(page).getByLabel('비용 항목').locator('option').allTextContents()).join('|')
    for (const n of ['감가상각비', '연료비', '수리비', '보험료']) expect(items).toContain(n)
    await fillOther(page, { item: '감가상각비', amount: '70000', date: '2027-05-11', equipment: '트랙터' })
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(page).toHaveURL(/\/cost\?/)
    const p = posts(fake, /^\/cost-logs$/)[0]
    expect(p.body).toMatchObject({ cost_category: 'EQUIPMENT', cost_detail_code_id: D('DEPRECIATION_COST'), equipment_code_id: TRACTOR_ID, amount: 70000 })
    // Owned-machine items and rental are shown apart on SCR-COST-01 (120,000 seeded + 70,000).
    const h = page.getByRole('region', { name: '장비 보유비용' })
    await expect(h.getByRole('row', { name: /감가상각비/ })).toContainText('190,000원')
    await expect(h.getByRole('row', { name: /임차 장비 소계/ })).toContainText('45,000원')
  })

  test('TC-FR-COST-03-06-E2E: 화면 흐름 — SCR-COST-02 공동배분(대상 작형 2개 이상·작형별 배분 금액·합계 일치 시에만 저장) → SCR-COST-01', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: URL_NEW })
    await tab(page, '공동배분').click()
    await expect(tab(page, '공동배분')).toHaveAttribute('aria-selected', 'true')
    const f = alloc(page)
    await f.getByLabel('비용 항목').selectOption({ label: '관수비' })
    await f.getByLabel('금액(원)', { exact: true }).fill('90000')
    await f.getByLabel('배분 기준').selectOption('AREA')
    await f.getByLabel('발생일').fill('2027-05-12')
    // Fewer than two cycles: disabled with the reason.
    await f.getByRole('checkbox', { name: C1 }).check()
    await expect(f.getByRole('button', { name: '배분 저장' })).toBeDisabled()
    await expect(f).toContainText('대상 작형을 2개 이상 선택해 주세요')
    await f.getByRole('checkbox', { name: C2 }).check()
    await f.getByLabel(`배분 금액 ${C1}`).fill('50000')
    await f.getByLabel(`배분 금액 ${C2}`).fill('30000')
    // Sum != amount: the message sits under the field and saving stays off.
    await expect(f.getByText(/배분 합계가 금액과 다릅니다/)).toBeVisible()
    await expect(f.getByRole('button', { name: '배분 저장' })).toBeDisabled()
    await expect(f).toContainText('배분 합계 80,000원 / 금액 90,000원')
    await f.getByLabel(`배분 금액 ${C2}`).fill('40000')
    await expect(f.getByRole('button', { name: '배분 저장' })).toBeEnabled()
    fake.writeDelayMs = 400
    await f.getByRole('button', { name: '배분 저장' }).dblclick()
    await expect(page).toHaveURL(/\/cost\?/)
    const p = posts(fake, /^\/cost-logs\/allocations$/)
    expect(p, 'a double click confirms the allocation once').toHaveLength(1)
    expect(p[0].key).toMatch(/^[0-9a-f-]{36}$/)
    expect(p[0].body).toEqual({
      cost_category: 'ETC',
      cost_detail_code_id: D('WATER_COST'),
      amount: 90000,
      allocation_basis: 'AREA',
      incurred_date: '2027-05-12',
      target_crop_cycle_ids: [C1, C2],
      allocated_amounts: [{ crop_cycle_id: C1, amount: 50000 }, { crop_cycle_id: C2, amount: 40000 }],
    })
    expect(fake.created).toBe(1)
    await expect(page.getByRole('status').filter({ hasText: '배분했습니다' })).toBeVisible()
    await expect(rowOf(page, /관수비.*배분.*50,000원/)).toHaveCount(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-COST-03-06-E2E [멱등]: 배분 확정 응답이 사라져도 같은 키로 재시도하면 배분은 1건', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: URL_NEW })
    await tab(page, '공동배분').click()
    const f = alloc(page)
    await f.getByLabel('비용 항목').selectOption({ label: '관수비' })
    await f.getByLabel('금액(원)', { exact: true }).fill('60000')
    await f.getByLabel('배분 기준').selectOption('PERIOD')
    await f.getByLabel('발생일').fill('2027-05-13')
    await f.getByRole('checkbox', { name: C1 }).check()
    await f.getByRole('checkbox', { name: C3 }).check()
    await f.getByLabel(`배분 금액 ${C1}`).fill('20000')
    await f.getByLabel(`배분 금액 ${C3}`).fill('40000')
    fake.failNext = 'lost'
    await f.getByRole('button', { name: '배분 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '네트워크' })).toBeVisible()
    await f.getByRole('button', { name: '배분 저장' }).click()
    await expect(page).toHaveURL(/\/cost\?/)
    const p = posts(fake, /allocations$/)
    expect(p).toHaveLength(2)
    expect(p[1].key).toBe(p[0].key)
    expect(new Set(fake.rows.filter((r) => r.incurred_date === '2027-05-13').map((r) => r.allocation_group_id)).size).toBe(1)
    expect(fake.rows.filter((r) => r.incurred_date === '2027-05-13')).toHaveLength(2)
  })

  test('TC-FR-COST-04-05-E2E: 화면 흐름 — SCR-COST-02 보조금 3유형(운영비 보전형·소득 보전형·자산성 투자 지원)과 유형별 처리 안내 → SCR-COST-01 별도 표시', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    await tab(page, '보조금').click()
    const f = subsidy(page)
    const types = await f.getByLabel('보조금 유형').locator('option').allTextContents()
    expect(types.join('|')).toContain('운영비 보전형')
    expect(types.join('|')).toContain('소득 보전형')
    expect(types.join('|')).toContain('자산성 투자 지원')
    await f.getByLabel('보조금 유형').selectOption('ASSET_INVESTMENT')
    await expect(f).toContainText('손익 계산에서 제외하고 별도로 표시합니다')
    await f.getByLabel('보조금 유형').selectOption('OPERATING_OFFSET')
    await expect(f).toContainText('해당 비용 항목에서 직접 차감합니다')
    await f.getByLabel('보조금 유형').selectOption('INCOME_OFFSET')
    await expect(f).toContainText('기타수익으로 계상합니다')
    await f.getByLabel('보조금 유형').selectOption('ASSET_INVESTMENT')
    await f.getByLabel('보조금 명칭').fill('농기계 구입 지원')
    await f.getByLabel('금액(원)').fill('500000')
    await f.getByLabel('발생일').fill('2027-05-12')
    await f.getByRole('button', { name: '보조금 저장' }).click()
    await expect(page).toHaveURL(/\/cost\?/)
    await expect(page.getByRole('status').filter({ hasText: '보조금을 등록했습니다' })).toBeVisible()
    const p = posts(fake, /subsidies$/)
    expect(p).toHaveLength(1)
    expect(p[0].body).toEqual({ crop_cycle_id: C1, subsidy_type_code: 'ASSET_INVESTMENT', subsidy_name: '농기계 구입 지원', amount: 500000, incurred_date: '2027-05-12' })
    // Shown apart by type; the cost totals do not move.
    await expect(subsidies(page).getByRole('row', { name: /자산성 투자 지원/ })).toContainText('500,000원')
    await expect(totals(page)).toContainText('495,000원')
    await expect(rowOf(page, /농기계 구입 지원.*보조금/)).toHaveCount(1)
  })

  test('TC-FR-COST-07-04-E2E: 화면 흐름 — SCR-COST-02 보조금 유형 선택·명칭(자유 입력)은 필수, 농장 대표만 등록', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    await tab(page, '보조금').click()
    const f = subsidy(page)
    await f.getByRole('button', { name: '보조금 저장' }).click()
    await expect(f.getByText('보조금 유형을 선택해 주세요.')).toBeVisible()
    await expect(f.getByText('보조금 명칭을 입력해 주세요.')).toBeVisible()
    await expect(f.getByText('금액을 입력해 주세요.')).toBeVisible()
    expect(fake.writes).toHaveLength(0)
    await f.getByLabel('보조금 유형').selectOption('INCOME_OFFSET')
    await f.getByLabel('보조금 명칭').fill('  쌀 소득 안정 직불금  ')
    await f.getByLabel('금액(원)').fill('1200000')
    await f.getByLabel('발생일').fill('2027-05-12')
    await f.getByRole('button', { name: '보조금 저장' }).click()
    await expect(page).toHaveURL(/\/cost\?/)
    expect(posts(fake, /subsidies$/)[0].body.subsidy_name).toBe('쌀 소득 안정 직불금')
    await expect(subsidies(page).getByRole('row', { name: /소득 보전형/ })).toContainText('1,200,000원')
  })

  test('마감 월에 등록하면 409 → 재오픈 요청 안내가 폼에 남고 입력값은 그대로(일반 저장 실패 문구 아님)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    await fillOther(page, { item: '관수비', amount: '45000', date: '2027-04-20' })
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    const alert = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(alert).toContainText('재오픈')
    await expect(other(page).getByLabel('금액(원)')).toHaveValue('45000')
    await expect(page).toHaveURL(/\/cost\/new/)
    expect(fake.created).toBe(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('준비 계정은 서버가 금전 동작을 거절한다 — 정식 계정으로 전환하라는 안내를 보여 준다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    await fillOther(page, { item: '관수비', amount: '45000', date: '2027-05-12' })
    fake.failNext = err(403, 'PERMISSION_DENIED', '준비 계정(FARM_STARTUP_PREP)은 정식 영농경영계정으로 전환한 뒤 이용할 수 있습니다')
    await other(page).getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('alert').filter({ hasText: '전환' })).toBeVisible()
  })

  test('보조금·공동배분·기타 탭은 키보드로 전환되고 각 탭의 폼이 접근성 검사를 통과한다', async ({ page }) => {
    await enter(page, 'FARM_OWNER', { url: URL_NEW })
    expect(await seriousA11yViolations(page)).toEqual([])
    await tab(page, '기타 비용').focus()
    await page.keyboard.press('ArrowRight')
    await expect(tab(page, '공동배분')).toHaveAttribute('aria-selected', 'true')
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.keyboard.press('ArrowRight')
    await expect(tab(page, '보조금')).toHaveAttribute('aria-selected', 'true')
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})
