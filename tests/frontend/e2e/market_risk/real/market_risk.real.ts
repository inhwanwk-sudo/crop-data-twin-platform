// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02 FR-AUTH-04
// WO-427: SCR-RISK-01 against the REAL backend (WO-411, DDL 29 build) in a throwaway dev schema. A FARM_OWNER records a market risk (the internal cost is pre-filled from the server's unit-cost, a
// PROHIBITED source cannot be picked, a HIGH level asks for the alert confirmation), leaves a sales decision, corrects (reason) and cancels (reason); the server's truth is read back after each
// step, the HIGH alert reaches SALES_MANAGER and FARM_OWNER but not the field worker; a FIELD_WORKER is turned away without one market-risk request and the API refuses the worker too.
// Supporting evidence, no TC-ID claimed (the cases are proven in mock mode). The driver (outside the repo) seeds users, one farm, a field, a rice cycle with 4,000 kg marketable and a total cost of
// 4,300,000 (unit cost 1,075 per kg) and passes them through E2E_USERS_JSON (no secret in any file): users SYSADMIN, OWNER, SALES, MANAGER, WORKER; ids {farm, cycle, crop_id}.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const list = (page: Page) => page.getByRole('region', { name: '시장위험 기록', exact: true })
const detail = (page: Page) => page.getByRole('region', { name: '시장위험 기록 상세', exact: true })
const form = (page: Page) => page.getByRole('form', { name: '시장위험 기록 입력' })
const lbl = (page: Page, l: string) => form(page).getByLabel(l, { exact: true })

test.describe.configure({ mode: 'serial' })

let okSource = ''
let banSource = ''
let riskId = ''

