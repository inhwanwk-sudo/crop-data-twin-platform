// @trace FR-PROFIT-01 FR-PROFIT-02 FR-PROFIT-04 FR-PROFIT-06 FR-PROFIT-07 FR-PROFIT-08 FR-PROFIT-09 FR-COST-04 FR-AUTH-04
// SCR-PROFIT-01 (작형별 손익 상세) — also the SCR-PROFIT-01 half of TC-FR-COST-04-05 (subsidy_breakdown, three kinds, shown separately).
// MOCK MODE: the profit API, /auth/me and /nav-menu-items are faked at the network boundary (support/fakeProfit.ts, shaped after the real backend of WO-308);
// login uses the in-repo mock auth adapter. Case ids are the FE cases of docs/traceability/test_cases.csv (current rows): SCREEN PROFIT-01-05 / 02-04 / 04-04 /
// 06-03 / 07-03 / 08-04 / 09-04, ACCEPT 01-10 / 06-06, ROLE 01-06 / 02-05 / 04-05 / 06-04 / 07-04 / 08-05 / 09-05 (one role per test, QA-D-063).
// Every figure on screen is the server's; the screen never recomputes. The real-backend run is real/profit.real.ts (driven outside the repository).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, sidebar } from '../menu/support/helpers'
import { COSTONLY, DONE, EMPTY, FULL, installFakeProfit, moneyKeysOf, type FakeProfit, type RoleCode } from './support/fakeProfit'

const URL_PROFIT = '/profit'
const region = (page: Page, name: string) => page.getByRole('region', { name })
const card = (page: Page, label: string) => region(page, '손익 요약').getByRole('listitem').filter({ hasText: label })
const profitReads = (fake: FakeProfit) => fake.urls.filter((u) => /profit-summary/.test(u) && !/recalculate/.test(u))

async function enter(page: Page, role: RoleCode, url = URL_PROFIT) {
  const fake = await installFakeProfit(page, { role })
  await login(page, url)
  return fake
}
async function pick(page: Page, cycle: string) {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
}
async function open(page: Page, role: RoleCode, cycle = FULL) {
  const fake = await enter(page, role)
  await expect(page.getByRole('heading', { level: 1, name: '작형별 손익 상세' })).toBeVisible()
  await pick(page, cycle)
  return fake
}

const ALLOWED: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER']
const BLOCKED: RoleCode[] = ['FIELD_WORKER', 'CONSULTANT', 'SYS_ADMIN']

