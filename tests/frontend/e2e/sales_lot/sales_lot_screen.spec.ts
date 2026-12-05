// @trace FR-SALE-03 FR-SALE-08
// SCR-SALE-01 lot-allocation area (register, FIFO suggestion) and SCR-SALE-02 allocation list / correction / cancel, MOCK MODE (support/fakeSalesLot.ts layered on
// the W3 sales fake, shaped after the real backend of WO-409/407). FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted):
// TC-FR-SALE-03-08-E2E (SCREEN, SCR-SALE-01 + SCR-SALE-02) and TC-FR-SALE-08-04-E2E (SCREEN, SCR-SALE-01); the ROLE cases are in sales_lot_role.spec.ts.
// Sales is PC only (no mobile screen, offline unsupported: Extended spec v1.15 / Core v1.33 SCR-SALE-01/02), so no OFFLINE case exists for these FRs.
// "Today" is fixed to 2027-05-10 (Asia/Seoul) by the W3 fake. One role per test (QA-D-063).
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, LOT_A, LOT_B, LOTC, SL1, isUuidV4 } from './support/fakeSalesLot'
import { detail, enterLot, fillSale, legacyRegion, lotRegion, openRegister, posts, registerForm, setRow, submitButton } from './support/helpers'

const totalBalance = (f: { balance(id: string): number }) => f.balance(LOT_A) + f.balance(LOT_B)