test('real: 출처 준비(SYS_ADMIN, API) → FARM_OWNER 시장위험 기록: 내부원가 미리 채움·사용 금지 출처 선택 불가·HIGH 알림 확인창', async ({ page, request }) => {
  const { ids } = payload()
  const mk = async (name: string, status: string) => {
    const c = await apiAs(request, 'SYSADMIN', 'POST', '/data-sources', { source_org: '실연동', source_name: name, source_url: 'https://example.invalid/' + encodeURIComponent(name), license_type: '공공누리 1유형', usage_scope: '참고용', checked_at: '2026-12-01', restriction_note: '출처 표시' })
    expect(c.status).toBe(201)
    if (status !== 'PENDING_REVIEW') {
      const p = await apiAs(request, 'SYSADMIN', 'PATCH', `/data-sources/${c.body.source_id}`, { review_status: status, reason: '실연동 준비' })
      expect(p.status).toBe(200)
    }
    return c.body.source_id as string
  }
  okSource = await mk('실연동 도매시세', 'APPROVED')
  banSource = await mk('실연동 금지 시세', 'PROHIBITED')

  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/market-risk')
  await expect(page.getByRole('heading', { level: 1, name: '시장위험' })).toBeVisible()
  await expect(page.getByText('등록된 시장위험 기록이 없습니다')).toBeVisible()
  await page.getByRole('button', { name: '시장위험 기록', exact: true }).click()
  await expect(form(page)).toBeVisible()
  await lbl(page, '작물').selectOption(ids.crop_id)
  await lbl(page, '작형').selectOption(ids.cycle)
  await expect(lbl(page, '내부원가(원/kg)')).toHaveValue('1075') // the server's unit cost: 4,300,000 / 4,000
  // a source on the PROHIBITED list is not selectable; the approved one is
  await expect(lbl(page, '가격 출처').locator(`option[value="${banSource}"]`)).toBeDisabled()
  await lbl(page, '가격 출처').selectOption(okSource)
  await expect(form(page).locator('.src-badge')).toHaveText('실연동 도매시세 · 공공누리 1유형 · 사용 가능')
  await lbl(page, '시장가격(원/kg)').fill('1200')
  await lbl(page, '가격 출처 메모').fill('실연동 12월 첫째 주 시세')
  await lbl(page, '위험유형').selectOption({ label: '가격 하락' })
  await lbl(page, '위험등급').selectOption({ label: '높음' })
  await form(page).getByRole('button', { name: '저장', exact: true }).click()
  const confirm = page.getByRole('dialog', { name: '높음 등급 저장 확인' })
  await expect(confirm).toContainText('알림이 발송됩니다')
  await confirm.getByRole('button', { name: '확인하고 저장', exact: true }).click()
  await expect(page.getByText('시장위험을 기록했습니다')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /market-risks'))).toEqual(['POST /market-risks 201'])
  await expect(detail(page)).toContainText('시장가 대비 원가 -10.42%')

  const truth = await apiAs(request, 'OWNER', 'GET', `/market-risks?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(truth.status).toBe(200)
  expect(truth.body.items).toHaveLength(1)
  const item = truth.body.items[0]
  expect(item).toMatchObject({ crop_cycle_id: ids.cycle, crop_id: ids.crop_id, market_price: 1200, internal_cost_per_kg: 1075, risk_level: 'HIGH', price_source_id: okSource })
  expect(item.source).toMatchObject({ source_name: '실연동 도매시세', review_status: 'APPROVED' })
  expect(item.reference_gap.cost_gap_pct).toBeCloseTo(-10.42, 2)
  riskId = item.risk_id as string

  // the HIGH alert: SALES_MANAGER and FARM_OWNER get one each, the field worker none (and cannot read it)
  for (const who of ['SALES', 'OWNER']) {
    const n = await apiAs(request, who, 'GET', '/me/notifications?limit=50')
    expect(n.body.items.filter((x: { related_entity_id: string }) => x.related_entity_id === riskId)).toHaveLength(1)
  }
  const wn = await apiAs(request, 'WORKER', 'GET', '/me/notifications?limit=50')
  expect(wn.body.items.filter((x: { related_entity_id: string }) => x.related_entity_id === riskId)).toHaveLength(0)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 판매 결정 남기기 → 정정(사유) → 취소(사유): 서버가 각 단계의 값을 그대로 돌려준다', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/market-risk?risk_id=${riskId}`)
  await expect(detail(page)).toBeVisible()
  await detail(page).getByRole('button', { name: '판매 결정 남기기', exact: true }).click()
  const decision = page.getByRole('form', { name: '판매 결정 기록' })
  await decision.getByLabel('의사결정', { exact: true }).selectOption({ label: '분할판매' })
  await decision.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
  const d1 = page.getByRole('dialog', { name: '판매 결정 기록 확인' })
  await d1.getByLabel('사유', { exact: true }).fill('일부만 우선 판매')
  await d1.getByRole('button', { name: '기록 저장', exact: true }).click()
  await expect(page.getByText('판매 결정을 기록했습니다')).toBeVisible()
  let truth = await apiAs(request, 'OWNER', 'GET', `/market-risks/${riskId}`)
  expect(truth.body.decision_action).toBe('PARTIAL_SALE')

  await detail(page).getByRole('button', { name: '정정', exact: true }).click()
  const fix = page.getByRole('form', { name: '시장위험 기록 정정' })
  await fix.getByLabel('시장가격(원/kg)', { exact: true }).fill('1100')
  await fix.getByLabel('위험등급', { exact: true }).selectOption({ label: '보통' })
  await fix.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
  const d2 = page.getByRole('dialog', { name: '정정 사유 확인' })
  await expect(d2).toContainText('1,200원')
  await expect(d2).toContainText('1,100원')
  await d2.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(d2).toContainText('사유를 입력해 주세요.')
  await d2.getByLabel('사유', { exact: true }).fill('시세 재확인')
  await d2.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByText('시장위험 기록을 정정했습니다')).toBeVisible()
  truth = await apiAs(request, 'OWNER', 'GET', `/market-risks/${riskId}`)
  expect(truth.body).toMatchObject({ market_price: 1100, risk_level: 'MEDIUM', decision_action: 'PARTIAL_SALE' })
  expect(truth.body.reference_gap.cost_gap_pct).toBeCloseTo(-2.27, 2) // (1075 - 1100) / 1100
  await expect(detail(page)).toContainText('시장가 대비 원가 -2.27%')

  await detail(page).getByRole('button', { name: '기록 취소', exact: true }).click()
  const d3 = page.getByRole('dialog', { name: '시장위험 기록 취소' })
  await d3.getByLabel('사유', { exact: true }).fill('실연동 정리')
  await d3.getByRole('button', { name: '기록 취소', exact: true }).click()
  await expect(page.getByText('시장위험 기록을 취소했습니다')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH') || s.includes('/cancel'))).toEqual(['PATCH /market-risks/:id 200', 'PATCH /market-risks/:id 200', 'POST /market-risks/:id/cancel 200'])
  const live = await apiAs(request, 'OWNER', 'GET', '/market-risks')
  expect(live.body.items.filter((x: { risk_id: string }) => x.risk_id === riskId)).toEqual([])
  const gone = await apiAs(request, 'OWNER', 'GET', `/market-risks/${riskId}`)
  expect(gone.body.cancelled_at).not.toBeNull()
  expect(gone.body.cancel_reason).toBe('실연동 정리')
})

test('real: FIELD_WORKER는 시장위험 화면에 들어갈 수 없고 요청 0건, API도 403(가격·원가가 응답에 없다)', async ({ page, request }) => {
  const { ids } = payload()
  const urls: string[] = []
  const answers: string[] = []
  page.on('request', (r) => urls.push(new URL(r.url()).pathname))
  page.on('response', async (r) => {
    if (/market-risks|unit-cost/.test(r.url())) answers.push(await r.text().catch(() => ''))
  })
  await loginAs(page, 'WORKER', '/market-risk')
  await expect(page).toHaveURL(/\/forbidden/)
  expect(urls.filter((u) => /market-risks|unit-cost/.test(u))).toEqual([])
  expect(answers).toEqual([])
  const api = await apiAs(request, 'WORKER', 'GET', '/market-risks')
  expect(api.status).toBe(403)
  expect(moneyKeys(api.body)).toEqual([])
  const cost = await apiAs(request, 'WORKER', 'GET', `/crop-cycles/${encodeURIComponent(ids.cycle)}/unit-cost`)
  expect(cost.status).toBe(403)
  const post = await apiAs(request, 'WORKER', 'POST', '/market-risks', { crop_id: ids.crop_id, observed_date: '2026-12-01', market_price: 1000, price_source: 'x', price_source_id: okSource })
  expect(post.status).toBe(403)
})
