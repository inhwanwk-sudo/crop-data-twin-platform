// @trace FR-QUAL-04 FR-QUAL-05 FR-QUAL-06 FR-AUTH-06
// SCR-QUAL-02 품질등급 변경 요청·승인 (PC, /quality/grade-changes). WO-424. MOCK MODE (support/fakeQuality.ts follows API Extended v1.10 section 4 and the real behaviour of RESULT-WO-406).
// Cases: TC-FR-QUAL-04-14 (flow, approval is a money/approval API: one Idempotency-Key per intent, requester != approver, existing sales keep their price),
// 05-06 and 06-06 (grade system and unconfirmed criteria, SCR-QUAL-02 half). Roles: quality_role.spec.ts. The screen is PC-only and online-only (spec: "PC 미지원").
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, D_BUYER_B, D_GRADE1, D_PREMIUM, P_OTHER, Q1, Q2, err } from './support/fakeQuality'
import { CHANGES, NO_PRICE_CHANGE, approveButton, changeDetail, changeRow, changesReady, decisions, enter, openChange, qualityReady, region, rejectButton, requests } from './support/helpers'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
const key = (w: { headers: Record<string, string> }) => w.headers['idempotency-key']
const statusBox = (page: import('@playwright/test').Page) => page.getByRole('status')

test('TC-FR-QUAL-04-14-E2E: 승인 대기 목록 — status=PENDING 요청을 요청자 표시와 함께 보여 주고, 기존 판매 단가 불변 안내가 항상 보인다', async ({ page }) => {
  const fake = await enter(page, CHANGES)
  await changesReady(page)
  expect(fake.urls.some((u) => u.startsWith('/api/v1/quality-grade-changes?') && u.includes('status=PENDING'))).toBe(true)
  const rows = region(page, '승인 대기 목록').getByRole('row')
  await expect(rows).toHaveCount(4) // header + 3 pending
  await expect(changeRow(page, '2027-10-06')).toContainText('거래처 등급')
  await expect(changeRow(page, '2027-10-06')).toContainText('다른 사용자')
  await expect(changeRow(page, '2027-10-12')).toContainText('본인')
  await expect(changeRow(page, '2027-10-12')).toContainText('대기')
  await expect(page.getByRole('note').filter({ hasText: NO_PRICE_CHANGE })).toBeVisible()
  await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-QUAL-04-14-E2E: 승인 — 요청자가 아닌 승인권자가 누르면 요청 1건(Idempotency-Key UUID v4), 등급이 바뀌고 기존 판매 단가는 바뀌지 않는다는 안내가 나온다', async ({ page }) => {
  const fake = await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  const d = changeDetail(page)
  await expect(d).toContainText('A사 특등')
  await expect(d).toContainText('A사 일반')
  await expect(d).toContainText('거래처 재판정')
  await expect(approveButton(page)).toBeEnabled()
  await approveButton(page).click()
  await expect(statusBox(page).filter({ hasText: NO_PRICE_CHANGE })).toBeVisible()
  await expect(statusBox(page)).toContainText('승인했습니다.')
  const posts = decisions(fake, 'approve')
  expect(posts).toHaveLength(1)
  expect(posts[0].key).toBe(`POST /quality-grade-changes/${P_OTHER}/approve`)
  expect(key(posts[0])).toMatch(UUID_V4)
  await expect(changeRow(page, '2027-10-06')).toHaveCount(0) // decided: no longer pending
  expect(fake.tests.find((t) => t.quality_test_id === Q2)?.buyer_grade_detail_id).toBe(D_BUYER_B) // the server's truth
  expect(fake.writes.some((w) => /sales/.test(w.key))).toBe(false) // an approval touches no sale
})

test('TC-FR-QUAL-04-14-E2E: 승인 더블클릭 — 진행 중에는 버튼이 비활성이라 요청은 1건만 간다', async ({ page }) => {
  const fake = await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  fake.decideDelayMs = 600
  await approveButton(page).dblclick()
  await expect(statusBox(page)).toContainText('승인했습니다.')
  expect(decisions(fake)).toHaveLength(1)
  expect(fake.changes.filter((c) => c.approval_status === 'APPROVED' && c.history_id === P_OTHER)).toHaveLength(1)
})