// ---- SCREEN / ACCEPT --------------------------------------------------------------------------------------------------------------------------
test.describe('SCR-PROFIT-01 작형별 손익 상세', () => {
  test('TC-FR-PROFIT-01-05-E2E: 화면 흐름 — Sidebar → 작형 선택 → 요약 → 손익 재계산(갱신 시각) → 채널별 비교', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', '/forbidden')
    await expandAllGroups(page)
    await sidebar(page).getByRole('link', { name: '손익 분석' }).click()
    await expect(page).toHaveURL(/\/profit$/)
    await expect(page.getByRole('heading', { level: 1, name: '작형별 손익 상세' })).toBeVisible()
    // before a cycle is picked nothing about money is requested
    await expect(page.getByText('작형을 선택하면 손익을 볼 수 있습니다.')).toBeVisible()
    expect(profitReads(fake)).toEqual([])

    await pick(page, FULL)
    await expect(page.getByLabel('작형 맥락')).toContainText(FULL)
    await expect(card(page, '순이익')).toContainText('5,300,000원')
    // the default basis is CASH (spec field rule)
    expect(profitReads(fake)[0]).toContain('basis=CASH')
    await expect(page.getByText(/갱신 시각: 2027-05-10 10:00:10/)).toBeVisible()

    await page.getByRole('button', { name: '손익 재계산' }).click()
    await expect(page.getByText(/갱신 시각: 2027-05-10 10:00:11/)).toBeVisible()
    expect(fake.calls.filter((c) => c.startsWith('POST') && c.endsWith('/profit-summary/recalculate'))).toHaveLength(1)
    // no delete button anywhere (ADR-0057)
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)

    await page.getByRole('link', { name: '채널별 비교' }).click()
    await expect(page).toHaveURL(/\/sales\/channels/)
    await page.goBack()
    await expect(page.getByRole('heading', { level: 1, name: '작형별 손익 상세' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PROFIT-01-05-E2E: 손익 재계산은 더블클릭해도 한 번만 요청 / 실패하면 재시도 안내', async ({ page }) => {
    const fake = await open(page, 'FARM_MANAGER')
    await expect(card(page, '순이익')).toBeVisible()
    fake.recalcDelayMs = 400
    const button = page.getByRole('button', { name: '손익 재계산' })
    await button.dblclick()
    await expect(button).toBeDisabled()
    await expect(button).toBeEnabled()
    expect(fake.recalcCount).toBe(1)
    fake.failNextRecalc = 500
    await button.click()
    const alert = page.getByRole('alert').filter({ hasText: '손익 재계산에 실패했습니다' })
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('다시 시도')
    // the figures stay and a retry works
    await expect(card(page, '순이익')).toContainText('5,300,000원')
    await alert.getByRole('button', { name: '다시 시도' }).click()
    await expect(alert).toHaveCount(0)
    expect(fake.recalcCount).toBe(3)
  })

  test('TC-FR-PROFIT-01-10-E2E: KPI 카드 4종(총매출·총비용·순이익·확정도)과 수익률·보조금을 서버 값 그대로 표시', async ({ page }) => {
    await open(page, 'FARM_OWNER')
    const cards = region(page, '손익 요약').getByRole('listitem')
    await expect(cards).toHaveCount(4)
    await expect(card(page, '총매출')).toContainText('9,000,000원')
    await expect(card(page, '총비용')).toContainText('4,000,000원')
    await expect(card(page, '순이익')).toContainText('5,300,000원')
    await expect(card(page, '순이익')).toContainText('수익률 58.9%')
    await expect(card(page, '확정도')).toContainText('예상손익(부분확정)')
  })

  test('TC-FR-PROFIT-02-04-E2E: 현금/관리 기준 전환 — 서버가 낸 두 기준 값을 비교하고 기본은 현금', async ({ page }) => {
    const fake = await open(page, 'FARM_OWNER')
    const basis = page.getByLabel('손익 기준', { exact: true })
    expect(await basis.locator('option').allTextContents()).toEqual(['현금 기준', '관리 기준'])
    await expect(basis).toHaveValue('CASH')
    await expect(card(page, '총비용')).toContainText('4,000,000원')
    await basis.selectOption('MANAGEMENT')
    await expect(card(page, '총비용')).toContainText('5,200,000원')
    await expect(card(page, '순이익')).toContainText('4,100,000원')
    await expect(card(page, '순이익')).toContainText('수익률 45.6%')
    expect(profitReads(fake).at(-1)).toContain('basis=MANAGEMENT')
    // comparison of the two bases (server numbers: cost +1,200,000, profit -1,200,000)
    const cmp = region(page, '기준 비교')
    await expect(cmp).toContainText('1,200,000원')
    await expect(cmp.getByText('관리 기준 비용 증가')).toBeVisible()
    await expect(cmp.getByText('관리 기준 순이익 감소')).toBeVisible()
    // switching back asks for the other basis again
    await basis.selectOption('CASH')
    await expect(card(page, '총비용')).toContainText('4,000,000원')
    expect(profitReads(fake).at(-1)).toContain('basis=CASH')
  })

  test('TC-FR-PROFIT-04-04-E2E: 손익분기 수량·단가와 실현 단가를 표시하고, 계산 불가면 사유를 보여 준다', async ({ page }) => {
    await open(page, 'FARM_OWNER')
    const be = region(page, '손익분기')
    await expect(be.getByText('손익분기 수량')).toBeVisible()
    await expect(be).toContainText('1,777.78 kg')
    await expect(be).toContainText('손익분기 단가')
    await expect(be).toContainText('1,052.63 원/kg')
    await expect(be).toContainText('실현 단가')
    await expect(be).toContainText('2,250 원/kg')
    // no confirmed sale: the server's reason is shown instead of numbers
    await pick(page, COSTONLY)
    await expect(be).toContainText('확정된 판매가 없어 손익분기를 계산할 수 없습니다')
    await expect(be).not.toContainText('원/kg')
  })

  test('TC-FR-PROFIT-06-03-E2E: 데이터 없음·일부 없음 안내와 조회 실패 재시도', async ({ page }) => {
    const fake = await open(page, 'FARM_OWNER', EMPTY)
    await expect(page.getByText('비용과 판매 데이터가 없습니다')).toBeVisible()
    // cost only: the notice explains, figures stay visible, profit rate says "매출 없음"
    await pick(page, COSTONLY)
    await expect(page.getByText('판매 데이터가 없습니다. 판매가 등록되면 손익이 계산됩니다')).toBeVisible()
    await expect(card(page, '총비용')).toContainText('700,000원')
    await expect(card(page, '순이익')).toContainText('매출 없음')
    // a failed read: standard message + retry that works
    fake.failNextRead = 500
    await pick(page, FULL)
    const alert = page.getByRole('alert').filter({ hasText: '손익을 불러오지 못했습니다' })
    await expect(alert).toBeVisible()
    await alert.getByRole('button', { name: '다시 시도' }).click()
    await expect(card(page, '순이익')).toContainText('5,300,000원')
  })

  test('TC-FR-PROFIT-06-06-E2E: 데이터 없는 작형은 KPI 대신 안내 문구', async ({ page }) => {
    await open(page, 'FARM_OWNER', EMPTY)
    await expect(region(page, '손익 요약')).toHaveCount(0)
    await expect(page.getByRole('status').filter({ hasText: '비용과 판매 데이터가 없습니다' })).toBeVisible()
    await expect(page.getByRole('button', { name: '손익 재계산' })).toBeEnabled()
  })

  test('TC-FR-PROFIT-07-03-E2E: 확정도 배지 — 예상손익 / 예상손익(부분확정) / 확정 (정산 확정 건수 함께)', async ({ page }) => {
    await open(page, 'FARM_OWNER', FULL)
    await expect(card(page, '확정도')).toContainText('예상손익(부분확정)')
    await expect(card(page, '확정도')).toContainText('정산 확정 1건 / 판매 3건')
    await expect(region(page, '정산·수금')).toContainText('6,000,000원')
    await pick(page, DONE)
    await expect(card(page, '확정도')).toContainText('확정')
    await expect(card(page, '확정도')).not.toContainText('예상손익')
    await expect(card(page, '확정도')).toContainText('정산 확정 2건 / 판매 2건')
    await pick(page, COSTONLY)
    await expect(card(page, '확정도')).toContainText('예상손익')
    await expect(card(page, '확정도')).not.toContainText('부분확정')
  })

  test('TC-FR-PROFIT-08-04-E2E: 목표 대비 편차(수확량·손익)와 목표 미설정 표시', async ({ page }) => {
    await open(page, 'FARM_OWNER', FULL)
    const t = region(page, '목표 대비')
    await expect(t).toContainText('목표 수확량')
    await expect(t).toContainText('3,000 kg')
    await expect(t).toContainText('3,800 kg')
    await expect(t).toContainText('+800 kg (+26.7%)')
    await expect(t).toContainText('목표 수익')
    await expect(t).toContainText('5,000,000원')
    await expect(t).toContainText('+300,000원 (+6.0%)')
    await pick(page, DONE)
    await expect(t).toContainText('목표 미설정')
    await expect(t).not.toContainText('목표 수확량')
  })

  test('TC-FR-PROFIT-09-04-E2E: 손익분기는 기준별로 다르고(현금/관리), 확정된 판매만 사용한다는 안내와 사유 문구', async ({ page }) => {
    await open(page, 'FARM_OWNER', FULL)
    const be = region(page, '손익분기')
    await expect(be).toContainText('확정된 판매만 사용합니다')
    await expect(be).toContainText('1,777.78 kg')
    await page.getByLabel('손익 기준', { exact: true }).selectOption('MANAGEMENT')
    await expect(be).toContainText('2,311.11 kg')
    await expect(be).toContainText('1,368.42 원/kg')
    await pick(page, EMPTY)
    await expect(be).toContainText('확정된 판매가 없어 손익분기를 계산할 수 없습니다')
  })

  test('TC-FR-COST-04-05-E2E: 보조금 3유형 — 운영비 보전은 비용에서 차감, 소득 보전은 기타수익, 자산성 투자는 손익 제외·별도 표시', async ({ page }) => {
    await open(page, 'FARM_OWNER', FULL)
    const sub = region(page, '보조금 반영')
    const row = (label: string) => sub.getByRole('listitem').filter({ hasText: label })
    await expect(row('운영비 보전')).toContainText('200,000원')
    await expect(row('운영비 보전')).toContainText('비용에서 차감')
    await expect(row('소득 보전')).toContainText('300,000원')
    await expect(row('소득 보전')).toContainText('기타수익')
    await expect(row('자산성 투자')).toContainText('500,000원')
    await expect(row('자산성 투자')).toContainText('손익에서 제외')
    // the asset-investment amount is not one of the four KPI cards (it is outside the profit)
    await expect(region(page, '손익 요약')).not.toContainText('500,000원')
    // no subsidy: the section says so instead of showing zero rows
    await pick(page, DONE)
    await expect(sub).toContainText('반영된 보조금이 없습니다')
  })

  test('SCR-PROFIT-01: 손실 요인은 Extended 영역으로 비활성 표시하고 순이익에서 다시 차감하지 않는다 / 값이 있으면 표시만', async ({ page }) => {
    const fake = await open(page, 'FARM_OWNER', FULL)
    const loss = region(page, '손실 요인(MVP-Extended 기능)')
    await expect(loss).toContainText('Extended 단계에서 활성화')
    await expect(loss).toContainText('순이익에서 다시 차감하지 않습니다')
    await expect(loss.getByRole('button').first()).toBeDisabled()
    await expect(card(page, '순이익')).toContainText('5,300,000원')
    // an Extended answer is displayed only
    fake.lossFactors = [{ type: 'DISASTER', label: '재해 손실', amount: 120_000 }]
    await page.getByRole('button', { name: '손익 재계산' }).click()
    await expect(loss).toContainText('재해 손실')
    await expect(loss).toContainText('120,000원')
    await expect(card(page, '순이익')).toContainText('5,300,000원')
  })

  test('SCR-PROFIT-01 (WO-428): 재해 손실 보기는 DISASTER_VIEW 보유 시 선택한 작형의 SCR-DISASTER-01 로 연결, 없으면 사유와 함께 비활성(저장 손실 보기는 그대로 비활성)', async ({ page }) => {
    await open(page, 'FARM_OWNER', FULL)
    const loss = region(page, '손실 요인(MVP-Extended 기능)')
    const link = loss.getByRole('link', { name: '재해 손실 보기' })
    await expect(link).toHaveAttribute('href', `/disaster?crop_cycle_id=${FULL}`)
    await expect(loss.getByRole('button', { name: '저장 손실 보기' })).toBeDisabled()
    await link.click()
    await expect(page).toHaveURL((u) => u.pathname === '/disaster' && u.searchParams.get('crop_cycle_id') === FULL)
    // SALES_MANAGER holds PROFIT_VIEW but not DISASTER_VIEW: the button stays visible, disabled, with a reason
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await open(page, 'SALES_MANAGER', FULL)
    const loss2 = region(page, '손실 요인(MVP-Extended 기능)')
    await expect(loss2.getByRole('link', { name: '재해 손실 보기' })).toHaveCount(0)
    const b = loss2.getByRole('button', { name: '재해 손실 보기' })
    await expect(b).toBeDisabled()
    await expect(b).toHaveAttribute('title', /권한/)
  })

  test('SCR-PROFIT-01: 딥링크 ?crop_cycle_id= 로 바로 열림 / 모르는 작형은 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', `/profit?crop_cycle_id=${DONE}`)
    await expect(card(page, '순이익')).toContainText('4,000,000원')
    await expect(page.getByLabel('작형', { exact: true })).toHaveValue(DONE)
    expect(profitReads(fake)).toHaveLength(1)
  })
})

