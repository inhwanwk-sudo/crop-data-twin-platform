// @trace FR-GROW-01 FR-GROW-03 FR-GROW-04 FR-AUTH-04
// WO-421: SCR-GROW-M-01 against the REAL backend (WO-401 growth) in a throwaway dev schema. FIELD_WORKER (assigned cycle): a stage-required item missing -> the server's 422 sits beside the
// field (REQUIRED_BY_STAGE), an out-of-range heading rate -> OUT_OF_RANGE, then the record is saved -> a photo (MOBILE, default description) -> server truth after each step; the PC entry goes
// to the mobile screen; no money key in any response. Supporting evidence, no TC-ID claimed (cases are proven in mock mode, growth_*.spec.ts). The driver (outside the repo) seeds users, one
// farm, an assigned IN_PROGRESS cycle and passes them through E2E_USERS_JSON. No secret in any file.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

declare const Buffer: { from(data: string, encoding: string): never }
const png = { name: 'leaf.png', mimeType: 'image/png', buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') }

test.describe.configure({ mode: 'serial' })
// moneyKeys() flags `rate_pct`; heading_rate_pct is the heading rate of a crop (not money), so it is the one safe key here
const money = (body: unknown) => moneyKeys(body).filter((k) => !k.endsWith('heading_rate_pct'))

test('real: 현장작업자 — 생육조사 입력(단계 필수 422·출수율 범위 422) → 저장 → 사진 → 서버 값 확인', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'WORKER', '/m/growth/new')
  await expect(page.getByRole('heading', { level: 1, name: '생육조사 입력' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await expect(page.getByLabel('생육단계', { exact: true }).locator('option', { hasText: '출수기' })).toBeAttached()
  await expect(page.getByRole('button', { name: '저장', exact: true })).toBeDisabled() // no measured value yet
  await page.getByLabel('생육단계', { exact: true }).selectOption({ label: '출수기' })
  await page.getByLabel('초장(cm)').fill('88')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByText("이 생육단계에서는 '출수일' 항목이 필수입니다")).toBeVisible()
  await expect(page.getByText("이 생육단계에서는 '출수율(%)' 항목이 필수입니다")).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /growth-observations'))).toEqual(['POST /growth-observations 422'])
  const today = await page.getByLabel('조사일').inputValue()
  await page.getByLabel('출수일').fill(today)
  await page.getByLabel('출수율(%)').fill('120')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByText('출수율은 0~100 범위여야 합니다')).toBeVisible()
  await page.getByLabel('출수율(%)').fill('70')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '생육조사를 저장했습니다' })).toBeVisible()
  const list = await apiAs(request, 'WORKER', 'GET', `/growth-observations?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(list.status).toBe(200)
  const mine = list.body.items.filter((i: { observed_date: string }) => i.observed_date === today) // the driver also seeded one record in a closed past month
  expect(mine).toHaveLength(1)
  expect(mine[0]).toMatchObject({ growth_stage_name: '출수기', plant_height_cm: 88, heading_rate_pct: 70, heading_date: today })
  expect(money(list.body)).toEqual([])
  const id = mine[0].observation_id as string

  await page.getByLabel('사진 추가(카메라)').setInputFiles(png)
  await expect(page.getByRole('status').filter({ hasText: '사진을 올렸습니다' })).toBeVisible()
  const detail = await apiAs(request, 'WORKER', 'GET', `/growth-observations/${id}`)
  expect(detail.body.photos).toHaveLength(1)
  expect(detail.body.photos[0].upload_channel).toBe('MOBILE')
  expect(detail.body.photos[0].description).toBe('생육조사 현장 사진')
  expect(money(detail.body)).toEqual([])
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 현장작업자 — PC 화면 진입은 모바일 입력 화면으로, 상담역 입력·무권한은 막힘', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'WORKER', '/growth')
  await expect(page).toHaveURL(/\/m\/growth\/new/)
  await expect(page.getByRole('heading', { level: 1, name: '생육조사 현황' })).toHaveCount(0)
  const consult = await apiAs(request, 'CONSULT', 'POST', '/growth-observations', { crop_cycle_id: ids.cycle, growth_stage_detail_id: '00000000-0000-4000-8000-000000000000', observed_date: '2026-05-01', plant_height_cm: 1 })
  expect(consult.status).toBe(403)
  const sales = await apiAs(request, 'SALES', 'GET', `/growth-observations?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(sales.status).toBe(403)
})
