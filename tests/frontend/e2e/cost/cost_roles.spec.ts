// @trace FR-COST-01 FR-COST-02 FR-COST-03 FR-COST-04 FR-COST-05 FR-COST-06 FR-COST-07 FR-COST-08 FR-COST-09 FR-EQUIP-03 FR-AUTH-04
// ROLE cases of SCR-COST-01/02: no permission = hidden (menu, button, direct URL); not possible = visible but disabled with the reason (ADR-0057/0061,
// CLAUDE.md row-level CRUD standard); FIELD_WORKER never reaches the cost screens, never asks for or sends an amount (ADR-0176). One role per test
// (QA-D-063). Permission sets are the DDL 18 seed (menu/support/seedPermissions.ts): COST_VIEW = FO, FM, AM; COST_CREATE = FO, FM; subsidy = FO only
// (FR-COST-07, Permission map v1.12). MOCK MODE: see support/fakeCost.ts.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, sidebar } from '../menu/support/helpers'
import { C1, type FakeCost, type RoleCode } from './support/fakeCost'
import { costCalls, detail, enter, listRegion, pickCycle, region, rowOf, tab, totals, URL_COST, URL_NEW } from './support/helpers'

const panelButton = (page: Page, name: string) => detail(page).getByRole('button', { name, exact: true })
async function openRow(page: Page, name: string | RegExp) {
  await rowOf(page, name).getByRole('button').first().click()
  await expect(detail(page)).toBeVisible()
}
const registerLink = (page: Page) => page.getByRole('link', { name: '비용 등록' })

/** No access: no Sidebar entry, direct URL entry ends on the forbidden screen and the cost API is never called. */
async function expectBlocked(page: Page, browser: import('@playwright/test').Browser, role: RoleCode, url: string = URL_COST, menuHidden = true) {
  const p = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
  await enter(p, role, { url: '/forbidden' })
  await expandAllGroups(p)
  await expect(sidebar(p).getByText('비용 관리', { exact: true }), `${role} menu entry`).toHaveCount(menuHidden ? 0 : 1) // COST_VIEW holders keep the menu; the register screen needs COST_CREATE
  await p.close()
  const q = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
  const direct: FakeCost = await enter(q, role, { url }) // direct URL entry (a reload would drop the in-memory session)
  await expect(q).toHaveURL(/\/forbidden/)
  expect(costCalls(direct), `${role} must not reach the cost API`).toEqual([])
  expect(direct.writes).toEqual([])
  await q.close()
}

