// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-AUTH-04
// WO-425: SCR-STORE-01 / SCR-STORE-02 against the REAL backend (WO-407, DDL 29 build) in a throwaway dev schema. A FARM_OWNER stores the first lot (confirmation, server-assigned code), a second one,
// moves stock between them, records a loss, offsets it by an ADJUSTMENT, corrects a lot (reason), is refused cancelling a lot with events and cancels an INBOUND-only lot; the server's truth
// (balances, loss amount) is read back after each step. A FIELD_WORKER sees no amount and requests none, corrects only own lots; a CONSULTANT is read-only. Supporting evidence, no TC-ID claimed
// (the cases are proven in mock mode, storage_screen / storage_role / storage_offline specs). The driver (outside the repo) seeds users, one farm, a field, an IN_PROGRESS cycle with 4,000 kg
// marketable (the worker assigned) and a cost of 4,300,000 (unit cost 1,075 per kg) and passes them through E2E_USERS_JSON (no secret in any file): users OWNER, MANAGER, WORKER, CONSULT; ids {farm, cycle}.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
const lotRow = (page: Page, code: string | RegExp) => region(page, '저장 로트').getByRole('row').filter({ hasText: code })
const balance = (page: Page) => region(page, '로트 요약').locator('xpath=.//dt[normalize-space()="잔량"]/following-sibling::dd[1]')
const entry = (page: Page) => page.getByRole('form', { name: '저장 로트 입고 등록', exact: true })

test.describe.configure({ mode: 'serial' })

let lotA = ''
let lotB = ''
let codeA = ''

const lotsOf = async (request: import('@playwright/test').APIRequestContext, who: string, cycle: string) => {
  const r = await apiAs(request, who, 'GET', `/storage-lots?crop_cycle_id=${encodeURIComponent(cycle)}`)
  expect(r.status).toBe(200)
  return r.body.items as Array<{ storage_lot_id: string; lot_code: string; location: string | null; initial_qty: number | string; balance_qty: number | string; pending_disposal_qty: number | string; created_by: string }>
}
const num = (v: number | string) => Number(v)

