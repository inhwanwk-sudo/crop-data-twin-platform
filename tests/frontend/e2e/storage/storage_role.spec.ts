// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04 FR-AUTH-04
// Role rules of SCR-STORE-01 / 02 / 03 (PC) and SCR-STORE-M-01 (mobile): who sees the menu and the screens, who may write, who may approve, and that a FIELD_WORKER never sees,
// requests or sends a money field (ADR-0176 #2, API 403). One role per case (QA-D-063). MOCK MODE (support/fakeStorage.ts, seed permissions of DDL 18):
// STORAGE_VIEW = FARM_OWNER, FARM_MANAGER, FIELD_WORKER, CONSULTANT; STORAGE_CREATE = FARM_OWNER, FARM_MANAGER, FIELD_WORKER; STORAGE_APPROVE = FARM_OWNER, FARM_MANAGER;
// SALES_MANAGER, ACCOUNT_MANAGER and SYS_ADMIN hold none. Money (loss amount, cost per kg) = holders of PROFIT_VIEW (FARM_OWNER, FARM_MANAGER here).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, sidebar } from '../menu/support/helpers'
import { C1, LOT_A, LOT_MINE, type RoleCode } from './support/fakeStorage'
import {
  APPROVAL, DETAIL, LIST, MONEY_KEYS, MONEY_WORDS, MOBILE, approvalDetail, approvalReady, decidePosts, detailReady, disposalPosts, enter, entryForm, eventRow, form, goInApp, listReady,
  lotRow, mobileReady, openPending, pickCycle, region, storageCalls,
} from './support/helpers'

const VIEWERS: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'CONSULTANT']
const WRITERS: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER']
const APPROVERS: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER']
const MONEY: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER']
const DENIED: RoleCode[] = ['SALES_MANAGER', 'ACCOUNT_MANAGER', 'SYS_ADMIN']

const menuLink = (page: Page) => sidebar(page).getByRole('link', { name: '저장 관리' })

async function expectBlocked(page: Page, url: string, fake: Awaited<ReturnType<typeof enter>>) {
  await goInApp(page, url)
  await expect(page).toHaveURL(/\/forbidden/)
  expect(storageCalls(fake).filter((c) => /storage-lots|inventory-txns|storage-loss|approvals/.test(c))).toEqual([]) // no storage request was made
}

