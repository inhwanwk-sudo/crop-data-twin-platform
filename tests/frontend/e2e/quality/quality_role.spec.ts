// @trace FR-QUAL-01 FR-QUAL-02 FR-QUAL-03 FR-QUAL-04 FR-QUAL-05 FR-QUAL-06 FR-AUTH-04 FR-AUTH-06
// Role rules of SCR-QUAL-01 / SCR-QUAL-02 (WO-424): who sees the menu and the screens, who may write, who may approve (requester != approver, preparation account), and that a role without
// QUALITY_VIEW never reaches the screens nor makes a quality request (FIELD_WORKER holds no QUALITY_* permission: nothing about price, payment or profit is shown or fetched).
// One role per case (QA-D-063). MOCK MODE (seed permissions of DDL 18): QUALITY_VIEW + CREATE + APPROVE = FARM_OWNER, FARM_MANAGER; QUALITY_VIEW only = SALES_MANAGER, CONSULTANT;
// none = ACCOUNT_MANAGER, FIELD_WORKER, SYS_ADMIN.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, sidebar } from '../menu/support/helpers'
import { C1, Q1, type RoleCode } from './support/fakeQuality'
import { CHANGES, LIST, MONEY_WORDS, approveButton, changeDetail, changesReady, decisions, enter, goInApp, openChange, openTest, pickCycle, qualityCalls, qualityReady, region, rejectButton, testDetail, testRow } from './support/helpers'

const FULL: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER']
const VIEW_ONLY: RoleCode[] = ['SALES_MANAGER', 'CONSULTANT']
const DENIED: RoleCode[] = ['ACCOUNT_MANAGER', 'FIELD_WORKER', 'SYS_ADMIN']

const menuLink = (page: Page) => sidebar(page).getByRole('link', { name: '품질 관리' })
const isQualityRequest = (c: string) => /quality-|harvest-logs/.test(c)

async function expectBlocked(page: Page, url: string, fake: Awaited<ReturnType<typeof enter>>) {
  await goInApp(page, url)
  await expect(page).toHaveURL(/\/forbidden/)
  expect(fake.calls.filter(isQualityRequest)).toEqual([]) // no quality request was made
}
async function blockedRole(page: Page, role: RoleCode) {
  const fake = await enter(page, '/forbidden', role)
  await expandAllGroups(page)
  await expect(menuLink(page)).toHaveCount(0)
  await expectBlocked(page, LIST, fake)
  await expectBlocked(page, CHANGES, fake)
  if (role === 'FIELD_WORKER') {
    expect(fake.responses.join('')).toBe('') // a field worker gets no quality payload at all
    await expect(page.locator('body')).not.toContainText(MONEY_WORDS)
  }
}

