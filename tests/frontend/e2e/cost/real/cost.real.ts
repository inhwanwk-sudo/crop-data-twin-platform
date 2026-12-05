// @trace FR-COST-01 FR-COST-02 FR-COST-03 FR-COST-04 FR-COST-05 FR-COST-07 FR-COST-08 FR-COST-09 FR-AUTH-04
// WO-321: SCR-COST-01/02 against the REAL backend (WO-301/302, qa-reviewed in WO-316) in a throwaway dev schema `test_<hex>` (never farm_db public). Supporting
// evidence, no TC-ID claimed (the cases are proven in mock mode: cost_list/cost_register/cost_roles.spec.ts). The driver (outside the repo) creates the schema,
// seeds one farm with users OWNER / MANAGER / ACCOUNT / WORKER / CONSULT and two crop cycles, starts the API and passes users and ids through E2E_USERS_JSON only
// ({"users": {...}, "ids": {farm, cycle, cycle2}}). No secret is ever written to a file.
import { test, expect, type APIRequestContext, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const totals = (page: Page) => region(page, '비용 합계')
const list = (page: Page) => region(page, '비용 목록')
const detail = (page: Page) => region(page, '비용 상세')
const key = () => crypto.randomUUID()

async function summary(request: APIRequestContext, who: string, cycle: string, basis = 'MANAGEMENT') {
  const r = await apiAs(request, who, 'GET', `/cost-logs/summary?crop_cycle_id=${cycle}&basis=${basis}`)
  expect(r.status).toBe(200)
  return r.body as { total_amount: number; subsidy_breakdown: Record<string, number> }
}

test.describe.configure({ mode: 'serial' })

test('real: 기타 비용 등록 → 정정(사유 필수) → 취소, 합계는 서버 값, 마감 월은 재오픈 안내 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/cost/new?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  const f = page.getByRole('form', { name: '기타 비용 등록' })
  await expect(f.getByLabel('작형', { exact: true })).toHaveValue(ids.cycle)
  await f.getByLabel('비용 항목').selectOption({ label: '관수비' })
  await f.getByLabel('금액(원)').fill('55000')
  await f.getByLabel('발생일').fill('2027-05-11')
  await f.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page).toHaveURL(/\/cost\?/)
  await expect(page.getByRole('status').filter({ hasText: '비용을 등록했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /cost-logs '))).toEqual(['POST /cost-logs 201'])
  await expect(totals(page)).toContainText('55,000원')
  expect((await summary(request, 'OWNER', ids.cycle)).total_amount).toBe(55000)
  await expect(list(page).getByRole('row', { name: /관수비.*수기.*경영원가.*55,000원/ })).toHaveCount(1)

  // correction: the reason is mandatory (nothing sent without it), the total is the server's
  await list(page).getByRole('row', { name: /관수비/ }).getByRole('button').first().click()
  await detail(page).getByRole('button', { name: '수정', exact: true }).click()
  const c = page.getByRole('form', { name: '비용 정정' })
  await c.getByLabel('금액(원)').fill('60000')
  await c.getByRole('button', { name: '정정 저장' }).click()
  await expect(c.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual([])
  await c.getByLabel('정정 사유').fill('금액 오기입')
  await c.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '비용을 정정했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual(['PATCH /cost-logs/:id 200'])
  await expect(totals(page)).toContainText('60,000원')
  expect((await summary(request, 'OWNER', ids.cycle)).total_amount).toBe(60000)

  // cancel: status cancel, out of the totals, never deleted
  await list(page).getByRole('row', { name: /관수비/ }).getByRole('button').first().click()
  await detail(page).getByRole('button', { name: '비용 취소', exact: true }).click()
  const x = page.getByRole('form', { name: '비용 취소 사유' })
  await x.getByLabel('취소 사유').fill('중복 등록')
  await x.getByRole('button', { name: '취소 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '비용을 취소했습니다' })).toBeVisible()
  expect((await summary(request, 'OWNER', ids.cycle)).total_amount).toBe(0)
  const all = await apiAs(request, 'OWNER', 'GET', `/cost-logs?crop_cycle_id=${ids.cycle}&include_cancelled=true`)
  expect(all.body.items.some((r: { is_cancelled: boolean; cancel_reason: string }) => r.is_cancelled && r.cancel_reason === '중복 등록')).toBe(true)
  expect(await seriousA11yViolations(page)).toEqual([])

  // closed month: the guide to the reopen request, nothing booked
  const close = await apiAs(request, 'OWNER', 'POST', `/farm-businesses/${ids.farm}/close-monthly`, { period_year_month: '2027-04' }, { 'Idempotency-Key': key() })
  expect([200, 201]).toContain(close.status)
  await loginAs(page, 'OWNER', `/cost/new?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  const g = page.getByRole('form', { name: '기타 비용 등록' })
  await g.getByLabel('비용 항목').selectOption({ label: '관수비' })
  await g.getByLabel('금액(원)').fill('45000')
  await g.getByLabel('발생일').fill('2027-04-20')
  await g.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByRole('alert').filter({ hasText: '재오픈' })).toBeVisible()
  await expect(page).toHaveURL(/\/cost\/new/)
  const after = await apiAs(request, 'OWNER', 'GET', `/cost-logs?crop_cycle_id=${ids.cycle}`)
  expect(after.body.items.some((r: { amount: number }) => r.amount === 45000)).toBe(false)
})

test('real: 공동배분(작형 2개) 등록 → 재배분 → 배분 취소, 보조금은 합계 밖 별도 표시 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/cost/new')
  await page.getByRole('tab', { name: '공동배분' }).click()
  const f = page.getByRole('form', { name: '공동배분 등록' })
  await f.getByLabel('비용 항목').selectOption({ label: '관수비' })
  await f.getByLabel('금액(원)', { exact: true }).fill('100000')
  await f.getByLabel('배분 기준').selectOption('AREA')
  await f.getByLabel('발생일').fill('2027-05-12')
  await f.getByRole('checkbox', { name: ids.cycle }).check()
  await f.getByRole('checkbox', { name: ids.cycle2 }).check()
  await f.getByLabel(`배분 금액 ${ids.cycle}`).fill('60000')
  await f.getByLabel(`배분 금액 ${ids.cycle2}`).fill('30000')
  await expect(f.getByRole('button', { name: '배분 저장' })).toBeDisabled() // 90,000 != 100,000
  await f.getByLabel(`배분 금액 ${ids.cycle2}`).fill('40000')
  await f.getByRole('button', { name: '배분 저장' }).dblclick()
  await expect(page).toHaveURL(/\/cost\?/)
  expect(seen.filter((s) => s.startsWith('POST /cost-logs/allocations '))).toEqual(['POST /cost-logs/allocations 201']) // a double click is one request
  expect((await summary(request, 'OWNER', ids.cycle)).total_amount).toBe(60000)
  expect((await summary(request, 'OWNER', ids.cycle2)).total_amount).toBe(40000)

  // re-allocation of the whole group
  await list(page).getByRole('row', { name: /관수비.*배분/ }).getByRole('button').first().click()
  await detail(page).getByRole('button', { name: '재배분', exact: true }).click()
  const r = page.getByRole('form', { name: '배분 재배분' })
  await expect(r.getByLabel(`배분 금액 ${ids.cycle2}`)).toHaveValue(/^40000/) // the group as the server holds it
  await r.getByLabel(`배분 금액 ${ids.cycle}`).fill('70000')
  await r.getByLabel(`배분 금액 ${ids.cycle2}`).fill('30000')
  await r.getByLabel('재배분 사유').fill('면적 기준 재계산')
  await r.getByRole('button', { name: '재배분 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '재배분했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PUT'))).toEqual(['PUT /cost-logs/allocations/:id 200'])
  expect((await summary(request, 'OWNER', ids.cycle)).total_amount).toBe(70000)
  expect((await summary(request, 'OWNER', ids.cycle2)).total_amount).toBe(30000)

  // group cancel: every row of the group, reason mandatory
  await list(page).getByRole('row', { name: /관수비.*배분/ }).getByRole('button').first().click()
  await detail(page).getByRole('button', { name: '배분 취소', exact: true }).click()
  const x = page.getByRole('form', { name: '배분 취소 사유' })
  await x.getByLabel('취소 사유').fill('배분 기준 오류')
  await x.getByRole('button', { name: '취소 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '배분을 취소했습니다' })).toBeVisible()
  expect((await summary(request, 'OWNER', ids.cycle)).total_amount).toBe(0)
  expect((await summary(request, 'OWNER', ids.cycle2)).total_amount).toBe(0)

  // subsidy: shown apart by type, the cost totals do not move
  await page.getByRole('link', { name: '비용 등록' }).first().click()
  await page.getByRole('tab', { name: '보조금' }).click()
  const s = page.getByRole('form', { name: '보조금 등록' })
  await s.getByLabel('보조금 유형').selectOption('ASSET_INVESTMENT')
  await s.getByLabel('보조금 명칭').fill('농기계 구입 지원')
  await s.getByLabel('금액(원)').fill('500000')
  await s.getByLabel('발생일').fill('2027-05-12')
  await s.getByRole('button', { name: '보조금 저장' }).click()
  await expect(page).toHaveURL(/\/cost\?/)
  await expect(region(page, '보조금(별도 표시)').getByRole('row', { name: /자산성 투자 지원/ })).toContainText('500,000원')
  const sum = await summary(request, 'OWNER', ids.cycle)
  expect(sum.total_amount).toBe(0)
  expect(sum.subsidy_breakdown.ASSET_INVESTMENT).toBe(500000)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 역할 — FARM_MANAGER 는 보조금 탭 비활성, ACCOUNT_MANAGER 는 조회만, FIELD_WORKER 는 화면 차단·금액 API 403', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'MANAGER', '/cost/new')
  await expect(page.getByRole('tab', { name: '보조금' })).toBeDisabled()
  await expect(page.getByText('보조금은 농장 대표(FARM_OWNER)만 등록할 수 있습니다')).toBeVisible()
  expect((await apiAs(request, 'MANAGER', 'POST', '/cost-logs/subsidies', { crop_cycle_id: ids.cycle, subsidy_type_code: 'INCOME_OFFSET', subsidy_name: 'x', amount: 1000 }, { 'Idempotency-Key': key() })).status).toBe(403)

  await page.context().clearCookies()
  await loginAs(page, 'ACCOUNT', '/cost')
  await page.getByLabel('작형', { exact: true }).first().selectOption(ids.cycle)
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await expect(totals(page)).toBeVisible()
  await expect(page.getByRole('link', { name: '비용 등록' })).toHaveCount(0)

  const urls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (/\/api\/v1\/(cost-logs|materials\/cost|labor\/cost|equipment\/cost)/.test(u.pathname)) urls.push(u.pathname)
  })
  await page.context().clearCookies()
  await loginAs(page, 'WORKER', '/cost')
  await expect(page).toHaveURL(/\/forbidden/)
  expect(urls).toEqual([])
  const denied = await apiAs(request, 'WORKER', 'GET', `/cost-logs?crop_cycle_id=${ids.cycle}`)
  expect(denied.status).toBe(403)
  expect(moneyKeys(denied.body)).toEqual([])
  const post = await apiAs(request, 'WORKER', 'POST', '/cost-logs', { crop_cycle_id: ids.cycle, cost_category: 'ETC', cost_detail_code_id: '00000000-0000-4000-8000-000000000000', amount: 1000, incurred_date: '2027-05-12' }, { 'Idempotency-Key': key() })
  expect(post.status).toBe(403)
})
