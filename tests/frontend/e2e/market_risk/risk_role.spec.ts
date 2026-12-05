// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02 FR-AUTH-04
// ROLE cases of the market-risk screens (WO-427; ADR-0057/0061, ADR-0079, ADR-0176 #2, DDL 18 seed): MARKET_RISK_VIEW = FARM_OWNER, FARM_MANAGER, SALES_MANAGER open SCR-RISK-01 / SCR-RISK-M-01;
// MARKET_RISK_CREATE = FARM_OWNER, SALES_MANAGER alone see 시장위험 기록 / 정정 / 판매 결정 남기기 / 기록 취소 (no permission -> hidden, not greyed). FIELD_WORKER (and ACCOUNT_MANAGER, CONSULTANT,
// SYS_ADMIN) hold no MARKET_RISK_VIEW: the Sidebar has no entry, the direct URL ends on /forbidden and NOT ONE market-risk / unit-cost request is made (so no price, cost or target price
// is fetched, not even unrendered). One role per case (QA-D-063). MOCK MODE (support/fakeRisk.ts).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, sidebar } from '../menu/support/helpers'
import { R_HIGH } from './support/fakeRisk'
import { ALL_ROLES, CREATE_ROLES, LIST, MONEY_KEYS, MONEY_WORDS, VIEW_ROLES, detail, enter, listReady, mobileUrl, openRow, readMarks, region, riskCalls } from './support/helpers'

async function expectForbidden(page: Page) {
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
}
const noMoneyOnThePage = async (page: Page) => expect(await page.locator('main').innerText()).not.toMatch(MONEY_WORDS)

for (const role of ALL_ROLES) {
  const canView = VIEW_ROLES.includes(role)
  const canCreate = CREATE_ROLES.includes(role)

  test(`TC-FR-RISK-01-12-E2E: 화면 권한 — SCR-RISK-01 ${role}: ${canView ? (canCreate ? '목록·기록 버튼이 보인다' : '목록만 조회한다(쓰기 버튼 숨김)') : '메뉴가 없고 URL 직접 진입도 차단되며 가격·원가를 요청하지 않는다'}`, async ({ page }) => {
    const fake = await enter(page, LIST, role)
    if (!canView) {
      await expectForbidden(page)
      expect(riskCalls(fake)).toEqual([]) // not even the list is requested
      await noMoneyOnThePage(page)
      await expandAllGroups(page)
      await expect(sidebar(page).getByRole('link', { name: '시장위험' })).toHaveCount(0)
      await expect(sidebar(page).getByText('시장위험')).toHaveCount(0)
      const wire = fake.responses.join('') + JSON.stringify(fake.writes)
      for (const k of MONEY_KEYS) expect(wire).not.toContain(k)
    } else {
      await listReady(page)
      await expect(page).toHaveURL(new RegExp(`${LIST}$`))
      const create = page.getByRole('button', { name: '시장위험 기록', exact: true })
      if (canCreate) await expect(create).toBeEnabled()
      else {
        await expect(create).toHaveCount(0)
        await expect(page.getByText('조회 전용입니다')).toBeVisible()
      }
      expect(fake.writes).toEqual([])
      // the Sidebar entry '시장위험' (nav_menu SCR-RISK) leads here
      await expandAllGroups(page)
      await expect(sidebar(page).getByRole('link', { name: '시장위험' })).toBeVisible()
    }
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test(`TC-FR-RISK-02-09-E2E: 화면 권한 — 정정·판매 결정·취소 버튼 ${role}: ${canCreate ? '세 버튼이 보인다' : canView ? '버튼이 숨겨진다' : '화면 진입이 차단된다'}`, async ({ page }) => {
    const fake = await enter(page, `${LIST}?risk_id=${R_HIGH}`, role)
    if (!canView) {
      await expectForbidden(page)
      expect(riskCalls(fake)).toEqual([])
      return
    }
    await listReady(page)
    await expect(detail(page)).toBeVisible()
    const names = ['판매 결정 남기기', '정정', '기록 취소']
    for (const n of names) {
      const b = detail(page).getByRole('button', { name: n, exact: true })
      if (canCreate) await expect(b).toBeEnabled()
      else await expect(b).toHaveCount(0)
    }
    if (!canCreate) {
      await openRow(page, '2027-10-05')
      for (const n of names) await expect(detail(page).getByRole('button', { name: n, exact: true })).toHaveCount(0)
    }
    expect(fake.writes).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test(`TC-FR-RISK-04-08-E2E: 화면 권한 — SCR-RISK-M-01 ${role}: ${canView ? '알림 상세를 연다(읽기 전용)' : '직접 URL 진입이 차단되고 가격을 요청하지 않는다'}`, async ({ page }) => {
    const fake = await enter(page, mobileUrl(R_HIGH), role)
    if (!canView) {
      await expectForbidden(page)
      expect(riskCalls(fake)).toEqual([])
      expect(fake.calls.filter((c) => c.includes('notifications'))).toEqual([]) // no alert is touched either
      await noMoneyOnThePage(page)
      const wire = fake.responses.join('') + JSON.stringify(fake.writes)
      for (const k of MONEY_KEYS) expect(wire).not.toContain(k)
    } else {
      await expect(page.getByRole('heading', { level: 1, name: '시장위험 알림' })).toBeVisible()
      await expect(region(page, '가격')).toBeVisible()
      await expect(page.getByText('PC에서 의사결정을 기록하세요')).toBeVisible()
      await expect(page.locator('main input, main select, main textarea')).toHaveCount(0)
      await expect(page.getByRole('button', { name: /저장|정정|기록 취소|판매 결정/ })).toHaveCount(0)
      // only the record itself and the user's own alert are touched; nothing else is written
      await expect.poll(() => readMarks(fake).length).toBe(1)
      expect(fake.writes.filter((w) => !/\/read$/.test(w.key))).toEqual([])
    }
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

test('TC-FR-RISK-02-09-E2E (권한 코드 기준): MARKET_RISK_VIEW만 가진 사용자에게는 쓰기 버튼이 없고 원가 조회도 하지 않는다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?risk_id=${R_HIGH}`, 'FARM_MANAGER', ['MARKET_RISK_VIEW', 'DATA_SOURCE_VIEW', 'CODE_MASTER_VIEW', 'CROP_CYCLE_VIEW'])
  await listReady(page)
  await expect(detail(page)).toBeVisible()
  for (const n of ['판매 결정 남기기', '정정', '기록 취소']) await expect(detail(page).getByRole('button', { name: n, exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '시장위험 기록', exact: true })).toHaveCount(0)
  expect(fake.calls.filter((c) => c.includes('unit-cost'))).toEqual([]) // the cost is fetched only for the registration form
})
