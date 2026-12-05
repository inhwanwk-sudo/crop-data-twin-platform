// @trace FR-STORE-04 FR-STORE-03 FR-AUTH-04
// WO-425: SCR-STORE-M-01 / SCR-STORE-03 against the REAL backend (WO-408, DDL 29 build) in a throwaway dev schema. A FIELD_WORKER requests a disposal with a photo on the mobile screen (the
// stock does not move, the pending quantity is its own figure), cannot approve (403), a FARM_OWNER requests one too and cannot approve or reject his OWN request (button disabled, server 403),
// the FARM_MANAGER approves the owner's request once (one Idempotency-Key, a replay is the same answer, the stock drops once), the owner approves the worker's request after adding a PC photo,
// a rejection needs a reason and leaves the stock; the server's truth is read back after each step. Supporting evidence, no TC-ID claimed (the cases are proven in mock mode, storage_screen /
// storage_role / storage_offline specs). The driver (outside the repo) seeds users, one farm, a field, an IN_PROGRESS cycle with 4,000 kg marketable (the worker assigned) and passes them through
// E2E_USERS_JSON (no secret in any file): users OWNER, MANAGER, WORKER, CONSULT; ids {farm, cycle}. The lot is stored through the API by the owner (setup, no screen claim).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

declare const Buffer: { from(data: string, encoding: string): any } // eslint-disable-line @typescript-eslint/no-explicit-any
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64')
const png = (name: string) => ({ name, mimeType: 'image/png', buffer: PNG })

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })
const pendingRow = (page: Page, text: string | RegExp) => region(page, '폐기 승인 대기').getByRole('row').filter({ hasText: text })
const num = (v: number | string) => Number(v)
const uuid4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

test.describe.configure({ mode: 'serial' })

let lot = ''
let workerTxn = ''
let ownTxn = ''

const balanceOf = async (request: import('@playwright/test').APIRequestContext, who: string) => {
  const r = await apiAs(request, who, 'GET', `/storage-lots/${lot}/transactions`)
  expect(r.status).toBe(200)
  return { balance: num(r.body.balance_qty), pending: num(r.body.pending_disposal_qty), items: r.body.items as Array<{ inventory_txn_id: string; txn_type: string; txn_qty: number | string; approval_status: string | null; created_by: string; evidence_photos?: Array<{ upload_channel: string }> }> }
}
/** Client-side navigation (a full page.goto would drop the in-memory session). */
const goInApp = async (page: Page, url: string) => {
  await page.waitForLoadState('networkidle')
  await page.evaluate((u) => {
    window.history.pushState({}, '', u)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }, url)
}
const mobileFill = async (page: Page, lotId: string, qty: string, reason: string, photos: number) => {
  await page.getByLabel('로트', { exact: true }).selectOption(lotId)
  await page.getByLabel('폐기수량(kg)', { exact: true }).fill(qty)
  await page.getByLabel('폐기사유', { exact: true }).fill(reason)
  await page.getByLabel('앨범에서 선택', { exact: true }).setInputFiles(Array.from({ length: photos }, (_, i) => png(`real-${i}.png`)))
}

