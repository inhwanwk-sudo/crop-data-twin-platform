// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04 FR-AUTH-04
// SCR-STORE-01 저장 로트 목록·입고·손실 현황 (PC), SCR-STORE-02 로트 상세·재고 사건·이동 (PC), SCR-STORE-03 폐기 승인 (PC), SCR-STORE-M-01 폐기 등록 (mobile).
// Spec: screen design Extended v1.15 + API Extended v1.10 section 5; backend WO-407 / WO-408 (qa-reviewed in QA-WO-416). MOCK MODE (support/fakeStorage.ts follows the real
// behaviour in RESULT-WO-407 / RESULT-WO-408); the real-backend run is storage/real/*.real.ts. Every test runs in the desktop and the 390px project.
// Rules proven here: the balance on screen is the SERVER's sum of events (never added up in the page), the pending disposal quantity is shown apart from it, an event row has no
// edit / delete (a correction is an ADJUSTMENT), a disposal needs 1..5 photos and the requester cannot approve it, an approve / reject is one Idempotency-Key per intent.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, sidebar } from '../menu/support/helpers'
import { C1, C2, LOT_A, LOT_B, LOT_C2, LOT_CLOSED, LOT_MINE, ME, P_CLOSED, P_FULL, P_OTHER, P_OWN, P_PC3, P_SHORT, TODAY as T } from './support/fakeStorage'
import {
  APPROVAL, DETAIL, LIST, MOBILE, albumInput, approvalDetail, approvalReady, approvePosts, decidePosts, detailReady, disposalPosts, enter, entryForm, eventRow, fillDisposal, form,
  goInApp, listReady, lotCancels, lotPatches, lotPosts, lotRow, mobileReady, openPending, pendingRow, photoPosts, pickCycle, pngs, region, rejectPosts, requestButton, summaryBalance, transferPosts,
  txnPosts,
} from './support/helpers'

const CLOSED_GUIDE = /마감된 월|마감된 기간/

// ====================================================================================================================
// SCR-STORE-01
// ====================================================================================================================
test('TC-FR-STORE-01-08-E2E: 사이드바 저장 관리 → 작형을 골라야 로트가 보이고, 잔량과 승인 대기 폐기량은 서버 값이 별도 열로 표시된다', async ({ page }) => {
  const fake = await enter(page, '/forbidden', 'FARM_OWNER')
  await expandAllGroups(page)
  await sidebar(page).getByRole('link', { name: '저장 관리' }).click()
  await listReady(page)
  await expect(page.getByText('작형을 선택하면 저장 로트를 볼 수 있습니다.')).toBeVisible()
  // the cycle is required (HG-07): the entry form waits for it and says why
  await expect(entryForm(page).getByLabel('입고량(kg)', { exact: true })).toBeDisabled()
  await expect(entryForm(page).getByRole('button', { name: '입고 등록', exact: true })).toBeDisabled()
  await expect(entryForm(page)).toContainText('작형을 먼저 선택해 주세요.')
  expect(fake.calls.filter((c) => c.startsWith('GET /storage-lots'))).toEqual([]) // nothing is read before a cycle is chosen

  await pickCycle(page)
  const head = region(page, '저장 로트').getByRole('columnheader')
  await expect(head).toHaveText(['로트코드', '위치', '입고일', '입고량(kg)', '잔량(kg)', '승인 대기 폐기량(kg)', '작업'])
  const a = lotRow(page, 'LOT-A').getByRole('cell')
  await expect(a.nth(1)).toHaveText('창고 A')
  await expect(a.nth(3)).toHaveText('1,000')
  await expect(a.nth(4)).toHaveText('710') // 1000 - 200 out - 50 loss - 30 approved disposal - 20 transferred + 10 adjusted; the pending 112 is NOT in it
  await expect(a.nth(5)).toHaveText('112')
  await expect(lotRow(page, 'LOT-ZERO').getByRole('cell').nth(4)).toHaveText('0')
  await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)

  // 잔량 있는 로트만 (HG-09)
  await page.getByLabel('잔량 있는 로트만 보기').check()
  await expect(lotRow(page, 'LOT-ZERO')).toHaveCount(0)
  await expect(lotRow(page, 'LOT-A')).toHaveCount(1)
  await page.getByLabel('잔량 있는 로트만 보기').uncheck()
  await expect(lotRow(page, 'LOT-ZERO')).toHaveCount(1)
  expect(fake.calls.filter((c) => c === 'GET /storage-lots').length).toBeGreaterThan(0)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-01-08-E2E: 입고 등록 — 작형 필수, 로트코드를 비우면 서버가 부여한다는 안내, 본문에 로트코드가 없고, 새 로트가 서버 부여 코드로 보인다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(region(page, '저장 로트').getByRole('row').nth(1)).toBeVisible()
  const f = entryForm(page)
  await expect(f).toContainText('비우면 서버가 로트 코드를 자동으로 부여합니다')
  await expect(f).toContainText(C1)
  // client checks: nothing is sent
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(f.getByText('입고량을 입력해 주세요.')).toBeVisible()
  await f.getByLabel('입고량(kg)', { exact: true }).fill('0')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(f.getByText('입고량은 0보다 커야 합니다.')).toBeVisible()
  await f.getByLabel('입고량(kg)', { exact: true }).fill('12ab')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(f.getByText('입고량은 숫자로 입력해 주세요.')).toBeVisible()
  expect(lotPosts(fake)).toEqual([])
  // a valid entry: the date defaults to today, the unit to kg
  await expect(f.getByLabel('입고일', { exact: true })).toHaveValue(T)
  await expect(f.getByLabel('단위', { exact: true })).toHaveValue('kg')
  await f.getByLabel('입고량(kg)', { exact: true }).fill('300')
  await f.getByLabel('위치', { exact: true }).fill('창고 G')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '저장 로트를 입고했습니다.' })).toBeVisible()
  expect(lotPosts(fake)).toHaveLength(1)
  expect(lotPosts(fake)[0].body).toEqual({ crop_cycle_id: C1, initial_qty: 300, location: '창고 G', unit: 'kg', stored_at: T }) // no lot_code key: the server assigns it
  await expect(lotRow(page, 'LOT-20271020-001')).toBeVisible()
  await expect(lotRow(page, 'LOT-20271020-001').getByRole('cell').nth(4)).toHaveText('300')
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveValue('') // cleared after a save
  // a typed code is sent as typed and a duplicate is a 409 the screen explains (the input stays)
  await f.getByLabel('로트코드', { exact: true }).fill('LOT-A')
  await f.getByLabel('입고량(kg)', { exact: true }).fill('10')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('이미 사용 중')
  await expect(f.getByLabel('로트코드', { exact: true })).toHaveValue('LOT-A')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-01-08-E2E: 입고 한도를 넘으면 409 안내(남은 입고 가능 수량)가 필드 옆에 나오고 입력은 그대로 남는다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(region(page, '저장 로트').getByRole('row').nth(1)).toBeVisible()
  const f = entryForm(page)
  await expect(f).toContainText('입고 가능 수량') // the rule is explained up front
  await f.getByLabel('입고량(kg)', { exact: true }).fill('4000') // room is 5000 - 1850 already stored = 3150
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('입고 한도를 넘습니다')
  await expect(f.getByText(/남은 입고 가능 수량 3150/)).toBeVisible()
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveValue('4000')
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveAttribute('aria-invalid', 'true')
  expect(lotPosts(fake)).toHaveLength(1)
  expect(fake.lots.filter((l) => l.created_by === ME)).toHaveLength(1) // only the seeded own lot
})

