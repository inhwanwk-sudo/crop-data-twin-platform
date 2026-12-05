// @trace FR-DISASTER-01 FR-DISASTER-02 FR-DISASTER-04 FR-DISASTER-05 FR-AUTH-04
// Role rules of SCR-DISASTER-01 (PC) and SCR-DISASTER-M-01 (mobile): who sees the menu and the screens, who may write, and that a FIELD_WORKER never sees, requests or sends a
// money field (ADR-0176 #2, API 403). One role per case (QA-D-063). MOCK MODE (support/fakeDisaster.ts, seed permissions of DDL 18): DISASTER_CREATE / DISASTER_VIEW =
// FARM_OWNER, FARM_MANAGER, FIELD_WORKER; SALES_MANAGER, ACCOUNT_MANAGER, CONSULTANT and SYS_ADMIN hold neither. Money = FARM_OWNER and FARM_MANAGER only.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, sidebar } from '../menu/support/helpers'
import { C1, L_MINE_OPEN, type RoleCode } from './support/fakeDisaster'
import { LIST, MONEY_KEYS, MONEY_WORDS, NEW, createPosts, detail, disasterCalls, enter, fillRequired, formReady, goInApp, listReady, openRow, region } from './support/helpers'

const ALLOWED: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER']
const MONEY: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER']
const DENIED: RoleCode[] = ['SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN']

const menuLink = (page: import('@playwright/test').Page) => sidebar(page).getByRole('link', { name: '재해 관리' })
const writeButtons = ['손실액 입력', '정정', '재해 종료', '재해 기록 취소']

async function expectBlocked(page: import('@playwright/test').Page, url: string, fake: Awaited<ReturnType<typeof enter>>) {
  await goInApp(page, url)
  await expect(page).toHaveURL(/\/forbidden/)
  expect(disasterCalls(fake).filter((c) => /disaster-logs|disaster-loss/.test(c))).toEqual([]) // no disaster request was made
}

