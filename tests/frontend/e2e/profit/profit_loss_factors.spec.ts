// @trace FR-DISASTER-02 FR-STORE-03 FR-PROFIT-01 FR-AUTH-04
// SCR-PROFIT-01 손실 요인 (WO-434, QA-D-088). MOCK MODE with the server's REAL loss_factors shape (the 5-key object of WO-407, Decimal amounts as strings; [] without
// Extended rows). Proves TC-FR-DISASTER-02-08(E2E) and TC-FR-STORE-03-08(E2E) ("실백엔드 또는 서버와 같은 형태의 응답"); the real-backend run is real/profit_loss.real.ts.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, sidebar } from '../menu/support/helpers'
import { FULL, installFakeProfit, LOSS_OBJECT, moneyKeysOf, type RoleCode } from './support/fakeProfit'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const LOSS = '손실 요인(MVP-Extended 기능)'
const row = (page: Page, label: string) => region(page, LOSS).getByRole('listitem').filter({ hasText: label })

async function open(page: Page, role: RoleCode, loss: unknown) {
  const fake = await installFakeProfit(page, { role })
  fake.lossFactors = loss
  await login(page, '/profit')
  await expect(page.getByRole('heading', { level: 1, name: '작형별 손익 상세' })).toBeVisible()
  await page.getByLabel('작형', { exact: true }).selectOption(FULL)
  await expect(region(page, '손익 요약').getByRole('listitem').filter({ hasText: '순이익' })).toBeVisible()
  return fake
}
const net = (page: Page) => region(page, '손익 요약').getByRole('listitem').filter({ hasText: '순이익' })

test.describe('SCR-PROFIT-01 loss_factors (서버 객체 형태)', () => {
  test('TC-FR-DISASTER-02-08-E2E: 재해 손실 추정액을 한국어 이름·원 단위로 표시하고 추정값임을 밝히며 순이익은 그대로', async ({ page }) => {
    const fake = await open(page, 'FARM_OWNER', [])
    const before = await net(page).innerText()
    // no Extended rows: the list is hidden, only the guidance shows
    await expect(region(page, LOSS).getByRole('listitem')).toHaveCount(0)
    await expect(region(page, LOSS)).toContainText('순이익에서 다시 차감하지 않습니다')
    fake.lossFactors = LOSS_OBJECT
    await page.getByRole('button', { name: '손익 재계산' }).click()
    const disaster = row(page, '재해 손실 추정액')
    await expect(disaster).toContainText('250,000원')
    await expect(disaster).toContainText('추정값')
    // no English key name, no boolean value text
    const text = await region(page, LOSS).innerText()
    expect(text).not.toMatch(/storage_loss|disaster_|unit_cost|is_estimate|true|false/i)
    // the net profit card is the same with and without loss_factors; the note stays
    expect(await net(page).innerText()).toBe(before)
    await expect(region(page, LOSS)).toContainText('순이익에서 다시 차감하지 않습니다')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DISASTER-02-08-E2E: 재해 추정이 아직 없으면(0) 0원, 추정 표시는 서버가 추정이라 할 때만', async ({ page }) => {
    await open(page, 'FARM_OWNER', { ...LOSS_OBJECT, disaster_estimated_loss_amount: '0', disaster_is_estimate: false })
    await expect(row(page, '재해 손실 추정액')).toContainText('0원')
    await expect(row(page, '재해 손실 추정액')).not.toContainText('추정값')
  })

  test('TC-FR-STORE-03-08-E2E: 저장 손실 수량은 kg(원 없음), 손실 금액·kg당 생산원가는 원 단위, 영문 키 없음, 순이익 불변', async ({ page }) => {
    const fake = await open(page, 'FARM_OWNER', [])
    const before = await net(page).innerText()
    fake.lossFactors = LOSS_OBJECT
    await page.getByRole('button', { name: '손익 재계산' }).click()
    const qty = row(page, '저장 손실 수량')
    await expect(qty).toContainText('50 kg')
    await expect(qty).not.toContainText('원')
    await expect(row(page, '저장 손실 금액')).toContainText('62,197.5원')
    await expect(row(page, 'kg당 생산원가')).toContainText('1,243.95 원/kg')
    expect(await region(page, LOSS).innerText()).not.toMatch(/storage_loss|unit_cost_per_kg|disaster_/)
    expect(await net(page).innerText()).toBe(before)
  })

  test('TC-FR-STORE-03-08-E2E: 판매 가능 수량이 없어 금액·단가가 null 이면 숫자를 지어내지 않고 산출 불가로 표시', async ({ page }) => {
    await open(page, 'FARM_OWNER', { ...LOSS_OBJECT, storage_loss_amount: null, unit_cost_per_kg: null })
    await expect(row(page, '저장 손실 수량')).toContainText('50 kg')
    await expect(row(page, '저장 손실 금액')).toContainText('산출 불가')
    await expect(row(page, 'kg당 생산원가')).toContainText('산출 불가')
  })

  test('TC-FR-STORE-03-08-E2E: 숫자형 금액(JSON number)도 같은 표시 / 기존 목록 형태도 계속 표시', async ({ page }) => {
    const fake = await open(page, 'FARM_MANAGER', { storage_loss_qty: 12.5, storage_loss_amount: 15000, unit_cost_per_kg: 1200, disaster_estimated_loss_amount: 0, disaster_is_estimate: true })
    await expect(row(page, '저장 손실 수량')).toContainText('12.5 kg')
    await expect(row(page, '저장 손실 금액')).toContainText('15,000원')
    fake.lossFactors = [{ type: 'DISASTER', label: '재해 손실', amount: 120_000 }]
    await page.getByRole('button', { name: '손익 재계산' }).click()
    await expect(row(page, '재해 손실')).toContainText('120,000원')
  })

  for (const role of ['FIELD_WORKER', 'CONSULTANT'] as RoleCode[]) {
    test(`TC-FR-STORE-03-08-E2E: ${role} 은(는) 손익 화면에 들어올 수 없어 손실 금액을 보지도 받지도 못한다(PROFIT_VIEW 없음)`, async ({ page }) => {
      const fake = await installFakeProfit(page, { role })
      fake.lossFactors = LOSS_OBJECT
      await login(page, '/profit')
      await expect(page).toHaveURL(/\/forbidden/)
      await expect(region(page, LOSS)).toHaveCount(0)
      await expandAllGroups(page)
      await expect(sidebar(page).getByRole('link', { name: '손익 분석' })).toHaveCount(0)
      expect(fake.urls.filter((u) => /profit-summary|dashboard\/metrics/.test(u))).toEqual([])
      expect(fake.bodies.join(' ')).not.toMatch(/storage_loss_amount|disaster_estimated_loss_amount/)
      expect(moneyKeysOf(fake.bodies)).toEqual([])
    })
  }
})