test('TC-FR-STORE-01-08-E2E: 첫 로트 입고는 확인창이 먼저 뜨고(돌아가기면 전송 없음), 확인해야 전송된다', async ({ page }) => {
  const fake = await enter(page, '/forbidden', 'FARM_OWNER')
  fake.lots.splice(fake.lots.findIndex((l) => l.storage_lot_id === LOT_C2), 1) // a cycle without any lot
  fake.txns = fake.txns.filter((t) => t.storage_lot_id !== LOT_C2)
  await goInApp(page, `${LIST}?cycle=${C2}`)
  await listReady(page)
  await expect(page.getByText('선택한 작형에 등록된 저장 로트가 없습니다.')).toBeVisible()
  const f = entryForm(page)
  await f.getByLabel('입고량(kg)', { exact: true }).fill('100')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  const dlg = page.getByRole('dialog', { name: '첫 로트 입고 확인' })
  await expect(dlg).toContainText('이후 이 작형의 판매는 로트 배분 방식으로 바뀝니다')
  await dlg.getByRole('button', { name: '돌아가기', exact: true }).click()
  await expect(dlg).toHaveCount(0)
  expect(lotPosts(fake)).toEqual([])
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await page.getByRole('dialog', { name: '첫 로트 입고 확인' }).getByRole('button', { name: '확인하고 입고', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '저장 로트를 입고했습니다.' })).toBeVisible()
  expect(lotPosts(fake)).toHaveLength(1)
  expect(lotPosts(fake)[0].body).toMatchObject({ crop_cycle_id: C2, initial_qty: 100 })
  // the second lot of the cycle needs no confirmation
  await f.getByLabel('입고량(kg)', { exact: true }).fill('50')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(page.getByRole('dialog', { name: '첫 로트 입고 확인' })).toHaveCount(0)
  await expect.poll(() => lotPosts(fake).length).toBe(2)
})

test('TC-FR-STORE-01-08-E2E: 로트 정정은 로트코드·위치와 사유만 — 수량은 비활성+안내, 바뀐 내용만 전송, 사유 필수', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(region(page, '저장 로트').getByRole('row').nth(1)).toBeVisible()
  await lotRow(page, 'LOT-B').getByRole('button', { name: '정정', exact: true }).click()
  const f = form(page, '저장 로트 정정')
  await expect(f.getByLabel('입고량(정정 불가)', { exact: true })).toBeDisabled()
  await expect(f.getByLabel('입고량(정정 불가)', { exact: true })).toHaveValue('500')
  await expect(f).toContainText('수량은 정정할 수 없습니다')
  await expect(f).toContainText('조정')
  await expect(f.getByLabel('로트코드', { exact: true })).toHaveValue('LOT-B')
  // nothing changed -> told, nothing sent
  await f.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('바뀐 내용이 없습니다')
  // changed but no reason
  await f.getByLabel('위치', { exact: true }).fill('냉장 창고 2')
  await f.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
  expect(lotPatches(fake)).toEqual([])
  await f.getByLabel('정정 사유', { exact: true }).fill('보관 위치 변경')
  await f.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '저장 로트를 정정했습니다.' })).toBeVisible()
  expect(lotPatches(fake)).toHaveLength(1)
  expect(lotPatches(fake)[0].body).toEqual({ location: '냉장 창고 2', reason: '보관 위치 변경' }) // only what changed + the reason; never a quantity
  await expect(lotRow(page, 'LOT-B').getByRole('cell').nth(1)).toHaveText('냉장 창고 2')
  await expect(lotRow(page, 'LOT-B').getByRole('cell').nth(3)).toHaveText('500') // the quantity did not move
  // a duplicate code is a 409 the screen explains; the form stays open with the input
  await lotRow(page, 'LOT-B').getByRole('button', { name: '정정', exact: true }).click()
  await f.getByLabel('로트코드', { exact: true }).fill('LOT-A')
  await f.getByLabel('정정 사유', { exact: true }).fill('코드 변경')
  await f.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('이미 사용 중')
  await expect(f.getByLabel('로트코드', { exact: true })).toHaveValue('LOT-A')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-01-08-E2E: 저장 로트 취소는 사유 필수, 입고 외 사건이 있으면 서버 409를 안내하고 목록은 그대로, 입고만 있는 로트는 취소된다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(region(page, '저장 로트').getByRole('row').nth(1)).toBeVisible()
  // register a lot with only its INBOUND event
  await entryForm(page).getByLabel('로트코드', { exact: true }).fill('L-NEW')
  await entryForm(page).getByLabel('입고량(kg)', { exact: true }).fill('100')
  await entryForm(page).getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(lotRow(page, 'L-NEW')).toBeVisible()
  // a lot with other events: the server refuses, the screen explains
  await lotRow(page, 'LOT-A').getByRole('button', { name: '저장 로트 취소', exact: true }).click()
  const f = form(page, '저장 로트 취소')
  await f.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(f.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
  expect(lotCancels(fake)).toEqual([])
  await f.getByLabel('취소 사유', { exact: true }).fill('잘못 등록')
  await f.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('입고 외 재고 사건')
  await expect(lotRow(page, 'LOT-A')).toBeVisible()
  expect(lotCancels(fake)).toHaveLength(1)
  // the INBOUND-only lot is cancelled: it leaves the list, a status tells, the body is {reason}
  await lotRow(page, 'L-NEW').getByRole('button', { name: '저장 로트 취소', exact: true }).click()
  await f.getByLabel('취소 사유', { exact: true }).fill('중복 등록')
  await f.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '저장 로트를 취소했습니다.' })).toBeVisible()
  await expect(lotRow(page, 'L-NEW')).toHaveCount(0)
  expect(lotCancels(fake)[1].body).toEqual({ reason: '중복 등록' })
  await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
})

