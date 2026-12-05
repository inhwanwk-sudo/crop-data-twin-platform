// @trace FR-SALE-03 FR-SALE-08
// WO-426: SCR-SALE-01 lot-allocation area and SCR-SALE-02 allocation list / correction / cancel against the REAL backend (WO-409 sales_lot, WO-407 storage,
// qa-checked in WO-416) in a throwaway dev schema `test_<hex>`. The driver (outside the repository) creates the schema, seeds users, a farm, one in-progress cycle
// with a harvest of 4,000 marketable and two storage lots (A 600 kg stored earlier, B 500 kg stored later) and starts uvicorn; users and ids arrive through
// the process-env variable E2E_USERS_JSON only (no secret in any file). Supporting evidence for the mock-mode cases, no TC-ID claimed.
// Scenario (FARM_OWNER): lot area -> FIFO suggestion fills the inputs and moves no stock -> register by allocations -> allocation list -> correction
// (other quantity, other split) -> a stock change behind the screen's back gives the server's 409 on the allocations -> cancel restores the lot stock.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
type Lot = { storage_lot_id: string; balance_qty: number | string }
const num = (v: number | string) => Number(v)

test.describe.configure({ mode: 'serial' })

async function balances(request: Parameters<typeof apiAs>[0], ids: Record<string, string>) {
  const r = await apiAs(request, 'OWNER', 'GET', `/storage-lots?crop_cycle_id=${ids.cycle}`)
  expect(r.status).toBe(200)
  const by = new Map((r.body.items as Lot[]).map((l) => [l.storage_lot_id, num(l.balance_qty)]))
  return { a: by.get(ids.lotA) as number, b: by.get(ids.lotB) as number }
}