// ---- ROLE: one role per test --------------------------------------------------------------------------------------------------------------------
type RoleCheck = (page: Page) => Promise<void>
const roleCases: Array<[string, string, string, RoleCheck]> = [
  ['TC-FR-PROFIT-01-06-E2E', '손익 요약·손익 재계산', FULL, async (p) => {
    await expect(card(p, '순이익')).toContainText('5,300,000원')
    await expect(p.getByRole('button', { name: '손익 재계산' })).toBeEnabled()
  }],
  ['TC-FR-PROFIT-02-05-E2E', '손익 기준 전환', FULL, async (p) => {
    await p.getByLabel('손익 기준', { exact: true }).selectOption('MANAGEMENT')
    await expect(card(p, '총비용')).toContainText('5,200,000원')
  }],
  ['TC-FR-PROFIT-04-05-E2E', '손익분기 수량', FULL, async (p) => {
    await expect(region(p, '손익분기')).toContainText('1,777.78 kg')
  }],
  ['TC-FR-PROFIT-06-04-E2E', '데이터 없음 안내', EMPTY, async (p) => {
    await expect(p.getByRole('status').filter({ hasText: '비용과 판매 데이터가 없습니다' })).toBeVisible()
  }],
  ['TC-FR-PROFIT-07-04-E2E', '확정도 배지', FULL, async (p) => {
    await expect(card(p, '확정도')).toContainText('예상손익(부분확정)')
  }],
  ['TC-FR-PROFIT-08-05-E2E', '목표 대비', FULL, async (p) => {
    await expect(region(p, '목표 대비')).toContainText('+800 kg (+26.7%)')
  }],
  ['TC-FR-PROFIT-09-05-E2E', '손익분기 단가', FULL, async (p) => {
    await expect(region(p, '손익분기')).toContainText('1,052.63 원/kg')
  }],
]