// ---- TC-FR-QUAL-01-09 (SCR-QUAL-01) ---------------------------------------------------------------------------------------------------
for (const role of FULL) {
  test(`TC-FR-QUAL-01-09-E2E [${role}]: 화면 권한 — 메뉴로 SCR-QUAL-01에 들어가 등록 폼과 행 작업(정정·등급 변경 요청·품질검사 취소)을 쓸 수 있고 삭제 버튼은 없다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expandAllGroups(page)
    await expect(menuLink(page)).toBeVisible()
    await menuLink(page).click()
    await qualityReady(page)
    await pickCycle(page)
    await expect(region(page, '품질검사 등록')).toBeVisible()
    await openTest(page, '2027-09-25')
    await expect(testDetail(page).getByRole('button', { name: '측정값 정정', exact: true })).toBeEnabled()
    await expect(testDetail(page).getByRole('button', { name: '품질검사 취소', exact: true })).toBeEnabled()
    await expect(testDetail(page).getByRole('link', { name: '등급 변경 요청', exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    expect(fake.calls.some((c) => c.startsWith('GET /quality-tests'))).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}
for (const role of VIEW_ONLY) {
  test(`TC-FR-QUAL-01-09-E2E [${role}]: 화면 권한 — 조회 권한만 있으면 목록·상세는 보이고 등록 폼과 쓰기 동작은 숨겨진다(수확 기록 요청도 없다)`, async ({ page }) => {
    const fake = await enter(page, LIST, role)
    await qualityReady(page)
    await pickCycle(page)
    await expect(region(page, '품질검사 등록')).toHaveCount(0)
    await openTest(page, '2027-09-25')
    await expect(testDetail(page).getByRole('button')).toHaveCount(0) // hidden, not disabled
    await expect(testDetail(page).getByRole('link', { name: '등급 변경 요청' })).toHaveCount(0)
    await expect(page.getByText('조회 권한만 있어 등록·정정·취소는 할 수 없습니다.')).toBeVisible()
    expect(fake.calls.filter((c) => c.startsWith('GET /harvest-logs'))).toEqual([])
    expect(fake.writes).toEqual([])
  })
}
for (const role of DENIED) {
  test(`TC-FR-QUAL-01-09-E2E [${role}]: 화면 권한 — QUALITY_VIEW 없는 역할은 메뉴 비노출·직접 URL 차단·품질 요청 0(민감정보 미노출)`, async ({ page }) => {
    await blockedRole(page, role)
  })
}

// ---- TC-FR-QUAL-02-05 (SCR-QUAL-01: grade fields of the registration form) ------------------------------------------------------------------
for (const role of FULL) {
  test(`TC-FR-QUAL-02-05-E2E [${role}]: 화면 권한 — QUALITY_CREATE 보유 역할만 공식·거래처 등급을 고르는 등록 폼을 본다`, async ({ page }) => {
    await enter(page, LIST, role)
    await qualityReady(page)
    await pickCycle(page)
    const form = region(page, '품질검사 등록')
    await expect(form.getByLabel('공식 등급', { exact: true })).toBeVisible()
    await expect(form.getByLabel('거래처 등급', { exact: true })).toBeVisible()
  })
}
for (const role of VIEW_ONLY) {
  test(`TC-FR-QUAL-02-05-E2E [${role}]: 화면 권한 — 등급을 고르는 등록 폼은 조회 전용 역할에게 숨겨지고 등급은 읽기 전용으로만 보인다`, async ({ page }) => {
    await enter(page, LIST, role)
    await qualityReady(page)
    await pickCycle(page)
    await expect(page.getByLabel('공식 등급', { exact: true })).toHaveCount(0)
    await expect(page.getByLabel('거래처 등급', { exact: true })).toHaveCount(0)
    await expect(testRow(page, '2027-10-06').getByRole('cell').nth(2)).toContainText('A사 특등') // visible as a value
  })
}
test('TC-FR-QUAL-02-05-E2E [QUALITY_VIEW만 가진 관리자]: 화면 권한 — 쓰기 권한을 일부러 뺀 계정은 등록 폼이 숨겨진다', async ({ page }) => {
  await enter(page, LIST, 'FARM_MANAGER', ['QUALITY_VIEW', 'CROP_CYCLE_VIEW'])
  await qualityReady(page)
  await pickCycle(page)
  await expect(region(page, '품질검사 등록')).toHaveCount(0)
})
for (const role of DENIED) {
  test(`TC-FR-QUAL-02-05-E2E [${role}]: 화면 권한 — QUALITY_VIEW 없는 역할은 등급 화면에 들어갈 수 없고 코드 요청도 없다`, async ({ page }) => {
    await blockedRole(page, role)
  })
}

// ---- TC-FR-QUAL-03-05 (KPI) ----------------------------------------------------------------------------------------------------------------
for (const role of [...FULL, ...VIEW_ONLY]) {
  test(`TC-FR-QUAL-03-05-E2E [${role}]: 화면 권한 — QUALITY_VIEW 보유 역할은 상품화율·불량률 KPI와 표본 참고값을 본다`, async ({ page }) => {
    const fake = await enter(page, LIST, role)
    await qualityReady(page)
    await pickCycle(page)
    await expect(region(page, '상품화율·불량률 KPI').getByText('54.8%', { exact: true })).toBeVisible()
    await expect(region(page, '참고(표본 기준)')).toBeVisible()
    expect(fake.calls).toContain(`GET /crop-cycles/${C1}/quality-rates`)
  })
}
for (const role of DENIED) {
  test(`TC-FR-QUAL-03-05-E2E [${role}]: 화면 권한 — QUALITY_VIEW 없는 역할은 KPI 화면·quality-rates 요청이 없다(판매단가·손익 미노출)`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expectBlocked(page, LIST, fake)
    expect(fake.calls.some((c) => c.includes('quality-rates'))).toBe(false)
    await expect(page.locator('body')).not.toContainText(MONEY_WORDS)
  })
}

// ---- TC-FR-QUAL-04-15 (SCR-QUAL-02: approval rights) ---------------------------------------------------------------------------------------
for (const role of FULL) {
  test(`TC-FR-QUAL-04-15-E2E [${role}]: 화면 권한 — 승인권자는 다른 사람이 요청한 건에 승인·반려 버튼을 쓸 수 있다`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expandAllGroups(page)
    await menuLink(page).click()
    await goInApp(page, CHANGES)
    await changesReady(page)
    await openChange(page, '2027-10-06', '거래처 등급')
    await expect(approveButton(page)).toBeEnabled()
    await expect(rejectButton(page)).toBeEnabled()
    expect(decisions(fake)).toHaveLength(0) // looking is not deciding
  })
  test(`TC-FR-QUAL-04-15-E2E [${role}]: 화면 권한 — 본인이 요청한 건은 승인·반려가 비활성이고 사유 \'본인이 요청한 건은 승인할 수 없습니다\'가 보인다(눌러도 요청 없음)`, async ({ page }) => {
    const fake = await enter(page, CHANGES, role)
    await changesReady(page)
    await openChange(page, '2027-10-12', '공식 등급') // requested by ME
    await expect(approveButton(page)).toBeDisabled()
    await expect(rejectButton(page)).toBeDisabled()
    await expect(changeDetail(page).getByText('본인이 요청한 건은 승인할 수 없습니다.')).toBeVisible()
    await expect(changeDetail(page).getByText('본인이 요청한 건은 반려할 수 없습니다.')).toBeVisible()
    await approveButton(page).click({ force: true })
    expect(decisions(fake)).toHaveLength(0)
  })
}
test('TC-FR-QUAL-04-15-E2E [준비 계정]: 화면 권한 — 준비 계정(FARM_STARTUP_PREP)은 승인·반려가 사전 비활성+사유이고 요청을 보내지 않는다', async ({ page }) => {
  const fake = await enter(page, CHANGES, 'FARM_OWNER', undefined, 'FARM_STARTUP_PREP')
  await changesReady(page)
  await openChange(page, '2027-10-06', '거래처 등급')
  await expect(approveButton(page)).toBeDisabled()
  await expect(rejectButton(page)).toBeDisabled()
  await expect(changeDetail(page).getByText('준비 계정에서는 승인·반려할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.')).toBeVisible()
  await approveButton(page).click({ force: true })
  expect(decisions(fake)).toHaveLength(0)
})
for (const role of VIEW_ONLY) {
  test(`TC-FR-QUAL-04-15-E2E [${role}]: 화면 권한 — 조회 전용 역할은 목록·이력만 보고 승인·반려 버튼과 변경 요청 폼은 숨겨진다`, async ({ page }) => {
    const fake = await enter(page, `${CHANGES}?test=${Q1}`, role)
    await changesReady(page)
    await expect(region(page, '등급 변경 요청')).toHaveCount(0)
    await expect(region(page, '변경 이력')).toBeVisible()
    await openChange(page, '2027-10-06', '거래처 등급')
    await expect(approveButton(page)).toHaveCount(0)
    await expect(rejectButton(page)).toHaveCount(0)
    await expect(changeDetail(page)).toContainText('거래처 재판정')
    expect(fake.writes).toEqual([])
  })
}
for (const role of DENIED) {
  test(`TC-FR-QUAL-04-15-E2E [${role}]: 화면 권한 — 품질 권한이 없는 역할은 승인 화면에 들어갈 수 없다(메뉴 비노출·직접 URL 차단·요청 0)`, async ({ page }) => {
    const fake = await enter(page, '/forbidden', role)
    await expectBlocked(page, CHANGES, fake)
  })
}

