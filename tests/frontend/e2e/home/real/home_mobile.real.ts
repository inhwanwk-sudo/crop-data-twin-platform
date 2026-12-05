// @trace FR-PLAN-03 FR-PLAN-04 FR-AUTH-04
// WO-232 (qa): SCR-HOME-M-01 (mobile 390x844) against the REAL backend: a FIELD_WORKER sees today's own plans, the overdue plan with the 지연 badge, the KPI
// summary and no money. Supporting evidence, no TC-ID claimed (cases are proven in mock mode, home_mobile.spec.ts).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { loginAs, payload } from '../../qa_w2_gate/support/realHelpers'

test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })
const region = (page: Page, name: string) => page.getByRole('region', { name })

test('real: 모바일 홈 - 오늘 할 일·지연 계획·KPI, 작업 완료 기록 링크는 계획 선택 입력, 금액 없음 (FIELD_WORKER)', async ({ page }) => {
  const { ids } = payload()
  const urls: string[] = []
  page.on('request', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/v1/')) urls.push(u.pathname + u.search)
  })
  await loginAs(page, 'WORKER', '/m/home')
  await expect(page.getByRole('heading', { level: 1, name: '오늘 할 일' })).toBeVisible()
  const open = region(page, '오늘 예정된 작업').getByRole('article', { name: /파종/ })
  await expect(open).toBeVisible()
  await expect(open.getByRole('link', { name: '작업 완료 기록' })).toHaveAttribute('href', `/m/work/new?plan_id=${ids.plan_today}`)
  const late = region(page, '지연된 작업').getByRole('article', { name: /논갈이/ })
  await expect(late).toContainText('지연')
  await expect(late).toContainText('7일')
  await expect(late.getByRole('link', { name: '작업 완료 기록' })).toHaveAttribute('href', `/m/work/new?plan_id=${ids.plan_overdue}`)
  await expect(region(page, '내 계획 이행 현황').locator('[data-kpi="completion"]')).toBeVisible()
  expect(urls.filter((u) => /sales|settlement|profit|payment/.test(u))).toEqual([])
  expect(await page.locator('body').innerText()).not.toMatch(/판매\s*단가|입금액|순이익|수익률|예상비용/)
  expect(await seriousA11yViolations(page)).toEqual([])
  // tapping the primary action lands on the work-log entry with the plan preselected
  await open.getByRole('link', { name: '작업 완료 기록' }).click()
  await expect(page).toHaveURL(new RegExp(`/m/work/new\\?plan_id=${ids.plan_today}`))
  await expect(page.getByRole('heading', { level: 1, name: '작업일지 입력' })).toBeVisible()
})