for (const role of ALLOWED) {
  test(`TC-FR-DISASTER-01-15-E2E [${role}]: 화면 권한 — DISASTER_VIEW 보유 역할은 메뉴와 목록을 보고, 삭제 버튼은 없다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expandAllGroups(page)
    await expect(menuLink(page)).toBeVisible()
    await menuLink(page).click()
    await listReady(page)
    await expect(region(page, '재해 기록').getByRole('row')).not.toHaveCount(1)
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    expect(fake.calls.some((c) => c.startsWith('GET /disaster-logs'))).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test(`TC-FR-DISASTER-01-15-E2E [${role}]: 화면 권한 — 쓰기 동작(정정·재해 종료·재해 기록 취소)은 DISASTER_CREATE 보유 역할에게 보이고, 손실액 입력은 대표·관리자에게만`, async ({ page }) => {
    await enter(page, LIST, role)
    await listReady(page)
    await openRow(page, '2027-10-01') // a record this user wrote (L_MINE_OPEN, ongoing, no loss yet)
    for (const name of ['정정', '재해 종료', '재해 기록 취소']) {
      await expect(detail(page).getByRole('button', { name, exact: true })).toBeEnabled()
    }
    const input = detail(page).getByRole('button', { name: '손실액 입력', exact: true })
    await expect(input).toHaveCount(MONEY.includes(role) ? 1 : 0) // hidden (not disabled) for a role without the right
  })
}

for (const role of DENIED) {
  test(`TC-FR-DISASTER-01-15-E2E [${role}]: 화면 권한 — DISASTER_VIEW 없는 역할은 메뉴 비노출·직접 URL 차단(PC·모바일)·재해 API 호출 0`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expandAllGroups(page)
    await expect(menuLink(page)).toHaveCount(0)
    await expectBlocked(page, LIST, fake)
    await expectBlocked(page, NEW, fake)
  })
}

test('TC-FR-DISASTER-01-15-E2E [조회 전용]: DISASTER_VIEW만 있으면 목록·상세는 보이고 쓰기 동작은 숨겨진다(요청도 없음), 입력 화면은 막힌다', async ({ page }) => {
  const fake = await enter(page, LIST, 'FARM_MANAGER', ['DISASTER_VIEW', 'CODE_MASTER_VIEW', 'CROP_CYCLE_VIEW'])
  await listReady(page)
  await openRow(page, '2027-10-01')
  for (const name of writeButtons) await expect(detail(page).getByRole('button', { name, exact: true })).toHaveCount(0)
  await detail(page).getByRole('button', { name: '사진 보기' }).click()
  const dlg = page.getByRole('dialog', { name: '증빙 사진' })
  await expect(dlg.getByRole('img')).not.toHaveCount(0)
  await expect(dlg.getByRole('button', { name: '사진 추가' })).toHaveCount(0) // read-only viewer
  expect(fake.writes).toEqual([])
  await page.keyboard.press('Escape')
  await goInApp(page, NEW)
  await expect(page).toHaveURL(/\/forbidden/)
})

for (const role of ALLOWED) {
  test(`TC-FR-DISASTER-02-05-E2E [${role}]: 화면 권한 — 손실 칸·합계 카드·손실액 미입력 필터는 ${MONEY.includes(role) ? '대표·관리자에게 보인다' : 'FIELD_WORKER에게 없고 요청도 없다'}`, async ({ page }) => {
    const fake = await enter(page, LIST, role)
    await listReady(page)
    const heads = region(page, '재해 기록').getByRole('columnheader', { name: '손실추정액', exact: true })
    const filter = page.getByLabel('손실액 미입력만 보기')
    const card = region(page, '재해 손실 요약')
    if (MONEY.includes(role)) {
      await expect(heads).toHaveCount(1)
      await expect(filter).toHaveCount(1)
      await expect(card).toBeVisible()
      await page.getByLabel('작형', { exact: true }).selectOption(C1)
      await page.getByRole('button', { name: '조회' }).click()
      await expect(card).toContainText('추정치')
      return
    }
    await expect(heads).toHaveCount(0)
    await expect(filter).toHaveCount(0)
    await expect(card).toHaveCount(0)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await page.getByRole('button', { name: '조회' }).click()
    await openRow(page, '2027-10-01')
    await expect(page.getByText(MONEY_WORDS)).toHaveCount(0)
    // on the wire: no loss endpoint, no money filter, no money key in any answer
    expect(fake.urls.filter((u) => /disaster-loss|loss_missing/.test(u))).toEqual([])
    expect(fake.responses.filter((b) => MONEY_KEYS.some((k) => b.includes(`"${k}"`)))).toEqual([])
    expect(fake.responses.length).toBeGreaterThan(0)
  })
}

for (const role of DENIED) {
  test(`TC-FR-DISASTER-02-05-E2E [${role}]: 화면 권한 — 손실 합계 화면(SCR-DISASTER-01)은 DISASTER_VIEW 없는 역할에게 열리지 않는다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expectBlocked(page, LIST, fake)
  })
}

test('TC-FR-DISASTER-02-05-E2E [FIELD_WORKER]: 모바일 등록 요청 본문에 금액 필드가 없다', async ({ page }) => {
  const fake = await enter(page, NEW, 'FIELD_WORKER')
  await formReady(page)
  await fillRequired(page)
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(createPosts(fake)).toHaveLength(1)
  for (const k of MONEY_KEYS) expect(JSON.stringify(createPosts(fake)[0].body)).not.toContain(k)
})

test('TC-FR-DISASTER-02-05-E2E [FIELD_WORKER]: 본인 기록 정정 요청에 금액 필드가 없다(손실액 입력 폼 자체가 없다)', async ({ page }) => {
  const fake = await enter(page, LIST, 'FIELD_WORKER')
  await listReady(page)
  await openRow(page, '2027-10-01')
  await detail(page).getByRole('button', { name: '정정', exact: true }).click()
  const form = page.getByRole('form', { name: '재해 정정' })
  await expect(form.getByLabel(/손실/)).toHaveCount(0)
  await form.getByLabel('피해면적(㎡)', { exact: true }).fill('310')
  await form.getByLabel('정정 사유').fill('재측량')
  await form.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
  for (const w of fake.writes) for (const k of MONEY_KEYS) expect(JSON.stringify(w.body)).not.toContain(k)
  expect(fake.writes).toHaveLength(1)
  expect(fake.rows.find((r) => r.disaster_log_id === L_MINE_OPEN)!.damaged_area_m2).toBe(310)
})