// ---- SCR-STORE-01 ---------------------------------------------------------------------------------------------------------
for (const role of VIEWERS) {
  test(`TC-FR-STORE-01-09-E2E [${role}]: 화면 권한 — STORAGE_VIEW 보유 역할은 메뉴와 로트 목록을 보고, 삭제 버튼은 없다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expandAllGroups(page)
    await expect(menuLink(page)).toBeVisible()
    await menuLink(page).click()
    await listReady(page)
    await pickCycle(page)
    await expect(lotRow(page, 'LOT-A')).toBeVisible()
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    expect(fake.calls.some((c) => c.startsWith('GET /storage-lots'))).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

for (const role of WRITERS) {
  test(`TC-FR-STORE-01-09-E2E [${role}]: 화면 권한 — 입고 폼과 정정·저장 로트 취소는 STORAGE_CREATE 보유 역할에게 보이고, ${role === 'FIELD_WORKER' ? '현장작업자는 본인이 등록한 로트만 처리(나머지는 비활성+사유)' : '모든 로트에 쓸 수 있다'}`, async ({ page }) => {
    await enter(page, `${LIST}?cycle=${C1}`, role)
    await listReady(page)
    await expect(lotRow(page, 'LOT-A')).toBeVisible()
    await expect(entryForm(page).getByRole('button', { name: '입고 등록', exact: true })).toBeEnabled()
    const own = lotRow(page, 'LOT-MINE')
    await expect(own.getByRole('button', { name: '정정', exact: true })).toBeEnabled()
    await expect(own.getByRole('button', { name: '저장 로트 취소', exact: true })).toBeEnabled()
    const other = lotRow(page, 'LOT-A')
    if (role === 'FIELD_WORKER') {
      for (const name of ['정정', '저장 로트 취소']) {
        const b = other.getByRole('button', { name, exact: true })
        await expect(b).toBeDisabled()
        await expect(b).toHaveAttribute('title', /본인이 등록한 로트만/)
      }
    } else {
      await expect(other.getByRole('button', { name: '정정', exact: true })).toBeEnabled()
      await expect(other.getByRole('button', { name: '저장 로트 취소', exact: true })).toBeEnabled()
    }
    // the approval screen is linked for approvers only (hidden, not disabled, for the rest)
    await expect(page.getByRole('link', { name: '폐기 승인', exact: true })).toHaveCount(APPROVERS.includes(role) ? 1 : 0)
    await expect(page.getByRole('link', { name: '폐기 등록(모바일 화면)', exact: true })).toHaveCount(1)
  })
}

test('TC-FR-STORE-01-09-E2E [CONSULTANT]: 화면 권한 — 조회 전용: 입고 폼·정정·저장 로트 취소·폐기 링크가 없고(요청도 없음) 상세 링크는 있다', async ({ page }) => {
  const fake = await enter(page, `${LIST}?cycle=${C1}`, 'CONSULTANT')
  await listReady(page)
  await expect(lotRow(page, 'LOT-A')).toBeVisible()
  await expect(entryForm(page)).toHaveCount(0)
  await expect(page.getByRole('button', { name: '정정' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: '저장 로트 취소' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: '폐기 승인', exact: true })).toHaveCount(0)
  await expect(page.getByRole('link', { name: '폐기 등록(모바일 화면)', exact: true })).toHaveCount(0)
  await expect(lotRow(page, 'LOT-A').getByRole('link', { name: '상세', exact: true })).toBeVisible()
  expect(fake.writes).toEqual([])
})

for (const role of DENIED) {
  test(`TC-FR-STORE-01-09-E2E [${role}]: 화면 권한 — STORAGE_VIEW 없는 역할은 메뉴 비노출·직접 URL 차단(목록·상세)·저장 API 호출 0`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expandAllGroups(page)
    await expect(menuLink(page)).toHaveCount(0)
    await expectBlocked(page, LIST, fake)
    await expectBlocked(page, DETAIL(LOT_A), fake)
  })
}

// ---- SCR-STORE-02 ---------------------------------------------------------------------------------------------------------
for (const role of WRITERS) {
  test(`TC-FR-STORE-02-11-E2E [${role}]: 화면 권한 — 사건·이동 폼과 상쇄 조정은 STORAGE_CREATE 보유 역할에게 보이고, 사건 행에 수정·삭제는 없다${role === 'FIELD_WORKER' ? ' (현장작업자의 조정은 본인 로트만)' : ''}`, async ({ page }) => {
    await enter(page, DETAIL(LOT_A), role)
    await detailReady(page)
    const f = form(page, '재고 사건 등록')
    await expect(f.getByRole('button', { name: '사건 등록', exact: true })).toBeEnabled()
    await expect(form(page, '이동 등록').getByRole('button', { name: '이동 등록', exact: true })).toBeEnabled()
    await expect(f.getByRole('radio', { name: '감모', exact: true })).toBeEnabled()
    const adjust = f.getByRole('radio', { name: '조정', exact: true })
    const offset = eventRow(page, '건조 감모').getByRole('button', { name: '상쇄 조정 등록', exact: true })
    if (role === 'FIELD_WORKER') {
      // LOT-A was created by somebody else: an ADJUSTMENT is the server's own-lot rule (403) -> disabled with the reason
      await expect(adjust).toBeDisabled()
      await expect(f).toContainText('조정은 본인이 등록한 로트에만 기록할 수 있습니다')
      await expect(offset).toBeDisabled()
      await expect(offset).toHaveAttribute('title', /본인이 등록한 로트에만/)
    } else {
      await expect(adjust).toBeEnabled()
      await expect(offset).toBeEnabled()
    }
    for (const name of [/수정/, /삭제/]) await expect(region(page, '재고 사건 이력').getByRole('button', { name })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

test('TC-FR-STORE-02-11-E2E [FIELD_WORKER]: 화면 권한 — 본인이 등록한 로트에서는 조정이 활성이다', async ({ page }) => {
  await enter(page, DETAIL(LOT_MINE), 'FIELD_WORKER')
  await detailReady(page)
  await expect(form(page, '재고 사건 등록').getByRole('radio', { name: '조정', exact: true })).toBeEnabled()
})

test('TC-FR-STORE-02-11-E2E [CONSULTANT]: 화면 권한 — 조회 전용: 이력은 보이고 사건·이동 폼, 상쇄 조정, 폐기 승인 열기가 없다(요청도 없음)', async ({ page }) => {
  const fake = await enter(page, DETAIL(LOT_A), 'CONSULTANT')
  await detailReady(page)
  await expect(form(page, '재고 사건 등록')).toHaveCount(0)
  await expect(form(page, '이동 등록')).toHaveCount(0)
  await expect(page.getByRole('button', { name: '상쇄 조정 등록' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: '폐기 승인 열기' })).toHaveCount(0)
  await expect(eventRow(page, '병해로 폐기').getByRole('button', { name: '사진 보기', exact: true })).toBeVisible()
  expect(fake.writes).toEqual([])
})

test('TC-FR-STORE-02-11-E2E [FARM_OWNER]: 화면 권한 — 승인 권한자에게는 대기 폐기 행에 폐기 승인 열기 링크가 있다', async ({ page }) => {
  await enter(page, DETAIL(LOT_A), 'FARM_OWNER')
  await detailReady(page)
  await expect(eventRow(page, '병해로 폐기').getByRole('link', { name: '폐기 승인 열기' })).toHaveAttribute('href', /\/storage\/disposals\?.*txn=/)
})

for (const role of DENIED) {
  test(`TC-FR-STORE-02-11-E2E [${role}]: 화면 권한 — 로트 상세·승인 화면은 STORAGE 권한 없는 역할에게 열리지 않는다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expectBlocked(page, DETAIL(LOT_A), fake)
    await expectBlocked(page, APPROVAL, fake)
  })
}

