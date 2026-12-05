// @trace FR-QUAL-01 FR-QUAL-02 FR-QUAL-03 FR-QUAL-04 FR-QUAL-06
// WO-424: SCR-QUAL-01 / SCR-QUAL-02 against the REAL backend (WO-405, WO-406) in a throwaway dev schema. A manager registers a test, the KPI shows the harvest-based rates, the same person
// asks for a grade change and cannot approve it (UI disabled + the server's 403), a second person approves it with a double click (one request), the grade changes and the history shows it;
// a reject keeps the grade. Supporting evidence, no TC-ID claimed (the cases are proven in mock mode: quality_screen / quality_change_screen / quality_role specs). The driver (outside the
// repo) seeds users OWNER, MANAGER, WORKER, CONSULT, one farm, one IN_PROGRESS cycle with one harvest (raw 5000 / marketable 3800 / non-marketable 200), the buyer grade codes, and passes them
// through E2E_USERS_JSON (no secret in any file): ids {farm, cycle, harvest, harvest_date, today}.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
test.describe.configure({ mode: 'serial' })

let testId = ''
let historyId = ''

test('real: 관리자가 품질검사를 등록하면 서버에 1건, KPI는 수확 기록 기준(76.0%·4.0%)이고 표본 값은 따로 보인다', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'MANAGER', '/quality')
  await expect(page.getByRole('heading', { level: 1, name: '품질 관리' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await expect(region(page, '품질검사 목록')).toBeVisible()
  await expect(region(page, '상품화율·불량률 KPI').getByText('76.0%', { exact: true })).toBeVisible()
  await expect(region(page, '상품화율·불량률 KPI').getByText('4.0%', { exact: true })).toBeVisible()
  await expect(region(page, '참고(표본 기준)').getByText('검사 표본 값이 없습니다.')).toBeVisible()
  const form = region(page, '품질검사 등록')
  await form.getByLabel('수확 기록', { exact: true }).selectOption(ids.harvest)
  await form.getByLabel('검사일', { exact: true }).fill(ids.test_date)
  await form.getByLabel('수분율(%)', { exact: true }).fill('14.2')
  await form.getByLabel('불량률(%) (검사 표본 기준)', { exact: true }).fill('2.5')
  await form.getByLabel('공식 등급', { exact: true }).selectOption({ label: '상 (기준 미확정)' })
  expect(await seriousA11yViolations(page)).toEqual([])
  await form.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '품질검사를 등록했습니다.' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /quality-tests'))).toEqual(['POST /quality-tests 201'])
  await expect(region(page, '참고(표본 기준)').getByText('검사 1건')).toBeVisible()
  await expect(region(page, '상품화율·불량률 KPI').getByText('76.0%', { exact: true })).toBeVisible() // the KPI did not move

  const truth = await apiAs(request, 'MANAGER', 'GET', `/quality-tests?crop_cycle_id=${encodeURIComponent(ids.cycle)}&farm_business_id=${ids.farm}`)
  expect(truth.status).toBe(200)
  expect(truth.body.items).toHaveLength(1)
  expect(truth.body.items[0]).toMatchObject({ test_date: ids.test_date, moisture_percent: 14.2, defect_rate: 2.5, official_grade: { detail_code: 'GRADE1', is_confirmed: false } })
  testId = truth.body.items[0].quality_test_id as string
})

test('real: 같은 관리자가 등급 변경을 요청하면 대기로 올라가고, 본인 승인은 화면에서 비활성이며 서버도 403이다', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'MANAGER', `/quality/grade-changes?test=${testId}`)
  await expect(page.getByRole('heading', { level: 1, name: '품질등급 변경 승인' })).toBeVisible()
  const form = region(page, '등급 변경 요청')
  await expect(form).toContainText('현재 공식 등급: 상')
  await form.getByLabel('새 등급', { exact: true }).selectOption({ label: '특 (기준 미확정)' })
  await form.getByLabel('사유', { exact: true }).fill('재검사 결과 상향')
  await form.getByRole('button', { name: '변경 요청', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '등급 변경을 요청했습니다.' })).toBeVisible()
  expect(seen.filter((s) => s.includes('/grade-changes'))).toEqual(['POST /quality-tests/:id/grade-changes 201'])
  await expect(form.getByRole('button', { name: '변경 요청', exact: true })).toBeDisabled()
  await expect(form.getByText('같은 검사·같은 등급 구분에 대기 중인 요청이 있어 새로 요청할 수 없습니다.')).toBeVisible()
  const row = region(page, '승인 대기 목록').getByRole('row').filter({ hasText: ids.test_date })
  await row.getByRole('button', { name: ids.test_date, exact: true }).click()
  const detail = region(page, '등급 변경 상세')
  await expect(detail.getByRole('button', { name: '승인', exact: true })).toBeDisabled()
  await expect(detail.getByText('본인이 요청한 건은 승인할 수 없습니다.')).toBeVisible()

  const pending = await apiAs(request, 'MANAGER', 'GET', `/quality-grade-changes?status=PENDING&farm_business_id=${ids.farm}`)
  expect(pending.body.items).toHaveLength(1)
  historyId = pending.body.items[0].history_id as string
  const self = await apiAs(request, 'MANAGER', 'POST', `/quality-grade-changes/${historyId}/approve?farm_business_id=${ids.farm}`, {}, { 'Idempotency-Key': globalThis.crypto.randomUUID() })
  expect(self.status).toBe(403) // the server judges too (ADR-0056)
  const still = await apiAs(request, 'MANAGER', 'GET', `/quality-tests/${testId}?farm_business_id=${ids.farm}`)
  expect(still.body.official_grade.detail_code).toBe('GRADE1')
})