// ---- TC-FR-QUAL-05-07 (grade system: management is the code master of the system administrator, not these screens) -------------------------
for (const role of FULL) {
  test(`TC-FR-QUAL-05-07-E2E [${role}]: 화면 권한 — 두 화면 어디에도 등급 대분류·상세코드를 만들거나 바꾸는 동작이 없다(시스템관리자의 기준정보 코드 관리 영역)`, async ({ page }) => {
    await enter(page, LIST, role)
    await qualityReady(page)
    await pickCycle(page)
    await openTest(page, '2027-09-25')
    await expect(page.getByRole('button', { name: /코드|등급 (추가|삭제|수정)|체계/ })).toHaveCount(0)
    await goInApp(page, `${CHANGES}?test=${Q1}`)
    await changesReady(page)
    await expect(page.getByRole('button', { name: /코드|등급 (추가|삭제|수정)|체계/ })).toHaveCount(0)
  })
}
for (const role of VIEW_ONLY) {
  test(`TC-FR-QUAL-05-07-E2E [${role}]: 화면 권한 — 조회 전용 역할은 등급 값을 읽기만 하고 등급 체계 선택·변경 동작은 숨겨진다`, async ({ page }) => {
    await enter(page, CHANGES, role)
    await changesReady(page)
    await openChange(page, '2027-10-06', '거래처 등급')
    await expect(changeDetail(page)).toContainText('A사 일반')
    await expect(page.getByRole('radio')).toHaveCount(0)
    await expect(page.getByRole('combobox')).toHaveCount(0)
  })
}
for (const role of DENIED) {
  test(`TC-FR-QUAL-05-07-E2E [${role}]: 화면 권한 — ${role === 'SYS_ADMIN' ? '시스템관리자도 품질 화면에는 권한이 없고(코드는 기준정보 코드 관리에서 관리)' : '품질 권한이 없는 역할은'} 두 화면 모두 직접 URL이 차단된다`, async ({ page }) => {
    await blockedRole(page, role)
  })
}