// ---- SCR-STORE-01 loss card: money (FR-STORE-03) -------------------------------------------------------------------------
for (const role of VIEWERS) {
  test(`TC-FR-STORE-03-05-E2E [${role}]: 화면 권한 — 손실액·kg당 생산원가는 ${MONEY.includes(role) ? '대표·관리자에게 보인다' : '이 역할에게 없다(현장작업자는 요청·응답에도 금액 키 0)'}`, async ({ page }) => {
    const fake = await enter(page, `${LIST}?cycle=${C1}`, role)
    await listReady(page)
    const card = region(page, '저장 손실 현황')
    await expect(card).toBeVisible()
    await expect(card).toContainText('180kg') // the quantity part is for everybody with STORAGE_VIEW
    if (MONEY.includes(role)) {
      await expect(card).toContainText('손실액')
      await expect(card).toContainText('kg당 생산원가')
      await expect(card).toContainText('154,800원')
      return
    }
    await expect(card.getByText(MONEY_WORDS)).toHaveCount(0)
    await expect(page.getByText(MONEY_WORDS)).toHaveCount(0)
    await expect(page.getByRole('link', { name: '손익 화면에서 손실 요인 보기' })).toHaveCount(0)
    expect(fake.writes.filter((w) => MONEY_KEYS.some((k) => k in w.body))).toEqual([])
    if (role !== 'FIELD_WORKER') return // a consultant's answer may carry the amount (only a FIELD_WORKER's is stripped by the server); the screen still shows none
    // on the wire: no money key in any answer
    expect(fake.responses.filter((b) => MONEY_KEYS.some((k) => b.includes(`"${k}"`)))).toEqual([])
    expect(fake.responses.length).toBeGreaterThan(0)
  })
}

