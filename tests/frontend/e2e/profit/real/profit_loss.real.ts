// @trace FR-DISASTER-02 FR-STORE-03
// WO-434: SCR-PROFIT-01 loss_factors against the REAL backend (WO-407) in a throwaway dev schema (driver outside the repository, users/ids via E2E_USERS_JSON only).
// Scenes: LOSSY cycle (harvest, cost, storage lot with a 50 kg loss, a disaster row with an estimate) and PLAIN cycle (no lot, no disaster row => loss_factors == []).
// The object the server sends is read back with the API and the screen must show exactly it (Korean names, kg vs won), the net profit equals the server's, and a FIELD_WORKER gets 403.
// Supporting evidence for TC-FR-DISASTER-02-08 / TC-FR-STORE-03-08 (same-shaped mock cases carry the TC-ID), no TC-ID claimed here.
import { test, expect, type Page } from '@playwright/test'
import { apiAs, loginAs, payload } from '../../qa_w2_gate/support/realHelpers'

const fmt = (n: number) => n.toLocaleString('ko-KR', { maximumFractionDigits: 2 })
const region = (page: Page, name: string) => page.getByRole('region', { name })
const LOSS = '손실 요인(MVP-Extended 기능)'
const row = (page: Page, label: string) => region(page, LOSS).getByRole('listitem').filter({ hasText: label })

test.describe.configure({ mode: 'serial' })

test('real: 로트·재해가 있는 작형 — 서버의 loss_factors 객체를 한국어 이름·kg/원 단위로 정확히 표시하고 순이익은 서버 값과 같다', async ({ page, request }) => {
  const { ids } = payload()
  const api = await apiAs(request, 'OWNER', 'GET', `/crop-cycles/${ids.cycle_lossy}/profit-summary?basis=MANAGEMENT&farm_business_id=${ids.farm}`)
  expect(api.status).toBe(200)
  const lf = api.body.loss_factors
  expect(Array.isArray(lf)).toBe(false)
  expect(Object.keys(lf).sort()).toEqual(['disaster_estimated_loss_amount', 'disaster_is_estimate', 'storage_loss_amount', 'storage_loss_qty', 'unit_cost_per_kg'])

  await loginAs(page, 'OWNER', `/profit?crop_cycle_id=${ids.cycle_lossy}`)
  await page.getByLabel('손익 기준', { exact: true }).selectOption('MANAGEMENT')
  await expect(region(page, '손익 요약').getByRole('listitem').filter({ hasText: '순이익' })).toContainText(`${fmt(api.body.net_profit_amount)}원`)
  await expect(row(page, '저장 손실 수량')).toContainText(`${fmt(Number(lf.storage_loss_qty))} kg`)
  await expect(row(page, '저장 손실 수량')).not.toContainText('원')
  await expect(row(page, '저장 손실 금액')).toContainText(`${fmt(Number(lf.storage_loss_amount))}원`)
  await expect(row(page, 'kg당 생산원가')).toContainText(`${fmt(Number(lf.unit_cost_per_kg))} 원/kg`)
  await expect(row(page, '재해 손실 추정액')).toContainText(`${fmt(Number(lf.disaster_estimated_loss_amount))}원`)
  if (lf.disaster_is_estimate) await expect(row(page, '재해 손실 추정액')).toContainText('추정값')
  const text = await region(page, LOSS).innerText()
  expect(text).not.toMatch(/storage_loss|disaster_|unit_cost|is_estimate/)
  await expect(region(page, LOSS)).toContainText('순이익에서 다시 차감하지 않습니다')
})

test('real: 로트·재해가 없는 작형 — loss_factors == [] 이면 목록 없이 안내만', async ({ page, request }) => {
  const { ids } = payload()
  const api = await apiAs(request, 'OWNER', 'GET', `/crop-cycles/${ids.cycle_plain}/profit-summary?basis=MANAGEMENT&farm_business_id=${ids.farm}`)
  expect(api.status).toBe(200)
  expect(api.body.loss_factors).toEqual([])
  await loginAs(page, 'OWNER', `/profit?crop_cycle_id=${ids.cycle_plain}`)
  await expect(region(page, '손익 요약').getByRole('listitem').filter({ hasText: '순이익' })).toBeVisible()
  await expect(region(page, LOSS).getByRole('listitem')).toHaveCount(0)
  await expect(region(page, LOSS)).toContainText('순이익에서 다시 차감하지 않습니다')
})

test('real: 현장작업자는 손익 API 가 403 이고 화면에 들어올 수 없다', async ({ page, request }) => {
  const { ids } = payload()
  const api = await apiAs(request, 'WORKER', 'GET', `/crop-cycles/${ids.cycle_lossy}/profit-summary?farm_business_id=${ids.farm}`)
  expect(api.status).toBe(403)
  expect(JSON.stringify(api.body)).not.toMatch(/storage_loss_amount|disaster_estimated_loss_amount/)
  await loginAs(page, 'WORKER', '/profit')
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(region(page, LOSS)).toHaveCount(0)
})