test('TC-FR-DISASTER-02-05-E2E [FIELD_WORKER]: 다른 사람이 쓴 기록의 정정·재해 종료·취소·사진 추가는 비활성+사유(본인 기록만)', async ({ page }) => {
  const fake = await enter(page, LIST, 'FIELD_WORKER')
  await listReady(page)
  await openRow(page, '2027-09-10') // L_OPEN written by someone else
  for (const name of ['정정', '재해 종료', '재해 기록 취소']) {
    const b = detail(page).getByRole('button', { name, exact: true })
    await expect(b).toBeDisabled()
    await expect(b).toHaveAttribute('title', '본인이 작성한 기록만 처리할 수 있습니다.')
  }
  await detail(page).getByRole('button', { name: '사진 보기' }).click()
  const dlg = page.getByRole('dialog', { name: '증빙 사진' })
  await expect(dlg.getByRole('button', { name: '사진 추가' })).toBeDisabled()
  await expect(dlg).toContainText('본인이 작성한 기록만')
  expect(fake.writes).toEqual([])
})

for (const role of ALLOWED) {
  test(`TC-FR-DISASTER-04-07-E2E [${role}]: 화면 권한 — 재해유형(원인)·피해증상 선택이 있는 입력 화면(SCR-DISASTER-M-01)은 DISASTER_CREATE 보유 역할에게 열린다`, async ({ page }) => {
    const fake = await enter(page, NEW, role)
    await formReady(page)
    await expect(page.getByRole('radiogroup', { name: '재해유형' }).getByRole('radio')).toHaveCount(5)
    await expect(page.getByLabel('피해증상', { exact: true })).toBeVisible()
    await fillRequired(page)
    await page.getByLabel('피해증상', { exact: true }).selectOption({ label: '도복' })
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page).toHaveURL(/\/m\/home$/)
    expect(createPosts(fake)).toHaveLength(1)
    for (const k of MONEY_KEYS) expect(Object.keys(createPosts(fake)[0].body)).not.toContain(k)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

for (const role of DENIED) {
  test(`TC-FR-DISASTER-04-07-E2E [${role}]: 화면 권한 — DISASTER_CREATE 없는 역할은 입력 화면 직접 URL 차단·재해 API 호출 0`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expectBlocked(page, NEW, fake)
  })
}

test('TC-FR-DISASTER-04-07-E2E [조회 전용]: DISASTER_VIEW만 있는 역할은 입력 화면에 들어갈 수 없고 코드 선택지도 요청하지 않는다', async ({ page }) => {
  const fake = await enter(page, '/forbidden', 'FARM_MANAGER', ['DISASTER_VIEW', 'CODE_MASTER_VIEW'])
  await goInApp(page, NEW)
  await expect(page).toHaveURL(/\/forbidden/)
  expect(fake.calls.filter((c) => /code-|disaster/.test(c))).toEqual([])
})

for (const role of ALLOWED) {
  test(`TC-FR-DISASTER-05-07-E2E [${role}]: 화면 권한 — 정정 화면의 재해유형·피해증상 선택은 DISASTER_CREATE 보유 역할에게 열리고(본인 기록), 대분류는 선택지가 아니다`, async ({ page }) => {
    await enter(page, LIST, role)
    await listReady(page)
    await openRow(page, '2027-10-01') // written by this user
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    const form = page.getByRole('form', { name: '재해 정정' })
    const causes = await form.getByLabel('재해유형', { exact: true }).locator('option').allTextContents()
    expect(causes.sort()).toEqual(['가뭄', '도복', '침수', '태풍', '폭염'])
    expect(await form.getByLabel('피해증상', { exact: true }).locator('option').allTextContents()).toEqual(['선택 안 함', '도복'])
    await expect(form.getByLabel(/손실/)).toHaveCount(MONEY.includes(role) ? 1 : 0)
  })
}

for (const role of DENIED) {
  test(`TC-FR-DISASTER-05-07-E2E [${role}]: 화면 권한 — 분류 코드 정정 화면은 비허용 역할에게 메뉴 비노출·직접 URL 차단`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expandAllGroups(page)
    await expect(menuLink(page)).toHaveCount(0)
    await expectBlocked(page, LIST, fake)
  })
}