test('TC-FR-STORE-03-05-E2E [FIELD_WORKER]: 화면 권한 — 서버가 금액 키를 실수로 보내도 화면에는 나오지 않는다(방어)', async ({ page }) => {
  const fake = await enter(page, '/forbidden', 'FIELD_WORKER')
  fake.leakMoney = true
  await goInApp(page, `${LIST}?cycle=${C1}`)
  await listReady(page)
  await expect(region(page, '저장 손실 현황')).toContainText('180kg')
  await expect(page.getByText(MONEY_WORDS)).toHaveCount(0)
  await expect(page.getByText(/154,?800|860원/)).toHaveCount(0)
  expect(fake.responses.some((b) => b.includes('"storage_loss_amount"'))).toBe(true) // the leak really happened on the wire
})

for (const role of DENIED) {
  test(`TC-FR-STORE-03-05-E2E [${role}]: 화면 권한 — 저장 손실 현황은 STORAGE_VIEW 없는 역할에게 열리지 않고 손실 요청이 없다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expectBlocked(page, `${LIST}?cycle=${C1}`, fake)
    expect(fake.calls.filter((c) => /storage-loss/.test(c))).toEqual([])
  })
}

// ---- SCR-STORE-M-01 and SCR-STORE-03 ---------------------------------------------------------------------------------------
for (const role of WRITERS) {
  test(`TC-FR-STORE-04-16-E2E [${role}]: 화면 권한 — 폐기 등록(모바일)은 STORAGE_CREATE 보유 역할에게 열리고 금액 필드가 없다`, async ({ page }) => {
    const fake = await enter(page, MOBILE, role)
    await mobileReady(page)
    await expect(page.getByRole('button', { name: '폐기 승인 요청', exact: true })).toBeEnabled()
    await expect(page.getByText(MONEY_WORDS)).toHaveCount(0)
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    expect(fake.calls.filter((c) => /storage-loss|approvals/.test(c))).toEqual([]) // the mobile form asks for neither the loss nor the approval list
    expect(fake.responses.filter((b) => MONEY_KEYS.some((k) => b.includes(`"${k}"`)))).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

for (const role of ['CONSULTANT', ...DENIED] as RoleCode[]) {
  test(`TC-FR-STORE-04-16-E2E [${role}]: 화면 권한 — 폐기 등록(모바일)은 STORAGE_CREATE 없는 역할에게 열리지 않고 저장 요청이 없다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expectBlocked(page, MOBILE, fake)
    expect(disposalPosts(fake)).toEqual([])
  })
}

for (const role of APPROVERS) {
  test(`TC-FR-STORE-04-16-E2E [${role}]: 화면 권한 — 폐기 승인(PC)은 STORAGE_APPROVE 보유 역할에게 열리고 승인·반려가 보이며, 본인 요청은 비활성이다`, async ({ page }) => {
    const fake = await enter(page, `${APPROVAL}?lot=${LOT_MINE}&txn=71000000-0000-4000-8000-000000000003`, role)
    await approvalReady(page)
    const d = approvalDetail(page)
    await expect(d.getByRole('button', { name: '승인', exact: true })).toBeDisabled() // own request
    await expect(d.getByRole('button', { name: '반려', exact: true })).toBeDisabled()
    await expect(d).toContainText('본인 등록 건은 승인할 수 없습니다')
    await openPending(page, 'LOT-A', '100')
    await expect(d.getByRole('button', { name: '승인', exact: true })).toBeEnabled()
    await expect(d.getByRole('button', { name: '반려', exact: true })).toBeEnabled()
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    expect(decidePosts(fake)).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

for (const role of ['FIELD_WORKER', 'CONSULTANT', ...DENIED] as RoleCode[]) {
  test(`TC-FR-STORE-04-16-E2E [${role}]: 화면 권한 — 폐기 승인(PC)은 STORAGE_APPROVE 없는 역할(현장작업자 포함)에게 열리지 않고 승인 대기 요청이 없다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expectBlocked(page, APPROVAL, fake)
    expect(fake.calls.filter((c) => /approvals|inventory-txns/.test(c))).toEqual([])
  })
}
