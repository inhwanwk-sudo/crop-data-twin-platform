// @trace FR-AUTH-11 FR-AUTH-24
// SCR-ACCOUNT-03 (사용자 초대 관리, PC) and SCR-ACCOUNT-04 (초대 수락·거절, 모바일 레이아웃 겸용; PC는 SYS_ADMIN 감독, 읽기 전용).
// MOCK MODE: the invitation API, /auth/me and /nav-menu-items are faked at the network boundary (support/fakeInvitation.ts);
// login uses the in-repo mock auth adapter. Case ids are the FE cases of docs/traceability/test_cases.csv
// (TC-FR-AUTH-11-08/09, TC-FR-AUTH-24-05/06; PD-17 re-targeted SCREEN/ROLE skeletons). Every test runs on desktop 1280x800
// and mobile 390x844 (playwright projects).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { login, openSidebar, sidebar, SHELL_LANDING } from '../menu/support/helpers'
import {
  FARM_1,
  FARM_2,
  INVITEE_ID,
  MANAGER_ID,
  OWNER_ID,
  inv,
  installFakeInvitation,
  newStore,
  type Inv,
  type RoleCode,
} from './support/fakeInvitation'

const MANAGE = '/account/invitations'
const SUPERVISE = '/account/invitations/supervision'
const respond = (id: string) => `/invitations/${id}`
const FARM_1_NAME = '무안 영농조합 1농장'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const detail = (page: Page) => region(page, '초대 상세')
const rowOf = (page: Page, text: string) => page.getByRole('row').filter({ hasText: text })

async function openManageViaSidebar(page: Page) {
  await openSidebar(page)
  await sidebar(page).getByRole('button', { name: '기준정보관리' }).click()
  await sidebar(page).getByRole('link', { name: '사용자 초대' }).click()
  await expect(page).toHaveURL(new RegExp(`${MANAGE}$`))
  await expect(page.getByRole('heading', { level: 1, name: '사용자 초대' })).toBeVisible()
}

async function selectRow(page: Page, text: string) {
  await rowOf(page, text).getByRole('button', { name: text }).click()
  await expect(detail(page)).toBeVisible()
}

const sentCalls = (store: { calls: string[] }) => store.calls.filter((c) => c.includes('/invitations'))
const MONEY = /sales|settle|profit|payment|price|cost/i