test('TC-FR-QUAL-04-14-E2E: 응답을 받지 못하면 입력은 그대로이고, 다시 누르면 같은 Idempotency-Key로 보내 처리는 1회뿐이다', async ({ page }) => {
  const fake = await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  fake.loseNextDecision = true
  await approveButton(page).click()
  await expect(page.getByText('응답을 받지 못했습니다. 같은 버튼을 다시 누르면 중복 없이 처리됩니다.')).toBeVisible()
  await expect(approveButton(page)).toBeEnabled()
  await approveButton(page).click()
  await expect(statusBox(page)).toContainText('승인했습니다.')
  const posts = decisions(fake, 'approve')
  expect(posts).toHaveLength(2)
  expect(key(posts[0])).toBe(key(posts[1])) // the same intent keeps its key
  expect(fake.changes.find((c) => c.history_id === P_OTHER)?.approval_status).toBe('APPROVED')
})

test('TC-FR-QUAL-04-14-E2E: 서버가 분명히 거절한 뒤 다시 누르면 새 동작이므로 새 Idempotency-Key를 쓴다(동시 수정 409는 최신 내용을 다시 불러온다)', async ({ page }) => {
  const fake = await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  fake.failNext = err(409, 'CONCURRENT_UPDATE', '다른 사용자가 먼저 수정했습니다.')
  await approveButton(page).click()
  await expect(page.getByText('다른 곳에서 먼저 수정되었습니다. 최신 내용을 새로 불러왔습니다.')).toBeVisible()
  await expect(approveButton(page)).toBeEnabled()
  await approveButton(page).click()
  await expect(statusBox(page)).toContainText('승인했습니다.')
  const posts = decisions(fake, 'approve')
  expect(posts).toHaveLength(2)
  expect(key(posts[0])).not.toBe(key(posts[1]))
  expect(key(posts[1])).toMatch(UUID_V4)
})

test('TC-FR-QUAL-04-14-E2E: 이미 처리된 요청(409 INVALID_STATE_TRANSITION)은 안내하고 목록을 새로 불러온다', async ({ page }) => {
  const fake = await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  const row = fake.changes.find((c) => c.history_id === P_OTHER)!
  row.approval_status = 'REJECTED' // somebody else decided it meanwhile
  await approveButton(page).click()
  await expect(page.getByText(/승인 대기\(PENDING\) 변경 요청만 처리할 수 있습니다.*최신 상태를 새로 불러왔습니다/)).toBeVisible()
  await expect(changeRow(page, '2027-10-06')).toHaveCount(0) // the refreshed list no longer has it
})

test('TC-FR-QUAL-04-14-E2E: 반려 — 사유가 필수이고, 사유와 함께 1건 전송되며 등급은 그대로다', async ({ page }) => {
  const fake = await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  await rejectButton(page).click()
  const form = region(page, '등급 변경 반려')
  await form.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(form.getByText('반려 사유를 입력해 주세요.')).toBeVisible()
  expect(decisions(fake)).toHaveLength(0)
  await form.getByLabel('반려 사유', { exact: true }).fill('검사 기록과 맞지 않음')
  await form.getByRole('button', { name: '반려 확정', exact: true }).click()
  await expect(statusBox(page)).toContainText('반려했습니다. 등급은 그대로입니다.')
  const posts = decisions(fake, 'reject')
  expect(posts).toHaveLength(1)
  expect(posts[0].body).toEqual({ reason: '검사 기록과 맞지 않음' })
  expect(key(posts[0])).toMatch(UUID_V4)
  expect(fake.tests.find((t) => t.quality_test_id === Q2)?.buyer_grade_detail_id).not.toBe(D_BUYER_B)
  await expect(changeRow(page, '2027-10-06')).toHaveCount(0)
})

test('TC-FR-QUAL-04-14-E2E: 변경 이력 — 선택한 요청의 검사 이력이 요청자·처리자·상태와 함께 오래된 순으로 보인다', async ({ page }) => {
  await enter(page, `${CHANGES}?test=${Q1}`)
  await changesReady(page)
  const history = region(page, '변경 이력')
  await expect(history).toBeVisible()
  const items = history.getByRole('listitem')
  await expect(items).toHaveCount(2)
  await expect(items.nth(0)).toContainText('공식 등급')
  await expect(items.nth(0)).toContainText('보통')
  await expect(items.nth(0)).toContainText('승인')
  await expect(items.nth(0)).toContainText('요청 다른 사용자')
  await expect(items.nth(0)).toContainText('처리 본인')
  await expect(items.nth(1)).toContainText('반려')
  await expect(items.nth(1)).toContainText('요청 본인')
  await expect(items.nth(1)).toContainText('처리 다른 사용자')
})

