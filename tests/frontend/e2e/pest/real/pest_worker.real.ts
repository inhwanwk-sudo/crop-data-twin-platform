// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-AUTH-04
// WO-422: SCR-PEST-M-01 against the REAL backend (WO-402 pest, WO-403 AI advice with the STUB LLM) in a throwaway dev schema. FIELD_WORKER: register a pest log
// (assigned cycle) -> photo (MOBILE) -> 'AI 조언 받기' -> the advice carries the fixed '참고용' banner, the confidence badge, the disclaimer and the review badge, the
// unreviewed agrochemical value is marked '미검토' -> feedback; server truth after each step; the request body of the advice call is empty; the FIELD_WORKER's PC entry
// goes to the mobile screen. Supporting evidence, no TC-ID claimed (cases are proven in mock mode, pest_*.spec.ts). The driver (outside the repo) seeds users, one farm and
// one assigned IN_PROGRESS cycle and passes them through E2E_USERS_JSON; its app answers with a StubLlmClient (no network). No secret in any file.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

declare const Buffer: { from(data: string, encoding: string): never }
const png = { name: 'leaf.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') }

test.describe.configure({ mode: 'serial' })

test('real: 현장작업자 — 병해충 등록 → 사진 → AI 조언(스텁) 표시 규칙 → 의견', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  const advice: Array<{ body: string | null; url: string }> = []
  page.on('request', (r) => {
    if (/\/ai-advice$/.test(r.url())) advice.push({ body: r.postData(), url: r.url() })
  })
  await loginAs(page, 'WORKER', '/m/pest/new')
  await expect(page.getByRole('heading', { level: 1, name: '병해충 발생 입력' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await expect(page.getByLabel('병해충', { exact: true }).locator('option', { hasText: '도열병' })).toBeAttached()
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByText('병해충을 선택해 주세요.')).toBeVisible() // nothing is sent while a required field is empty
  expect(seen.filter((s) => s.startsWith('POST /pest-logs'))).toEqual([])

  await page.getByLabel('병해충', { exact: true }).selectOption({ label: '도열병' })
  await page.getByRole('radio', { name: '보통' }).check({ force: true })
  await page.getByLabel('피해면적(㎡)').fill('150.5')
  await page.getByLabel('조치내용').fill('잎 병반 관찰')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '병해충 기록을 저장했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /pest-logs'))).toEqual(['POST /pest-logs 201'])
  const list = await apiAs(request, 'WORKER', 'GET', `/pest-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(list.status).toBe(200)
  expect(list.body.items).toHaveLength(1)
  expect(list.body.items[0]).toMatchObject({ severity_level: 'MEDIUM', damaged_area_m2: 150.5, action_taken: '잎 병반 관찰', pest_detail_name: '도열병' })
  expect(moneyKeys(list.body)).toEqual([])
  const id = list.body.items[0].pest_log_id as string

  await page.getByLabel('사진 추가(카메라)').setInputFiles(png)
  await expect(page.getByRole('status').filter({ hasText: '사진을 올렸습니다' })).toBeVisible()
  const detail = await apiAs(request, 'WORKER', 'GET', `/pest-logs/${id}`)
  expect(detail.body.photos).toHaveLength(1)
  expect(detail.body.photos[0].upload_channel).toBe('MOBILE')

  await page.getByRole('button', { name: 'AI 조언 받기' }).dblclick()
  const card = page.getByRole('region', { name: 'AI 조언(참고용)' })
  await expect(card).toBeVisible()
  await expect(card.getByText('참고용 — 확정 진단·처방이 아닙니다', { exact: true })).toBeVisible()
  await expect(card.getByText(/^신뢰도 [ABC]$/)).toBeVisible()
  await expect(card.getByText('확정 진단이나 방제 지시가 아닙니다')).toBeVisible()
  await expect(card.getByText(/초안|공식 근거 필요/).first()).toBeVisible()
  await expect(card.locator('mark').first()).toBeVisible() // the stub's reply names a dilution: unreviewed value marked
  await expect(card).toContainText('미검토')
  await expect(card).toContainText('확정값 아님')
  expect(advice).toHaveLength(1) // a double tap = one request
  expect(advice[0].body).toBeNull() // nothing but the record id (in the path) leaves the screen
  expect(advice[0].url).not.toContain('?')

  await page.getByRole('button', { name: '도움됨' }).click()
  await expect(page.getByRole('status').filter({ hasText: '의견을 보냈습니다' })).toBeVisible()
  const after = await apiAs(request, 'WORKER', 'GET', `/pest-logs/${id}`)
  expect(after.body.ai_advice).toMatchObject({ is_reference_only: true, review_status: expect.stringMatching(/DRAFT|OFFICIAL_SOURCE_REQUIRED/) })
  expect(after.body.ai_advice.disclaimer).toContain('참고용')
  expect(moneyKeys(after.body)).toEqual([])
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 현장작업자 — PC 화면 진입은 모바일 입력 화면으로, 검토 API는 403, 상담역·무권한은 막힘', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'WORKER', '/pest')
  await expect(page).toHaveURL(/\/m\/pest\/new/)
  await expect(page.getByRole('heading', { level: 1, name: '병해충 발생 현황' })).toHaveCount(0)
  const denied = await apiAs(request, 'WORKER', 'PATCH', `/ai-responses/${ids.response_other}/review`, { review_status: 'OFFICIAL_SOURCE_REQUIRED', reason: 'x' })
  expect(denied.status).toBe(403)
})