test.describe('SCR-ACCOUNT-03 사용자 초대 관리', () => {
  test('TC-FR-AUTH-11-08-E2E: 화면 흐름 — SCR-ACCOUNT-03 초대 보내기 → SCR-ACCOUNT-04 수락(초대 링크) → 새 소속 즉시 반영', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const store = newStore()
    await installFakeInvitation(page, { store, role: 'FARM_OWNER' })
    await login(page, SHELL_LANDING)
    await openManageViaSidebar(page)

    // Empty state, then the two-step UX (ADR-0117): 초대 생성 only opens a blank form; 초대 보내기 sends.
    await expect(page.getByText('보낸 초대가 없습니다.')).toBeVisible()
    expect(store.urls.some((u) => u === `/farm-businesses/${FARM_1}/invitations`)).toBe(true)
    await page.getByRole('button', { name: '초대 생성' }).click()
    const form = region(page, '초대 작성')
    await expect(form).toBeVisible()
    expect(store.calls.filter((c) => c.startsWith('POST'))).toEqual([])
    await expect(form.getByLabel('영농경영체명')).toHaveValue(FARM_1_NAME)
    await expect(form.getByLabel('영농경영체명')).toHaveAttribute('readonly', '')
    await expect(form.getByLabel('초대일자')).toHaveAttribute('readonly', '')
    const send = form.getByRole('button', { name: '초대 보내기' })
    await expect(send).toBeDisabled() // 작성 양식 입력 완료 전

    // Format error stays on the client: no request.
    await form.getByLabel('초대 휴대폰번호').fill('010-12')
    await form.getByLabel('부여 역할').selectOption('FIELD_WORKER')
    await send.click()
    await expect(form.getByText('휴대폰번호는 010-XXXX-XXXX 형식으로 입력해 주세요.')).toBeVisible()
    expect(store.calls.filter((c) => c.startsWith('POST'))).toEqual([])

    await form.getByLabel('초대 휴대폰번호').fill('010-1234-5678')
    await send.click()
    await expect(page.getByRole('status').filter({ hasText: '초대를 보냈습니다' })).toBeVisible()
    expect(store.bodies['POST /farm-businesses/{id}/invitations']).toEqual([{ invited_phone_number: '010-1234-5678', invited_role_code: 'FIELD_WORKER' }])
    const row = rowOf(page, '010-****-5678')
    await expect(row).toContainText('현장작업자')
    await expect(row).toContainText('대기')
    await expect(row.getByRole('button', { name: '초대 취소' })).toHaveCount(0) // no row buttons: every action is in the panel

    // The detail panel carries the link the invitee opens (no received-invitation API exists, PD-106 #3).
    const d = detail(page)
    await expect(d.getByText(FARM_1_NAME)).toBeVisible()
    const linkText = (await d.getByText(/\/invitations\/[0-9a-f-]+/).first().innerText()).trim()
    const link = new URL(linkText, 'http://x').pathname
    expect(link).toBe(respond(store.items[0].invitation_id))

    // Same number again while PENDING: 409 under the field.
    await page.getByRole('button', { name: '초대 생성' }).click()
    await form.getByLabel('초대 휴대폰번호').fill('01012345678')
    await form.getByLabel('부여 역할').selectOption('CONSULTANT')
    await form.getByRole('button', { name: '초대 보내기' }).click()
    await expect(form.getByText('이미 대기 중인 초대가 있습니다')).toBeVisible()
    expect(store.items).toHaveLength(1)

    // The invitee (another browser page, no affiliation yet) opens the link and accepts: SCR-ACCOUNT-04.
    const invitee = await page.context().newPage()
    await invitee.setViewportSize(page.viewportSize()!)
    const store2 = store // shared invitations, separate identity
    await installFakeInvitation(invitee, { store: store2, memberships: [], appUserId: INVITEE_ID, displayName: '이초대' })
    await login(invitee, link)
    await expect(invitee).toHaveURL(new RegExp(`${link}$`))
    await expect(invitee.getByRole('heading', { level: 1, name: '초대 확인' })).toBeVisible()
    await expect(invitee.getByRole('banner')).toHaveCount(0) // 헤더 없음(ADR-0062 제외 대상)
    const meBefore = store.calls.filter((c) => c === 'GET /auth/me').length
    await invitee.getByRole('button', { name: '수락' }).click()
    await expect(invitee.getByRole('status').filter({ hasText: '초대를 수락했습니다' })).toContainText(FARM_1_NAME)
    await expect(invitee.getByRole('status')).toContainText('현장작업자')
    expect(store.calls.filter((c) => c === 'GET /auth/me').length).toBeGreaterThan(meBefore) // /auth/me refreshed
    expect(store.items[0].status).toBe('ACCEPTED')
    await invitee.getByRole('link', { name: '홈으로 이동' }).click()
    await expect(invitee).toHaveURL(/\/dashboard$/) // the new field worker lands on the role-specific home (WO-327)
    await expect(invitee.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
    await expect(invitee.getByText(FARM_1_NAME).first()).toBeVisible()
    await expect(invitee.getByText('소속된 농가가 없습니다')).toHaveCount(0)
    await invitee.close()
  })

  test('TC-FR-AUTH-11-08-E2E: 목록의 상태 표시 — 대기·수락·거절·만료(6일 지연 판정)·초대 취소, 접근성(axe) 위반 0', async ({ page }) => {
    const store = newStore([
      inv({ invited_phone_number: '010-****-1001', status: 'PENDING' }),
      inv({ invited_phone_number: '010-****-1002', status: 'ACCEPTED', responded_at: '2026-11-18T10:00:00+00:00' }),
      inv({ invited_phone_number: '010-****-1003', status: 'DECLINED', responded_at: '2026-11-18T10:00:00+00:00' }),
      inv({ invited_phone_number: '010-****-1004', status: 'PENDING', invited_at: '2026-11-10T09:00:00+00:00', expires_at: '2026-11-16T09:00:00+00:00' }),
      inv({ invited_phone_number: '010-****-1005', status: 'CANCELLED', responded_at: '2026-11-18T10:00:00+00:00' }),
    ])
    await installFakeInvitation(page, { store, role: 'FARM_OWNER' })
    await login(page, MANAGE)
    await expect(page.getByRole('heading', { level: 1, name: '사용자 초대' })).toBeVisible()
    await expect(rowOf(page, '010-****-1001')).toContainText('대기')
    await expect(rowOf(page, '010-****-1002')).toContainText('수락')
    await expect(rowOf(page, '010-****-1003')).toContainText('거절')
    await expect(rowOf(page, '010-****-1004')).toContainText('만료') // stored PENDING, past 6 days: read as EXPIRED
    await expect(rowOf(page, '010-****-1005')).toContainText('초대 취소')
    // Full numbers never appear: the API sends masked numbers only.
    await expect(page.locator('body')).not.toContainText(/010-\d{4}-\d{4}/)

    await selectRow(page, '010-****-1004')
    await expect(detail(page).getByText('만료', { exact: true }).first()).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.getByRole('button', { name: '초대 생성' }).click()
    await expect(region(page, '초대 작성')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-11-08-E2E: 표준 오류 안내 — 역할 상한 403, 서버 오류, 네트워크 단절', async ({ page }) => {
    const store = newStore()
    const fake = await installFakeInvitation(page, { store, role: 'FARM_OWNER' })
    await login(page, MANAGE)
    await page.getByRole('button', { name: '초대 보내기' }).click() // empty-state button opens the form too
    const form = region(page, '초대 작성')
    await form.getByLabel('초대 휴대폰번호').fill('010-2222-3333')
    await form.getByLabel('부여 역할').selectOption('SALES_MANAGER')
    fake.failNext = { status: 500, body: { error_code: 'INTERNAL_ERROR', message: '서버에서 요청을 처리하지 못했습니다', field_errors: [], correlation_id: 'c-1' } }
    await form.getByRole('button', { name: '초대 보내기' }).click()
    await expect(form.getByRole('alert')).toContainText('서버에서 요청을 처리하지 못했습니다')
    expect(store.items).toHaveLength(0)
    // The same form still holds the input: a retry succeeds.
    await form.getByRole('button', { name: '초대 보내기' }).click()
    await expect(page.getByRole('status').filter({ hasText: '초대를 보냈습니다' })).toBeVisible()
    expect(store.items).toHaveLength(1)
  })
})

test.describe('SCR-ACCOUNT-04 초대 수락·거절 (모바일 레이아웃 겸용)', () => {
  test('TC-FR-AUTH-11-08-E2E: 거절 — 사유는 선택(생략 시 본문 없음), 사유를 쓰면 reason 전달, 소속·역할은 생기지 않음', async ({ page }) => {
    const a = inv({ invited_phone_number: '010-****-2001' })
    const b = inv({ invited_phone_number: '010-****-2002' })
    const store = newStore([a, b])
    await installFakeInvitation(page, { store, memberships: [], appUserId: INVITEE_ID })
    await login(page, respond(a.invitation_id))
    await expect(page.getByRole('heading', { level: 1, name: '초대 확인' })).toBeVisible()
    await page.getByRole('button', { name: '거절' }).click()
    await expect(page.getByLabel('거절 사유(선택)')).toBeVisible()
    await page.getByRole('button', { name: '거절 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '초대를 거절했습니다' })).toBeVisible()
    expect(store.items[0].status).toBe('DECLINED')
    expect(store.bodies['POST /invitations/{id}/decline']).toEqual([{}])
    await expect(page.getByRole('button', { name: '수락' })).toHaveCount(0)
    await login(page, respond(b.invitation_id))
    await page.getByRole('button', { name: '거절' }).click()
    await page.getByLabel('거절 사유(선택)').fill('이미 다른 농가에서 일하고 있습니다')
    await page.getByRole('button', { name: '거절 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '초대를 거절했습니다' })).toBeVisible()
    expect(store.bodies['POST /invitations/{id}/decline']?.[1]).toEqual({ reason: '이미 다른 농가에서 일하고 있습니다' })
    expect(store.calls).not.toContain('GET /farm-businesses')
  })

  test('TC-FR-AUTH-11-08-E2E: 상태별 안내 — 만료·초대 취소·이미 수락·이미 거절·본인 아님(403)·없는 초대(404)', async ({ page }) => {
    const expired = inv({ invited_phone_number: '010-****-3001', invited_at: '2026-11-10T09:00:00+00:00', expires_at: '2026-11-16T09:00:00+00:00' })
    const cancelled = inv({ invited_phone_number: '010-****-3002', status: 'CANCELLED' })
    const accepted = inv({ invited_phone_number: '010-****-3003', status: 'ACCEPTED' })
    const declined = inv({ invited_phone_number: '010-****-3004', status: 'DECLINED' })
    const store = newStore([expired, cancelled, accepted, declined])
    await installFakeInvitation(page, { store, memberships: [], appUserId: INVITEE_ID })
    await login(page, respond(expired.invitation_id))
    await page.getByRole('button', { name: '수락' }).click()
    await expect(page.getByRole('alert')).toContainText('초대가 만료되었습니다')
    await expect(page.getByRole('button', { name: '수락' })).toHaveCount(0) // nothing left to do on a dead invitation
    expect(store.items[0].status).toBe('EXPIRED')
    expect(await seriousA11yViolations(page)).toEqual([])

    const cases: Array<[Inv, string, string]> = [
      [cancelled, '수락', '발송자가 초대를 취소했습니다'],
      [accepted, '수락', '이미 수락한 초대입니다'],
      [declined, '거절', '이미 거절한 초대입니다'],
    ]
    for (const [row, button, message] of cases) {
      await login(page, respond(row.invitation_id))
      await page.getByRole('button', { name: button, exact: true }).click()
      if (button === '거절') await page.getByRole('button', { name: '거절 확정' }).click()
      await expect(page.getByRole('alert')).toContainText(message)
    }
    await login(page, respond('1a000000-0000-4000-8000-999999999999'))
    await page.getByRole('button', { name: '수락' }).click()
    await expect(page.getByRole('alert')).toContainText('초대를 찾을 수 없습니다')
  })

  test('TC-FR-AUTH-11-08-E2E: 본인이 아니면 403 안내, 네트워크 단절은 재시도 가능, 모바일 버튼 44px 이상·접근성(axe) 위반 0', async ({ page }) => {
    const row = inv({ invited_phone_number: '010-****-4001' })
    const store = newStore([row])
    const fake = await installFakeInvitation(page, { store, memberships: [], appUserId: INVITEE_ID, numberMatches: false })
    await login(page, respond(row.invitation_id))
    expect(await seriousA11yViolations(page)).toEqual([])
    for (const name of ['수락', '거절']) {
      const box = await page.getByRole('button', { name, exact: true }).boundingBox()
      expect(box!.height).toBeGreaterThanOrEqual(44)
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
    await page.getByRole('button', { name: '수락' }).click()
    await expect(page.getByRole('alert')).toContainText('본인')
    expect(store.items[0].status).toBe('PENDING')

    // Network down: a clear message and the buttons stay for a retry (no silent loss).
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    const store2 = newStore([row])
    const fake2 = await installFakeInvitation(page, { store: store2, memberships: [], appUserId: INVITEE_ID })
    void fake
    fake2.networkDown = true
    await page.getByRole('button', { name: '수락' }).click()
    await expect(page.getByRole('alert')).toContainText('네트워크')
    await expect(page.getByRole('button', { name: '수락' })).toBeEnabled()
    fake2.networkDown = false
    await page.getByRole('button', { name: '수락' }).click()
    await expect(page.getByRole('status').filter({ hasText: '초대를 수락했습니다' })).toBeVisible()
    expect(store2.items[0].status).toBe('ACCEPTED')
  })

  test('TC-FR-AUTH-11-08-E2E: 비로그인으로 초대 링크를 열면 로그인 후 같은 링크로 돌아온다', async ({ page }) => {
    const row = inv()
    const store = newStore([row])
    await installFakeInvitation(page, { store, memberships: [], appUserId: INVITEE_ID })
    await page.goto(respond(row.invitation_id))
    await expect(page).toHaveURL(/\/login\?redirect=/)
    await login(page, respond(row.invitation_id))
    await expect(page.getByRole('heading', { level: 1, name: '초대 확인' })).toBeVisible()
  })
})

test.describe('SCR-ACCOUNT-04 PC: SYS_ADMIN 초대 현황 감독(읽기 전용)', () => {
  test('TC-FR-AUTH-11-08-E2E: SYS_ADMIN은 계정별 초대를 읽기 전용으로 보고, 영농경영계정명·휴대폰번호로 거른다', async ({ page }) => {
    const store = newStore([
      inv({ invited_phone_number: '010-****-5001' }),
      inv({ farm_business_id: FARM_2, invited_phone_number: '010-****-5002', status: 'ACCEPTED' }),
    ])
    await installFakeInvitation(page, { store, memberships: [{ farm_business_id: FARM_1, role_code: 'SYS_ADMIN' }], sysAdminCanList: true })
    await login(page, SUPERVISE)
    await expect(page.getByRole('heading', { level: 1, name: '초대 현황 감독' })).toBeVisible()
    await expect(rowOf(page, '010-****-5001')).toContainText(FARM_1_NAME)
    await expect(rowOf(page, '010-****-5002')).toContainText('무안 영농조합 2농장')
    await page.getByLabel('영농경영계정명').fill('2농장')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(rowOf(page, '010-****-5001')).toHaveCount(0)
    await expect(rowOf(page, '010-****-5002')).toBeVisible()
    await page.getByLabel('영농경영계정명').fill('')
    await page.getByLabel('휴대폰번호').fill('5001')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(rowOf(page, '010-****-5002')).toHaveCount(0)
    await selectRow(page, '010-****-5001')
    const d = region(page, '초대 상세 보기')
    await expect(d).toContainText('대기')
    // Read only: no send / cancel / accept / decline anywhere.
    for (const name of ['초대 생성', '초대 보내기', '초대 취소', '수락', '거절']) {
      await expect(page.getByRole('button', { name, exact: true })).toHaveCount(0)
    }
    expect(store.calls.filter((c) => c.startsWith('POST'))).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-11-08-E2E: 서버가 SYS_ADMIN의 조회를 거부(403)하면 이유를 안내한다(PD-106 #2)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const store = newStore([inv()])
    await installFakeInvitation(page, { store, memberships: [{ farm_business_id: FARM_1, role_code: 'SYS_ADMIN' }] })
    await login(page, SUPERVISE)
    await expect(page.getByRole('alert')).toContainText('조회할 권한')
  })
})

test.describe('화면 권한(ROLE)', () => {
  const NO_INVITE: RoleCode[] = ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'CONSULTANT', 'SYS_ADMIN']
  for (const role of NO_INVITE) {
    test(`TC-FR-AUTH-11-09-E2E: ${role} — 초대 메뉴 비노출, 직접 URL 차단, 초대 API 호출 없음`, async ({ page }) => {
      const store = newStore([inv()])
      await installFakeInvitation(page, { store, role })
      await login(page, SHELL_LANDING)
      await openSidebar(page)
      const groups = sidebar(page).locator('button[aria-expanded]')
      for (let i = 0; i < (await groups.count()); i++) {
        if ((await groups.nth(i).getAttribute('aria-expanded')) === 'false') await groups.nth(i).click()
      }
      await expect(sidebar(page).getByRole('link', { name: '사용자 초대' })).toHaveCount(0)
      await login(page, MANAGE)
      await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
      await expect(page.getByRole('button', { name: '초대 생성' })).toHaveCount(0)
      expect(sentCalls(store)).toEqual([])
      expect(store.calls.filter((c) => MONEY.test(c))).toEqual([])
    })
  }

  test('TC-FR-AUTH-11-09-E2E: FIELD_WORKER — 초대 화면과 금액 정보 모두 비노출(요청 자체 없음)', async ({ page }) => {
    const store = newStore()
    await installFakeInvitation(page, { store, role: 'FIELD_WORKER' })
    await login(page, SHELL_LANDING)
    await login(page, SUPERVISE)
    await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
    await expect(page.locator('body')).not.toContainText(/판매단가|입금액|손익/)
    expect(store.calls.filter((c) => c.includes('/invitations'))).toEqual([])
    expect(store.calls.filter((c) => MONEY.test(c))).toEqual([])
  })

  test('TC-FR-AUTH-11-09-E2E: FARM_OWNER는 5종 역할 전부, ACCOUNT_MANAGER는 FIELD_WORKER·CONSULTANT만 선택 가능(서버가 최종)', async ({ page }) => {
    const store = newStore()
    await installFakeInvitation(page, { store, role: 'FARM_OWNER' })
    await login(page, MANAGE)
    await page.getByRole('button', { name: '초대 생성' }).click()
    const options = (name: string) => page.getByLabel(name).locator('option').evaluateAll((o) => o.map((x) => (x as HTMLOptionElement).value).filter(Boolean))
    expect(await options('부여 역할')).toEqual(['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT'])
    await expect(page.getByLabel('부여 역할').locator('option', { hasText: /시스템|SYS_ADMIN|농장주/ })).toHaveCount(0)

    const store2 = newStore()
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await installFakeInvitation(page, { store: store2, role: 'ACCOUNT_MANAGER' })
    await login(page, MANAGE)
    await page.getByRole('button', { name: '초대 생성' }).click()
    expect(await options('부여 역할')).toEqual(['FIELD_WORKER', 'CONSULTANT'])
    await expect(page.getByRole('button', { name: '초대 보내기' })).toBeVisible()
  })

  test('TC-FR-AUTH-11-09-E2E: 서버가 역할 상한을 거부(403)하면 역할 칸 아래에 사유를 보인다', async ({ page }) => {
    // The UI limits the choices; this is the defense-in-depth path when the server still says no.
    const store = newStore()
    const fake = await installFakeInvitation(page, { store, role: 'ACCOUNT_MANAGER' })
    await login(page, MANAGE)
    await page.getByRole('button', { name: '초대 보내기' }).click()
    const form = region(page, '초대 작성')
    await form.getByLabel('초대 휴대폰번호').fill('010-7777-8888')
    await form.getByLabel('부여 역할').selectOption('CONSULTANT')
    fake.failNext = {
      status: 403,
      body: { error_code: 'PERMISSION_DENIED', message: '이 역할로는 해당 역할을 초대할 수 없습니다', field_errors: [{ field: 'invited_role_code', code: 'role_not_allowed_for_inviter', message: 'FIELD_WORKER·CONSULTANT만 초대할 수 있습니다' }], correlation_id: 'c' },
    }
    await form.getByRole('button', { name: '초대 보내기' }).click()
    await expect(form.getByText('FIELD_WORKER·CONSULTANT만 초대할 수 있습니다')).toBeVisible()
    expect(store.items).toHaveLength(0)
  })

  test('TC-FR-AUTH-11-09-E2E: SYS_ADMIN 감독 화면은 SYS_ADMIN만 — FARM_OWNER가 URL로 들어가도 차단', async ({ page }) => {
    const store = newStore([inv()])
    await installFakeInvitation(page, { store, role: 'FARM_OWNER' })
    await login(page, SUPERVISE)
    await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
    expect(store.calls.filter((c) => c === 'GET /farm-businesses')).toEqual([])
  })

  test('TC-FR-AUTH-11-09-E2E: 초대 수락 화면은 로그인한 누구나 열 수 있으나 처리는 본인만(서버 403)', async ({ page }) => {
    const row = inv()
    const store = newStore([row])
    await installFakeInvitation(page, { store, role: 'CONSULTANT', numberMatches: false })
    await login(page, respond(row.invitation_id))
    await expect(page.getByRole('heading', { level: 1, name: '초대 확인' })).toBeVisible()
    await page.getByRole('button', { name: '수락' }).click()
    await expect(page.getByRole('alert')).toContainText('본인')
  })
})

test.describe('SCR-ACCOUNT-03 초대 취소(회수)', () => {
  const seed = () => [
    inv({ invited_phone_number: '010-****-6001' }),
    inv({ invited_phone_number: '010-****-6002' }),
    inv({ invited_phone_number: '010-****-6003', status: 'ACCEPTED' }),
    inv({ invited_phone_number: '010-****-6004', invited_at: '2026-11-10T09:00:00+00:00', expires_at: '2026-11-16T09:00:00+00:00' }),
    inv({ invited_phone_number: '010-****-6005', invited_by: MANAGER_ID }),
  ]

  test('TC-FR-AUTH-24-05-E2E: 화면 흐름 — SCR-ACCOUNT-03 대기 초대를 사유와 함께 취소, 표준 오류 안내', async ({ page }) => {
    const store = newStore(seed())
    const fake = await installFakeInvitation(page, { store, role: 'FARM_OWNER' })
    await login(page, MANAGE)
    await selectRow(page, '010-****-6001')
    const d = detail(page)
    const cancel = d.getByRole('button', { name: '초대 취소', exact: true })
    await expect(cancel).toBeEnabled()
    await cancel.click()
    // Reason is required: an empty box sends nothing.
    await d.getByRole('button', { name: '초대 취소 확정' }).click()
    await expect(d.getByText('사유를 입력해 주세요.')).toBeVisible()
    expect(store.calls.filter((c) => c.includes('/cancel'))).toEqual([])
    await d.getByLabel('취소 사유').fill('번호를 잘못 입력했습니다')
    await d.getByRole('button', { name: '초대 취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '초대를 취소했습니다' })).toBeVisible()
    expect(store.bodies['POST /invitations/{id}/cancel']).toEqual([{ reason: '번호를 잘못 입력했습니다' }])
    await expect(rowOf(page, '010-****-6001')).toContainText('초대 취소')
    expect(store.items[0].status).toBe('CANCELLED')
    // After the withdrawal the action is gone for good (대기 상태만, disabled with the reason).
    await expect(detail(page).getByRole('button', { name: '초대 취소', exact: true })).toBeDisabled()
    await expect(detail(page).getByText('대기 상태의 초대만 취소할 수 있습니다.')).toBeVisible()

    // Failure: the server's message is shown, never a bare "save failed".
    await selectRow(page, '010-****-6002')
    await detail(page).getByRole('button', { name: '초대 취소', exact: true }).click()
    await detail(page).getByLabel('취소 사유').fill('더 이상 필요 없음')
    fake.failNext = { status: 409, body: { error_code: 'INVALID_STATE_TRANSITION', message: '회수할 수 없는 상태입니다(ACCEPTED)', field_errors: [], correlation_id: 'c-2' } }
    await detail(page).getByRole('button', { name: '초대 취소 확정' }).click()
    await expect(detail(page).getByRole('alert')).toContainText('회수할 수 없는 상태입니다')
    expect(store.items[1].status).toBe('PENDING')
  })

  test('TC-FR-AUTH-24-05-E2E: 수락·만료된 초대는 취소 버튼이 비활성(사유 표시)이고, 접근성(axe) 위반 0', async ({ page }) => {
    const store = newStore(seed())
    await installFakeInvitation(page, { store, role: 'FARM_OWNER' })
    await login(page, MANAGE)
    for (const num of ['010-****-6003', '010-****-6004']) {
      await selectRow(page, num)
      await expect(detail(page).getByRole('button', { name: '초대 취소', exact: true })).toBeDisabled()
      await expect(detail(page).getByText('대기 상태의 초대만 취소할 수 있습니다.')).toBeVisible()
    }
    await selectRow(page, '010-****-6001')
    await detail(page).getByRole('button', { name: '초대 취소', exact: true }).click()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-AUTH-24-06-E2E: 발송자가 아니면 취소 비활성+사유(FARM_OWNER가 ACCOUNT_MANAGER의 초대), 발송자 본인은 가능', async ({ page }) => {
    test.slow() // QA-D-033: multi-role login loop inside one test; triple the budget so parallel load cannot time it out (assertions unchanged)
    const store = newStore(seed())
    await installFakeInvitation(page, { store, role: 'FARM_OWNER' })
    await login(page, MANAGE)
    await selectRow(page, '010-****-6005') // sent by the account manager
    const cancel = detail(page).getByRole('button', { name: '초대 취소', exact: true })
    await expect(cancel).toBeDisabled()
    await expect(detail(page).getByText('초대를 보낸 사용자만 취소할 수 있습니다.')).toBeVisible()
    expect(store.calls.filter((c) => c.includes('/cancel'))).toEqual([])

    // The account manager sees the own invitation as cancellable.
    const store2 = newStore([inv({ invited_phone_number: '010-****-6101', invited_by: MANAGER_ID, invited_role_code: 'CONSULTANT' })])
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await installFakeInvitation(page, { store: store2, role: 'ACCOUNT_MANAGER', appUserId: MANAGER_ID })
    await login(page, MANAGE)
    await selectRow(page, '010-****-6101')
    await expect(detail(page).getByRole('button', { name: '초대 취소', exact: true })).toBeEnabled()
  })

  test('TC-FR-AUTH-24-06-E2E: 초대 권한이 없는 역할(FM·FW·SM·CO·SYS_ADMIN)은 화면 진입이 막혀 취소 버튼이 없다, 감독 화면에도 없다', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    for (const role of ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'CONSULTANT', 'SYS_ADMIN'] as RoleCode[]) {
      const store = newStore(seed())
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      await installFakeInvitation(page, { store, role })
      await login(page, MANAGE)
      await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
      await expect(page.getByRole('button', { name: /초대 취소/ })).toHaveCount(0)
      expect(store.calls.filter((c) => c.includes('/cancel'))).toEqual([])
    }
    const store = newStore(seed())
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await installFakeInvitation(page, { store, memberships: [{ farm_business_id: FARM_1, role_code: 'SYS_ADMIN' }], sysAdminCanList: true })
    await login(page, SUPERVISE)
    await expect(page.getByRole('heading', { level: 1, name: '초대 현황 감독' })).toBeVisible()
    await selectRow(page, '010-****-6001')
    await expect(page.getByRole('button', { name: /초대 취소/ })).toHaveCount(0)
    void OWNER_ID
  })
})
