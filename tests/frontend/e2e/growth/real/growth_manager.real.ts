// @trace FR-GROW-01 FR-GROW-02 FR-GROW-03 FR-GROW-04 FR-AUTH-25
// WO-421: SCR-GROW-01 and SCR-GROW-02 against the REAL backend (WO-401) in a throwaway dev schema. FARM_MANAGER: the list (oldest first) -> correction with a stage change (the server's 422 beside
// the field, then saved) -> cancel with a reason (out of the list and the summary) -> the summary cards (NULL-safe harvest and quality) -> a CLOSED month: the correction and cancel buttons are
// disabled with the reason and the reopen link, and a direct PATCH is 409 CLOSED_PERIOD. CONSULTANT reads only. Supporting evidence, no TC-ID claimed. The driver (outside the repo) seeds users,
// a farm, a cycle, one observation in the closed month 2026-03 and passes them through E2E_USERS_JSON.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

test.describe.configure({ mode: 'serial' })
// moneyKeys() flags `rate_pct`; heading_rate_pct is the heading rate of a crop (not money), so it is the one safe key here
const money = (body: unknown) => moneyKeys(body).filter((k) => !k.endsWith('heading_rate_pct'))
const KEY = () => ({ 'Content-Type': 'application/json' })

test('real: 관리자 — 목록 → 단계 변경 정정(422 → 저장) → 취소 → 요약', async ({ page, request }) => {
  const { ids } = payload()
  const stages = await apiAs(request, 'MANAGER', 'GET', `/growth-stages?farm_business_id=${ids.farm}`)
  expect(stages.status).toBe(200)
  expect(stages.body.is_provisional).toBe(true)
  const stageId = (name: string) => stages.body.items.find((s: { name: string }) => s.name === name).growth_stage_detail_id as string
  const a = await apiAs(request, 'MANAGER', 'POST', '/growth-observations', { crop_cycle_id: ids.cycle, growth_stage_detail_id: stageId('분얼기'), observed_date: '2026-05-10', tiller_count: 20, plant_height_cm: 40 }, KEY())
  const b = await apiAs(request, 'MANAGER', 'POST', '/growth-observations', { crop_cycle_id: ids.cycle, growth_stage_detail_id: stageId('유수형성기'), observed_date: '2026-06-20', plant_height_cm: 75, leaf_color: '진녹색' }, KEY())
  expect([a.status, b.status]).toEqual([201, 201])

  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'MANAGER', '/growth')
  await expect(page.getByRole('heading', { level: 1, name: '생육조사 현황' })).toBeVisible()
  const records = page.getByRole('region', { name: '생육조사 기록', exact: true })
  await expect(records.getByRole('button', { name: '2026-06-20', exact: true })).toBeVisible()
  const dates = await records.getByRole('row').locator('td:first-child').allTextContents()
  expect(dates.map((d) => d.trim())).toEqual(['2026-03-10', '2026-05-10', '2026-06-20']) // oldest first
  await records.getByRole('button', { name: '2026-05-10', exact: true }).click()
  const detail = page.getByRole('region', { name: '생육조사 상세', exact: true })
  await detail.getByRole('button', { name: '정정' }).click()
  const form = page.getByRole('form', { name: '생육조사 정정' })
  await form.getByLabel('생육단계', { exact: true }).selectOption({ label: '출수기' })
  await form.getByLabel('정정 사유').fill('단계 재확인')
  await form.getByRole('button', { name: '정정 저장' }).click()
  await expect(form.getByText("이 생육단계에서는 '출수일' 항목이 필수입니다")).toBeVisible() // the server's REQUIRED_BY_STAGE, beside the field
  await form.getByLabel('출수일').fill('2026-05-09')
  await form.getByLabel('출수율(%)').fill('30')
  await form.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual(['PATCH /growth-observations/:id 422', 'PATCH /growth-observations/:id 200'])
  const after = await apiAs(request, 'MANAGER', 'GET', `/growth-observations/${a.body.observation_id}`)
  expect(after.body).toMatchObject({ growth_stage_name: '출수기', heading_rate_pct: 30, heading_date: '2026-05-09' })

  await detail.getByRole('button', { name: '생육조사 취소' }).click()
  const cancel = page.getByRole('form', { name: '생육조사 취소' })
  await cancel.getByLabel('취소 사유').fill('중복 입력')
  await cancel.getByRole('button', { name: '취소 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '생육조사를 취소했습니다' })).toBeVisible()
  const live = await apiAs(request, 'MANAGER', 'GET', `/growth-observations?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(live.body.items.map((i: { observed_date: string }) => i.observed_date)).toEqual(['2026-03-10', '2026-06-20'])
  expect(money(live.body)).toEqual([])

  await detail.getByRole('link', { name: '작형 요약 보기' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '작형별 생육 요약' })).toBeVisible()
  await expect(page.getByRole('region', { name: '생육 추이' }).getByRole('table', { name: '생육조사 시계열' }).getByRole('row')).toHaveCount(3) // header + 2 live
  await expect(page.getByRole('region', { name: '수확 합계' })).toContainText('수확 기록이 없습니다')
  await expect(page.getByRole('region', { name: '품질 요약' })).toContainText('품질검사 기록이 없습니다')
  await expect(page.getByText('참고자료이며 예측값이 아닙니다')).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 관리자 — 마감 월 기록은 정정·취소가 사유와 함께 비활성(재오픈 링크), 직접 호출은 409 CLOSED_PERIOD', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'MANAGER', '/growth')
  const records = page.getByRole('region', { name: '생육조사 기록', exact: true })
  await records.getByRole('button', { name: ids.closed_date, exact: true }).click()
  const detail = page.getByRole('region', { name: '생육조사 상세', exact: true })
  await expect(detail.getByText(/마감된 월의 기록이라/)).toBeVisible()
  await expect(detail.getByRole('button', { name: '정정' })).toBeDisabled()
  await expect(detail.getByRole('button', { name: '생육조사 취소' })).toBeDisabled()
  await expect(detail.getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', /\/close\/reopen/)
  const direct = await apiAs(request, 'MANAGER', 'PATCH', `/growth-observations/${ids.closed_obs}`, { tiller_count: 16, reason: '직접 호출' }, KEY())
  expect(direct.status).toBe(409)
  expect(direct.body.error_code).toBe('CLOSED_PERIOD')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 상담역 — 조회만(정정·취소 없음), 요약 카드는 권한대로', async ({ page }) => {
  const { ids } = payload()
  await loginAs(page, 'CONSULT', '/growth')
  const records = page.getByRole('region', { name: '생육조사 기록', exact: true })
  await records.getByRole('button', { name: ids.closed_date, exact: true }).click()
  const detail = page.getByRole('region', { name: '생육조사 상세', exact: true })
  await expect(detail.getByRole('heading', { level: 2 })).toBeVisible()
  for (const b of ['정정', '생육조사 취소']) await expect(detail.getByRole('button', { name: b })).toHaveCount(0)
  await detail.getByRole('link', { name: '작형 요약 보기' }).click()
  await expect(page.getByRole('region', { name: '생육 추이' })).toBeVisible()
  await expect(page.getByRole('region', { name: '수확 합계' })).toHaveCount(0) // CONSULTANT holds no HARVEST_VIEW
  await expect(page.getByRole('region', { name: '품질 요약' })).toBeVisible()
})