test.describe('SCR-SALE-01 로트 배분 입력', () => {
  test('TC-FR-SALE-03-08-E2E: 화면 흐름 — SCR-SALE-01 (로트 있는 작형 → 배분 행 → 합계·잔량 검증 → 등록 → 목록 상세의 배분 내역)', async ({ page }) => {
    const fake = await openRegister(page)
    // the lot area replaces the disabled placeholder; the Core direct-deduction hint is gone
    await expect(legacyRegion(page)).toHaveCount(0)
    await expect(page.getByText('저장 로트 배분 없이 이 작형의 판매가능 수량에서 바로 차감됩니다')).toHaveCount(0)
    expect(fake.lotReads).toBe(1)
    const area = lotRegion(page)
    await fillSale(page, { buyer: '신안수협', channel: 'AUCTION_MARKET', qty: '800', price: '3,100' })

    // nothing allocated yet: save is closed and the reason is on screen
    await expect(submitButton(page)).toBeDisabled()
    await expect(area).toContainText('판매 등록을 할 수 없는 이유')
    // lot choices show stock and stored date; the second row cannot pick the lot the first row holds
    await setRow(area, 1, LOT_A, '500')
    await expect(area).toContainText('배분 합계(500)가 판매수량(800)과 300 모자랍니다.')
    await expect(submitButton(page)).toBeDisabled()
    await area.getByRole('button', { name: '배분 행 추가' }).click()
    const second = area.getByLabel('배분 로트 2', { exact: true })
    await expect(second.locator('option')).toHaveCount(2) // placeholder + LOT_B only
    await expect(second.locator(`option[value="${LOT_A}"]`)).toHaveCount(0)
    await expect(area.getByLabel('배분 로트 1', { exact: true }).locator(`option[value="${LOT_A}"]`)).toHaveCount(1)
    await expect(second).toContainText('입고 2027-04-10')
    await expect(second).toContainText('잔량 500')

    // a row over its lot's stock is told on the row (the server judges at save)
    await setRow(area, 1, null, '700')
    await setRow(area, 2, LOT_B, '100')
    await expect(area).toContainText('이 로트의 재고 잔량(600)보다 100 많습니다.')
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    await expect(submitButton(page)).toBeDisabled()
    // too much in total / exact total
    await setRow(area, 1, null, '500')
    await setRow(area, 2, null, '400')
    await expect(area).toContainText('배분 합계(900)가 판매수량(800)과 100 많습니다.')
    await setRow(area, 2, null, '300')
    await expect(area).toContainText('배분 합계 800 / 판매수량 800')
    await expect(submitButton(page)).toBeEnabled()
    // a row can be taken out again; the last row stays as an empty one
    await area.getByRole('button', { name: '행 빼기 2' }).click()
    await expect(area.getByLabel('배분 로트 2', { exact: true })).toHaveCount(0)
    await expect(submitButton(page)).toBeDisabled()
    await area.getByRole('button', { name: '배분 행 추가' }).click()
    await setRow(area, 2, LOT_B, '300')
    await expect(submitButton(page)).toBeEnabled()
    expect(await seriousA11yViolations(page)).toEqual([])

    expect(posts(fake)).toHaveLength(0)
    await submitButton(page).click()
    await expect(page).toHaveURL(/\/sales\?/)
    await expect(page.getByRole('status').filter({ hasText: '판매를 등록했습니다' })).toBeVisible()
    // one POST, the allocations as typed, one UUID v4 key; the stock left the lots at registration (ADR-0054)
    expect(posts(fake)).toHaveLength(1)
    const body = fake.bodies['POST /sales-logs'][0]
    expect(body).toMatchObject({ crop_cycle_id: LOTC, sold_qty: 800, buyer_name: '신안수협', allocations: [{ storage_lot_id: LOT_A, allocated_qty: 500 }, { storage_lot_id: LOT_B, allocated_qty: 300 }] })
    expect(fake.keys['POST /sales-logs']).toHaveLength(1)
    expect(isUuidV4(fake.keys['POST /sales-logs'][0])).toBe(true)
    expect(fake.balance(LOT_A)).toBe(100)
    expect(fake.balance(LOT_B)).toBe(200)

    // SCR-SALE-02: the new sale is open in the detail, 배분 내역 lists lot and quantity (read only, no price or amount in the list)
    await expect(detail(page).getByRole('heading', { level: 2, name: '신안수협' })).toBeVisible()
    await detail(page).getByRole('button', { name: '배분 내역', exact: true }).click()
    const list = detail(page).getByRole('region', { name: '배분 내역 목록' })
    await expect(list.getByRole('row', { name: /LOT-20270401-001/ })).toContainText('500')
    await expect(list.getByRole('row', { name: /LOT-20270410-002/ })).toContainText('300')
    await expect(list).toContainText('배분 합계 800')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-SALE-03-08-E2E: 로트 없는 작형은 Core 직접 차감 그대로(배분 영역은 비활성 안내), 로트 목록을 읽지 못해도 Core 모드로 남고 서버 422는 안내', async ({ page }) => {
    const fake = await enterLot(page, 'FARM_OWNER', { url: '/sales/new' })
    const f = registerForm(page)
    await f.getByLabel('작형', { exact: true }).selectOption(C1)
    await expect(legacyRegion(page)).toContainText('확장 단계에서 활성화')
    await expect(page.getByText('저장 로트 배분 없이 이 작형의 판매가능 수량에서 바로 차감됩니다')).toBeVisible()
    await expect(lotRegion(page)).toHaveCount(0)
    await fillSale(page, { buyer: '목포농협', channel: 'DIRECT', qty: '100', price: '2,000' })
    await expect(submitButton(page)).toBeEnabled()
    await submitButton(page).click()
    await expect(page).toHaveURL(/\/sales\?/)
    expect(fake.w3.bodies['POST /sales-logs']).not.toHaveProperty('allocations')

    // lots cannot be known (the list fails): Core mode stays; the server then says the cycle needs allocations (422) and the screen shows it
    await page.getByRole('link', { name: '판매 등록' }).click()
    fake.lotsFail = true
    await f.getByLabel('작형', { exact: true }).selectOption(LOTC)
    await expect(legacyRegion(page)).toBeVisible()
    await fillSale(page, { buyer: '신안수협', channel: 'DIRECT', qty: '100', price: '2,000' })
    await submitButton(page).click()
    await expect(page.getByRole('alert').filter({ hasText: '로트 배분' }).first()).toBeVisible()
    expect(posts(fake)).toHaveLength(1)
    // the lots become readable: the next answer of the server makes the screen read them again, the lot area appears and the typed input is kept
    fake.lotsFail = false
    await submitButton(page).click()
    await expect(lotRegion(page)).toBeVisible()
    await expect(lotRegion(page).getByRole('alert').filter({ hasText: '로트 배분' })).toBeVisible()
    await expect(f.getByLabel('구매처', { exact: true })).toHaveValue('신안수협')
    await expect(submitButton(page)).toBeDisabled()
  })

  test('TC-FR-SALE-03-08-E2E: 서버 422(합계 불일치)는 배분 영역에 표시되고 입력은 남으며, 다시 보내면 새 Idempotency-Key', async ({ page }) => {
    const fake = await openRegister(page)
    const area = lotRegion(page)
    await fillSale(page, { buyer: '신안수협', channel: 'DIRECT', qty: '800', price: '3,000' })
    await setRow(area, 1, LOT_A, '500')
    await area.getByRole('button', { name: '배분 행 추가' }).click()
    await setRow(area, 2, LOT_B, '300')
    fake.failNext = {
      status: 422,
      body: { error_code: 'UNPROCESSABLE', message: '배분 합계 불일치', field_errors: [{ field: 'allocations', code: 'sum_mismatch', message: '배분 수량 합계(700)가 판매수량(800)과 같아야 합니다.' }], correlation_id: 'x' },
    }
    await submitButton(page).click()
    await expect(area.getByRole('alert').filter({ hasText: '배분 수량 합계(700)가 판매수량(800)과 같아야 합니다.' })).toBeVisible()
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('500')
    await submitButton(page).click()
    await expect(page).toHaveURL(/\/sales\?/)
    const keys = fake.keys['POST /sales-logs']
    expect(keys).toHaveLength(2)
    expect(keys[1]).not.toBe(keys[0]) // a 4xx answer ended the first intent
  })

  test('TC-FR-SALE-03-08-E2E: 병렬 판매로 잔량이 줄면 서버 409(CONFLICT) 안내와 함께 로트 잔량을 다시 불러온다 / 판매 건은 생기지 않는다', async ({ page }) => {
    const fake = await openRegister(page)
    const area = lotRegion(page)
    await fillSale(page, { buyer: '신안수협', channel: 'DIRECT', qty: '500', price: '3,000' })
    await setRow(area, 1, LOT_A, '500')
    await expect(submitButton(page)).toBeEnabled()
    fake.takeOutside(LOT_A, 400) // somebody else took 400 out of the lot after this screen loaded it (stock 600 -> 200)
    await submitButton(page).click()
    await expect(area.getByRole('alert').filter({ hasText: '재고 잔량(200)을 넘는 배분' })).toBeVisible()
    await expect.poll(() => fake.lotReads).toBe(2)
    await expect(area.getByLabel('배분 로트 1', { exact: true })).toContainText('잔량 200')
    await expect(area).toContainText('이 로트의 재고 잔량(200)보다 300 많습니다.')
    await expect(submitButton(page)).toBeDisabled()
    expect(fake.lotSales.filter((s) => s.buyer_name === '신안수협' && s.sold_qty === 500 && s.sales_log_id !== SL1)).toHaveLength(0)
    expect(fake.balance(LOT_A)).toBe(200)
  })

  test('TC-FR-SALE-03-08-E2E: 마감된 기간은 재오픈 요청 안내, 응답 유실은 같은 키로 재전송해 1건만, 더블클릭은 1회', async ({ page }) => {
    const fake = await openRegister(page)
    const area = lotRegion(page)
    await fillSale(page, { buyer: '진도수협', channel: 'DIRECT', qty: '200', price: '3,000' })
    await setRow(area, 1, LOT_A, '200')
    // closed month: guidance to the reopen request, never a bare "save failed"
    fake.closedMonths = ['2027-05']
    await submitButton(page).click()
    const alert = page.getByRole('alert').filter({ hasText: '마감된 기간' })
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('재오픈')
    expect(fake.lotSales.filter((s) => s.buyer_name === '진도수협')).toHaveLength(0)
    fake.closedMonths = []
    // lost response: the same intent is sent again with the SAME key, the server stores one sale
    fake.dropResponseNext = true
    await submitButton(page).click()
    await expect(page.getByText('응답을 받지 못했습니다')).toBeVisible()
    await submitButton(page).click()
    await expect(page).toHaveURL(/\/sales\?/)
    const keys = fake.keys['POST /sales-logs']
    expect(keys).toHaveLength(3)
    expect(keys[2]).toBe(keys[1])
    expect(keys[1]).not.toBe(keys[0]) // the closed-period answer was a definite one
    expect(fake.lotSales.filter((s) => s.buyer_name === '진도수협')).toHaveLength(1)
    expect(fake.balance(LOT_A)).toBe(400) // 600 - 200, taken once
  })

  test('TC-FR-SALE-03-08-E2E: 더블클릭은 한 번만 전송(진행 중 비활성)', async ({ page }) => {
    const fake = await openRegister(page)
    const area = lotRegion(page)
    await fillSale(page, { buyer: '목포공판장', channel: 'DIRECT', qty: '100', price: '3,000' })
    await setRow(area, 1, LOT_B, '100')
    fake.writeDelayMs = 700
    await submitButton(page).dblclick()
    await expect(page).toHaveURL(/\/sales\?/)
    expect(posts(fake)).toHaveLength(1)
    expect(fake.balance(LOT_B)).toBe(400)
  })

  test('TC-FR-SALE-03-08-E2E: 서버가 Decimal 문자열로 수량을 줘도(잔량·제안·배분) 같은 화면이 나온다', async ({ page }) => {
    const fake = await openRegister(page, 'FARM_OWNER', { decimalStrings: true })
    const area = lotRegion(page)
    await expect(area.getByLabel('배분 로트 1', { exact: true })).toContainText('잔량 600')
    await fillSale(page, { buyer: '신안수협', channel: 'DIRECT', qty: '800', price: '3,000' })
    await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('600')
    await expect(area.getByLabel('배분 수량 2', { exact: true })).toHaveValue('200')
    await submitButton(page).click()
    await expect(page).toHaveURL(/\/sales\?/)
    await detail(page).getByRole('button', { name: '배분 내역', exact: true }).click()
    await expect(detail(page).getByRole('region', { name: '배분 내역 목록' })).toContainText('배분 합계 800')
    expect(fake.balance(LOT_A) + fake.balance(LOT_B)).toBe(300)
  })
})