test('TC-FR-STORE-01-08-E2E: 마감된 월의 입고는 409 — 재오픈 요청 절차로 안내(대표·관리자에게 링크)하고 입력은 유지된다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  const f = entryForm(page)
  await f.getByLabel('입고량(kg)', { exact: true }).fill('10')
  await f.getByLabel('입고일', { exact: true }).fill('2027-06-15')
  await f.getByRole('button', { name: '입고 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText(CLOSED_GUIDE)
  await expect(page.getByRole('alert').getByRole('link', { name: '재오픈 요청 작성' })).toBeVisible()
  await expect(f.getByLabel('입고량(kg)', { exact: true })).toHaveValue('10')
  expect(lotPosts(fake)).toHaveLength(1)
})

// ====================================================================================================================
// SCR-STORE-01 손실 현황 (FR-STORE-03)
// ====================================================================================================================
test('TC-FR-STORE-03-04-E2E: 저장 손실 현황 — 손실수량=감모+승인 폐기, 승인 대기 폐기량은 별도, 손실액·kg당 생산원가는 서버 값, 손익 화면 링크', async ({ page }) => {
  const fake = await enter(page, LIST, 'FARM_OWNER')
  await listReady(page)
  await expect(region(page, '저장 손실 현황')).toHaveCount(0) // no cycle, no card
  await pickCycle(page)
  const card = region(page, '저장 손실 현황')
  await expect(card).toBeVisible()
  await expect(card.getByText('손실수량(감모+승인 폐기)', { exact: true })).toBeVisible()
  await expect(card).toContainText('180kg') // 150 loss (50 + the 100 of LOT-ZERO) + 30 approved disposal
  await expect(card).toContainText('감모 150kg')
  await expect(card).toContainText('승인 폐기 30kg')
  await expect(card).toContainText('승인 대기 폐기량(손실에 포함되지 않음)')
  await expect(card).toContainText('725kg') // 112 + 600 + 10 + 3 pending, apart from the loss
  await expect(card).toContainText('154,800원') // server: 180 x 4,300,000 / 5,000
  await expect(card).toContainText('860원') // server: kg 당 생산원가
  await expect(card).toContainText('순이익에서 다시 차감하지 않습니다')
  await expect(card.getByRole('link', { name: '손익 화면에서 손실 요인 보기' })).toHaveAttribute('href', new RegExp(`/profit\\?crop_cycle_id=${C1}`))
  expect(fake.calls).toContain(`GET /crop-cycles/${C1}/storage-loss`)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-03-04-E2E: 로트 상세에서 감모를 기록한 뒤 목록으로 돌아오면 손실 현황이 서버 값으로 다시 계산돼 있다(화면에서 합산하지 않음)', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(region(page, '저장 손실 현황')).toContainText('180kg')
  await lotRow(page, 'LOT-B').getByRole('link', { name: '상세', exact: true }).click()
  await detailReady(page)
  const f = form(page, '재고 사건 등록')
  await f.getByRole('radio', { name: '감모', exact: true }).check()
  await f.getByLabel('수량(kg)', { exact: true }).fill('20')
  await f.getByLabel('사유', { exact: true }).fill('건조 감모')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '재고 사건을 기록했습니다.' })).toBeVisible()
  await page.getByRole('link', { name: '저장 로트 목록', exact: true }).click()
  await expect(region(page, '저장 로트').getByRole('row').nth(1)).toBeVisible()
  await expect(region(page, '저장 손실 현황')).toContainText('200kg') // 180 + 20, computed by the server
  await expect(lotRow(page, 'LOT-B').getByRole('cell').nth(4)).toHaveText('500')
  expect(fake.calls.filter((c) => c === `GET /crop-cycles/${C1}/storage-loss`).length).toBeGreaterThanOrEqual(2)
})

