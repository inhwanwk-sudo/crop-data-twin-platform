// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04
// The OFFLINE skeleton cases of the storage FRs ("모바일 — 네트워크 불안정 시 입력 보존·재시도"). Lot entries, stock events, transfers and disposal requests are ONLINE ONLY
// (ADR-0065: growth, pest, disaster and disposal registrations are never queued; the storage screens say "오프라인: PC 미지원" / "온라인 전용"). So "input kept, no duplicate" means:
// (1) with no connection the save button is blocked with the reason and everything typed (photos included) stays, (2) a dead network or a lost answer during the save keeps the
// input and offers a retry, (3) the retry creates exactly ONE record (the screen first looks for the record an unanswered attempt may have stored). There is no outbox for stock
// events: that is the "해당 없음" part of the case wording (see RESULT). Every test runs in the desktop and the 390px project.
// MOCK MODE (support/fakeStorage.ts): `page.context().setOffline()` = no connection at all; `fake.offline` = the storage API fails like a dead network; `loseNextWriteResponse` =
// the server processed the write but its answer never arrived.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, LOT_A, LOT_B, ME, P_OTHER } from './support/fakeStorage'
import {
  APPROVAL, DETAIL, LIST, MOBILE, approvalDetail, approvalReady, approvePosts, detailReady, disposalPosts, enter, entryForm, fillDisposal, form, listReady, lotPosts, lotRow, mobileReady,
  openPending, region, requestButton, transferPosts, txnPosts,
} from './support/helpers'

const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'

// ---- FR-STORE-01: lot entry --------------------------------------------------------------------------------------------------
test('TC-FR-STORE-01-10-E2E: 연결이 없으면 입고 입력은 유지되고 저장은 사유와 함께 막히며, 복구 후 한 번만 전송된다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(lotRow(page, 'LOT-A')).toBeVisible()
  const f = entryForm(page)
  await page.context().setOffline(true)
  await f.getByLabel('로트코드', { exact: true }).fill('L-OFF')
  await f.getByLabel('입고량(kg)', { exact: true }).fill('77')
  const save = f.getByRole('button', { name: '입고 등록', exact: true })
  await expect(save).toBeDisabled()
  await expect(f.getByRole('status').filter({ hasText: '연결이 없어' })).toContainText(offlineReason)
  await expect(save).toHaveAttribute('aria-describedby', /.+/)
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveValue('77')
  expect(lotPosts(fake)).toEqual([]) // nothing queued, nothing sent
  await page.context().setOffline(false)
  await expect(save).toBeEnabled()
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveValue('77')
  await save.click()
  await expect(lotRow(page, 'L-OFF')).toBeVisible()
  expect(lotPosts(fake)).toHaveLength(1)
  expect(fake.lots.filter((l) => l.lot_code === 'L-OFF')).toHaveLength(1)
})

test('TC-FR-STORE-01-10-E2E (unstable): 입고 저장 중 네트워크 오류 → 입력 유지, 다시 시도 → 응답이 유실돼도 로트는 한 개만 생긴다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(lotRow(page, 'LOT-A')).toBeVisible()
  const f = entryForm(page)
  await f.getByLabel('입고량(kg)', { exact: true }).fill('55')
  await f.getByLabel('위치', { exact: true }).fill('창고 불안정')
  const before = fake.lots.length
  fake.offline = true
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
  await expect(page.getByRole('alert')).toContainText('입력한 내용은 그대로')
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveValue('55')
  await expect(f.getByLabel('위치', { exact: true })).toHaveValue('창고 불안정')
  expect(fake.lots).toHaveLength(before)
  // the server stores the lot but its answer is lost: the screen offers the retry again, and the retry finds the stored lot instead of creating a second one
  fake.offline = false
  fake.loseNextWriteResponse = true
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
  expect(fake.lots).toHaveLength(before + 1)
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('status').filter({ hasText: '저장 로트를 입고했습니다.' })).toBeVisible()
  expect(fake.lots).toHaveLength(before + 1) // still exactly one
  expect(fake.lots.filter((l) => l.created_by === ME && l.location === '창고 불안정')).toHaveLength(1)
  expect(lotPosts(fake)).toHaveLength(2) // the dead one + the one whose answer was lost; the retry sent nothing new
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveValue('')
  expect(await seriousA11yViolations(page)).toEqual([])
})