for (const [tc, what, cycle, check] of roleCases) {
  test.describe(`${tc} 화면 권한 — ${what}`, () => {
    for (const role of ALLOWED) {
      test(`${tc}: ${role} 은(는) 조회한다 (${what})`, async ({ page }) => {
        const fake = await open(page, role, cycle)
        await check(page)
        await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
        if (tc.endsWith('01-06-E2E')) {
          await expandAllGroups(page)
          await expect(sidebar(page).getByRole('link', { name: '손익 분석' })).toBeVisible()
        }
        expect(profitReads(fake).length).toBeGreaterThan(0)
      })
    }
    for (const role of BLOCKED) {
      test(`${tc}: ${role} 은(는) 메뉴가 없고 직접 URL도 막히며 손익을 요청하지 않는다`, async ({ page }) => {
        const fake = await enter(page, role, URL_PROFIT)
        await expect(page).toHaveURL(/\/forbidden/)
        await expect(page.getByRole('region', { name: '손익 요약' })).toHaveCount(0)
        await expandAllGroups(page)
        await expect(sidebar(page).getByRole('link', { name: '손익 분석' })).toHaveCount(0)
        expect(fake.urls.filter((u) => /profit-summary|dashboard\/metrics/.test(u))).toEqual([])
        expect(moneyKeysOf(fake.bodies)).toEqual([])
        await expect(page.getByText(/원$/)).toHaveCount(0)
      })
    }
  })
}