test.describe('ROLE — SCR-COST-01/02', () => {
  // ---- FR-COST-01 ----------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-COST-01-05-E2E [FARM_OWNER]: 화면 권한 — 메뉴·조회·비용 등록 모두 보인다', async ({ page }) => {
    await enter(page, 'FARM_OWNER', { url: '/forbidden' })
    await expandAllGroups(page)
    await expect(sidebar(page).getByText('비용 관리', { exact: true })).toHaveCount(1)
    await sidebar(page).getByRole('link', { name: '비용 관리' }).click()
    await expect(page).toHaveURL(/\/cost$/)
    await pickCycle(page, C1)
    await expect(totals(page)).toContainText('495,000원')
    await expect(registerLink(page).first()).toBeVisible()
  })
  test('TC-FR-COST-01-05-E2E [ACCOUNT_MANAGER]: 화면 권한 — 조회만(재무 필드 범위), 비용 등록 버튼은 비노출', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page, C1)
    await expect(totals(page)).toContainText('495,000원')
    await expect(registerLink(page)).toHaveCount(0)
    await expect(page.getByRole('button', { name: '비용 등록' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
  test('TC-FR-COST-01-05-E2E [FIELD_WORKER]: 화면 권한 — 메뉴 비노출·직접 URL 차단, 비용 요청 0건(금액 비노출)', async ({ page, browser }) => {
    await expectBlocked(page, browser, 'FIELD_WORKER')
  })

  // ---- FR-COST-02 ----------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-COST-02-03-E2E [FARM_MANAGER]: 화면 권한 — 비용 등록(기타 비용 직접 귀속)은 COST_CREATE 보유 역할에게 보인다', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await expect(registerLink(page).first()).toBeVisible()
    await registerLink(page).first().click()
    await expect(tab(page, '기타 비용')).toBeEnabled()
    await expect(page.getByRole('form', { name: '기타 비용 등록' })).toBeVisible()
  })
  test('TC-FR-COST-02-03-E2E [CONSULTANT]: 화면 권한 — 메뉴 비노출·직접 URL 차단', async ({ page, browser }) => {
    await expectBlocked(page, browser, 'CONSULTANT')
  })

  // ---- FR-COST-03 ----------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-COST-03-07-E2E [FARM_MANAGER]: 화면 권한 — 공동배분 탭을 쓸 수 있다', async ({ page }) => {
    await enter(page, 'FARM_MANAGER', { url: URL_NEW })
    await expect(tab(page, '공동배분')).toBeEnabled()
    await tab(page, '공동배분').click()
    await expect(page.getByRole('form', { name: '공동배분 등록' })).toBeVisible()
  })
  test('TC-FR-COST-03-07-E2E [ACCOUNT_MANAGER]: 화면 권한 — 비용 등록 화면은 직접 URL 로도 열 수 없다(조회 전용), 쓰기 요청 0', async ({ page, browser }) => {
    await expectBlocked(page, browser, 'ACCOUNT_MANAGER', URL_NEW, false)
  })

  // ---- FR-COST-04 / FR-COST-07: subsidy = FARM_OWNER only -------------------------------------------------------------------------------------
  test('TC-FR-COST-04-06-E2E [FARM_OWNER]: 화면 권한 — 보조금 탭은 농장 대표에게 활성', async ({ page }) => {
    await enter(page, 'FARM_OWNER', { url: URL_NEW })
    await expect(tab(page, '보조금')).toBeEnabled()
    await tab(page, '보조금').click()
    await expect(page.getByRole('form', { name: '보조금 등록' })).toBeVisible()
  })
  test('TC-FR-COST-04-06-E2E [FARM_MANAGER]: 화면 권한 — 보조금 탭은 보이되 비활성 + 사유(농장 대표만), 보조금 요청 0', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: URL_NEW })
    await expect(tab(page, '보조금')).toBeVisible()
    await expect(tab(page, '보조금')).toBeDisabled()
    await expect(page.getByText('보조금은 농장 대표(FARM_OWNER)만 등록할 수 있습니다')).toBeVisible()
    await expect(page.getByRole('form', { name: '보조금 등록' })).toHaveCount(0)
    expect(fake.writes).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })
  test('TC-FR-COST-04-06-E2E [FIELD_WORKER]: 화면 권한 — 비용 등록 화면 직접 URL 차단, 요청 0', async ({ page, browser }) => {
    await expectBlocked(page, browser, 'FIELD_WORKER', URL_NEW)
  })

  // ---- FR-COST-05 ----------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-COST-05-05-E2E [ACCOUNT_MANAGER]: 화면 권한 — 금액은 재무 조회 역할에게만 보이고, 쓰기 동작은 없다', async ({ page }) => {
    const fake = await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page, C1)
    await expect(listRegion(page).getByRole('row', { name: /기타비용.*100,000원/ })).toBeVisible()
    await openRow(page, /기타비용.*수기.*100,000원/)
    await expect(detail(page).getByRole('button')).toHaveCount(0) // read only: no 수정/취소 for AM (hidden, not merely disabled)
    expect(fake.writes).toEqual([])
  })
  test('TC-FR-COST-05-05-E2E [FIELD_WORKER]: 화면 권한 — 금액 요청 0건·응답 노출 0, 화면 진입 차단', async ({ page, browser }) => {
    const q = await browser.newPage({ viewport: page.viewportSize() ?? undefined })
    const seen: string[] = []
    q.on('response', async (r) => {
      if (/\/api\/v1\/(cost-logs|materials\/cost|labor\/cost|equipment\/cost)/.test(r.url())) seen.push(await r.text())
    })
    const fake = await enter(q, 'FIELD_WORKER', { url: URL_COST })
    await expect(q).toHaveURL(/\/forbidden/)
    expect(costCalls(fake)).toEqual([])
    expect(seen).toEqual([])
    await q.close()
  })

  // ---- FR-COST-06 ----------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-COST-06-05-E2E [FARM_MANAGER]: 화면 권한 — 임차료(농지) 항목을 선택할 수 있다', async ({ page }) => {
    await enter(page, 'FARM_MANAGER', { url: `${URL_NEW}?crop_cycle_id=${C1}` })
    const items = await page.getByRole('form', { name: '기타 비용 등록' }).getByLabel('비용 항목').locator('option').allTextContents()
    expect(items.join('|')).toContain('임차료(농지)')
  })
  test('TC-FR-COST-06-05-E2E [SALES_MANAGER]: 화면 권한 — 메뉴 비노출·직접 URL 차단', async ({ page, browser }) => {
    await expectBlocked(page, browser, 'SALES_MANAGER')
  })

  // ---- FR-COST-07 ----------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-COST-07-05-E2E [FARM_OWNER]: 화면 권한 — 보조금 등록은 농장 대표에게 열려 있고 유형 3종이 모두 선택된다', async ({ page }) => {
    await enter(page, 'FARM_OWNER', { url: URL_NEW })
    await tab(page, '보조금').click()
    const types = await page.getByRole('form', { name: '보조금 등록' }).getByLabel('보조금 유형').locator('option').allTextContents()
    expect(types.filter((t) => /보전형|투자 지원/.test(t))).toHaveLength(3)
  })
  test('TC-FR-COST-07-05-E2E [SYS_ADMIN]: 화면 권한 — 비용 화면에 접근할 수 없다(플랫폼 운영자는 농가 금액을 보지 않는다)', async ({ page, browser }) => {
    await expectBlocked(page, browser, 'SYS_ADMIN')
  })

  // ---- FR-COST-08 ----------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-COST-08-10-E2E [FARM_MANAGER]: 화면 권한 — 수정·비용 취소 버튼이 보이고 수기 비용에 활성', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /기타비용.*수기.*100,000원/)
    await expect(panelButton(page, '수정')).toBeEnabled()
    await expect(panelButton(page, '비용 취소')).toBeEnabled()
  })
  test('TC-FR-COST-08-10-E2E [ACCOUNT_MANAGER]: 화면 권한 — 수정·비용 취소 버튼은 비노출(조회만)', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /기타비용.*수기.*100,000원/)
    await expect(page.getByRole('button', { name: /^(수정|비용 취소|재배분|배분 취소)$/ })).toHaveCount(0)
  })

  // ---- FR-COST-09 ----------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-COST-09-15-E2E [FARM_MANAGER]: 화면 권한 — 배분 행은 재배분·배분 취소만(개별 수정은 비활성 + 사유)', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /관수비.*배분/)
    await expect(panelButton(page, '재배분')).toBeEnabled()
    await expect(panelButton(page, '배분 취소')).toBeEnabled()
    await expect(panelButton(page, '수정')).toBeDisabled()
    await expect(detail(page)).toContainText('묶음 단위')
  })
  test('TC-FR-COST-09-15-E2E [ACCOUNT_MANAGER]: 화면 권한 — 재배분·배분 취소는 비노출', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page, C1)
    await openRow(page, /관수비.*배분/)
    await expect(page.getByRole('button', { name: /^(수정|비용 취소|재배분|배분 취소)$/ })).toHaveCount(0)
  })
  test('TC-FR-COST-09-15-E2E [CONSULTANT]: 화면 권한 — 메뉴 비노출·직접 URL 차단', async ({ page, browser }) => {
    await expectBlocked(page, browser, 'CONSULTANT')
  })

  // ---- FR-EQUIP-03 ---------------------------------------------------------------------------------------------------------------------------
  test('TC-FR-EQUIP-03-08-E2E [FARM_OWNER]: 화면 권한 — 장비 보유비용이 보이고 비용 추가(비용 등록)가 활성', async ({ page }) => {
    await enter(page, 'FARM_OWNER')
    await pickCycle(page, C1)
    await expect(region(page, '장비 보유비용')).toBeVisible()
    await expect(region(page, '장비비 현황').getByRole('link', { name: '비용 추가' })).toBeVisible()
  })
  test('TC-FR-EQUIP-03-08-E2E [ACCOUNT_MANAGER]: 화면 권한 — 장비 보유비용은 읽기 전용(비용 추가·수정 비노출)', async ({ page }) => {
    await enter(page, 'ACCOUNT_MANAGER')
    await pickCycle(page, C1)
    await expect(region(page, '장비 보유비용')).toBeVisible()
    await expect(page.getByRole('link', { name: '비용 추가' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
  test('TC-FR-EQUIP-03-08-E2E [FIELD_WORKER]: 화면 권한 — 장비 비용 화면 접근 차단·금액 비노출', async ({ page, browser }) => {
    await expectBlocked(page, browser, 'FIELD_WORKER')
  })
})