// ---- FR-STORE-02: events and transfers -----------------------------------------------------------------------------------------
test('TC-FR-STORE-02-12-E2E: 연결이 없으면 사건·이동 입력은 유지되고 저장은 사유와 함께 막히며, 복구 후 한 번만 전송된다', async ({ page }) => {
  const fake = await enter(page, DETAIL(LOT_B), 'FARM_OWNER')
  await detailReady(page)
  const ev = form(page, '재고 사건 등록')
  const tr = form(page, '이동 등록')
  await page.context().setOffline(true)
  await ev.getByRole('radio', { name: '감모', exact: true }).check()
  await ev.getByLabel('수량(kg)', { exact: true }).fill('12')
  await ev.getByLabel('사유', { exact: true }).fill('오프라인 감모')
  await tr.getByLabel('도착 로트', { exact: true }).selectOption(LOT_A)
  await tr.getByLabel('이동 수량(kg)', { exact: true }).fill('8')
  await tr.getByLabel('이동 사유', { exact: true }).fill('오프라인 이동')
  for (const [f, name] of [[ev, '사건 등록'], [tr, '이동 등록']] as const) {
    await expect(f.getByRole('button', { name, exact: true })).toBeDisabled()
    await expect(f.getByRole('status').filter({ hasText: '연결이 없어' })).toContainText(offlineReason)
  }
  await expect(ev.getByLabel('수량(kg)', { exact: true })).toHaveValue('12')
  await expect(tr.getByLabel('이동 사유', { exact: true })).toHaveValue('오프라인 이동')
  expect(txnPosts(fake)).toEqual([])
  expect(transferPosts(fake)).toEqual([])
  await page.context().setOffline(false)
  await ev.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '재고 사건을 기록했습니다.' })).toBeVisible()
  await tr.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '이동을 기록했습니다.' })).toBeVisible()
  expect(txnPosts(fake)).toHaveLength(1)
  expect(transferPosts(fake)).toHaveLength(1)
  expect(fake.balanceOf(LOT_B)).toBe(500) // 520 - 12 - 8, each once
})

test('TC-FR-STORE-02-12-E2E (unstable): 사건 저장 중 오류 → 같은 입력을 다시 보내면 한 번만 반영, 응답이 유실된 이동도 다시 시도해 두 번 기록되지 않는다', async ({ page }) => {
  const fake = await enter(page, DETAIL(LOT_B), 'FARM_OWNER')
  await detailReady(page)
  const ev = form(page, '재고 사건 등록')
  await ev.getByRole('radio', { name: '감모', exact: true }).check()
  await ev.getByLabel('수량(kg)', { exact: true }).fill('15')
  await ev.getByLabel('사유', { exact: true }).fill('불안정 감모')
  fake.offline = true
  await ev.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
  await expect(ev.getByLabel('수량(kg)', { exact: true })).toHaveValue('15')
  await expect(ev.getByLabel('사유', { exact: true })).toHaveValue('불안정 감모')
  expect(fake.balanceOf(LOT_B)).toBe(520)
  fake.offline = false
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('status').filter({ hasText: '재고 사건을 기록했습니다.' })).toBeVisible()
  expect(fake.balanceOf(LOT_B)).toBe(505)
  expect(txnPosts(fake)).toHaveLength(2) // the dead attempt + the retry
  expect(txnPosts(fake)[1].body).toEqual(txnPosts(fake)[0].body) // the same input, resent unchanged
  // a transfer whose answer is lost: the retry finds the stored transfer
  const tr = form(page, '이동 등록')
  await tr.getByLabel('도착 로트', { exact: true }).selectOption(LOT_A)
  await tr.getByLabel('이동 수량(kg)', { exact: true }).fill('9')
  await tr.getByLabel('이동 사유', { exact: true }).fill('유실 이동')
  fake.loseNextWriteResponse = true
  await tr.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
  expect(fake.balanceOf(LOT_B)).toBe(496) // the server did it
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('status').filter({ hasText: '이동을 기록했습니다.' })).toBeVisible()
  expect(fake.balanceOf(LOT_B)).toBe(496) // not 487
  expect(transferPosts(fake)).toHaveLength(1)
  expect(fake.txns.filter((t) => t.txn_type === 'TRANSFER' && t.created_by === ME && t.reason === '유실 이동')).toHaveLength(2) // departure + arrival, once
  expect(await seriousA11yViolations(page)).toEqual([])
})