// ====================================================================================================================
// SCR-STORE-02
// ====================================================================================================================
test('TC-FR-STORE-02-10-E2E: 로트 상세 — 6유형 이력(폐기는 승인 상태·증빙), 잔량·승인 대기 폐기량 별도, 사건 행에 수정·삭제 없음', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'FARM_OWNER')
  await listReady(page)
  await expect(region(page, '저장 로트').getByRole('row').nth(1)).toBeVisible()
  await lotRow(page, 'LOT-A').getByRole('link', { name: '상세', exact: true }).click()
  await detailReady(page)
  await expect(page).toHaveURL(new RegExp(`/storage/lots/${LOT_A}`))
  const sum = region(page, '로트 요약')
  await expect(sum).toContainText('LOT-A')
  await expect(sum).toContainText(C1)
  await expect(sum.getByText('잔량', { exact: true })).toBeVisible()
  await expect(sum.locator('dd').filter({ hasText: /^710kg/ })).toBeVisible() // the server's balance
  await expect(sum.getByText('승인 대기 폐기량', { exact: true })).toBeVisible()
  await expect(sum.locator('dd').filter({ hasText: /^112kg/ })).toBeVisible()
  await expect(sum).toContainText('승인 전이라 잔량에 포함되지 않습니다')
  const hist = region(page, '재고 사건 이력')
  await expect(hist.getByRole('columnheader')).toHaveText(['유형', '수량(kg)', '일자', '사유', '승인 상태', '관련 판매건', '증빙', '작업'])
  await expect(hist.getByRole('row')).toHaveCount(11) // header + 10 events of LOT-A
  for (const label of ['입고', '출고', '감모', '폐기', '이동', '조정']) await expect(hist.getByRole('cell', { name: label, exact: true }).first()).toBeVisible()
  // effect of each type on the balance, as the server stores it
  await expect(eventRow(page, '건조 감모').getByRole('cell').nth(1)).toHaveText('-50')
  await expect(eventRow(page, '판매 배분').getByRole('cell').nth(1)).toHaveText('-200')
  await expect(eventRow(page, '실사 정정').getByRole('cell').nth(1)).toHaveText('+10')
  await expect(eventRow(page, '창고 정리').getByRole('cell').nth(1)).toHaveText('-20')
  // disposal: the approval state, the pending ones do not move the balance
  await expect(eventRow(page, '곰팡이').getByRole('cell').nth(4)).toHaveText('승인')
  await expect(eventRow(page, '곰팡이').getByRole('cell').nth(1)).toHaveText('-30')
  await expect(eventRow(page, '병해로 폐기').getByRole('cell').nth(4)).toHaveText('대기')
  await expect(eventRow(page, '병해로 폐기').getByRole('cell').nth(1)).toContainText('100')
  await expect(eventRow(page, '병해로 폐기').getByRole('cell').nth(1)).toContainText('잔량 미반영')
  await expect(eventRow(page, '오염').getByRole('cell').nth(4)).toHaveText('반려')
  // evidence photos of a disposal
  await eventRow(page, '병해로 폐기').getByRole('button', { name: '사진 보기', exact: true }).click()
  const dlg = page.getByRole('dialog', { name: '증빙 사진' })
  await expect(dlg.getByRole('img')).toHaveCount(2)
  await expect(dlg.getByRole('button', { name: '사진 추가' })).toHaveCount(0) // read-only here: the PC add lives on SCR-STORE-03
  await page.keyboard.press('Escape')
  await expect(dlg).toHaveCount(0)
  // related sale
  await expect(eventRow(page, '판매 배분').getByRole('link', { name: '판매건 보기' })).toHaveAttribute('href', /\/sales/)
  // immutable: no edit / delete / cancel button on any event row
  for (const name of [/수정/, /삭제/, /정정/, /^취소/]) await expect(hist.getByRole('button', { name })).toHaveCount(0)
  expect(fake.writes).toEqual([])
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-02-10-E2E: 상쇄 조정 — 입고·감모·조정 행에서만 열리고(나머지는 비활성+사유) 반대 수량이 채워지며, 조정은 사유 필수·음수 허용', async ({ page }) => {
  const fake = await enter(page, DETAIL(LOT_A), 'FARM_OWNER')
  await detailReady(page)
  const f = form(page, '재고 사건 등록')
  for (const [text, enabled] of [
    ['건조 감모', true],
    ['실사 정정', true],
    ['판매 배분', false],
    ['곰팡이', false],
    ['창고 정리', false],
  ] as const) {
    const b = eventRow(page, text).getByRole('button', { name: '상쇄 조정 등록', exact: true })
    if (enabled) await expect(b).toBeEnabled()
    else {
      await expect(b).toBeDisabled()
      await expect(b).toHaveAttribute('title', /.+/) // the reason
    }
  }
  await eventRow(page, '건조 감모').getByRole('button', { name: '상쇄 조정 등록', exact: true }).click()
  await expect(f.getByRole('radio', { name: '조정', exact: true })).toBeChecked()
  await expect(f.getByLabel('수량(kg)', { exact: true })).toHaveValue('50') // the opposite of the -50 loss
  await expect(f.getByLabel('수량(kg)', { exact: true })).toBeFocused()
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(f.getByText('사유를 입력해 주세요.')).toBeVisible()
  expect(txnPosts(fake)).toEqual([])
  await f.getByLabel('사유', { exact: true }).fill('감모 입력 오류 상쇄')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '재고 사건을 기록했습니다.' })).toBeVisible()
  expect(txnPosts(fake)).toHaveLength(1)
  expect(txnPosts(fake)[0].body).toEqual({ txn_type: 'ADJUSTMENT', txn_qty: 50, txn_date: T, reason: '감모 입력 오류 상쇄' })
  await expect(summaryBalance(page)).toContainText('760kg') // 710 + 50, from the server
  // a negative adjustment is allowed, zero is not
  await f.getByRole('radio', { name: '조정', exact: true }).check()
  await f.getByLabel('수량(kg)', { exact: true }).fill('0')
  await f.getByLabel('사유', { exact: true }).fill('x')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(f.getByText('조정 수량은 0이 아닌 수여야 합니다.')).toBeVisible()
  await f.getByLabel('수량(kg)', { exact: true }).fill('-5')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(summaryBalance(page)).toContainText('755kg')
  expect(txnPosts(fake)[1].body).toMatchObject({ txn_type: 'ADJUSTMENT', txn_qty: -5 })
})

test('TC-FR-STORE-02-10-E2E: 감모 등록 — 사유 필수, 음수·0 거부, 잔량을 넘으면 서버 409(부족 수량)가 수량 옆에 나오고 입력·잔량은 그대로', async ({ page }) => {
  const fake = await enter(page, DETAIL(LOT_B), 'FARM_MANAGER')
  await detailReady(page)
  const f = form(page, '재고 사건 등록')
  await expect(f.getByRole('radio')).toHaveCount(3) // 입고 · 감모 · 조정 (출고는 판매, 폐기는 모바일 화면)
  await expect(f).toContainText('출고는 판매 배분으로, 폐기는 폐기 등록(모바일) 화면에서')
  await f.getByRole('radio', { name: '감모', exact: true }).check()
  await f.getByLabel('수량(kg)', { exact: true }).fill('-3')
  await f.getByLabel('사유', { exact: true }).fill('x')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(f.getByText('수량은 0보다 커야 합니다.')).toBeVisible()
  await f.getByLabel('수량(kg)', { exact: true }).fill('20')
  await f.getByLabel('사유', { exact: true }).fill('')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(f.getByText('사유를 입력해 주세요.')).toBeVisible()
  expect(txnPosts(fake)).toEqual([])
  await f.getByLabel('사유', { exact: true }).fill('건조 감모')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '재고 사건을 기록했습니다.' })).toBeVisible()
  expect(txnPosts(fake)[0].body).toEqual({ txn_type: 'LOSS', txn_qty: 20, txn_date: T, reason: '건조 감모' })
  await expect(summaryBalance(page)).toContainText('500kg')
  await expect(eventRow(page, '건조 감모').getByRole('cell').nth(1)).toHaveText('-20')
  // more than the stock: the server's 409 with the missing quantity, next to the field
  await f.getByLabel('수량(kg)', { exact: true }).fill('9999')
  await f.getByLabel('사유', { exact: true }).fill('과다')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('부족 수량 9499')
  await expect(f.getByLabel('수량(kg)', { exact: true })).toHaveAttribute('aria-invalid', 'true')
  await expect(f.getByLabel('수량(kg)', { exact: true })).toHaveValue('9999')
  await expect(summaryBalance(page)).toContainText('500kg')
  expect(fake.txns.filter((t) => t.storage_lot_id === LOT_B && t.txn_type === 'LOSS')).toHaveLength(1)
})