test('TC-FR-QUAL-04-14-E2E: 요청 상세를 열면 그 검사의 이력이 함께 보이고 품질검사 보기 링크가 SCR-QUAL-01로 이어진다', async ({ page }) => {
  await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-12', '공식 등급')
  const history = region(page, '이 검사의 변경 이력')
  await expect(history.getByRole('listitem')).toHaveCount(1)
  await expect(history).toContainText('대기')
  await changeDetail(page).getByRole('link', { name: '품질검사 보기', exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/quality\\?crop_cycle_id=${C1}`))
  await qualityReady(page)
  await expect(region(page, '품질검사 목록')).toBeVisible() // the cycle of the link is already chosen
})

test('TC-FR-QUAL-04-14-E2E: 승인한 뒤 \'품질검사 보기\'로 가면 갱신된 등급이 보인다', async ({ page }) => {
  await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  await approveButton(page).click()
  await expect(statusBox(page)).toContainText('승인했습니다.')
  await page.getByRole('link', { name: '품질검사 보기', exact: true }).click()
  await qualityReady(page)
  const row = region(page, '품질검사 목록').getByRole('row').filter({ hasText: '2027-10-06' })
  await expect(row.getByRole('cell').nth(2)).toContainText('A사 일반')
})

test('TC-FR-QUAL-04-14-E2E: 마감 월 요청을 승인하면 409 — 마감 안내와 재오픈 요청 링크, 요청은 대기로 남는다', async ({ page }) => {
  const fake = await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-06-10', '공식 등급')
  await approveButton(page).click()
  await expect(page.getByText(/마감된 월의 기록이라 변경할 수 없습니다/)).toBeVisible()
  const link = page.getByRole('link', { name: '재오픈 요청 작성' })
  await expect(link).toHaveAttribute('href', new RegExp(`/close/reopen\\?month=2027-06&crop_cycle_id=${C1}`))
  expect(fake.changes.find((c) => c.history_id === '90000000-0000-4000-8000-000000000002')?.approval_status).toBe('PENDING')
  await expect(changeRow(page, '2027-06-10')).toHaveCount(1)
})

test('TC-FR-QUAL-04-14-E2E: 등급 변경 요청 — 검사에서 들어오면 등급 구분·새 등급·사유를 받아 1건 요청하고, 같은 구분의 중복 요청은 막힌다', async ({ page }) => {
  const fake = await enter(page, `${CHANGES}?test=${Q1}`)
  await changesReady(page)
  const form = region(page, '등급 변경 요청')
  await expect(form).toContainText('2027-09-25')
  await expect(form).toContainText('현재 공식 등급: 상')
  await expect(form.getByRole('radio', { name: '공식 등급', exact: true })).toBeChecked()
  await form.getByRole('button', { name: '변경 요청', exact: true }).click()
  await expect(form.getByText('새 등급을 선택해 주세요.')).toBeVisible()
  await expect(form.getByText('사유를 입력해 주세요.')).toBeVisible()
  await form.getByLabel('새 등급', { exact: true }).selectOption(D_GRADE1) // the current grade
  await form.getByLabel('사유', { exact: true }).fill('재검사')
  await form.getByRole('button', { name: '변경 요청', exact: true }).click()
  await expect(form.getByText('현재 등급과 같은 등급으로는 요청할 수 없습니다.')).toBeVisible()
  expect(requests(fake)).toHaveLength(0)
  await form.getByLabel('새 등급', { exact: true }).selectOption(D_PREMIUM)
  await form.getByRole('button', { name: '변경 요청', exact: true }).click()
  await expect(statusBox(page)).toContainText('등급 변경을 요청했습니다. 승인권자가 승인하면 등급이 바뀝니다.')
  expect(requests(fake)).toHaveLength(1)
  expect(requests(fake)[0].key).toBe(`POST /quality-tests/${Q1}/grade-changes`)
  expect(requests(fake)[0].body).toEqual({ grade_type: 'OFFICIAL', new_grade_detail_id: D_PREMIUM, reason: '재검사' })
  await expect(changeRow(page, '2027-09-25')).toHaveCount(1) // now waiting for somebody else
  await expect(form.getByRole('button', { name: '변경 요청', exact: true })).toBeDisabled()
  await expect(form.getByText('같은 검사·같은 등급 구분에 대기 중인 요청이 있어 새로 요청할 수 없습니다.')).toBeVisible()
})

test('TC-FR-QUAL-04-14-E2E: 같은 검사·같은 등급 구분에 대기 요청이 있으면 요청이 비활성+사유, 다른 구분은 요청할 수 있다', async ({ page }) => {
  await enter(page, `${CHANGES}?test=${Q2}`) // Q2 has a pending buyer-grade request
  await changesReady(page)
  const form = region(page, '등급 변경 요청')
  await form.getByRole('radio', { name: '거래처 등급', exact: true }).check()
  await expect(form.getByRole('button', { name: '변경 요청', exact: true })).toBeDisabled()
  await expect(form.getByText('같은 검사·같은 등급 구분에 대기 중인 요청이 있어 새로 요청할 수 없습니다.')).toBeVisible()
  await form.getByRole('radio', { name: '공식 등급', exact: true }).check()
  await expect(form.getByRole('button', { name: '변경 요청', exact: true })).toBeEnabled()
})

test('TC-FR-QUAL-04-14-E2E: 서버 409(대기 중 요청 있음)는 안내하고 입력은 그대로 남는다', async ({ page }) => {
  const fake = await enter(page, `${CHANGES}?test=${Q1}`)
  await changesReady(page)
  const form = region(page, '등급 변경 요청')
  await form.getByLabel('새 등급', { exact: true }).selectOption(D_PREMIUM)
  await form.getByLabel('사유', { exact: true }).fill('재검사')
  fake.failNext = err(409, 'CONFLICT', '같은 검사·같은 등급 구분에 대기 중인 변경 요청이 이미 있습니다.')
  await form.getByRole('button', { name: '변경 요청', exact: true }).click()
  await expect(page.getByText(/대기 중인 변경 요청이 이미 있습니다/)).toBeVisible()
  await expect(form.getByLabel('사유', { exact: true })).toHaveValue('재검사')
})

test('TC-FR-QUAL-04-14-E2E: 없는 검사로 들어오면 찾을 수 없다는 안내를 보이고 요청 폼은 열지 않는다', async ({ page }) => {
  await enter(page, `${CHANGES}?test=80000000-0000-4000-8000-0000000000ee`)
  await changesReady(page)
  await expect(page.getByText('품질검사를 찾을 수 없습니다.')).toBeVisible()
  await expect(region(page, '등급 변경 요청')).toHaveCount(0)
})

test('TC-FR-QUAL-05-06-E2E: [SCR-QUAL-02] 새 등급 선택지는 고른 등급 구분의 체계에 속한 등급뿐이고 대분류는 선택지가 아니다', async ({ page }) => {
  const fake = await enter(page, `${CHANGES}?test=${Q1}`)
  await changesReady(page)
  const form = region(page, '등급 변경 요청')
  const official = await form.getByLabel('새 등급', { exact: true }).locator('option').allTextContents()
  expect(official.map((t) => t.replace(/\s*\(기준 미확정\)$/, ''))).toEqual(['선택해 주세요', '특', '상', '보통', '규격 외'])
  await form.getByRole('radio', { name: '거래처 등급', exact: true }).check()
  const buyer = await form.getByLabel('새 등급', { exact: true }).locator('option').allTextContents()
  expect(buyer).toEqual(['선택해 주세요', 'A사 특등', 'A사 일반'])
  expect(fake.urls.some((u) => u.startsWith('/api/v1/code-details?') && u.includes('selectable=true'))).toBe(true)
  await expect(page.getByRole('button', { name: /등급 (추가|코드)|코드 (추가|등록|삭제)/ })).toHaveCount(0)
})

test('TC-FR-QUAL-06-06-E2E: [SCR-QUAL-02] 정량 기준이 확정되지 않은 새 등급은 선택지와 상세 패널에서 \'기준 미확정\'으로 표시된다', async ({ page }) => {
  await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-12', '공식 등급') // GRADE2 -> PREMIUM (both DRAFT)
  const d = changeDetail(page)
  await expect(d.getByText('기준 미확정').first()).toBeVisible()
  await expect(d).toContainText('특')
  await openChange(page, '2027-10-06', '거래처 등급') // approved buyer codes: no mark
  await expect(changeDetail(page).getByText('기준 미확정')).toHaveCount(0)
  await expect(page.getByText('등급별 정량 기준은 공식 기준서 확인 전까지 확정값이 아닙니다.')).toBeVisible()
})

test('TC-FR-QUAL-04-14-E2E: 반응형 — 좁은 화면에서도 목록·상세가 한 열로 쌓이고 페이지가 가로로 넘치지 않는다', async ({ page }) => {
  await enter(page, CHANGES)
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  await expect(changeDetail(page)).toBeVisible()
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  expect(overflow).toBeLessThanOrEqual(1)
  expect(await seriousA11yViolations(page)).toEqual([])
})