test.describe('SCR-SALE-01 FIFO 제안(읽기 전용)', () => {
  test('TC-FR-SALE-08-04-E2E: 화면 흐름 — SCR-SALE-01 (오래된 입고분부터 제안 → 입력란만 채움 → 확인·수정 후에만 등록, 재고는 등록 때만 차감)', async ({ page }) => {
    const fake = await openRegister(page)
    const area = lotRegion(page)
    await expect(area).toContainText('제안은 조회만 하며 재고는 바뀌지 않습니다')
    // no sale quantity yet: the screen asks for it and sends nothing
    await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
    await expect(area).toContainText('판매수량을 먼저 입력해 주세요.')
    expect(fake.suggestions).toBe(0)

    await fillSale(page, { buyer: '신안수협', channel: 'AUCTION_MARKET', qty: '800', price: '3,100' })
    const before = totalBalance(fake)
    await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
    // oldest lot first: LOT_A (stored 04-01) takes 600, LOT_B (04-10) the other 200; only the input rows are filled
    await expect(area.getByLabel('배분 로트 1', { exact: true })).toHaveValue(LOT_A)
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('600')
    await expect(area.getByLabel('배분 로트 2', { exact: true })).toHaveValue(LOT_B)
    await expect(area.getByLabel('배분 수량 2', { exact: true })).toHaveValue('200')
    await expect(area.getByRole('status').filter({ hasText: '제안 결과' })).toContainText('800 배분 가능')
    expect(fake.suggestions).toBe(1)
    expect(posts(fake)).toHaveLength(0) // nothing registered, no write of any kind
    expect(fake.calls.filter((c) => c.startsWith('POST') || c.startsWith('PATCH'))).toEqual([])
    expect(totalBalance(fake)).toBe(before) // the read moved no stock

    // the user may change the suggestion; the sum rule applies to the changed input
    await setRow(area, 2, null, '150')
    await expect(area).toContainText('배분 합계(750)가 판매수량(800)과 50 모자랍니다.')
    await expect(submitButton(page)).toBeDisabled()
    await setRow(area, 2, null, '200')
    await expect(submitButton(page)).toBeEnabled()
    expect(await seriousA11yViolations(page)).toEqual([])
    await submitButton(page).click()
    await expect(page).toHaveURL(/\/sales\?/)
    expect(fake.bodies['POST /sales-logs'][0]).toMatchObject({ allocations: [{ storage_lot_id: LOT_A, allocated_qty: 600 }, { storage_lot_id: LOT_B, allocated_qty: 200 }] })
    expect(fake.balance(LOT_A)).toBe(0) // the stock is taken by the confirmed registration only
    expect(fake.balance(LOT_B)).toBe(300)
  })

  test('TC-FR-SALE-08-04-E2E: 재고가 모자라면 부족 수량을 표시하고 등록은 닫힌 채 남으며, 재고가 없으면 배분 가능한 로트가 없다고 안내', async ({ page }) => {
    const fake = await openRegister(page)
    const area = lotRegion(page)
    await fillSale(page, { buyer: '신안수협', channel: 'DIRECT', qty: '1,500', price: '3,000' })
    await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
    await expect(area.getByRole('status').filter({ hasText: '제안 결과' })).toContainText('부족 수량 400')
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('600')
    await expect(area.getByLabel('배분 수량 2', { exact: true })).toHaveValue('500')
    await expect(area).toContainText('배분 합계(1,100)가 판매수량(1,500)과 400 모자랍니다.')
    await expect(submitButton(page)).toBeDisabled()
    // no stock anywhere: nothing to suggest, the typed rows stay
    fake.takeOutside(LOT_A, 600)
    fake.takeOutside(LOT_B, 500)
    await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
    await expect(area.getByRole('status').filter({ hasText: '배분 가능한 로트가 없습니다' })).toBeVisible()
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('600')
    expect(posts(fake)).toHaveLength(0)
  })

  test('TC-FR-SALE-08-04-E2E: 제안 조회가 실패해도 입력은 그대로 남고 수동 배분으로 계속할 수 있다', async ({ page }) => {
    const fake = await openRegister(page)
    const area = lotRegion(page)
    await fillSale(page, { buyer: '신안수협', channel: 'DIRECT', qty: '300', price: '3,000' })
    await setRow(area, 1, LOT_B, '300')
    fake.offline = true
    await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
    await expect(area.getByRole('alert').filter({ hasText: '제안을 불러오지 못했습니다' })).toContainText('그대로 남아')
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('300')
    fake.offline = false
    await expect(submitButton(page)).toBeEnabled()
  })
})