test('TC-FR-STORE-02-10-E2E: 이동 — 같은 작형의 다른 로트만 고르고 사유 필수, 출발 잔량이 줄고, 다른 작형 422·잔량 부족 409는 안내만 나오고 입력이 남는다', async ({ page }) => {
  const fake = await enter(page, DETAIL(LOT_A), 'FARM_OWNER')
  await detailReady(page)
  const f = form(page, '이동 등록')
  const target = f.getByLabel('도착 로트', { exact: true })
  await expect(target.locator(`option[value="${LOT_B}"]`)).toBeAttached()
  await expect(target.locator(`option[value="${LOT_A}"]`)).toHaveCount(0) // not itself
  await expect(target.locator(`option[value="${LOT_C2}"]`)).toHaveCount(0) // not another cycle
  await f.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(f.getByText('도착 로트를 선택해 주세요.')).toBeVisible()
  await target.selectOption(LOT_B)
  await f.getByLabel('이동 수량(kg)', { exact: true }).fill('10')
  await f.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(f.getByText('이동 사유를 입력해 주세요.')).toBeVisible()
  expect(transferPosts(fake)).toEqual([])
  await f.getByLabel('이동 사유', { exact: true }).fill('창고 정리')
  await f.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '이동을 기록했습니다.' })).toBeVisible()
  expect(transferPosts(fake)[0].body).toEqual({ target_storage_lot_id: LOT_B, txn_qty: 10, txn_date: T, reason: '창고 정리' })
  await expect(summaryBalance(page)).toContainText('700kg')
  expect(fake.txns.filter((t) => t.txn_type === 'TRANSFER' && t.created_by === ME)).toHaveLength(2) // departure and arrival, written by the server in one transaction
  // more than the balance
  await f.getByLabel('이동 수량(kg)', { exact: true }).fill('5000')
  await f.getByLabel('이동 사유', { exact: true }).fill('과다')
  await f.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('부족 수량 4300')
  await expect(f.getByLabel('이동 수량(kg)', { exact: true })).toHaveValue('5000')
  // another cycle (a stale list): the server's 422 names the field
  fake.failNext = { status: 422, body: { error_code: 'UNPROCESSABLE', message: '같은 작형의 로트로만 이동할 수 있습니다', field_errors: [{ field: 'target_storage_lot_id', code: 'invalid_target', message: '같은 작형의 로트로만 이동할 수 있습니다' }], correlation_id: 'x' } }
  await f.getByLabel('이동 수량(kg)', { exact: true }).fill('1')
  await f.getByRole('button', { name: '이동 등록', exact: true }).click()
  await expect(f.getByText('같은 작형의 로트로만 이동할 수 있습니다')).toBeVisible()
  await expect(target).toHaveAttribute('aria-invalid', 'true')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-02-10-E2E: 마감된 월의 사건 기록은 409 — 재오픈 안내, 취소된·없는 로트는 안내 문구', async ({ page }) => {
  const fake = await enter(page, DETAIL(LOT_B), 'FARM_OWNER')
  await detailReady(page)
  const f = form(page, '재고 사건 등록')
  await f.getByRole('radio', { name: '감모', exact: true }).check()
  await f.getByLabel('수량(kg)', { exact: true }).fill('1')
  await f.getByLabel('일자', { exact: true }).fill('2027-06-20')
  await f.getByLabel('사유', { exact: true }).fill('마감 전 감모')
  await f.getByRole('button', { name: '사건 등록', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText(CLOSED_GUIDE)
  await expect(page.getByRole('alert').getByRole('link', { name: '재오픈 요청 작성' })).toBeVisible()
  expect(txnPosts(fake)).toHaveLength(1)
  await goInApp(page, DETAIL('70000000-0000-4000-8000-0000000000ff'))
  await expect(page.getByText('로트를 찾을 수 없습니다')).toBeVisible()
})

// ====================================================================================================================
// SCR-STORE-M-01 (mobile) and SCR-STORE-03 (PC)
// ====================================================================================================================
test('TC-FR-STORE-04-15-E2E: 모바일 폐기 등록 — 잔량 있는 로트만, 수량·사유·증빙 사진으로 승인 요청(멀티파트·MOBILE), 재고는 그대로, 승인 대기 안내 후 홈으로', async ({ page }) => {
  const fake = await enter(page, MOBILE, 'FIELD_WORKER')
  await mobileReady(page)
  const lots = page.getByLabel('로트', { exact: true })
  await expect(lots.locator(`option[value="${LOT_A}"]`)).toBeAttached()
  await expect(lots.locator('option', { hasText: 'LOT-ZERO' })).toHaveCount(0) // balance 0: not selectable
  await expect(lots.locator(`option[value="${LOT_C2}"]`)).toHaveCount(0) // not assigned to this worker
  await expect(page.getByLabel('폐기일', { exact: true })).toHaveValue(T)
  await lots.selectOption(LOT_A)
  await expect(page.locator('.st-ctx')).toContainText(C1) // cycle header of the chosen lot
  await expect(page.locator('.st-ctx')).toContainText('잔량 710kg')
  await fillDisposal(page, { qty: '40', reason: '곰팡이 발생', photos: 2 })
  await expect(page.getByText('증빙사진 2/5장')).toBeVisible()
  await requestButton(page).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(disposalPosts(fake)).toHaveLength(1)
  const w = disposalPosts(fake)[0]
  expect(w.key).toBe(`POST /storage-lots/${LOT_A}/disposals`)
  expect(w.body).toEqual({ txn_qty: '40', txn_date: T, reason: '곰팡이 발생', channel: 'MOBILE' })
  expect(w.files.map((f) => f.name)).toEqual(['evidence_photos', 'evidence_photos'])
  const made = fake.txns.find((t) => t.txn_type === 'DISPOSAL' && t.created_by === ME && t.reason === '곰팡이 발생')!
  expect(made.approval_status).toBe('PENDING')
  expect(fake.balanceOf(LOT_A)).toBe(710) // not reduced before the approval
})