// ---- FR-STORE-03: loss card read ---------------------------------------------------------------------------------------------
test('TC-FR-STORE-03-06-E2E: 손실 현황 조회 — 끊기면 마지막 목록·카드가 남고 다시 조회로 복구되며, 처음부터 끊겨 있으면 안내와 다시 조회가 나온다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(region(page, '저장 손실 현황')).toContainText('180kg')
  await expect(lotRow(page, 'LOT-A')).toBeVisible()
  fake.offline = true
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('연결이 불안정해 조회하지 못했습니다')
  await expect(lotRow(page, 'LOT-A')).toBeVisible() // the last list stays
  await expect(region(page, '저장 손실 현황')).toContainText('180kg') // and the last card
  fake.offline = false
  await page.getByRole('alert').getByRole('button', { name: '다시 조회' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
  await expect(region(page, '저장 손실 현황')).toContainText('180kg')
  // dead from the start
  fake.offline = true
  await page.getByLabel('작형', { exact: true }).selectOption('')
  await page.getByLabel('작형', { exact: true }).selectOption(C1)
  await expect(page.getByRole('alert')).toContainText('연결이 불안정해 조회하지 못했습니다')
  fake.offline = false
  await page.getByRole('alert').getByRole('button', { name: '다시 조회' }).click()
  await expect(lotRow(page, 'LOT-A')).toBeVisible()
  await expect(region(page, '저장 손실 현황')).toContainText('180kg')
  expect(await seriousA11yViolations(page)).toEqual([])
})

// ---- FR-STORE-04: mobile disposal request --------------------------------------------------------------------------------------
test('TC-FR-STORE-04-17-E2E: 연결이 없으면 폐기 입력(사진 포함)은 유지되고 승인 요청은 사유와 함께 막히며, 복구 후 한 번만 전송된다', async ({ page }) => {
  const fake = await enter(page, MOBILE, 'FIELD_WORKER')
  await mobileReady(page)
  await page.context().setOffline(true)
  await fillDisposal(page, { qty: '33', reason: '오프라인 폐기', photos: 2 })
  await expect(requestButton(page)).toBeDisabled()
  const status = page.getByRole('status').filter({ hasText: '연결이 없어' })
  await expect(status).toContainText(offlineReason)
  await expect(requestButton(page)).toHaveAttribute('aria-describedby', /.+/) // the reason is wired to the disabled button
  await expect(page.getByLabel('폐기수량(kg)', { exact: true })).toHaveValue('33')
  await expect(page.getByLabel('폐기사유', { exact: true })).toHaveValue('오프라인 폐기')
  await expect(page.getByText('증빙사진 2/5장')).toBeVisible()
  expect(disposalPosts(fake)).toEqual([])
  await page.context().setOffline(false)
  await expect(requestButton(page)).toBeEnabled()
  await expect(page.getByLabel('폐기수량(kg)', { exact: true })).toHaveValue('33')
  await requestButton(page).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(disposalPosts(fake)).toHaveLength(1)
  expect(disposalPosts(fake)[0].files).toHaveLength(2)
  expect(fake.txns.filter((t) => t.txn_type === 'DISPOSAL' && t.created_by === ME && t.reason === '오프라인 폐기')).toHaveLength(1)
})

test('TC-FR-STORE-04-17-E2E (unstable): 요청 중 네트워크 오류 → 입력·사진 유지, 다시 시도 → 응답이 유실돼도 폐기 요청은 한 건만 생긴다', async ({ page }) => {
  const fake = await enter(page, MOBILE, 'FIELD_WORKER')
  await mobileReady(page)
  await fillDisposal(page, { qty: '21', reason: '불안정 폐기', photos: 3 })
  const mine = () => fake.txns.filter((t) => t.txn_type === 'DISPOSAL' && t.created_by === ME && t.reason === '불안정 폐기')
  fake.offline = true
  await requestButton(page).click()
  await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
  await expect(page.getByRole('alert')).toContainText('입력한 내용은 그대로')
  await expect(page.getByLabel('폐기수량(kg)', { exact: true })).toHaveValue('21')
  await expect(page.getByText('증빙사진 3/5장')).toBeVisible()
  expect(mine()).toHaveLength(0)
  fake.offline = false
  fake.loseNextWriteResponse = true
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
  expect(mine()).toHaveLength(1) // the server stored it, the answer was lost
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(mine()).toHaveLength(1) // still exactly one
  expect(disposalPosts(fake)).toHaveLength(2) // the dead one + the stored one; the retry sent nothing new
  expect(fake.balanceOf(LOT_A)).toBe(710)
})

test('TC-FR-STORE-04-17-E2E: 승인 화면(PC)에서도 연결이 끊기면 입력(반려 사유·사진 설명)이 남고, 다시 시도한 승인은 같은 키로 한 번만 처리된다', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_OWNER')
  await approvalReady(page)
  await openPending(page, 'LOT-A', '100')
  const d = approvalDetail(page)
  await d.getByRole('button', { name: '반려', exact: true }).click()
  const f = form(page, '폐기 반려')
  await f.getByLabel('반려 사유', { exact: true }).fill('연결 끊김 중 입력')
  fake.offline = true
  await f.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('응답을 받지 못했습니다')
  await expect(f.getByLabel('반려 사유', { exact: true })).toHaveValue('연결 끊김 중 입력')
  fake.offline = false
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('status').filter({ hasText: '폐기를 반려했습니다.' })).toBeVisible()
  expect(fake.txns.find((t) => t.inventory_txn_id === P_OTHER)!.approval_status).toBe('REJECTED')
  expect(approvePosts(fake)).toEqual([])
})