test.describe('SCR-SALE-02 배분 판매의 정정·취소·배분 내역', () => {
  const OPEN = `/sales?crop_cycle_id=${LOTC}&sales_log_id=${SL1}`

  test('TC-FR-SALE-03-08-E2E: 화면 흐름 — SCR-SALE-02 (배분 내역 → 수정으로 로트 배분 정정 → 판매 취소로 재고 복원)', async ({ page }) => {
    const fake = await enterLot(page, 'FARM_OWNER', { url: OPEN })
    await expect(detail(page).getByRole('heading', { level: 2, name: '신안수협' })).toBeVisible()
    const alloc = detail(page).getByRole('button', { name: '배분 내역', exact: true })
    await expect(alloc).toBeEnabled()
    await alloc.click()
    await expect(detail(page).getByRole('region', { name: '배분 내역 목록' }).getByRole('row', { name: /LOT-20270401-001/ })).toContainText('300')
    expect(await seriousA11yViolations(page)).toEqual([])

    // correction: the form carries the sale's own allocations; a lot may be topped up by what the sale already holds (stock 600 + own 300)
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    const form = page.getByRole('form', { name: '판매 수정' })
    const area = form.getByRole('region', { name: '로트 배분 판매', exact: true })
    await expect(area).toBeVisible()
    await expect(area.getByLabel('배분 로트 1', { exact: true })).toHaveValue(LOT_A)
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('300')
    await form.getByLabel('판매수량', { exact: true }).fill('400')
    await expect(area).toContainText('배분 합계(300)가 판매수량(400)과 100 모자랍니다.')
    await setRow(area, 1, null, '901')
    await expect(area).toContainText('이 로트의 재고 잔량(900)보다 1 많습니다.')
    await setRow(area, 1, null, '250')
    await area.getByRole('button', { name: '배분 행 추가' }).click()
    await setRow(area, 2, LOT_B, '150')
    await form.getByLabel('수정 사유').fill('배분 로트 변경')
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '판매를 수정했습니다' })).toBeVisible()
    expect(fake.keys['PATCH /sales-logs/' + SL1]).toHaveLength(1)
    expect(isUuidV4(fake.keys['PATCH /sales-logs/' + SL1][0])).toBe(true)
    const patch = fake.bodies['PATCH /sales-logs/' + SL1][0]
    expect(patch).toMatchObject({ sold_qty: 400, reason: '배분 로트 변경', allocations: [{ storage_lot_id: LOT_A, allocated_qty: 250 }, { storage_lot_id: LOT_B, allocated_qty: 150 }] })
    expect(typeof patch.expected_updated_at).toBe('string')
    expect(fake.balance(LOT_A)).toBe(650)
    expect(fake.balance(LOT_B)).toBe(350)

    // cancel: the notice says the lot stock comes back; the reason is required; the stock is restored by the server
    await detail(page).getByRole('button', { name: '판매 취소', exact: true }).click()
    const cancel = page.getByRole('form', { name: '판매 취소' })
    await expect(cancel).toContainText('로트 재고가 복원됩니다')
    await cancel.getByRole('button', { name: '판매 취소 실행' }).click()
    await expect(cancel.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
    expect(fake.calls.filter((c) => c.endsWith('/cancel'))).toHaveLength(0)
    await cancel.getByLabel('취소 사유').fill('구매처 요청')
    await cancel.getByRole('button', { name: '판매 취소 실행' }).click()
    await expect(page.getByRole('status').filter({ hasText: '판매를 취소했습니다' })).toBeVisible()
    expect(fake.calls.filter((c) => c.endsWith('/cancel'))).toHaveLength(1)
    expect(fake.balance(LOT_A)).toBe(900)
    expect(fake.balance(LOT_B)).toBe(500)
  })

  test('TC-FR-SALE-03-08-E2E: 정정 충돌(CONCURRENT_UPDATE)·재고 부족 409·마감 월은 필드·안내로 표시되고 정정 폼은 입력을 유지한다', async ({ page }) => {
    const fake = await enterLot(page, 'FARM_OWNER', { url: OPEN })
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    const form = page.getByRole('form', { name: '판매 수정' })
    const area = form.getByRole('region', { name: '로트 배분 판매', exact: true })
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('300')
    // stock moved outside after the form opened: 600 + 300 own allowed by the screen, the server says no (409) and the lots are read again
    fake.takeOutside(LOT_A, 500)
    await form.getByLabel('판매수량', { exact: true }).fill('700')
    await setRow(area, 1, null, '700')
    await form.getByLabel('수정 사유').fill('수량 증가')
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(area.getByRole('alert').filter({ hasText: '재고 잔량(400)을 넘는 배분' })).toBeVisible()
    await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('700')
    await expect.poll(() => fake.lotReads).toBeGreaterThanOrEqual(2)
    // back to what fits, but the month is closed now: guidance to the reopen request
    await form.getByLabel('판매수량', { exact: true }).fill('400')
    await setRow(area, 1, null, '400')
    fake.closedMonths = ['2027-05']
    await form.getByRole('button', { name: '수정 저장' }).click()
    const alert = page.getByRole('alert').filter({ hasText: '마감된 기간' })
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('재오픈')
    const keys = fake.keys['PATCH /sales-logs/' + SL1]
    expect(keys).toHaveLength(2)
    expect(keys[1]).not.toBe(keys[0])
    // a stale form (another user saved first)
    fake.closedMonths = []
    fake.lotSales[0].updated_at = '2027-05-10T09:00:00+00:00'
    await form.getByRole('button', { name: '수정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '다른 곳에서 먼저 수정되었습니다' })).toBeVisible()
  })

  test('TC-FR-SALE-03-08-E2E: 배분 없는 판매(직접 차감)는 배분 내역 버튼이 비활성+사유, 취소된 배분 판매는 수정·취소 없이 읽기 전용', async ({ page }) => {
    const fake = await enterLot(page, 'FARM_OWNER', { url: `/sales?crop_cycle_id=${C1}` })
    await page.getByRole('button', { name: '대구청과', exact: true }).click()
    await expect(detail(page).getByRole('button', { name: '배분 내역', exact: true })).toBeDisabled()
    await expect(detail(page)).toContainText('로트 배분 판매가 아닙니다')
    expect(fake.calls.filter((c) => /allocations/.test(c))).toHaveLength(1)
    await page.getByLabel('작형', { exact: true }).selectOption(LOTC)
    await page.getByRole('button', { name: '목포상회', exact: true }).click()
    await expect(detail(page).getByRole('heading', { level: 2, name: '목포상회' })).toBeVisible()
    await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toBeDisabled()
    await expect(detail(page).getByRole('button', { name: '판매 취소', exact: true })).toHaveCount(0)
  })
})
