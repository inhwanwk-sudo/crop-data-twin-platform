// @trace FR-RISK-04 FR-DATASRC-02 FR-AUTH-04
// WO-427: SCR-RISK-M-01 against the REAL backend (WO-411) in a throwaway dev schema. A HIGH market risk is recorded (API, as FARM_OWNER); the SALES_MANAGER opens the alert detail by its deep link
// (the id of the risk and of the notification), reads the cards and the source badge, finds no input, and the alert is marked read (the server's truth is read back); a FIELD_WORKER's direct URL is
// blocked without one market-risk or notification request. Supporting evidence, no TC-ID claimed. The driver (outside the repo) seeds users, one farm, a field and a rice cycle and passes them through
// E2E_USERS_JSON (no secret in any file): users SYSADMIN, OWNER, SALES, MANAGER, WORKER; ids {farm, cycle, crop_id}.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, payload } from '../../qa_w2_gate/support/realHelpers'

test.describe.configure({ mode: 'serial' })

let riskId = ''
let notificationId = ''

test('real: HIGH 시장위험 기록(API) → SALES_MANAGER가 푸시 딥링크로 모바일 알림 상세를 열고 읽음 처리된다', async ({ page, request }) => {
  const { ids } = payload()
  const src = await apiAs(request, 'SYSADMIN', 'POST', '/data-sources', { source_org: '실연동', source_name: '실연동 알림 시세', source_url: 'https://example.invalid/alert', license_type: '이용 허락 필요', usage_scope: '참고용', checked_at: '2026-12-01', restriction_note: '비영리 목적만 사용' })
  expect(src.status).toBe(201)
  const patched = await apiAs(request, 'SYSADMIN', 'PATCH', `/data-sources/${src.body.source_id}`, { review_status: 'RESTRICTED_USE', reason: '실연동 준비' })
  expect(patched.status).toBe(200)
  const made = await apiAs(request, 'OWNER', 'POST', '/market-risks', {
    crop_cycle_id: ids.cycle, observed_date: '2026-12-01', market_price: 1200, price_source: '실연동 알림 시세 메모', price_source_id: src.body.source_id,
    internal_cost_per_kg: 1500, target_price: 1800, risk_type: 'PRICE_DROP', risk_level: 'HIGH',
  })
  expect(made.status).toBe(201)
  riskId = made.body.risk_id as string
  const inbox = await apiAs(request, 'SALES', 'GET', '/me/notifications?limit=50')
  const mine = inbox.body.items.filter((x: { related_entity_id: string }) => x.related_entity_id === riskId)
  expect(mine).toHaveLength(1)
  notificationId = mine[0].notification_id as string
  expect(mine[0].is_read).toBe(false)

  await loginAs(page, 'SALES', `/m/market-risks/${riskId}?notification_id=${notificationId}`)
  await expect(page.getByRole('heading', { level: 1, name: '시장위험 알림' })).toBeVisible()
  await expect(page.getByRole('region', { name: '위험 요약', exact: true })).toContainText('높음')
  await expect(page.getByRole('region', { name: '가격', exact: true })).toContainText('1,200원')
  await expect(page.getByRole('region', { name: '가격', exact: true })).toContainText('+25%')
  await expect(page.getByRole('region', { name: '가격 출처', exact: true }).locator('.src-badge')).toHaveText('실연동 알림 시세 · 이용 허락 필요 · 제한 사용')
  await expect(page.getByText('PC에서 의사결정을 기록하세요')).toBeVisible()
  await expect(page.locator('main input, main select, main textarea')).toHaveCount(0)
  await expect.poll(async () => (await apiAs(request, 'SALES', 'GET', '/me/notifications?limit=50')).body.items.find((x: { notification_id: string }) => x.notification_id === notificationId).is_read).toBe(true)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: FIELD_WORKER 직접 URL은 차단되고 시장위험·알림 요청이 0건이다', async ({ page, request }) => {
  const urls: string[] = []
  page.on('request', (r) => urls.push(new URL(r.url()).pathname))
  await loginAs(page, 'WORKER', `/m/market-risks/${riskId}`)
  await expect(page).toHaveURL(/\/forbidden/)
  expect(urls.filter((u) => /market-risks|notifications|unit-cost/.test(u))).toEqual([])
  const api = await apiAs(request, 'WORKER', 'GET', `/market-risks/${riskId}`)
  expect(api.status).toBe(403)
})
