// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-AUTH-25
// WO-422: SCR-PEST-01 and SCR-PEST-02 against the REAL backend in a throwaway dev schema. FARM_MANAGER: the list shows the worker's record, the detail carries the AI
// summary with every NFR-PEST-01 mark; correct (reason required) and cancel ('병해충 기록 취소', reason required); SCR-PEST-02: the waiting advice of another user is
// reviewed (REVIEWED needs source_ref) -> confirmed display with the source and the history; the manager's OWN request has the review button disabled (and the server
// answers 403 to a direct call); CONSULTANT reads only. Supporting evidence, no TC-ID claimed. The driver seeds the rows (a record with an advice asked by the worker, a
// record with an advice asked by the manager) and passes the ids through E2E_USERS_JSON.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
test.describe.configure({ mode: 'serial' })

test('real: 관리자 PC — 목록·상세(AI 요약) → 정정(사유 필수) → 병해충 기록 취소(사유 필수)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'MANAGER', '/pest')
  await expect(page.getByRole('heading', { level: 1, name: '병해충 발생 현황' })).toBeVisible()
  const records = region(page, '병해충 발생 기록')
  await expect(records.getByRole('row').filter({ hasText: '도열병' })).toHaveCount(3)
  await expect(page.getByRole('button', { name: /등록|생성/ })).toHaveCount(0)
  await records.getByRole('row').filter({ hasText: ids.dateA }).getByRole('button').click()
  const detail = region(page, '병해충 상세')
  const card = detail.getByRole('region', { name: 'AI 조언(참고용)' })
  await expect(card.getByText('참고용 — 확정 진단·처방이 아닙니다', { exact: true })).toBeVisible()
  await expect(card.getByText(/^신뢰도 [ABC]$/)).toBeVisible()
  await expect(card.getByText('확정 진단이나 방제 지시가 아닙니다')).toBeVisible()

  // correct and cancel the record without an advice
  await records.getByRole('row').filter({ hasText: ids.dateC }).getByRole('button').click()
  await expect(detail.getByRole('heading', { level: 2, name: new RegExp(ids.dateC) })).toBeVisible()
  await detail.getByRole('button', { name: '정정' }).click()
  const f = page.getByRole('form', { name: '병해충 정정' })
  await f.getByRole('radio', { name: '높음' }).check({ force: true })
  await f.getByRole('button', { name: '정정 저장' }).click()
  await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual([])
  await f.getByLabel('정정 사유').fill('현장 재확인')
  await f.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual(['PATCH /pest-logs/:id 200'])
  const truth = await apiAs(request, 'MANAGER', 'GET', `/pest-logs/${ids.pest_c}`)
  expect(truth.body.severity_level).toBe('HIGH')
  expect(moneyKeys(truth.body)).toEqual([])

  await detail.getByRole('button', { name: '병해충 기록 취소' }).click()
  const c = page.getByRole('form', { name: '병해충 기록 취소' })
  await c.getByRole('button', { name: '취소 확정' }).click()
  await expect(c.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
  await c.getByLabel('취소 사유').fill('중복 등록')
  await c.getByRole('button', { name: '취소 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '병해충 기록을 취소했습니다' })).toBeVisible()
  await expect(records.getByRole('row').filter({ hasText: '취소됨' })).toHaveCount(1)
  const gone = await apiAs(request, 'MANAGER', 'GET', `/pest-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(gone.body.items.some((i: { pest_log_id: string }) => i.pest_log_id === ids.pest_c)).toBe(false)
  const again = await apiAs(request, 'MANAGER', 'POST', `/pest-logs/${ids.pest_c}/cancel`, { reason: '다시' })
  expect(again.status).toBe(409)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: SCR-PEST-02 — 다른 사용자의 조언 검토(출처 필수) → 검토 완료 표시·이력, 본인 요청은 비활성(서버 403)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'MANAGER', '/pest/ai-reviews')
  await expect(page.getByRole('heading', { level: 1, name: 'AI 조언 검토' })).toBeVisible()
  const waiting = region(page, 'AI 조언 검토 대기')
  await expect(waiting.getByRole('button')).toHaveCount(1) // only the worker's advice: his own request is not offered
  await waiting.getByRole('button').first().click()
  const d = region(page, 'AI 조언 상세')
  const card = d.getByRole('region', { name: 'AI 조언(참고용)' })
  await expect(card.getByText('참고용 — 확정 진단·처방이 아닙니다', { exact: true })).toBeVisible()
  await expect(card).toContainText('확정값 아님')
  const f = d.getByRole('form', { name: 'AI 조언 검토' })
  await f.getByLabel('검토상태').selectOption('REVIEWED')
  await f.getByRole('button', { name: '검토상태 변경' }).click()
  await expect(f.getByText('기관명을 입력해 주세요.')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual([])
  await f.getByLabel('사유').fill('센터 회신 확인')
  await f.getByLabel('기관명').fill('무안 농업기술센터')
  await f.getByLabel('자료명').fill('벼 병해충 방제 지침')
  await f.getByLabel('확인일').fill(ids.dateConfirm)
  await f.getByRole('button', { name: '검토상태 변경' }).click()
  await expect(page.getByRole('status').filter({ hasText: '검토상태를 변경했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual(['PATCH /ai-responses/:id/review 200'])
  await expect(card).toContainText(`검토 완료(출처: 무안 농업기술센터 · 벼 병해충 방제 지침 · ${ids.dateConfirm})`)
  await expect(card).not.toContainText('확정값 아님')
  await expect(card.getByText('참고용 — 확정 진단·처방이 아닙니다', { exact: true })).toBeVisible()
  const hist = await apiAs(request, 'MANAGER', 'GET', `/ai-responses/${ids.response_other}/review-history`)
  expect(hist.body.items).toHaveLength(1)
  expect(hist.body.items[0]).toMatchObject({ new_status: 'REVIEWED', reason: '센터 회신 확인' })
  await expect(d.getByRole('region', { name: '검토 이력' })).toContainText('센터 회신 확인')

  // the manager's own request: button disabled with the reason; a direct call is 403
  const own = await apiAs(request, 'MANAGER', 'PATCH', `/ai-responses/${ids.response_own}/review`, { review_status: 'OFFICIAL_SOURCE_REQUIRED', reason: 'x' })
  expect(own.status).toBe(403)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 본인 요청 조언은 화면에서 검토 비활성(사유), 상담역은 조회만', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'MANAGER', `/pest/ai-reviews?response_id=${ids.response_own}`)
  const f = page.getByRole('form', { name: 'AI 조언 검토' })
  await expect(f.getByRole('button', { name: '검토상태 변경' })).toBeDisabled()
  await expect(f.getByText('본인이 요청한 AI 조언은 검토할 수 없습니다')).toBeVisible()
  const ro = await apiAs(request, 'CONSULT', 'GET', `/ai-responses/${ids.response_own}`)
  expect(ro.status).toBe(200)
  const deny = await apiAs(request, 'CONSULT', 'PATCH', `/ai-responses/${ids.response_own}/review`, { review_status: 'OFFICIAL_SOURCE_REQUIRED', reason: 'x' })
  expect(deny.status).toBe(403)
})
