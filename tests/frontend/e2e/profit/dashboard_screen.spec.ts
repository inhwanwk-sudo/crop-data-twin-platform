// @trace FR-PROFIT-03 FR-PROFIT-05 FR-SALE-04 FR-SETTLE-01 FR-AUTH-04 FR-AUTH-22
// SCR-HOME-PC-01 (관리자 홈 대시보드) and the role-specific first screen after login (SCR-COMMON-01 → home).
// MOCK MODE: GET /dashboard/metrics, /dashboard/worker, /approvals/pending, /auth/me and /nav-menu-items are faked at the network boundary
// (support/fakeProfit.ts, shaped after the real backend of WO-309/305). Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted):
// SCREEN PROFIT-03-04 / 05-03, ACCEPT PROFIT-05-06, ROLE PROFIT-03-05 / 05-04 (one role per test, QA-D-063). FIELD_WORKER (and CONSULTANT) use the money-free
// GET /dashboard/worker: no metrics, no profit, no approvals request and no money key in any answer. "Today" is fixed to 2027-05-10 (Asia/Seoul).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { login } from '../menu/support/helpers'
import { FULL, installFakeProfit, moneyKeysOf, S1, type FakeProfit, type RoleCode } from './support/fakeProfit'

const DASH = '/dashboard'
const region = (page: Page, name: string) => page.getByRole('region', { name })
const card = (page: Page, label: string) => region(page, '집계 요약').getByRole('listitem').filter({ hasText: label })
const metricsUrls = (f: FakeProfit) => f.urls.filter((u) => u.includes('/dashboard/metrics'))
const forbiddenForWorker = (f: FakeProfit) => f.urls.filter((u) => /dashboard\/metrics|profit-summary|approvals\/pending/.test(u))

async function enter(page: Page, role: RoleCode, opts: { approvals?: Array<Record<string, unknown>> } = {}) {
  const fake = await installFakeProfit(page, { role, approvals: opts.approvals })
  await login(page, DASH)
  return fake
}
async function open(page: Page, role: RoleCode, opts: { approvals?: Array<Record<string, unknown>> } = {}) {
  const fake = await enter(page, role, opts)
  await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
  return fake
}

const ALLOWED: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER']

