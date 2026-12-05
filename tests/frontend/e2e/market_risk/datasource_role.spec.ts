// @trace FR-DATASRC-01 FR-DATASRC-02 FR-AUTH-04
// ROLE cases of SCR-MASTER-04 and of the source badge (WO-427; ADR-0057/0061, DDL 18 seed + DDL 23 global codes): DATA_SOURCE_MANAGE (FARM_OWNER, SYS_ADMIN) alone sees 소스 추가 / 수정 / 사용 금지
// (no permission -> hidden, not greyed); DATA_SOURCE_VIEW (everybody but FIELD_WORKER) reads the registry and sees the source badges; FIELD_WORKER is turned away by URL without one request.
// One role per case (QA-D-063). MOCK MODE (support/fakeRisk.ts).
import { test, expect, type Page } from '@playwright/test'
import { login } from '../menu/support/helpers'
import { seriousA11yViolations } from '../../support/a11y'
import { ALL_ROLES, LIST, MONEY_KEYS, SOURCES, SOURCE_MANAGE_ROLES, SOURCE_VIEW_ROLES, VIEW_ROLES, badges, enter, list, listReady } from './support/helpers'

const table = (page: Page) => page.getByRole('region', { name: '데이터 소스 목록', exact: true })
const panel = (page: Page) => page.getByRole('region', { name: '데이터 소스 상세', exact: true })
const WRITE = /소스 추가|^수정$|사용 금지|변경 내용 확인/

for (const role of ALL_ROLES) {
  const view = SOURCE_VIEW_ROLES.includes(role)
  const manage = SOURCE_MANAGE_ROLES.includes(role)

  test(`TC-FR-DATASRC-01-08-E2E: 화면 권한 — SCR-MASTER-04 ${role}: ${!view ? '진입이 차단되고 요청도 하지 않는다' : manage ? '추가·수정·사용 금지 버튼이 보인다' : '조회만 하고 쓰기 버튼은 숨겨진다'}`, async ({ page }) => {
    const fake = await enter(page, SOURCES, role)
    if (!view) {
      await expect(page).toHaveURL(/\/forbidden/)
      await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
      expect(fake.calls.filter((c) => c.includes('data-sources'))).toEqual([])
      return
    }
    await expect(page.getByRole('heading', { level: 1, name: '외부데이터 소스 관리' })).toBeVisible()
    await expect(table(page).getByRole('row')).toHaveCount(5)
    const add = page.getByRole('button', { name: '소스 추가', exact: true })
    await table(page).getByRole('row', { name: /병해충 예찰 DB/ }).getByRole('button').click()
    // the Extended values are readable by every viewer
    await expect(panel(page)).toContainText('이용범위')
    await expect(panel(page)).toContainText('약관 확인 중')
    if (manage) {
      await expect(add).toBeEnabled()
      await expect(panel(page).getByRole('button', { name: '수정', exact: true })).toBeEnabled()
      await expect(panel(page).getByRole('button', { name: '사용 금지', exact: true })).toBeEnabled()
    } else {
      await expect(add).toHaveCount(0)
      await expect(page.getByText('조회 전용입니다').first()).toBeVisible()
      await expect(page.getByRole('button', { name: WRITE })).toHaveCount(0)
      expect(fake.writes).toEqual([])
    }
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test(`TC-FR-DATASRC-02-04-E2E: 화면 권한 — 출처 배지 ${role}: ${view ? '기준정보 화면에서 배지를 본다' : '출처 화면 진입 차단'}${VIEW_ROLES.includes(role) ? ', 시장위험 화면에서도 본다' : ', 시장위험 화면은 열 수 없다'}`, async ({ page }) => {
    const fake = await enter(page, SOURCES, role)
    if (view) {
      await expect(table(page).getByRole('row')).toHaveCount(5)
      await expect(badges(table(page))).toHaveCount(4)
    } else {
      await expect(page).toHaveURL(/\/forbidden/)
      expect(fake.calls.filter((c) => c.includes('data-sources'))).toEqual([])
    }
    // the same session opens the market-risk screen: only MARKET_RISK_VIEW roles get there, the badge is on every row; the others are turned away without a price request
    await login(page, LIST)
    if (VIEW_ROLES.includes(role)) {
      await listReady(page)
      await expect(badges(list(page))).toHaveCount(4)
    } else {
      await expect(page).toHaveURL(/\/forbidden/)
      expect(fake.calls.filter((c) => /market-risks|unit-cost/.test(c))).toEqual([])
      const wire = fake.responses.join('')
      for (const k of MONEY_KEYS) expect(wire).not.toContain(k)
    }
  })
}
