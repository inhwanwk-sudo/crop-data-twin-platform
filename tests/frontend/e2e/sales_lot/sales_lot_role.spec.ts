// @trace FR-SALE-03 FR-SALE-08 FR-AUTH-04
// ROLE cases of the lot-allocation sales screens, MOCK MODE (support/fakeSalesLot.ts): TC-FR-SALE-03-09-E2E (SCR-SALE-01/02 lot area and allocation list) and
// TC-FR-SALE-08-05-E2E (FIFO suggestion). One role per test (QA-D-063). Sales holds three permission groups: register/correct/cancel (SALES_CREATE: FARM_OWNER,
// FARM_MANAGER, SALES_MANAGER), view only (SALES_VIEW: ACCOUNT_MANAGER) and none (FIELD_WORKER, CONSULTANT, SYS_ADMIN: no menu, direct URL ends on the forbidden
// page, nothing is requested, no unit price or amount is ever fetched). A prep account (FARM_STARTUP_PREP) cannot do money actions: disabled with the reason.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { LOT_A, LOTC, SL1 } from './support/fakeSalesLot'
import { detail, enterLot, fillSale, lotRegion, NEW, openRegister, setRow, submitButton, type FakeLot } from './support/helpers'

type Role = 'FARM_OWNER' | 'FARM_MANAGER' | 'SALES_MANAGER' | 'ACCOUNT_MANAGER' | 'FIELD_WORKER' | 'CONSULTANT' | 'SYS_ADMIN'
const ALL: Role[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'FIELD_WORKER', 'CONSULTANT', 'SYS_ADMIN']
const WRITERS: Role[] = ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER']
const NO_SALES: Role[] = ['FIELD_WORKER', 'CONSULTANT', 'SYS_ADMIN']

/** Bodies of every sales/lot response the page received (to prove no price or amount reached a role that may not see it). */
function watch(page: Page) {
  const bodies: string[] = []
  page.on('response', async (r) => {
    if (/\/api\/v1\/(sales-logs|storage-lots)/.test(r.url())) bodies.push(await r.text().catch(() => ''))
  })
  return bodies
}
const lotRequests = (fake: FakeLot) => fake.calls.filter((c) => /storage-lots|allocation/.test(c))

async function expectBlocked(page: Page, fake: FakeLot, bodies: string[]) {
  await expect(page).toHaveURL(/\/forbidden/)
  expect(fake.calls).toEqual([]) // no lot, suggestion, allocation or sale request at all
  expect(fake.w3.calls.filter((c) => /sales-(logs|orders)/.test(c))).toEqual([])
  await expect(page.getByText('판매금액')).toHaveCount(0)
  await expect(page.getByText('단가')).toHaveCount(0)
  expect(bodies.filter((t) => /sales_amount|unit_price_amount|net_amount/.test(t))).toEqual([])
}