test('real: 대표 — 첫 로트 입고(확인창·서버 부여 코드) → 둘째 로트 → 입고 한도 409 → 서버 값 대조', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/storage?cycle=${encodeURIComponent(ids.cycle)}`)
  await expect(page.getByRole('heading', { level: 1, name: '저장 관리' })).toBeVisible()
  await expect(page.getByText('선택한 작형에 등록된 저장 로트가 없습니다.')).toBeVisible()
  const f = entry(page)
  await f.getByLabel('입고량(kg)', { exact: true }).fill('1000')
  await f.getByLabel('위치', { exact: true }).fill('실연동 창고 A')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  const dlg = page.getByRole('dialog', { name: '첫 로트 입고 확인' })
  await expect(dlg).toContainText('로트 배분 방식으로 바뀝니다')
  await dlg.getByRole('button', { name: '확인하고 입고', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '저장 로트를 입고했습니다.' })).toBeVisible()
  const row = lotRow(page, /^LOT-\d{8}-001/)
  await expect(row).toBeVisible()
  codeA = (await row.getByRole('cell').nth(0).innerText()).trim()
  await expect(row.getByRole('cell').nth(4)).toHaveText('1,000')
  expect(seen.filter((s) => s.startsWith('POST /storage-lots'))).toEqual(['POST /storage-lots 201'])
  let lots = await lotsOf(request, 'OWNER', ids.cycle)
  expect(lots).toHaveLength(1)
  expect(lots[0]).toMatchObject({ lot_code: codeA, location: '실연동 창고 A' })
  expect(num(lots[0].balance_qty)).toBe(1000)
  lotA = lots[0].storage_lot_id

  // second lot with a typed code (no confirmation any more)
  await f.getByLabel('로트코드', { exact: true }).fill('L-REAL-B')
  await f.getByLabel('입고량(kg)', { exact: true }).fill('500')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(lotRow(page, 'L-REAL-B')).toBeVisible()
  await expect(page.getByRole('dialog', { name: '첫 로트 입고 확인' })).toHaveCount(0)
  // over the entry limit: 4,000 kg marketable - 1,500 stored = 2,500 left
  await f.getByLabel('입고량(kg)', { exact: true }).fill('3000')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('입고 한도를 넘습니다')
  await expect(f.getByText(/남은 입고 가능 수량 2500/)).toBeVisible()
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveValue('3000')
  lots = await lotsOf(request, 'OWNER', ids.cycle)
  expect(lots).toHaveLength(2)
  lotB = lots.find((l) => l.lot_code === 'L-REAL-B')!.storage_lot_id
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 대표 — 이동(사유 필수) → 감모 → 상쇄 조정 → 서버 잔량 대조 → 손실 현황(서버 값)', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/storage/lots/${lotA}`)
  await expect(page.getByRole('heading', { level: 1, name: '로트 상세·재고 사건' })).toBeVisible()
  const hist = region(page, '재고 사건 이력')
  await expect(hist.getByRole('row')).toHaveCount(2) // header + the INBOUND
  const tf = page.getByRole('form', { name: '이동 등록', exact: true })
  await tf.getByLabel('도착 로트', { exact: true }).selectOption(lotB)
  await tf.getByLabel('이동 수량(kg)', { exact: true }).fill('100')
  await tf.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(tf.getByText('이동 사유를 입력해 주세요.')).toBeVisible()
  await tf.getByLabel('이동 사유', { exact: true }).fill('실연동 창고 정리')
  await tf.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '이동을 기록했습니다.' })).toBeVisible()
  await expect(balance(page)).toContainText('900kg')
  let a = await apiAs(request, 'OWNER', 'GET', `/storage-lots/${lotA}/transactions`)
  expect(num(a.body.balance_qty)).toBe(900)
  const b = await apiAs(request, 'OWNER', 'GET', `/storage-lots/${lotB}/transactions`)
  expect(num(b.body.balance_qty)).toBe(600)

  const ef = page.getByRole('form', { name: '재고 사건 등록', exact: true })
  await ef.getByRole('radio', { name: '감모', exact: true }).check()
  await ef.getByLabel('수량(kg)', { exact: true }).fill('50')
  await ef.getByLabel('사유', { exact: true }).fill('실연동 건조 감모')
  await ef.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '재고 사건을 기록했습니다.' })).toBeVisible()
  await expect(balance(page)).toContainText('850kg')
  // more than the stock: the server's sentence with the missing quantity
  await ef.getByLabel('수량(kg)', { exact: true }).fill('99999')
  await ef.getByLabel('사유', { exact: true }).fill('과다')
  await ef.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('부족 수량')
  await expect(ef.getByLabel('수량(kg)', { exact: true })).toHaveAttribute('aria-invalid', 'true')
  // offset the loss by an ADJUSTMENT (the event itself is immutable)
  await hist.getByRole('row').filter({ hasText: '실연동 건조 감모' }).getByRole('button', { name: '상쇄 조정 등록', exact: true }).click()
  await expect(ef.getByLabel('수량(kg)', { exact: true })).toHaveValue('50')
  await ef.getByLabel('사유', { exact: true }).fill('감모 입력 상쇄')
  await ef.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(balance(page)).toContainText('900kg')
  await expect(hist.getByRole('button', { name: /수정|삭제/ })).toHaveCount(0)
  expect(seen.filter((s) => s.startsWith('POST /storage-lots/:id/transactions'))).toEqual(['POST /storage-lots/:id/transactions 201', 'POST /storage-lots/:id/transactions 409', 'POST /storage-lots/:id/transactions 201'])
  a = await apiAs(request, 'OWNER', 'GET', `/storage-lots/${lotA}/transactions`)
  expect(num(a.body.balance_qty)).toBe(900)
  expect(a.body.items.map((t: { txn_type: string }) => t.txn_type)).toEqual(['INBOUND', 'TRANSFER', 'LOSS', 'ADJUSTMENT'])

  // a second loss, then the loss card of the list: server values (unit cost 4,300,000 / 4,000 = 1,075)
  await ef.getByRole('radio', { name: '감모', exact: true }).check()
  await ef.getByLabel('수량(kg)', { exact: true }).fill('40')
  await ef.getByLabel('사유', { exact: true }).fill('실연동 두 번째 감모')
  await ef.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '재고 사건을 기록했습니다.' })).toBeVisible()
  await page.getByRole('link', { name: '저장 로트 목록', exact: true }).click()
  const card = region(page, '저장 손실 현황')
  await expect(card).toBeVisible()
  await expect(card).toContainText('손실수량(감모+승인 폐기)')
  const truth = await apiAs(request, 'OWNER', 'GET', `/crop-cycles/${encodeURIComponent(payload().ids.cycle)}/storage-loss`)
  expect(truth.status).toBe(200)
  expect(num(truth.body.storage_loss_qty)).toBe(90) // 50 + 40
  await expect(card).toContainText('90kg')
  await expect(card).toContainText('감모 90kg')
  await expect(card).toContainText(`${(90 * 1075).toLocaleString('ko-KR')}원`) // 96,750
  await expect(card).toContainText('1,075원')
})