test('TC-FR-STORE-04-15-E2E: 모바일 폐기 등록 검증 — 증빙 0장 저장 불가·6번째 차단, 수량 0 초과·잔량 이하, 사유 필수, 서버 잔량 409는 수량 옆 안내', async ({ page }) => {
  const fake = await enter(page, MOBILE, 'FARM_MANAGER') // FARM_MANAGER and FARM_OWNER may register too
  await mobileReady(page)
  await requestButton(page).click() // nothing filled
  await expect(page.getByText('로트를 선택해 주세요.')).toBeVisible()
  await expect(page.getByText('폐기수량을 입력해 주세요.')).toBeVisible()
  await expect(page.getByText('폐기사유를 입력해 주세요.')).toBeVisible()
  await expect(page.getByText('증빙사진을 1장 이상 첨부해 주세요.')).toBeVisible()
  expect(disposalPosts(fake)).toEqual([])
  await fillDisposal(page, { qty: '9999', photos: 0 })
  await requestButton(page).click()
  await expect(page.getByText('폐기수량은 잔량(710kg) 이하여야 합니다.')).toBeVisible()
  await expect(page.getByText('증빙사진을 1장 이상 첨부해 주세요.')).toBeVisible()
  await page.getByLabel('폐기수량(kg)', { exact: true }).fill('0')
  await requestButton(page).click()
  await expect(page.getByText('폐기수량은 0보다 커야 합니다.')).toBeVisible()
  // the 6th photo is refused, the five stay
  await albumInput(page).setInputFiles(pngs(5))
  await expect(page.getByText('증빙사진 5/5장')).toBeVisible()
  await albumInput(page).setInputFiles(pngs(1))
  await expect(page.getByText('증빙사진은 최대 5장까지 첨부할 수 있습니다.')).toBeVisible()
  await expect(page.getByText('증빙사진 5/5장')).toBeVisible()
  await page.getByRole('button', { name: '사진 5 제외' }).click()
  await expect(page.getByText('증빙사진 4/5장')).toBeVisible()
  expect(disposalPosts(fake)).toEqual([])
  // the server's stock check (the screen's balance can be stale): 409 with the missing quantity next to the field
  await page.getByLabel('폐기수량(kg)', { exact: true }).fill('700')
  fake.txns.push({ ...fake.txns.find((t) => t.txn_type === 'LOSS')!, inventory_txn_id: '72000000-0000-4000-8000-0000000009ff', storage_lot_id: LOT_A, txn_qty: 300, created_by: ME, txn_date: T })
  await requestButton(page).click()
  await expect(page.getByRole('alert')).toContainText('부족 수량 290')
  await expect(page.getByLabel('폐기수량(kg)', { exact: true })).toHaveValue('700')
  await expect(page.getByText('증빙사진 4/5장')).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-04-15-E2E: 마감된 월의 폐기 요청은 409 — 모바일에서도 마감 안내가 나오고(재오픈 권한이 없는 현장작업자에게는 링크 없음) 입력·사진은 유지된다', async ({ page }) => {
  const fake = await enter(page, MOBILE, 'FIELD_WORKER')
  await mobileReady(page)
  await fillDisposal(page, { qty: '3', reason: '마감 전 폐기', photos: 1 })
  await page.getByLabel('폐기일', { exact: true }).fill('2027-06-12')
  await requestButton(page).click()
  await expect(page.getByRole('alert')).toContainText(CLOSED_GUIDE)
  await expect(page.getByRole('alert').getByRole('link', { name: '재오픈 요청 작성' })).toHaveCount(0)
  await expect(page.getByLabel('폐기수량(kg)', { exact: true })).toHaveValue('3')
  await expect(page.getByText('증빙사진 1/5장')).toBeVisible()
  expect(disposalPosts(fake)).toHaveLength(1)
  expect(fake.txns.filter((t) => t.txn_type === 'DISPOSAL' && t.reason === '마감 전 폐기')).toHaveLength(0)
})

test('TC-FR-STORE-04-15-E2E: 폐기 승인 — 대기 목록(본인 요청 제외)에서 상세를 열어 승인하면 요청당 Idempotency-Key 1개로 한 번 처리되고 잔량·손실이 서버 값으로 바뀐다', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_OWNER')
  await approvalReady(page)
  await expect(page.getByRole('button', { name: '생성' })).toHaveCount(0) // no create button: the request is the mobile screen
  const list = region(page, '폐기 승인 대기')
  await expect(list.getByRole('columnheader')).toHaveText(['로트', '수량(kg)', '사유', '사진', '등록자', '등록일'])
  await expect(pendingRow(page, 'LOT-A').filter({ hasText: '100' })).toBeVisible()
  await expect(pendingRow(page, 'LOT-MINE')).toHaveCount(0) // the server leaves the caller's own request out
  expect(fake.urls.some((u) => /\/approvals\/pending\?.*type=STORAGE_DISPOSAL/.test(u))).toBe(true)
  await openPending(page, 'LOT-A', '100')
  const d = approvalDetail(page)
  await expect(d.getByRole('heading', { level: 2 })).toContainText('LOT-A')
  await expect(d).toContainText('병해로 폐기')
  await expect(d).toContainText('다른 사용자')
  await expect(d).toContainText('현재 잔량')
  await expect(d.locator('dd').filter({ hasText: /^710kg/ })).toBeVisible()
  await expect(d.getByText('승인 대기 폐기량', { exact: true })).toBeVisible()
  await expect(d.getByRole('img')).toHaveCount(2) // the evidence photos
  await expect(d.getByRole('button', { name: '승인', exact: true })).toBeEnabled()
  await d.getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '폐기를 승인했습니다.' })).toBeVisible()
  await expect(page.getByRole('status').filter({ hasText: '재고가 100kg 줄었습니다' })).toBeVisible()
  expect(approvePosts(fake)).toHaveLength(1)
  expect(approvePosts(fake)[0].key).toBe(`POST /inventory-txns/${P_OTHER}/approve`)
  expect(approvePosts(fake)[0].headers['idempotency-key']).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
  expect(fake.balanceOf(LOT_A)).toBe(610)
  await expect(pendingRow(page, 'LOT-A').filter({ hasText: '병해로 폐기' })).toHaveCount(0)
  // next: the lot screen shows the new balance and loss (the server's sum)
  await page.getByRole('link', { name: '저장 로트 화면에서 잔량·손실 현황 보기' }).click()
  await expect(region(page, '저장 로트').getByRole('row').nth(1)).toBeVisible()
  await expect(lotRow(page, 'LOT-A').getByRole('cell').nth(4)).toHaveText('610')
  await expect(region(page, '저장 손실 현황')).toContainText('280kg') // 150 + 30 + 100 approved
  await expect(region(page, '저장 손실 현황')).toContainText('625kg') // the pending one left the pending quantity
})