test.describe('ROLE SALE-03-09: 로트 배분 입력·배분 내역(SCR-SALE-01/02) 접근', () => {
  for (const role of ALL) {
    const writer = WRITERS.includes(role)
    test(`TC-FR-SALE-03-09-E2E: ${role} — ${writer ? '로트 배분 입력·정정·취소 가능' : role === 'ACCOUNT_MANAGER' ? '배분 내역 조회만(등록·수정·취소 없음)' : '직접 URL 차단(요청·금액 0)'}`, async ({ page }) => {
      const bodies = watch(page)
      if (NO_SALES.includes(role)) {
        const fake = await enterLot(page, role, { url: NEW })
        await expectBlocked(page, fake, bodies)
        return
      }
      if (writer) {
        const fake = await openRegister(page, role)
        const area = lotRegion(page)
        await expect(area.getByRole('button', { name: '배분 행 추가' })).toBeEnabled()
        await fillSale(page, { buyer: '신안수협', channel: 'DIRECT', qty: '100', price: '3,000' })
        await setRow(area, 1, LOT_A, '100')
        await expect(submitButton(page)).toBeEnabled()
        // SALES_MANAGER holds no STORAGE_VIEW: the lot list is refused (403) and the lots come from the FIFO suggestion read (SALES_VIEW)
        const lotList = fake.calls.filter((c) => c === 'GET /storage-lots')
        expect(lotList).toHaveLength(1)
        if (role === 'SALES_MANAGER') expect(fake.calls).toContain('GET /sales-logs/allocation-suggestion')
        else expect(fake.calls).not.toContain('GET /sales-logs/allocation-suggestion')
        return
      }
      // ACCOUNT_MANAGER: no register screen; the list shows the allocation list but no write button
      const fake = await enterLot(page, role, { url: `/sales?crop_cycle_id=${LOTC}&sales_log_id=${SL1}` })
      await expect(detail(page).getByRole('heading', { level: 2, name: '신안수협' })).toBeVisible()
      await expect(detail(page).getByRole('button', { name: '배분 내역', exact: true })).toBeEnabled()
      await detail(page).getByRole('button', { name: '배분 내역', exact: true }).click()
      await expect(detail(page).getByRole('region', { name: '배분 내역 목록' })).toContainText('LOT-20270401-001')
      await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toHaveCount(0)
      await expect(detail(page).getByRole('button', { name: '판매 취소', exact: true })).toHaveCount(0)
      expect(lotRequests(fake).filter((c) => c.includes('storage-lots') || c.includes('suggestion'))).toEqual([]) // no lot list, no suggestion
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }

  test('TC-FR-SALE-03-09-E2E: FARM_MANAGER — 준비 계정은 배분 입력이 비활성+사유, 등록 요청 없음', async ({ page }) => {
    const fake = await openRegister(page, 'FARM_MANAGER', { prep: true })
    const area = lotRegion(page)
    await expect(area.getByRole('button', { name: '배분 행 추가' })).toBeDisabled()
    await expect(area.getByLabel('배분 로트 1', { exact: true })).toBeDisabled()
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toBeDisabled()
    await expect(area).toContainText('준비 계정에서는 판매를 등록할 수 없습니다')
    await expect(submitButton(page)).toBeDisabled()
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])
  })
})

test.describe('ROLE SALE-08-05: FIFO 제안 조회(SCR-SALE-01)', () => {
  for (const role of ALL) {
    const writer = WRITERS.includes(role)
    test(`TC-FR-SALE-08-05-E2E: ${role} — ${writer ? '제안 버튼 노출·조회만(재고 불변)' : role === 'ACCOUNT_MANAGER' ? '등록 화면 없음·제안 요청 0' : '직접 URL 차단(요청·금액 0)'}`, async ({ page }) => {
      const bodies = watch(page)
      if (writer) {
        const fake = await openRegister(page, role)
        const area = lotRegion(page)
        await fillSale(page, { buyer: '신안수협', channel: 'DIRECT', qty: '300', price: '3,000' })
        const before = fake.balance(LOT_A)
        await expect(area.getByRole('button', { name: '오래된 입고분부터 제안' })).toBeEnabled()
        const probe = fake.suggestions // SALES_MANAGER used one probe read to learn the lots
        await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
        await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('300')
        expect(fake.suggestions).toBe(probe + 1)
        expect(fake.balance(LOT_A)).toBe(before)
        expect(fake.calls.filter((c) => c.startsWith('POST') || c.startsWith('PATCH'))).toEqual([])
        return
      }
      if (role === 'ACCOUNT_MANAGER') {
        const fake = await enterLot(page, role, { url: NEW })
        await expect(page).toHaveURL(/\/forbidden/)
        expect(fake.calls.filter((c) => c.includes('suggestion'))).toEqual([])
        expect(fake.suggestions).toBe(0)
        return
      }
      const fake = await enterLot(page, role, { url: NEW })
      await expectBlocked(page, fake, bodies)
    })
  }

  test('TC-FR-SALE-08-05-E2E: FARM_OWNER — 준비 계정은 제안 버튼 비활성+사유(요청 0), 입력 영역은 읽기만', async ({ page }) => {
    const fake = await openRegister(page, 'FARM_OWNER', { prep: true })
    const area = lotRegion(page)
    await expect(area.getByRole('button', { name: '오래된 입고분부터 제안' })).toBeDisabled()
    await expect(area).toContainText('준비 계정에서는 판매를 등록할 수 없습니다')
    expect(fake.suggestions).toBe(0)
    expect(fake.calls.filter((c) => c.includes('suggestion'))).toEqual([])
  })
})