test('real: 로트 배분 판매 — 제안(재고 불변) -> 등록 -> 배분 내역 -> 정정 -> 서버 409 -> 취소로 재고 복원 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  expect(await balances(request, ids)).toEqual({ a: 600, b: 500 })

  await loginAs(page, 'OWNER', '/sales/new')
  const form = page.getByRole('form', { name: '판매 등록' })
  await form.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  const area = region(page, '로트 배분 판매')
  await expect(area).toBeVisible()
  await expect(page.getByText('저장 로트 배분 없이 이 작형의 판매가능 수량에서 바로 차감됩니다')).toHaveCount(0)
  await form.getByLabel('구매처', { exact: true }).fill('신안수협')
  await form.getByLabel('판매채널', { exact: true }).selectOption('AUCTION_MARKET')
  await form.getByLabel('판매수량', { exact: true }).fill('800')
  await form.getByLabel('단가(원)', { exact: true }).fill('3,100')

  // FIFO suggestion: the earlier lot first; only the inputs are filled and the server's stock does not move
  await area.getByRole('button', { name: '오래된 입고분부터 제안' }).click()
  await expect(area.getByLabel('배분 로트 1', { exact: true })).toHaveValue(ids.lotA)
  await expect(area.getByLabel('배분 수량 1', { exact: true })).toHaveValue('600')
  await expect(area.getByLabel('배분 로트 2', { exact: true })).toHaveValue(ids.lotB)
  await expect(area.getByLabel('배분 수량 2', { exact: true })).toHaveValue('200')
  expect(seen.filter((s) => s.startsWith('POST /sales-logs'))).toEqual([])
  expect(await balances(request, ids)).toEqual({ a: 600, b: 500 })

  // the user changes the suggestion (500 + 300); over the lot's stock is stopped on the screen, the exact split is registered
  await area.getByLabel('배분 수량 1', { exact: true }).fill('700')
  await expect(area).toContainText('이 로트의 재고 잔량(600)보다 100 많습니다.')
  await expect(form.getByRole('button', { name: '판매 등록' })).toBeDisabled()
  await area.getByLabel('배분 수량 1', { exact: true }).fill('500')
  await area.getByLabel('배분 수량 2', { exact: true }).fill('300')
  await expect(form.getByRole('button', { name: '판매 등록' })).toBeEnabled()
  expect(await seriousA11yViolations(page)).toEqual([])
  await form.getByRole('button', { name: '판매 등록' }).click()
  await expect(page).toHaveURL(/\/sales\?/)
  await expect(page.getByRole('status').filter({ hasText: '판매를 등록했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /sales-logs'))).toEqual(['POST /sales-logs 201'])

  // server truth: one PENDING sale, two allocation rows, stock taken at registration
  const list = await apiAs(request, 'OWNER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}`)
  expect(list.body.items).toHaveLength(1)
  const sale = list.body.items[0]
  expect(sale).toMatchObject({ buyer_name: '신안수협', approval_status: 'PENDING' })
  expect(num(sale.sold_qty)).toBe(800)
  const al = await apiAs(request, 'OWNER', 'GET', `/sales-logs/${sale.sales_log_id}/allocations`)
  expect(al.status).toBe(200)
  expect((al.body.items as Array<{ storage_lot_id: string; allocated_qty: number | string }>).map((i) => [i.storage_lot_id, num(i.allocated_qty)])).toEqual([[ids.lotA, 500], [ids.lotB, 300]])
  expect(await balances(request, ids)).toEqual({ a: 100, b: 200 })

  // SCR-SALE-02: 배분 내역 shows lot and quantity
  const detail = region(page, '판매 상세')
  await expect(detail.getByRole('heading', { level: 2, name: '신안수협' })).toBeVisible()
  await detail.getByRole('button', { name: '배분 내역', exact: true }).click()
  const listBox = detail.getByRole('region', { name: '배분 내역 목록' })
  await expect(listBox).toContainText('배분 합계 800')
  await expect(listBox.getByRole('row')).toHaveCount(3) // header + 2 rows
  expect(await seriousA11yViolations(page)).toEqual([])

  // correction: 700 kg as 500 (A) + 200 (B); the form starts from the stored allocations
  await detail.getByRole('button', { name: '수정', exact: true }).click()
  const edit = page.getByRole('form', { name: '판매 수정' })
  const eArea = edit.getByRole('region', { name: '로트 배분 판매', exact: true })
  await expect(eArea.getByLabel('배분 수량 1', { exact: true })).toHaveValue('500')
  await expect(eArea.getByLabel('배분 수량 2', { exact: true })).toHaveValue('300')
  await edit.getByLabel('판매수량', { exact: true }).fill('700')
  await eArea.getByLabel('배분 수량 2', { exact: true }).fill('200')
  await edit.getByLabel('수정 사유').fill('수량 조정')
  await edit.getByRole('button', { name: '수정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '판매를 수정했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH /sales-logs'))).toEqual(['PATCH /sales-logs/:id 200'])
  expect(await balances(request, ids)).toEqual({ a: 100, b: 300 })

  // a stock change behind the screen's back (a loss booked on lot B): the screen still thinks B can give 300 + 200, the server says 409 on the allocations
  await detail.getByRole('button', { name: '수정', exact: true }).click()
  const edit2 = page.getByRole('form', { name: '판매 수정' })
  const eArea2 = edit2.getByRole('region', { name: '로트 배분 판매', exact: true })
  await expect(eArea2.getByLabel('배분 수량 2', { exact: true })).toHaveValue('200')
  const loss = await apiAs(request, 'OWNER', 'POST', `/storage-lots/${ids.lotB}/transactions`, { txn_type: 'LOSS', txn_qty: 250, txn_date: ids.today, reason: '냉해 손실' }, { 'Idempotency-Key': crypto.randomUUID() })
  expect([200, 201]).toContain(loss.status)
  expect(await balances(request, ids)).toEqual({ a: 100, b: 50 })
  await edit2.getByLabel('판매수량', { exact: true }).fill('950')
  await eArea2.getByLabel('배분 수량 1', { exact: true }).fill('500')
  await eArea2.getByLabel('배분 수량 2', { exact: true }).fill('450')
  await edit2.getByLabel('수정 사유').fill('수량 증가 시도')
  await edit2.getByRole('button', { name: '수정 저장' }).click()
  const alert = eArea2.getByRole('alert')
  await expect(alert).toBeVisible()
  await expect(alert).toContainText('재고 잔량')
  expect(await balances(request, ids)).toEqual({ a: 100, b: 50 }) // nothing was taken
  await edit2.getByRole('button', { name: '닫기' }).click()

  // cancel: the lot stock comes back (A 100 + 500, B 50 + 200)
  await detail.getByRole('button', { name: '판매 취소', exact: true }).click()
  const cancel = page.getByRole('form', { name: '판매 취소' })
  await expect(cancel).toContainText('로트 재고가 복원됩니다')
  await cancel.getByLabel('취소 사유').fill('구매처 요청')
  await cancel.getByRole('button', { name: '판매 취소 실행' }).click()
  await expect(page.getByRole('status').filter({ hasText: '판매를 취소했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.endsWith('/cancel 200'))).toHaveLength(1)
  expect(await balances(request, ids)).toEqual({ a: 600, b: 250 })
  const after = await apiAs(request, 'OWNER', 'GET', `/sales-logs?crop_cycle_id=${ids.cycle}&include_cancelled=true`)
  expect(after.body.items[0].approval_status).toBe('CANCELLED')
  expect(await seriousA11yViolations(page)).toEqual([])
})