test('TC-FR-STORE-04-15-E2E: 폐기 반려 — 반려 사유 필수, 반려하면 잔량은 그대로이고 목록에서 빠진다', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_MANAGER')
  await approvalReady(page)
  await openPending(page, 'LOT-A', '100')
  const d = approvalDetail(page)
  await d.getByRole('button', { name: '반려', exact: true }).click()
  const f = form(page, '폐기 반려')
  await f.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(f.getByText('반려 사유를 입력해 주세요.')).toBeVisible()
  expect(decidePosts(fake)).toEqual([])
  await f.getByLabel('반려 사유', { exact: true }).fill('증빙 사진이 불충분')
  await f.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '폐기를 반려했습니다.' })).toBeVisible()
  expect(rejectPosts(fake)).toHaveLength(1)
  expect(rejectPosts(fake)[0].body).toEqual({ reason: '증빙 사진이 불충분' })
  expect(rejectPosts(fake)[0].headers['idempotency-key']).toMatch(/^[0-9a-f-]{36}$/)
  expect(fake.balanceOf(LOT_A)).toBe(710)
  await expect(pendingRow(page, 'LOT-A').filter({ hasText: '병해로 폐기' })).toHaveCount(0)
})

test('TC-FR-STORE-04-15-E2E: 잔량보다 큰 폐기는 승인 비활성+사유(부족 수량)로 반려를 유도하고, 승인 직전에 잔량이 줄면 서버 409의 부족 수량을 보여 준다', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_OWNER')
  await approvalReady(page)
  await openPending(page, 'LOT-B', '600')
  const d = approvalDetail(page)
  await expect(d.getByRole('button', { name: '승인', exact: true })).toBeDisabled()
  await expect(d).toContainText('잔량 520kg이 폐기 수량 600kg보다 적어 승인할 수 없습니다(부족 80kg). 반려해 주세요.')
  await expect(d.getByRole('button', { name: '반려', exact: true })).toBeEnabled()
  // a normal one, but somebody used the stock after the screen was read
  await openPending(page, 'LOT-A', '100')
  await expect(d.getByRole('button', { name: '승인', exact: true })).toBeEnabled()
  fake.txns.push({ ...fake.txns.find((t) => t.txn_type === 'LOSS')!, inventory_txn_id: '72000000-0000-4000-8000-0000000009fe', storage_lot_id: LOT_A, txn_qty: 700, created_by: ME, txn_date: T })
  await d.getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('부족 수량 90')
  expect(approvePosts(fake)).toHaveLength(1)
  expect(fake.balanceOf(LOT_A)).toBe(10)
  // the screen re-read the lot: it now explains the shortage and offers the rejection
  await expect(d).toContainText('잔량 10kg이 폐기 수량 100kg보다 적어 승인할 수 없습니다(부족 90kg).')
  await expect(d.getByRole('button', { name: '승인', exact: true })).toBeDisabled()
  await expect(pendingRow(page, 'LOT-A').filter({ hasText: '병해로 폐기' })).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-04-15-E2E: 등록자 본인은 승인·반려가 비활성+사유(\'본인 등록 건은 승인할 수 없습니다\') — 목록에 섞여 와도, 딥링크로 열어도 요청이 나가지 않는다', async ({ page }) => {
  const fake = await enter(page, `${APPROVAL}?lot=${LOT_MINE}&txn=${P_OWN}`, 'FARM_OWNER')
  await approvalReady(page)
  const d = approvalDetail(page)
  await expect(d.getByRole('heading', { level: 2 })).toContainText('LOT-MINE')
  await expect(d).toContainText('본인')
  await expect(d.getByRole('button', { name: '승인', exact: true })).toBeDisabled()
  await expect(d.getByRole('button', { name: '반려', exact: true })).toBeDisabled()
  await expect(d).toContainText('본인 등록 건은 승인할 수 없습니다')
  await d.getByRole('button', { name: '승인', exact: true }).click({ force: true }).catch(() => undefined)
  expect(decidePosts(fake)).toEqual([])
  // a server that lists the own request among the pending ones: the row is there, still disabled
  fake.listOwnPending = true
  await page.getByRole('button', { name: '다시 조회', exact: true }).click()
  await openPending(page, 'LOT-MINE', '10')
  await expect(approvalDetail(page).getByRole('button', { name: '승인', exact: true })).toBeDisabled()
  await expect(approvalDetail(page)).toContainText('본인 등록 건은 승인할 수 없습니다')
  expect(decidePosts(fake)).toEqual([])
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-04-15-E2E: 승인 더블클릭은 1회만 처리된다 — 진행 중 버튼 비활성, 요청 1건, 잔량 한 번만 차감', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_OWNER')
  await approvalReady(page)
  await openPending(page, 'LOT-A', '100')
  fake.decideDelayMs = 600
  await approvalDetail(page).getByRole('button', { name: '승인', exact: true }).dblclick()
  await expect(page.getByRole('status').filter({ hasText: '폐기를 승인했습니다.' })).toBeVisible()
  expect(approvePosts(fake)).toHaveLength(1)
  expect(fake.balanceOf(LOT_A)).toBe(610)
})

test('TC-FR-STORE-04-15-E2E: 응답이 유실돼도 같은 Idempotency-Key로 다시 시도해 한 번만 처리되고, 거절(4xx) 뒤의 새 시도는 새 키를 쓴다', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_OWNER')
  await approvalReady(page)
  await openPending(page, 'LOT-A', '100')
  const d = approvalDetail(page)
  // a 4xx is a definite answer: the next press is a NEW intent (a new key)
  fake.failNext = { status: 409, body: { error_code: 'CONFLICT', message: '잠시 후 다시 시도해 주세요', field_errors: [], correlation_id: 'x' } }
  await d.getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('잠시 후 다시 시도해 주세요')
  // the answer of the next one is lost: the server processed it, the screen offers the retry with the SAME key
  fake.loseNextWriteResponse = true
  await d.getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('응답을 받지 못했습니다')
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('status').filter({ hasText: '폐기를 승인했습니다.' })).toBeVisible()
  const posts = approvePosts(fake)
  expect(posts).toHaveLength(3)
  const keys = posts.map((p) => p.headers['idempotency-key'])
  expect(keys[1]).toBe(keys[2]) // the unanswered attempt is retried with its own key
  expect(keys[0]).not.toBe(keys[1]) // a refused attempt ends its intent
  expect(fake.balanceOf(LOT_A)).toBe(610) // processed once
})