test('real: 현장작업자 모바일 폐기 요청(사진) → 재고는 그대로·승인 대기만 늘고 → 금액 키 0 → 승인은 서버가 403', async ({ page, request }) => {
  const { ids } = payload()
  // setup (API, owner): one lot of 1,000 kg
  const made = await apiAs(request, 'OWNER', 'POST', '/storage-lots', { crop_cycle_id: ids.cycle, lot_code: 'L-DISP', location: '실연동 폐기 창고', initial_qty: 1000 })
  expect(made.status).toBe(201)
  lot = made.body.storage_lot_id as string

  const seen: string[] = []
  writes(page, seen)
  const bodies: string[] = []
  page.on('request', (r) => {
    if (r.method() === 'POST' && r.url().includes('/disposals')) bodies.push(r.postData() ?? '')
  })
  await loginAs(page, 'WORKER', '/m/storage/disposal/new')
  await expect(page.getByRole('heading', { level: 1, name: '폐기 등록' })).toBeVisible()
  await expect(page.getByLabel('로트', { exact: true }).locator(`option[value="${lot}"]`)).toBeAttached()
  // nothing is sent while a required thing is missing (no photo)
  await page.getByLabel('로트', { exact: true }).selectOption(lot)
  await expect(page.locator('.st-ctx')).toContainText('잔량 1,000kg')
  await page.getByLabel('폐기수량(kg)', { exact: true }).fill('100')
  await page.getByLabel('폐기사유', { exact: true }).fill('실연동 곰팡이')
  await page.getByRole('button', { name: '폐기 승인 요청', exact: true }).click()
  await expect(page.getByText('증빙사진을 1장 이상 첨부해 주세요.')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /storage-lots'))).toEqual([])
  await page.getByLabel('폐기수량(kg)', { exact: true }).fill('5000')
  await page.getByLabel('앨범에서 선택', { exact: true }).setInputFiles([png('a.png'), png('b.png')])
  await page.getByRole('button', { name: '폐기 승인 요청', exact: true }).click()
  await expect(page.getByText('폐기수량은 잔량(1,000kg) 이하여야 합니다.')).toBeVisible()
  await page.getByLabel('폐기수량(kg)', { exact: true }).fill('100')
  await page.getByRole('button', { name: '폐기 승인 요청', exact: true }).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(seen.filter((s) => s.startsWith('POST /storage-lots'))).toEqual(['POST /storage-lots/:id/disposals 201'])
  expect(bodies.join('')).not.toMatch(/amount|cost|price/i) // no money field was sent

  const t = await balanceOf(request, 'OWNER')
  expect(t.balance).toBe(1000) // not reduced before the approval
  expect(t.pending).toBe(100) // apart from the balance
  const d = t.items.find((x) => x.txn_type === 'DISPOSAL')!
  expect(d).toMatchObject({ approval_status: 'PENDING', created_by: expect.any(String) })
  expect(d.evidence_photos).toHaveLength(2)
  expect(d.evidence_photos!.map((p) => p.upload_channel)).toEqual(['MOBILE', 'MOBILE'])
  workerTxn = d.inventory_txn_id
  const w = await apiAs(request, 'WORKER', 'GET', `/storage-lots/${lot}/transactions`)
  expect(moneyKeys(w.body)).toEqual([]) // a field worker gets no money key on the wire
  // the worker may not approve: the server's 403 (STORAGE_APPROVE is FARM_OWNER / FARM_MANAGER)
  const appr = await apiAs(request, 'WORKER', 'POST', `/inventory-txns/${workerTxn}/approve`, {}, { 'Idempotency-Key': 'a1b2c3d4-0000-4000-8000-000000000001' })
  expect(appr.status).toBe(403)
  // and the approval screen is closed to the worker (direct URL)
  await goInApp(page, '/storage/disposals')
  await expect(page).toHaveURL(/\/forbidden/)
})

test('real: 대표가 직접 폐기를 요청하면 본인 승인·반려는 버튼 비활성+사유(목록에도 없음), 서버도 403', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/m/storage/disposal/new')
  await expect(page.getByRole('heading', { level: 1, name: '폐기 등록' })).toBeVisible()
  await mobileFill(page, lot, '30', '실연동 대표 폐기', 1)
  await page.getByRole('button', { name: '폐기 승인 요청', exact: true }).click()
  await expect(page.getByText('폐기 승인을 요청했습니다.')).toBeVisible()
  const t = await balanceOf(request, 'OWNER')
  const mine = t.items.filter((x) => x.txn_type === 'DISPOSAL' && num(x.txn_qty) === 30)
  expect(mine).toHaveLength(1)
  ownTxn = mine[0].inventory_txn_id
  expect(t.balance).toBe(1000)
  expect(t.pending).toBe(130)

  // the approval list does not even contain the own request; the deep link shows it, disabled with the reason
  await goInApp(page, `/storage/disposals?lot=${lot}&txn=${ownTxn}`)
  await expect(page.getByRole('heading', { level: 1, name: '폐기 승인' })).toBeVisible()
  const detail = region(page, '폐기 승인 상세')
  await expect(detail).toBeVisible()
  await expect(pendingRow(page, 'L-DISP').filter({ hasText: '실연동 대표 폐기' })).toHaveCount(0)
  await expect(detail.getByRole('button', { name: '승인', exact: true })).toBeDisabled()
  await expect(detail.getByRole('button', { name: '반려', exact: true })).toBeDisabled()
  await expect(detail).toContainText('본인 등록 건은 승인할 수 없습니다')
  // the server says the same
  const a = await apiAs(request, 'OWNER', 'POST', `/inventory-txns/${ownTxn}/approve`, {}, { 'Idempotency-Key': 'a1b2c3d4-0000-4000-8000-000000000002' })
  expect(a.status).toBe(403)
  const r = await apiAs(request, 'OWNER', 'POST', `/inventory-txns/${ownTxn}/reject`, { reason: 'x' }, { 'Idempotency-Key': 'a1b2c3d4-0000-4000-8000-000000000003' })
  expect(r.status).toBe(403)
  expect(seen.filter((s) => /approve|reject/.test(s))).toEqual([]) // the screen sent nothing
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 관리자가 대표의 요청을 승인하면 요청 키 1개로 한 번만 차감되고, 같은 키의 재전송은 같은 응답이다', async ({ page, request }) => {
  const seen: string[] = []
  const keys: string[] = []
  page.on('request', (q) => {
    if (q.method() === 'POST' && /\/inventory-txns\/.+\/(approve|reject)/.test(q.url())) keys.push(q.headers()['idempotency-key'] ?? '')
  })
  writes(page, seen)
  await loginAs(page, 'MANAGER', '/storage/disposals')
  await expect(page.getByRole('heading', { level: 1, name: '폐기 승인' })).toBeVisible()
  const row = pendingRow(page, 'L-DISP').filter({ hasText: '실연동 대표 폐기' })
  await expect(row).toBeVisible()
  await expect(row.getByRole('cell').nth(4)).toHaveText('다른 사용자')
  await row.getByRole('button').first().click()
  const md = region(page, '폐기 승인 상세')
  await expect(md.getByRole('heading', { level: 2 })).toContainText('L-DISP')
  await expect(md.getByRole('img')).toHaveCount(1)
  await expect(md.getByRole('button', { name: '승인', exact: true })).toBeEnabled()
  await md.getByRole('button', { name: '승인', exact: true }).dblclick()
  await expect(page.getByRole('status').filter({ hasText: '폐기를 승인했습니다.' })).toBeVisible()
  expect(seen.filter((s) => /approve/.test(s))).toEqual(['POST /inventory-txns/:id/approve 200'])
  expect(keys).toHaveLength(1)
  expect(keys[0]).toMatch(uuid4)
  const after = await balanceOf(request, 'OWNER')
  expect(after.balance).toBe(970) // 1,000 - 30, once
  expect(after.pending).toBe(100)
  const replay = await apiAs(request, 'MANAGER', 'POST', `/inventory-txns/${ownTxn}/approve`, {}, { 'Idempotency-Key': keys[0] })
  expect(replay.status).toBe(200)
  expect((await balanceOf(request, 'OWNER')).balance).toBe(970)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 대표가 작업자 요청에 PC 사진을 더하고 반려(사유 필수) → 재고 유지·결정된 건 재승인은 서버 409', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/storage/disposals?lot=${lot}&txn=${workerTxn}`)
  await expect(page.getByRole('heading', { level: 1, name: '폐기 승인' })).toBeVisible()
  const d = region(page, '폐기 승인 상세')
  await expect(d.getByRole('heading', { level: 2 })).toContainText('L-DISP')
  await expect(d).toContainText('실연동 곰팡이')
  await expect(d.locator('dd').filter({ hasText: /^970kg/ })).toBeVisible()
  await expect(d.getByRole('img')).toHaveCount(2)
  await d.getByRole('button', { name: '사진 보기·추가', exact: true }).click()
  const dlg = page.getByRole('dialog', { name: '증빙 사진' })
  await expect(dlg.getByRole('img')).toHaveCount(2)
  await dlg.getByLabel('사진 파일', { exact: true }).setInputFiles(png('pc.png'))
  await dlg.getByLabel('사진 설명', { exact: true }).fill('실연동 PC 추가 사진')
  await dlg.getByRole('button', { name: '사진 추가', exact: true }).click()
  await expect(dlg.getByRole('status')).toContainText('사진을 추가했습니다.')
  await expect(dlg.getByRole('img')).toHaveCount(3)
  await page.keyboard.press('Escape')
  const withPc = await balanceOf(request, 'OWNER')
  const wd = withPc.items.find((x) => x.inventory_txn_id === workerTxn)!
  expect(wd.evidence_photos!.map((p) => p.upload_channel).sort()).toEqual(['MOBILE', 'MOBILE', 'PC'])

  await d.getByRole('button', { name: '반려', exact: true }).click()
  const rf = page.getByRole('form', { name: '폐기 반려', exact: true })
  await rf.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(rf.getByText('반려 사유를 입력해 주세요.')).toBeVisible()
  expect(seen.filter((s) => /reject/.test(s))).toEqual([])
  await rf.getByLabel('반려 사유', { exact: true }).fill('실연동 시험 반려')
  await rf.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '폐기를 반려했습니다.' })).toBeVisible()
  expect(seen.filter((s) => /reject/.test(s))).toEqual(['POST /inventory-txns/:id/reject 200'])
  const rej = await balanceOf(request, 'OWNER')
  expect(rej.balance).toBe(970)
  expect(rej.pending).toBe(0)
  expect(rej.items.find((x) => x.inventory_txn_id === workerTxn)!.approval_status).toBe('REJECTED')
  const again = await apiAs(request, 'OWNER', 'POST', `/inventory-txns/${workerTxn}/approve`, {}, { 'Idempotency-Key': 'a1b2c3d4-0000-4000-8000-000000000004' })
  expect(again.status).toBe(409)
})