test('real: 다른 승인권자(대표)가 더블클릭으로 승인하면 요청 1건, 등급이 바뀌고 이력에 승인으로 남으며 기존 판매 단가 불변 안내가 보인다', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/quality/grade-changes')
  await expect(region(page, '승인 대기 목록')).toBeVisible()
  const row = region(page, '승인 대기 목록').getByRole('row').filter({ hasText: ids.test_date })
  await expect(row).toContainText('다른 사용자')
  await row.getByRole('button', { name: ids.test_date, exact: true }).click()
  const detail = region(page, '등급 변경 상세')
  await expect(detail).toContainText('재검사 결과 상향')
  await detail.getByRole('button', { name: '승인', exact: true }).dblclick()
  await expect(page.getByRole('status').filter({ hasText: '기존 판매 단가는 바뀌지 않습니다' })).toBeVisible()
  expect(seen.filter((s) => s.includes('/approve'))).toEqual(['POST /quality-grade-changes/:id/approve 200'])
  await expect(region(page, '승인 대기 목록').getByRole('row').filter({ hasText: ids.test_date })).toHaveCount(0)

  const after = await apiAs(request, 'OWNER', 'GET', `/quality-tests/${testId}?farm_business_id=${ids.farm}`)
  expect(after.body.official_grade.detail_code).toBe('PREMIUM')
  const hist = await apiAs(request, 'OWNER', 'GET', `/quality-tests/${testId}/history?farm_business_id=${ids.farm}`)
  expect(hist.body.items).toHaveLength(1)
  expect(hist.body.items[0]).toMatchObject({ approval_status: 'APPROVED', previous_grade_code: 'GRADE1', new_grade_code: 'PREMIUM' })
  await page.getByRole('link', { name: '품질검사 보기', exact: true }).click()
  await expect(region(page, '품질검사 목록').getByRole('row').filter({ hasText: ids.test_date }).getByRole('cell').nth(1)).toContainText('특')
})

test('real: 거래처 등급 변경 요청을 다른 사용자가 반려하면(사유 필수) 등급은 그대로이고 이력에 반려로 남는다', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'MANAGER', `/quality/grade-changes?test=${testId}`)
  const form = region(page, '등급 변경 요청')
  await form.getByRole('radio', { name: '거래처 등급', exact: true }).check()
  await form.getByLabel('새 등급', { exact: true }).selectOption({ label: 'A사 특등' })
  await form.getByLabel('사유', { exact: true }).fill('거래처 등급 부여')
  await form.getByRole('button', { name: '변경 요청', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '등급 변경을 요청했습니다.' })).toBeVisible()

  await loginAs(page, 'OWNER', '/quality/grade-changes')
  const row = region(page, '승인 대기 목록').getByRole('row').filter({ hasText: '거래처 등급' })
  await row.getByRole('button', { name: ids.test_date, exact: true }).click()
  await page.getByRole('region', { name: '등급 변경 상세', exact: true }).getByRole('button', { name: '반려', exact: true }).click()
  const rf = region(page, '등급 변경 반려')
  await rf.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(rf.getByText('반려 사유를 입력해 주세요.')).toBeVisible()
  await rf.getByLabel('반려 사유', { exact: true }).fill('거래처 확인 전')
  await rf.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '반려했습니다. 등급은 그대로입니다.' })).toBeVisible()
  expect(seen.filter((s) => s.includes('/reject'))).toEqual(['POST /quality-grade-changes/:id/reject 200'])
  const truth = await apiAs(request, 'OWNER', 'GET', `/quality-tests/${testId}?farm_business_id=${ids.farm}`)
  expect(truth.body.buyer_grade).toBeNull()
  const hist = await apiAs(request, 'OWNER', 'GET', `/quality-tests/${testId}/history?farm_business_id=${ids.farm}`)
  expect(hist.body.items.map((h: { approval_status: string }) => h.approval_status)).toEqual(['APPROVED', 'REJECTED'])
})