test('TC-FR-STORE-04-15-E2E: 같은 키로 다른 내용이 가면 409 IDEMPOTENCY_CONFLICT는 안내 문구, 이미 처리된 건은 새로고침 안내, 마감 월은 재오픈 안내', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_OWNER')
  await approvalReady(page)
  await openPending(page, 'LOT-A', '100')
  const d = approvalDetail(page)
  fake.failNext = { status: 409, body: { error_code: 'IDEMPOTENCY_CONFLICT', message: 'x', field_errors: [], correlation_id: 'x' } }
  await d.getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('같은 요청 번호로 다른 내용')
  // already decided elsewhere
  fake.txns.find((t) => t.inventory_txn_id === P_OTHER)!.approval_status = 'APPROVED'
  await d.getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('승인 대기(PENDING) 폐기 건만 처리할 수 있습니다')
  await expect(page.getByRole('alert')).toContainText('새로 불러왔습니다')
  await expect(pendingRow(page, 'LOT-A').filter({ hasText: '병해로 폐기' })).toHaveCount(0) // the list was re-read
  // a closed month
  await openPending(page, 'LOT-OLD', '3')
  await approvalDetail(page).getByRole('button', { name: '승인', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText(CLOSED_GUIDE)
  await expect(page.getByRole('alert').getByRole('link', { name: '재오픈 요청 작성' })).toBeVisible()
  expect(P_CLOSED).toBeTruthy()
  expect(approvePosts(fake).length).toBeGreaterThanOrEqual(3)
})

test('TC-FR-STORE-04-15-E2E: 준비 계정(FARM_STARTUP_PREP)은 승인·반려가 비활성+사유이고 요청이 나가지 않는다', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_OWNER', undefined, 'FARM_STARTUP_PREP')
  await approvalReady(page)
  await openPending(page, 'LOT-A', '100')
  const d = approvalDetail(page)
  await expect(d.getByRole('button', { name: '승인', exact: true })).toBeDisabled()
  await expect(d.getByRole('button', { name: '반려', exact: true })).toBeDisabled()
  await expect(d).toContainText('준비 계정(FARM_STARTUP_PREP)')
  expect(decidePosts(fake)).toEqual([])
})

test('TC-FR-STORE-04-15-E2E: 증빙 사진 — 보기·PC 추가(channel PC, 사진마다 Idempotency-Key, 설명 기본값), PC 3장·전체 5장은 비활성+사유, 서버 409 안내', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_OWNER')
  await approvalReady(page)
  await openPending(page, 'LOT-A', '100')
  await approvalDetail(page).getByRole('button', { name: '사진 보기·추가', exact: true }).click()
  const dlg = page.getByRole('dialog', { name: '증빙 사진' })
  await expect(dlg.getByRole('img')).toHaveCount(2)
  await expect(dlg).toContainText('전체 5장까지, PC에서는 3장까지')
  await dlg.getByLabel('사진 파일', { exact: true }).setInputFiles(pngs(1))
  await dlg.getByRole('button', { name: '사진 추가', exact: true }).click() // the description is optional: a default is sent
  await expect(dlg.getByRole('status')).toContainText('사진을 추가했습니다.')
  await expect(dlg.getByRole('img')).toHaveCount(3)
  const p = photoPosts(fake)
  expect(p).toHaveLength(1)
  expect(p[0].body).toMatchObject({ channel: 'PC', description: '폐기 증빙 사진' })
  expect(p[0].files).toHaveLength(1)
  expect(p[0].headers['idempotency-key']).toMatch(/^[0-9a-f-]{36}$/)
  await dlg.getByLabel('사진 설명', { exact: true }).fill('바닥 젖음')
  await dlg.getByLabel('사진 파일', { exact: true }).setInputFiles(pngs(1))
  await dlg.getByRole('button', { name: '사진 추가', exact: true }).click()
  await expect(dlg.getByRole('img')).toHaveCount(4)
  expect(photoPosts(fake)[1].body).toMatchObject({ description: '바닥 젖음' })
  expect(photoPosts(fake)[1].headers['idempotency-key']).not.toBe(photoPosts(fake)[0].headers['idempotency-key'])
  await page.keyboard.press('Escape')
  // PC channel full (3 PC photos): disabled with the reason
  await pendingRow(page, 'LOT-A').filter({ hasText: '습기 피해' }).getByRole('button').first().click()
  await approvalDetail(page).getByRole('button', { name: '사진 보기·추가', exact: true }).click()
  await expect(dlg.getByRole('button', { name: '사진 추가', exact: true })).toBeDisabled()
  await expect(dlg).toContainText('PC에서는 기록당 3장까지')
  await page.keyboard.press('Escape')
  // 5 photos in total
  await pendingRow(page, 'LOT-A').filter({ hasText: '쥐 피해' }).getByRole('button').first().click()
  await approvalDetail(page).getByRole('button', { name: '사진 보기·추가', exact: true }).click()
  await expect(dlg.getByRole('button', { name: '사진 추가', exact: true })).toBeDisabled()
  await expect(dlg).toContainText('5장이라 더 추가할 수 없습니다')
  expect(photoPosts(fake)).toHaveLength(2)
  expect(P_FULL && P_PC3 && P_SHORT).toBeTruthy()
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-STORE-04-15-E2E: 폐기 승인 화면 — 대기 건이 없으면 안내, 조회 실패는 다시 조회', async ({ page }) => {
  const fake = await enter(page, APPROVAL, 'FARM_MANAGER')
  await approvalReady(page)
  for (const t of fake.txns) if (t.txn_type === 'DISPOSAL' && t.approval_status === 'PENDING') t.approval_status = 'REJECTED'
  await page.getByRole('button', { name: '다시 조회', exact: true }).click()
  await expect(page.getByText('승인 대기 중인 폐기 건이 없습니다.')).toBeVisible()
  fake.offline = true
  await page.getByRole('button', { name: '다시 조회', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('연결이 불안정해 조회하지 못했습니다')
  fake.offline = false
  await page.getByRole('button', { name: '다시 조회', exact: true }).click()
  await expect(page.getByText('승인 대기 중인 폐기 건이 없습니다.')).toBeVisible()
})