test('real: 대표 — 로트 정정(사유 필수·수량 불가) → 이벤트가 있는 로트 취소는 서버 409 안내 → 입고만 있는 로트는 취소된다', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/storage?cycle=${encodeURIComponent(ids.cycle)}`)
  await expect(lotRow(page, 'L-REAL-B')).toBeVisible()
  await lotRow(page, 'L-REAL-B').getByRole('button', { name: '정정', exact: true }).click()
  const fx = page.getByRole('form', { name: '저장 로트 정정', exact: true })
  await expect(fx.getByLabel('입고량(정정 불가)', { exact: true })).toBeDisabled()
  await fx.getByLabel('위치', { exact: true }).fill('실연동 냉장 창고')
  await fx.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(fx.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
  await fx.getByLabel('정정 사유', { exact: true }).fill('보관 위치 변경')
  await fx.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '저장 로트를 정정했습니다.' })).toBeVisible()
  const lots = await lotsOf(request, 'OWNER', ids.cycle)
  expect(lots.find((l) => l.lot_code === 'L-REAL-B')!.location).toBe('실연동 냉장 창고')
  // B received a transfer: cancelling it is refused by the server
  await lotRow(page, 'L-REAL-B').getByRole('button', { name: '저장 로트 취소', exact: true }).click()
  const fc = page.getByRole('form', { name: '저장 로트 취소', exact: true })
  await fc.getByLabel('취소 사유', { exact: true }).fill('실연동 취소 시도')
  await fc.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('입고 외')
  await expect(lotRow(page, 'L-REAL-B')).toBeVisible()
  // an INBOUND-only lot is cancelled
  await entry(page).getByLabel('로트코드', { exact: true }).fill('L-REAL-C')
  await entry(page).getByLabel('입고량(kg)', { exact: true }).fill('10')
  await entry(page).getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(lotRow(page, 'L-REAL-C')).toBeVisible()
  await lotRow(page, 'L-REAL-C').getByRole('button', { name: '저장 로트 취소', exact: true }).click()
  await fc.getByLabel('취소 사유', { exact: true }).fill('중복 등록')
  await fc.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '저장 로트를 취소했습니다.' })).toBeVisible()
  await expect(lotRow(page, 'L-REAL-C')).toHaveCount(0)
  expect((await lotsOf(request, 'OWNER', ids.cycle)).map((l) => l.lot_code)).not.toContain('L-REAL-C')
})

test('real: 현장작업자 — 손실 현황에 금액 없음·금액 요청/키 0, 본인 로트만 정정, 서버는 금액 전송을 403 / 조회 전용 컨설턴트', async ({ page, request }) => {
  const { ids } = payload()
  const urls: string[] = []
  page.on('request', (r) => urls.push(new URL(r.url()).pathname + new URL(r.url()).search))
  const answers: string[] = []
  page.on('response', async (r) => {
    if (/\/api\/v1\/.*(storage|inventory)/.test(r.url())) answers.push(await r.text().catch(() => ''))
  })
  await loginAs(page, 'WORKER', `/storage?cycle=${encodeURIComponent(ids.cycle)}`)
  await expect(page.getByRole('heading', { level: 1, name: '저장 관리' })).toBeVisible()
  const card = region(page, '저장 손실 현황')
  await expect(card).toContainText('90kg')
  await expect(card.getByText(/손실액|생산원가/)).toHaveCount(0)
  await expect(page.getByText(/손실액|생산원가/)).toHaveCount(0)
  expect(answers.filter((a) => a.includes('storage_loss_amount') || a.includes('unit_cost_per_kg'))).toEqual([])
  expect(answers.length).toBeGreaterThan(0)
  // somebody else's lot: correcting / cancelling is disabled with the reason
  const other = lotRow(page, 'L-REAL-B')
  await expect(other.getByRole('button', { name: '정정', exact: true })).toBeDisabled()
  await expect(other.getByRole('button', { name: '저장 로트 취소', exact: true })).toBeDisabled()
  // the worker stores a lot and may correct it
  await entry(page).getByLabel('로트코드', { exact: true }).fill('L-REAL-W')
  await entry(page).getByLabel('입고량(kg)', { exact: true }).fill('20')
  await entry(page).getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(lotRow(page, 'L-REAL-W')).toBeVisible()
  await expect(lotRow(page, 'L-REAL-W').getByRole('button', { name: '정정', exact: true })).toBeEnabled()
  expect(urls.filter((u) => /amount|cost_per/.test(u))).toEqual([])
  expect(await seriousA11yViolations(page)).toEqual([])
  // the server's rules, independent of the screen (ADR-0176 #2): money from a field worker is a 403, and the answers carry no money key
  const sent = await apiAs(request, 'WORKER', 'POST', '/storage-lots', { crop_cycle_id: ids.cycle, initial_qty: 1, storage_loss_amount: 100 })
  expect(sent.status).toBe(403)
  const loss = await apiAs(request, 'WORKER', 'GET', `/crop-cycles/${encodeURIComponent(ids.cycle)}/storage-loss`)
  expect(moneyKeys(loss.body)).toEqual([])
  const mine = (await lotsOf(request, 'WORKER', ids.cycle)).filter((l) => l.lot_code === 'L-REAL-W')
  expect(mine).toHaveLength(1)
})

test('real: 컨설턴트 — 조회 전용(입고 폼·정정·취소 없음), 저장 쓰기 요청 0', async ({ page }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'CONSULT', `/storage?cycle=${encodeURIComponent(ids.cycle)}`)
  await expect(lotRow(page, 'L-REAL-B')).toBeVisible()
  await expect(entry(page)).toHaveCount(0)
  await expect(page.getByRole('button', { name: '정정' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '저장 로트 취소' })).toHaveCount(0)
  expect(seen.filter((s) => !s.startsWith('POST /auth'))).toEqual([])
})