test('real: 작업자의 두 번째 폐기 요청(모바일)', async ({ page }) => {
  await loginAs(page, 'WORKER', '/m/storage/disposal/new')
  await expect(page.getByRole('heading', { level: 1, name: '폐기 등록' })).toBeVisible()
  await mobileFill(page, lot, '70', '실연동 두 번째 폐기', 1)
  await page.getByRole('button', { name: '폐기 승인 요청', exact: true }).click()
  await expect(page).toHaveURL(/\/m\/home$/)
})

test('real: 대표가 두 번째 요청을 승인 → 잔량·손실 현황은 서버 값(반려된 폐기는 손실이 아니다)', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'OWNER', '/storage/disposals')
  await expect(page.getByRole('heading', { level: 1, name: '폐기 승인' })).toBeVisible()
  const row = pendingRow(page, 'L-DISP').filter({ hasText: '실연동 두 번째 폐기' })
  await expect(row).toBeVisible()
  await row.getByRole('button').first().click()
  const d = region(page, '폐기 승인 상세')
  await d.getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '재고가 70kg 줄었습니다' })).toBeVisible()
  const done = await balanceOf(request, 'OWNER')
  expect(done.balance).toBe(900) // 970 - 70
  await page.getByRole('link', { name: '저장 로트 화면에서 잔량·손실 현황 보기' }).click()
  await expect(region(page, '저장 로트').getByRole('row').filter({ hasText: 'L-DISP' }).getByRole('cell').nth(4)).toHaveText('900')
  const truth = await apiAs(request, 'OWNER', 'GET', `/crop-cycles/${encodeURIComponent(ids.cycle)}/storage-loss`)
  expect(num(truth.body.storage_loss_qty)).toBe(100) // 30 + 70 approved; the rejected 100 is no loss
  await expect(region(page, '저장 손실 현황')).toContainText('100kg')
  await expect(region(page, '저장 손실 현황')).toContainText('승인 폐기 100kg')
})
