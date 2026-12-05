// WO-329 (qa) COPY of profit/real/profit.real.ts (WO-325) with the stale `홈 대시보드 열기` click replaced by a login that lands on /dashboard (two spots, see QA-D-073); everything else is the original text.
// @trace FR-PROFIT-01 FR-PROFIT-02 FR-PROFIT-03 FR-PROFIT-04 FR-PROFIT-05 FR-PROFIT-07 FR-PROFIT-08 FR-PROFIT-09 FR-AUTH-04
// WO-325: SCR-PROFIT-01 and SCR-HOME-PC-01 against the REAL backend (WO-308/309, qa-checked in WO-316) in a throwaway dev schema `test_<hex>`. The driver
// (outside the repository) creates the schema, seeds users, one in-progress crop cycle with a harvest, two confirmed sales (one settled), one pending sale, cost
// rows and cycle targets, starts uvicorn and runs this file through its own Playwright config; users and ids arrive through the process-env variable
// E2E_USERS_JSON only (no secret in any file). Supporting evidence for the mock-mode cases, no TC-ID claimed.
// Scenarios: FARM_OWNER (dashboard roll-ups = the API's numbers, approval card, profit detail = the API's numbers, basis switch, recalculation),
// FARM_MANAGER (cost-and-work dashboard, no sales keys in the body), ACCOUNT_MANAGER (finance without work), FIELD_WORKER (work-only dashboard, nothing money is requested
// or received, profit screen blocked, the API answers 403 also when money keys are asked for).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../qa_w2_gate/support/realHelpers'

const fmt = (n: number) => n.toLocaleString('ko-KR', { maximumFractionDigits: 2 })
const won = (n: number) => `${fmt(n)}원`
const region = (page: Page, name: string) => page.getByRole('region', { name })
const card = (page: Page, parent: string, label: string) => region(page, parent).getByRole('listitem').filter({ hasText: label })

test.describe.configure({ mode: 'serial' })

test('real: 대표 — 홈 대시보드(필지·작물·농장 집계, 승인 대기) → 손익 상세(기준 전환·재계산) 가 API 수치와 같다', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/dashboard') // WO-327 lands a PROFIT_VIEW holder on /dashboard after login: the old link on `/` no longer exists (QA-D-073)
  await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()

  const farmUrl = `/dashboard/metrics?farm_business_id=${ids.farm}&period=${ids.year}&basis=CASH`
  const whole = await apiAs(request, 'OWNER', 'GET', `${farmUrl}&scope=farm_business`)
  expect(whole.status).toBe(200)
  const t = whole.body.totals
  await expect(card(page, '집계 요약', '총매출')).toContainText(won(t.total_sales_amount))
  await expect(card(page, '집계 요약', '총비용')).toContainText(won(t.total_cost_amount))
  await expect(card(page, '집계 요약', '순이익')).toContainText(won(t.net_profit_amount))
  await expect(card(page, '집계 요약', '확정도')).toContainText(t.confirmation_label)
  await expect(card(page, '집계 요약', '미수금')).toContainText(won(t.outstanding_amount))
  await expect(region(page, '작업 현황')).toBeVisible()

  // roll-up per field and per crop = the server's groups
  for (const [value, scope] of [['field', 'field'], ['crop', 'crop']] as const) {
    await page.getByLabel('집계 단위', { exact: true }).selectOption(value)
    const g = await apiAs(request, 'OWNER', 'GET', `${farmUrl}&scope=${scope}`)
    expect(g.status).toBe(200)
    expect(g.body.groups.length).toBeGreaterThan(0)
    for (const row of g.body.groups as Array<{ name: string; total_sales_amount: number }>) {
      await expect(region(page, '집계 표').getByRole('row', { name: new RegExp(row.name) })).toContainText(fmt(row.total_sales_amount))
    }
  }

  // the pending sale is on the approval card and opens SCR-SALE-02
  const pend = await apiAs(request, 'OWNER', 'GET', `/approvals/pending?farm_business_id=${ids.farm}`)
  expect(pend.status).toBe(200)
  const sale = (pend.body.items as Array<{ type: string; title: string }>).find((i) => i.type === 'SALES_CONFIRM')
  expect(sale).toBeTruthy()
  await expect(region(page, '승인 대기').getByRole('link', { name: sale!.title })).toBeVisible()
  await expect(page.getByRole('link', { name: /승인 대기 \d+건 보기/ })).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])

  // profit detail
  await page.getByLabel('집계 단위', { exact: true }).selectOption('farm_business')
  await region(page, '손익 차트').getByRole('link', { name: '손익 상세 보기' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '작형별 손익 상세' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  const cash = await apiAs(request, 'OWNER', 'GET', `/crop-cycles/${ids.cycle}/profit-summary?basis=CASH&farm_business_id=${ids.farm}`)
  expect(cash.status).toBe(200)
  await expect(card(page, '손익 요약', '총매출')).toContainText(won(cash.body.total_sales_amount))
  await expect(card(page, '손익 요약', '총비용')).toContainText(won(cash.body.total_cost_amount))
  await expect(card(page, '손익 요약', '순이익')).toContainText(won(cash.body.net_profit_amount))
  await expect(card(page, '손익 요약', '확정도')).toContainText(cash.body.confirmation_label)
  await expect(region(page, '손익분기')).toContainText('확정된 판매만 사용합니다')
  if (cash.body.breakeven_price_per_kg !== null) await expect(region(page, '손익분기')).toContainText(`${fmt(cash.body.breakeven_price_per_kg)} 원/kg`)
  await expect(region(page, '목표 대비')).toContainText('목표 수확량')
  expect(await seriousA11yViolations(page)).toEqual([])

  // basis switch asks the server for the other basis (the cost rows differ by basis)
  const mgmt = await apiAs(request, 'OWNER', 'GET', `/crop-cycles/${ids.cycle}/profit-summary?basis=MANAGEMENT&farm_business_id=${ids.farm}`)
  expect(mgmt.status).toBe(200)
  await page.getByLabel('손익 기준', { exact: true }).selectOption('MANAGEMENT')
  await expect(card(page, '손익 요약', '총비용')).toContainText(won(mgmt.body.total_cost_amount))
  await expect(card(page, '손익 요약', '순이익')).toContainText(won(mgmt.body.net_profit_amount))
  await expect(region(page, '기준 비교')).toContainText(won(Math.abs(mgmt.body.basis_comparison.cost_difference_amount)))

  // manual recalculation
  const answered = page.waitForResponse((r) => r.url().includes('/profit-summary/recalculate'))
  await page.getByRole('button', { name: '손익 재계산' }).click()
  expect((await answered).status()).toBe(200)
  await expect(page.getByText(/갱신 시각: \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/)).toBeVisible()
  expect(seen.filter((s) => s.includes('profit-summary'))).toEqual([`POST /crop-cycles/${ids.cycle}/profit-summary/recalculate 200`])
})