// ---- SCREEN / ACCEPT --------------------------------------------------------------------------------------------------------------------------
test.describe('SCR-HOME-PC-01 관리자 홈 대시보드', () => {
  test('TC-FR-PROFIT-03-04-E2E: 화면 흐름 — 로그인 후 홈 → 대시보드 → 필지·작물·농장 단위 상향 집계 → 손익 상세', async ({ page }) => {
    const fake = await installFakeProfit(page, { role: 'FARM_OWNER' })
    await login(page) // '/' sends a login on to the role-specific first screen (WO-327, STATE memo 99)
    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()

    // default: the whole farm, this season year, one request, server numbers as received
    await expect(card(page, '총매출')).toContainText('9,000,000원')
    await expect(card(page, '순이익')).toContainText('5,300,000원')
    await expect(card(page, '순이익')).toContainText('수익률 58.9%')
    expect(metricsUrls(fake)).toHaveLength(1)
    expect(metricsUrls(fake)[0]).toContain('scope=farm_business')
    expect(metricsUrls(fake)[0]).toContain('period=2027')
    expect(metricsUrls(fake)[0]).toContain('basis=CASH')
    expect(metricsUrls(fake)[0]).toContain('farm_business_id=farm-1')
    await expect(page.getByText(/조회 시각: 2027-05-10 10:00/)).toBeVisible()
    // opening the dashboard reads no profit-summary of any cycle
    expect(fake.urls.filter((u) => u.includes('profit-summary'))).toEqual([])

    // field roll-up: one row per field, numbers are the server's (75% / 25% of the farm)
    await page.getByLabel('집계 단위', { exact: true }).selectOption('field')
    const table = region(page, '집계 표')
    await expect(table.getByRole('row', { name: /A01 필지/ })).toContainText('6,750,000')
    await expect(table.getByRole('row', { name: /A02 필지/ })).toContainText('2,250,000')
    expect(metricsUrls(fake).at(-1)).toContain('scope=field')
    // crop roll-up
    await page.getByLabel('집계 단위', { exact: true }).selectOption('crop')
    await expect(table.getByRole('row', { name: /벼/ })).toContainText('9,000,000')
    expect(metricsUrls(fake).at(-1)).toContain('scope=crop')
    // back to the farm, another season year and basis
    await page.getByLabel('집계 단위', { exact: true }).selectOption('farm_business')
    await page.getByLabel('재배연도', { exact: true }).selectOption('2026')
    await expect(card(page, '총매출')).toContainText('4,500,000원')
    expect(metricsUrls(fake).at(-1)).toContain('period=2026')
    await page.getByLabel('손익 기준', { exact: true }).selectOption('MANAGEMENT')
    expect(metricsUrls(fake).at(-1)).toContain('basis=MANAGEMENT')

    // the profit chart opens SCR-PROFIT-01
    await expect(region(page, '손익 차트')).toBeVisible()
    await region(page, '손익 차트').getByRole('link', { name: '손익 상세 보기' }).click()
    await expect(page).toHaveURL(/\/profit/)
    await expect(page.getByRole('heading', { level: 1, name: '작형별 손익 상세' })).toBeVisible()
  })

  test('TC-FR-PROFIT-03-04-E2E: 집계 실패는 다시 시도 / 오프라인이면 마지막 집계를 읽기 전용으로 유지', async ({ page }) => {
    const fake = await installFakeProfit(page, { role: 'FARM_OWNER' })
    fake.failNextMetrics = true
    await login(page, DASH)
    const alert = page.getByRole('alert').filter({ hasText: '집계를 불러오지 못했습니다' })
    await expect(alert).toBeVisible()
    await expect(card(page, '총매출')).toHaveCount(0)
    await alert.getByRole('button', { name: '다시 시도' }).click()
    await expect(card(page, '총매출')).toContainText('9,000,000원')
    // network gone: the last answer stays, read-only notice with its time
    await page.route('**/api/v1/dashboard/metrics**', (r) => r.abort('failed'))
    await page.getByLabel('집계 단위', { exact: true }).selectOption('field')
    await expect(page.getByRole('status').filter({ hasText: '마지막 집계' })).toBeVisible()
    await expect(card(page, '총매출')).toContainText('9,000,000원')
  })

  test('TC-FR-PROFIT-05-03-E2E: 화면 흐름 — 대표: 승인 대기 열기(판매 확정 화면으로) · 작업 현황 · 손익 요약 한 화면', async ({ page }) => {
    const fake = await open(page, 'FARM_OWNER')
    await expect(region(page, '작업 현황')).toContainText('오늘 할 일')
    await expect(region(page, '작업 현황').getByRole('listitem').filter({ hasText: '지연 계획' })).toContainText('1')
    await expect(card(page, '확정도')).toContainText('예상손익(부분확정)')
    await expect(card(page, '미수금')).toContainText('2,000,000원')
    const approvals = region(page, '승인 대기')
    await expect(page.getByRole('link', { name: '승인 대기 2건 보기' })).toBeVisible()
    await expect(approvals.getByText('판매 확정 대기 - 무안농협 1000')).toBeVisible()
    await expect(approvals.getByText('정산 확정 대기 - 대구청과 500')).toBeVisible()
    // the pending list is asked for the active farm only
    expect(fake.urls.some((u) => u.includes('/approvals/pending') && u.includes('farm_business_id=farm-1'))).toBe(true)
    // the sale approval opens the sale on SCR-SALE-02
    const saleLink = approvals.getByRole('link', { name: '판매 확정 대기 - 무안농협 1000' })
    await expect(saleLink).toHaveAttribute('href', new RegExp(`/sales\\?crop_cycle_id=${FULL}&sales_log_id=${S1}`))
    // settlement / reopen screens are other work orders: a link when the screen exists, else disabled with the reason
    const settle = approvals.getByRole('listitem').filter({ hasText: '정산 확정 대기' })
    await expect(settle.getByRole('link').or(settle.getByText('정산 화면은 아직 제공되지 않습니다'))).toHaveCount(1)
    expect(await seriousA11yViolations(page)).toEqual([])
    await saleLink.click()
    await expect(page).toHaveURL(new RegExp(`/sales\\?crop_cycle_id=${FULL}&sales_log_id=${S1}`))
  })

  test('TC-FR-PROFIT-05-03-E2E (WO-428): 폐기·품질 등급 변경 승인 항목은 SCR-STORE-03 폐기 승인·SCR-QUAL-02 등급 변경 승인으로 연결(응답 type STORAGE_DISPOSAL·QUALITY_APPROVE)', async ({ page }) => {
    // Replaces the former 'QUALITY_APPROVE has no target' behaviour (the card said '이 승인 항목의 화면은 아직 제공되지 않습니다.'): both screens exist now (WO-424, WO-425).
    const disposal = { type: 'STORAGE_DISPOSAL', target_id: 'a0000000-0000-4000-8000-000000000001', title: '폐기 승인 대기 - 저장 로트 A 120kg', crop_cycle_id: FULL, requested_at: '2027-05-09T03:00:00+00:00', requested_by: 'u2' }
    const grade = { type: 'QUALITY_APPROVE', target_id: 'a0000000-0000-4000-8000-000000000002', title: '품질 등급 변경 승인 대기 - 2등급', crop_cycle_id: FULL, requested_at: '2027-05-09T04:00:00+00:00', requested_by: 'u2' }
    await open(page, 'FARM_OWNER', { approvals: [disposal, grade] })
    const approvals = region(page, '승인 대기')
    const dl = approvals.getByRole('link', { name: disposal.title })
    const gl = approvals.getByRole('link', { name: grade.title })
    await expect(dl).toHaveAttribute('href', '/storage/disposals')
    await expect(gl).toHaveAttribute('href', '/quality/grade-changes')
    await expect(approvals.getByText('아직 제공되지 않습니다')).toHaveCount(0)
    await dl.click()
    await expect(page).toHaveURL((u) => u.pathname === '/storage/disposals')
  })

  test('TC-FR-PROFIT-05-03-E2E: 승인 대기 0건 안내', async ({ page }) => {
    await open(page, 'FARM_OWNER', { approvals: [] })
    await expect(region(page, '승인 대기')).toContainText('승인 대기 항목이 없습니다')
    await expect(page.getByRole('link', { name: /승인 대기 \d+건 보기/ })).toHaveCount(0)
  })

  test('TC-FR-PROFIT-05-03-E2E: 승인 목록 실패는 그 영역만 다시 시도(나머지 집계는 그대로)', async ({ page }) => {
    const fake = await installFakeProfit(page, { role: 'FARM_OWNER', approvals: [] })
    fake.failNextApprovals = true
    await login(page, DASH)
    const alert = page.getByRole('alert').filter({ hasText: '승인 대기 목록을 불러오지 못했습니다' })
    await expect(alert).toBeVisible()
    await expect(card(page, '총매출')).toContainText('9,000,000원') // the rest of the page is intact
    await alert.getByRole('button', { name: '다시 시도' }).click()
    await expect(region(page, '승인 대기')).toContainText('승인 대기 항목이 없습니다')
    expect(fake.urls.filter((u) => u.includes('/approvals/pending'))).toHaveLength(2)
  })

  test('TC-FR-PROFIT-05-03-E2E: 관리자 — 비용·작업 중심(매출·손익·정산 없음), 승인 영역 없음', async ({ page }) => {
    const fake = await open(page, 'FARM_MANAGER')
    await expect(card(page, '총비용')).toContainText('4,000,000원')
    await expect(region(page, '작업 현황')).toContainText('작업일지')
    for (const t of ['총매출', '순이익', '확정도', '정산', '수금', '미수금']) await expect(region(page, '집계 요약')).not.toContainText(t)
    await expect(region(page, '손익 차트')).toHaveCount(0)
    await expect(region(page, '승인 대기')).toHaveCount(0)
    expect(fake.urls.some((u) => u.includes('/approvals/pending'))).toBe(true) // FM holds SALES_VIEW: the list is asked, the server answers empty
  })

  test('TC-FR-PROFIT-05-03-E2E: 판매 담당 — 손익·정산 카드와 판매 승인 항목만, 작업 현황 없음', async ({ page }) => {
    await open(page, 'SALES_MANAGER')
    await expect(card(page, '총매출')).toContainText('9,000,000원')
    await expect(region(page, '작업 현황')).toHaveCount(0)
    const approvals = region(page, '승인 대기')
    await expect(approvals.getByText('판매 확정 대기 - 무안농협 1000')).toBeVisible()
    await expect(approvals.getByText(/정산 확정 대기/)).toHaveCount(0)
  })

  test('TC-FR-PROFIT-05-03-E2E: 회계 담당 — 손익·정산 카드와 정산 승인 항목만', async ({ page }) => {
    await open(page, 'ACCOUNT_MANAGER')
    await expect(card(page, '정산금액')).toContainText('6,000,000원')
    await expect(region(page, '작업 현황')).toHaveCount(0)
    const approvals = region(page, '승인 대기')
    await expect(approvals.getByText(/정산 확정 대기/)).toBeVisible()
    await expect(approvals.getByText(/판매 확정 대기/)).toHaveCount(0)
  })

  test('TC-FR-PROFIT-05-06-E2E: 대표/관리자 화면은 역할에 맞는 위젯만, 작업자 화면에는 금액·손익 위젯이 없다', async ({ page, browser, baseURL }) => {
    // owner: the money widgets and the approvals exist
    await open(page, 'FARM_OWNER')
    await expect(card(page, '순이익')).toBeVisible()
    await expect(region(page, '승인 대기')).toBeVisible()
    // the field worker uses the work-only view of the same address
    const ctx = await browser.newContext({ baseURL: baseURL ?? undefined, viewport: page.viewportSize() ?? undefined, locale: 'ko-KR' })
    const wp = await ctx.newPage()
    const fake = await installFakeProfit(wp, { role: 'FIELD_WORKER' })
    await login(wp, DASH)
    await expect(wp.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
    await expect(region(wp, '오늘 할 일')).toContainText('제초')
    await expect(wp.getByRole('listitem').filter({ hasText: '내 작업일지' })).toContainText('5')
    for (const t of ['총매출', '총비용', '순이익', '수익률', '정산', '미수금', '손익']) await expect(wp.locator('main')).not.toContainText(t)
    await expect(wp.getByRole('region', { name: '손익 차트' })).toHaveCount(0)
    expect(fake.urls.filter((u) => u.includes('/dashboard/worker'))).toHaveLength(1)
    expect(forbiddenForWorker(fake)).toEqual([])
    expect(moneyKeysOf(fake.bodies)).toEqual([])
    await ctx.close()
  })
})

// ---- ROLE: one role per test --------------------------------------------------------------------------------------------------------------------
type Check = (page: Page, fake: FakeProfit) => Promise<void>
const ownerWidgets: Check = async (p) => {
  await expect(card(p, '순이익')).toBeVisible()
  await expect(region(p, '작업 현황')).toBeVisible()
  await expect(region(p, '승인 대기')).toBeVisible()
}
const managerWidgets: Check = async (p) => {
  await expect(card(p, '총비용')).toBeVisible()
  await expect(region(p, '작업 현황')).toBeVisible()
  await expect(region(p, '집계 요약')).not.toContainText('총매출')
}
const financeWidgets: Check = async (p) => {
  await expect(card(p, '순이익')).toBeVisible()
  await expect(region(p, '작업 현황')).toHaveCount(0)
}
const widgetCheck: Partial<Record<RoleCode, Check>> = {
  FARM_OWNER: ownerWidgets, FARM_MANAGER: managerWidgets, SALES_MANAGER: financeWidgets, ACCOUNT_MANAGER: financeWidgets,
}
const aggregateCheck: Partial<Record<RoleCode, Check>> = {
  FARM_OWNER: async (p) => {
    await p.getByLabel('집계 단위', { exact: true }).selectOption('field')
    await expect(region(p, '집계 표').getByRole('row', { name: /A01 필지/ })).toContainText('6,750,000')
  },
  FARM_MANAGER: async (p) => {
    await p.getByLabel('집계 단위', { exact: true }).selectOption('field')
    const row = region(p, '집계 표').getByRole('row', { name: /A01 필지/ })
    await expect(row).toContainText('3,000,000') // cost only
    await expect(row).not.toContainText('6,750,000')
  },
  SALES_MANAGER: async (p) => {
    await p.getByLabel('집계 단위', { exact: true }).selectOption('crop')
    await expect(region(p, '집계 표').getByRole('row', { name: /벼/ })).toContainText('9,000,000')
  },
  ACCOUNT_MANAGER: async (p) => {
    await p.getByLabel('집계 단위', { exact: true }).selectOption('crop')
    await expect(region(p, '집계 표').getByRole('row', { name: /벼/ })).toContainText('5,300,000')
  },
}

for (const [tc, what, table] of [
  ['TC-FR-PROFIT-03-05-E2E', '상향 집계', aggregateCheck],
  ['TC-FR-PROFIT-05-04-E2E', '위젯 구성', widgetCheck],
] as const) {
  test.describe(`${tc} 화면 권한 — ${what}`, () => {
    for (const role of ALLOWED) {
      test(`${tc}: ${role} 은(는) 자기 역할의 ${what}을 본다`, async ({ page }) => {
        const fake = await open(page, role)
        await table[role]!(page, fake)
        await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
        expect(fake.urls.some((u) => u.includes('/dashboard/worker'))).toBe(false)
      })
    }
    for (const role of ['FIELD_WORKER', 'CONSULTANT'] as RoleCode[]) {
      test(`${tc}: ${role} 은(는) 금액 없는 작업 현황만 보고 금액·손익·승인을 요청하지 않는다`, async ({ page }) => {
        const fake = await open(page, role)
        await expect(region(page, '오늘 할 일')).toBeVisible()
        await expect(page.getByRole('listitem').filter({ hasText: '내 작업일지' })).toBeVisible()
        await expect(page.locator('main')).not.toContainText('총매출')
        await expect(page.locator('main')).not.toContainText('순이익')
        await expect(region(page, '승인 대기')).toHaveCount(0)
        expect(fake.urls.filter((u) => u.includes('/dashboard/worker'))).toHaveLength(1)
        expect(forbiddenForWorker(fake)).toEqual([])
        expect(moneyKeysOf(fake.bodies)).toEqual([])
      })
    }
    test(`${tc}: SYS_ADMIN 은(는) 직접 URL도 막히고 아무것도 요청하지 않는다`, async ({ page }) => {
      const fake = await enter(page, 'SYS_ADMIN')
      await expect(page).toHaveURL(/\/forbidden/)
      expect(fake.urls.filter((u) => /dashboard|profit-summary|approvals/.test(u))).toEqual([])
      expect(moneyKeysOf(fake.bodies)).toEqual([])
    })
  })
}