// ---- TC-FR-QUAL-06-07 (unconfirmed grade criteria are visible to everyone who may see grades) ------------------------------------------------
for (const role of FULL) {
  test(`TC-FR-QUAL-06-07-E2E [${role}]: 화면 권한 — 등록 권한 역할은 정량 기준 미확정 등급을 고를 수 있고 \'기준 미확정\' 표시가 함께 보인다`, async ({ page }) => {
    await enter(page, LIST, role)
    await qualityReady(page)
    await pickCycle(page)
    const options = await region(page, '품질검사 등록').getByLabel('공식 등급', { exact: true }).locator('option').allTextContents()
    expect(options.filter((t) => t.includes('기준 미확정'))).toHaveLength(4)
  })
}
for (const role of VIEW_ONLY) {
  test(`TC-FR-QUAL-06-07-E2E [${role}]: 화면 권한 — 조회 전용 역할에게도 미확정 등급은 \'기준 미확정\' 표시와 함께 읽기 전용으로 보인다`, async ({ page }) => {
    await enter(page, LIST, role)
    await qualityReady(page)
    await pickCycle(page)
    await expect(testRow(page, '2027-09-25').getByRole('cell').nth(1)).toContainText('기준 미확정')
  })
}
for (const role of DENIED) {
  test(`TC-FR-QUAL-06-07-E2E [${role}]: 화면 권한 — QUALITY_VIEW 없는 역할은 등급 화면에 들어갈 수 없다(민감정보 미노출)`, async ({ page }) => {
    await blockedRole(page, role)
  })
}