test('real: 관리자 — 비용·작업 중심 대시보드, 응답 본문에 매출·손익 키가 없다', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'MANAGER', '/dashboard')
  await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
  await expect(card(page, '집계 요약', '총비용')).toBeVisible()
  await expect(region(page, '작업 현황')).toBeVisible()
  for (const t of ['총매출', '순이익', '확정도', '미수금']) await expect(region(page, '집계 요약')).not.toContainText(t)
  const m = await apiAs(request, 'MANAGER', 'GET', `/dashboard/metrics?farm_business_id=${ids.farm}&period=${ids.year}`)
  expect(m.status).toBe(200)
  expect(JSON.stringify(m.body)).not.toMatch(/total_sales_amount|net_profit_amount|settled_amount|received_amount|profit_rate_pct/)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 회계 담당 — 손익·정산 카드, 작업 현황 없음', async ({ page }) => {
  await loginAs(page, 'ACCOUNT', '/dashboard')
  await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
  await expect(card(page, '집계 요약', '총매출')).toBeVisible()
  await expect(card(page, '집계 요약', '정산금액')).toBeVisible()
  await expect(region(page, '작업 현황')).toHaveCount(0)
})

test('real: 현장 작업자 — 금액 없는 작업 현황만, 손익 화면은 막히고 금액 요청·응답이 0건', async ({ page, request }) => {
  const { ids } = payload()
  const api: Array<{ path: string; body: unknown }> = []
  const calls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/v1/')) calls.push(u.pathname.replace('/api/v1', ''))
  })
  page.on('response', async (r) => {
    const u = new URL(r.url())
    if (!u.pathname.startsWith('/api/v1/') || !/dashboard|approvals|profit|sales|settle|cost/.test(u.pathname)) return
    try {
      api.push({ path: u.pathname, body: await r.json() })
    } catch {
      api.push({ path: u.pathname, body: null })
    }
  })
  await loginAs(page, 'WORKER', '/dashboard') // WO-327 landing (QA-D-073)
  await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
  await expect(region(page, '작업 요약')).toBeVisible()
  await expect(page.getByRole('listitem').filter({ hasText: '내 작업일지' })).toBeVisible()
  for (const t of ['총매출', '총비용', '순이익', '수익률', '정산', '미수금', '손익']) await expect(page.locator('main')).not.toContainText(t)
  const w = await apiAs(request, 'WORKER', 'GET', `/dashboard/worker?farm_business_id=${ids.farm}&period=${ids.year}`)
  expect(w.status).toBe(200)
  await expect(page.getByRole('listitem').filter({ hasText: '오늘 할 일' }).first()).toContainText(`${w.body.today_plan_count}건`)
  expect(moneyKeys(w.body)).toEqual([])
  expect(await seriousA11yViolations(page)).toEqual([])

  // the profit screen is closed and nothing about money is requested
  await loginAs(page, 'WORKER', '/profit')
  await expect(page).toHaveURL(/\/forbidden/)
  expect(calls.filter((c) => /dashboard\/metrics|profit-summary|approvals\/pending|\/sales-logs|\/settlements|\/cost-logs/.test(c))).toEqual([])
  for (const r of api) expect(moneyKeys(r.body)).toEqual([])

  // the API agrees: 403 for every money call, also with money keys in the query
  for (const path of [
    `/dashboard/metrics?farm_business_id=${ids.farm}&period=${ids.year}`,
    `/crop-cycles/${ids.cycle}/profit-summary?basis=CASH&farm_business_id=${ids.farm}&total_sales_amount=1`,
  ]) {
    const r = await apiAs(request, 'WORKER', 'GET', path)
    expect(r.status).toBe(403)
    expect(moneyKeys(r.body)).toEqual([])
  }
})
