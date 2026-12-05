// @trace FR-PLAN-06 FR-RISK-04 FR-AUTH-04
// SCR-NOTIF-01 알림함 (route /notifications, PC split panel + mobile one column) and SCR-NOTIF-M-02 푸시 알림 설정
// (route /m/notifications/settings), WO-227. MOCK MODE: /me/* , /auth/me and /nav-menu-items are faked at the network
// boundary and the browser push API (Notification, PushManager, service worker) is a stub (support/fakeNotif.ts); no push
// server is ever called. Real devices / iOS PWA push are manual (docs/orchestration/ops_checks/push_manual_checklist.md).
// "Now" = 2027-05-10 10:00 KST (page.clock.setFixedTime). Every spec runs in both Playwright projects (1280x800, 390x844).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { login } from '../menu/support/helpers'
import { installFakePlan, type RoleCode } from '../work_plan/support/fakePlan'
import {
  installFakeNotif,
  N_READ,
  N_RISK,
  RISK_ID,
  N_UNREAD,
  N_UNREAD2,
  seedNotifications,
  stubState,
  STUB_AUTH,
  STUB_ENDPOINT,
  STUB_P256DH,
  SUB_HERE,
  SUB_OTHER,
  VAPID_KEY,
  type FakeNotif,
  type FakeNotifOptions,
} from './support/fakeNotif'

const LIST = '/notifications'
const SETTINGS = '/m/notifications/settings'
const rows = (page: Page) => page.getByRole('list', { name: '알림 목록' }).getByRole('listitem')
const row = (page: Page, text: string | RegExp) => rows(page).filter({ hasText: text })
const panel = (page: Page) => page.getByRole('region', { name: '알림 상세' })
const patches = (fake: FakeNotif, id: string) => fake.calls.filter((c) => c === `PATCH /me/notifications/${id}/read`)

async function enter(page: Page, role: RoleCode, url: string, opts: Partial<FakeNotifOptions> = {}) {
  const fake = await installFakeNotif(page, { role, ...opts })
  await login(page, url)
  return fake
}

/** Collects console output to prove no subscription value is ever printed. */
function watchConsole(page: Page): string[] {
  const lines: string[] = []
  page.on('console', (m) => lines.push(m.text()))
  page.on('pageerror', (e) => lines.push(String(e)))
  return lines
}
const SECRETS = [STUB_ENDPOINT, 'SECRET-ENDPOINT-TOKEN', STUB_P256DH, STUB_AUTH]
async function expectNoSecrets(page: Page, console_: string[]) {
  const text = await page.locator('body').innerText()
  for (const s of SECRETS) {
    expect(text).not.toContain(s)
    expect(console_.join('\n')).not.toContain(s)
  }
}

test.describe('SCR-NOTIF-01 알림함', () => {
  test('TC-FR-PLAN-06-06-E2E: 화면 흐름 — SCR-HOME-M-01 알림 → SCR-NOTIF-01 목록 → 알림 열기(읽음 처리) → SCR-PLAN-01', async ({ page }) => {
    await installFakePlan(page, { role: 'FARM_MANAGER' })
    const fake = await installFakeNotif(page, { role: 'FARM_MANAGER' })
    await login(page, '/m/home')
    // SCR-HOME-M-01 -> 알림 아이콘/링크 -> SCR-NOTIF-01 (screen spec: 진입점)
    await page.locator('#main-content').getByRole('link', { name: '알림', exact: true }).click()
    await expect(page).toHaveURL(/\/notifications$/)
    await expect(page.getByRole('heading', { level: 1, name: '알림함' })).toBeVisible()
    await expect(rows(page)).toHaveCount(4)
    // 읽지 않음 is text, not only colour; newest first.
    const first = rows(page).first()
    await expect(first).toContainText('파종 작업이 3일 지연되었습니다.')
    await expect(first).toContainText('미진행 작업')
    await expect(first).toContainText('10분 전')
    await expect(first).toContainText('새 알림')
    await expect(row(page, '방제 작업')).not.toContainText('새 알림')
    // 알림 열기: read first, then the target screen of the trigger domain (SCR-PLAN-01 for a plan manager).
    await first.getByRole('button').click()
    await panel(page).getByRole('button', { name: '알림 열기' }).click()
    await expect(page).toHaveURL(/\/work-plans$/)
    expect(patches(fake, N_UNREAD)).toHaveLength(1)
    expect(fake.notifications.find((n) => n.notification_id === N_UNREAD)!.is_read).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-06-06-E2E (list): 읽지 않음 표시·행 선택 시 읽음 전환(1회)·모두 읽음·필터·빈 상태', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', LIST)
    await expect(rows(page)).toHaveCount(4)
    expect(fake.calls.some((c) => c.startsWith('GET /me/notifications'))).toBe(true)
    // The spec's read marker: selecting a row marks it read (PATCH .../read once), the panel shows its content.
    await row(page, '시비 작업').getByRole('button').click()
    await expect(panel(page)).toContainText('시비 작업이 5일 지연되었습니다.')
    await expect(row(page, '시비 작업')).not.toContainText('새 알림')
    await row(page, '시비 작업').getByRole('button').click()
    expect(patches(fake, N_UNREAD2)).toHaveLength(1)
    expect(patches(fake, N_READ)).toHaveLength(0) // an already read row is never patched again
    // Filters (A-10): 읽음 여부 / 유형 / 기간 with 조회 and 초기화.
    await page.getByLabel('읽음 여부').selectOption('unread')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(rows(page)).toHaveCount(2) // N_UNREAD and N_RISK are still unread
    await page.getByLabel('유형').selectOption('MARKET_RISK_ALERT')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(rows(page)).toHaveCount(1)
    await expect(rows(page).first()).toContainText('시장위험')
    await page.getByRole('button', { name: '초기화' }).click()
    await expect(rows(page)).toHaveCount(4)
    await page.getByLabel('기간 시작').fill('2027-05-09')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(rows(page)).toHaveCount(2) // 2027-05-10 only
    await page.getByRole('button', { name: '초기화' }).click()
    // 모두 읽음: only while unread notifications exist, patches every unread one, then the button is gone.
    await expect(page.getByRole('button', { name: '모두 읽음' })).toBeVisible()
    await page.getByRole('button', { name: '모두 읽음' }).click()
    await expect(page.getByRole('button', { name: '모두 읽음' })).toHaveCount(0)
    expect(fake.notifications.every((n) => n.is_read)).toBe(true)
    expect(patches(fake, N_UNREAD)).toHaveLength(1)
    expect(patches(fake, N_RISK)).toHaveLength(1)
    expect(patches(fake, N_UNREAD2)).toHaveLength(1) // not read twice
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-06-06-E2E (empty/error): 알림 없음 안내와 조회 실패 시 다시 시도', async ({ page }) => {
    const fake = await installFakeNotif(page, { role: 'FARM_MANAGER', notifications: [] })
    await login(page, LIST)
    await expect(page.getByText('새 알림이 없습니다')).toBeVisible()
    await expect(page.getByRole('button', { name: '모두 읽음' })).toHaveCount(0)
    fake.notifications.push(...seedNotifications())
    fake.failNextList = 500
    await page.getByRole('button', { name: '다시 불러오기' }).click()
    await expect(page.getByRole('alert')).toContainText('알림을 불러오지 못했습니다')
    await page.getByRole('button', { name: '다시 시도' }).click()
    await expect(rows(page)).toHaveCount(4)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-06-07-E2E: 화면 권한 — 모든 역할이 본인 알림만, 알림 열기는 열 수 있는 화면으로만(FIELD_WORKER 는 홈), 시장위험은 비활성+사유, 금액 비노출, 비로그인은 차단', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    // FIELD_WORKER: no plan-management permission -> the overdue notification leads to SCR-HOME-M-01, never to SCR-PLAN-01.
    const fake = await enter(page, 'FIELD_WORKER', LIST)
    await row(page, '파종 작업').getByRole('button').click()
    await expect(panel(page).getByRole('button', { name: '알림 열기' })).toBeEnabled()
    const body = await page.locator('body').innerText()
    expect(body).not.toMatch(/판매\s*단가|입금액|순이익|수익률|예상비용|원가/)
    expect(fake.calls.filter((c) => /sales|settlement|profit|payment/.test(c))).toEqual([])
    await panel(page).getByRole('button', { name: '알림 열기' }).click()
    await expect(page).toHaveURL(/\/m\/home$/)

    // Market-risk notification (WO-428, ADR-0075 lifted for this alert): FARM_OWNER (MARKET_RISK_VIEW) opens SCR-RISK-M-01 with ?notification_id=; FIELD_WORKER holds
    // no MARKET_RISK_VIEW -> open disabled with the permission reason (no longer the Extended note), read still possible. The MVP-Extended badge is gone for both.
    // Replaces the former per-role assertion 'open disabled + Extended 단계에서 활성화' for FARM_OWNER.
    for (const role of ['FARM_OWNER', 'FIELD_WORKER'] as RoleCode[]) {
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      const f = await enter(page, role, LIST)
      await expect(row(page, '시장 위험').getByText('MVP-Extended')).toHaveCount(0)
      await row(page, '시장 위험').getByRole('button').click()
      await expect(panel(page)).not.toContainText('Extended 단계에서 활성화')
      if (role === 'FARM_OWNER') {
        await expect(panel(page).getByRole('button', { name: '알림 열기' })).toBeEnabled()
        await panel(page).getByRole('button', { name: '알림 열기' }).click()
        await expect(page).toHaveURL((u) => u.pathname === `/m/market-risks/${RISK_ID}` && u.searchParams.get('notification_id') === N_RISK)
      } else {
        await expect(panel(page).getByRole('button', { name: '알림 열기' })).toBeDisabled()
        await expect(panel(page)).toContainText('권한')
      }
      expect(patches(f, N_RISK)).toHaveLength(1)
    }

    // A role without any plan permission (SALES_MANAGER) still reads its own inbox but cannot open the plan screens.
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await enter(page, 'SALES_MANAGER', LIST)
    await expect(rows(page)).toHaveCount(4)
    await row(page, '파종 작업').getByRole('button').click()
    await expect(panel(page).getByRole('button', { name: '알림 열기' })).toBeDisabled()
    await expect(panel(page)).toContainText('권한')
    expect(await seriousA11yViolations(page)).toEqual([])

    // Direct URL without a session -> login (never an empty inbox).
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await page.goto(LIST)
    await expect(page).toHaveURL(/\/login/)
  })

  test('TC-FR-PLAN-06-08-E2E: 모바일 — 네트워크 단절 시 받아 둔 목록 유지, 읽음 표시는 보존되고 복구 후 한 번만 전송', async ({ page }) => {
    const fake = await enter(page, 'FIELD_WORKER', LIST)
    await expect(rows(page)).toHaveCount(4)
    fake.offline = true
    await row(page, '시비 작업').getByRole('button').click()
    // The list the user already has stays; the offline note explains; the read mark is kept locally and waits.
    await expect(page.getByRole('status').filter({ hasText: '네트워크에 연결되지 않아' })).toBeVisible()
    await expect(rows(page)).toHaveCount(4)
    await expect(row(page, '시비 작업')).not.toContainText('새 알림')
    await page.getByRole('button', { name: '다시 불러오기' }).click()
    await expect(rows(page)).toHaveCount(4)
    expect(fake.notifications.find((n) => n.notification_id === N_UNREAD2)!.is_read).toBe(false) // nothing reached the server
    // Recovery: the waiting read mark is sent exactly once, the list is reloaded without duplicates.
    fake.offline = false
    await page.evaluate(() => window.dispatchEvent(new Event('online')))
    await expect.poll(() => fake.notifications.find((n) => n.notification_id === N_UNREAD2)!.is_read).toBe(true)
    await page.getByRole('button', { name: '다시 불러오기' }).click()
    await expect(rows(page)).toHaveCount(4)
    await expect(page.getByText('네트워크에 연결되지 않아')).toHaveCount(0)
    const sent = fake.calls.filter((c) => c === `PATCH /me/notifications/${N_UNREAD2}/read`)
    expect(sent).toHaveLength(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

test.describe('SCR-NOTIF-M-02 푸시 알림 설정', () => {
  test('TC-FR-PLAN-06-11-E2E: 알림 화면과 푸시 설정 — SCR-NOTIF-01 에서 알림 확인·읽음 전환, SCR-NOTIF-M-02 에서 구독 등록·해제(브라우저 구독도 해제)', async ({ page }) => {
    const logs = watchConsole(page)
    const fake = await enter(page, 'FIELD_WORKER', LIST)
    await row(page, '파종 작업').getByRole('button').click()
    await expect(row(page, '파종 작업')).not.toContainText('새 알림')
    expect(patches(fake, N_UNREAD)).toHaveLength(1)

    // 알림함 -> 알림 설정 (screen flow: SCR-NOTIF-M-02 and back).
    await page.locator('#main-content').getByRole('link', { name: '알림 설정' }).click()
    await expect(page).toHaveURL(/\/m\/notifications\/settings$/)
    await expect(page.getByRole('heading', { level: 1, name: '푸시 알림 설정' })).toBeVisible()
    await expect(page.getByText('미구독')).toBeVisible()
    // Nothing asked the browser before the user's tap (permission prompts only from a user gesture).
    expect((await stubState(page)).requestCalls).toEqual([])
    expect(fake.calls).toContain('GET /me/push-config')
    expect(fake.calls).toContain('GET /me/push-subscriptions')

    await page.getByRole('button', { name: '알림 받기 켜기' }).click()
    await expect(page.getByText('구독 중')).toBeVisible()
    await expect(page.getByRole('button', { name: '알림 받기 끄기' })).toBeVisible()
    const st = await stubState(page)
    expect(st.requestCalls).toEqual([true]) // asked once, inside the tap (user activation)
    expect(st.subscribeCalls).toHaveLength(1)
    expect(st.subscribeCalls[0]).toMatch(/^bytes:65:true$/) // VAPID public key bytes as applicationServerKey, userVisibleOnly
    expect(fake.postBodies).toEqual([{ endpoint: STUB_ENDPOINT, p256dh_key: STUB_P256DH, auth_key: STUB_AUTH }])
    // This device is listed with the push service host only; the value is not on screen.
    await expect(page.getByRole('list', { name: '구독된 기기' })).toContainText('push.example.test')
    await expect(page.getByRole('list', { name: '구독된 기기' })).toContainText('이 기기')
    await expectNoSecrets(page, logs)
    expect(await seriousA11yViolations(page)).toEqual([])

    // A reload of the screen (same session) still shows this device as subscribed.
    await page.locator('#main-content').getByRole('link', { name: '알림함' }).click()
    await expect(page).toHaveURL(/\/notifications$/)
    await page.locator('#main-content').getByRole('link', { name: '알림 설정' }).click()
    await expect(page.getByRole('button', { name: '알림 받기 끄기' })).toBeVisible()

    await page.getByRole('button', { name: '알림 받기 끄기' }).click()
    await expect(page.getByText('미구독')).toBeVisible()
    expect(fake.calls).toContain(`DELETE /me/push-subscriptions/${SUB_HERE}`)
    expect((await stubState(page)).unsubscribeCalls).toBe(1)
    expect(fake.subscriptions.find((s) => s.subscription_id === SUB_HERE)!.is_active).toBe(false)
    await expect(page.getByRole('button', { name: '알림 받기 켜기' })).toBeVisible()
    await expectNoSecrets(page, logs)
  })

  test('TC-FR-PLAN-06-11-E2E (states): 거부·미지원(iOS 홈 화면 추가)·서버 키 없음은 비활성 + 이유, 요청도 하지 않는다', async ({ page }) => {
    // 거부: the browser setting must be changed by the user.
    let fake = await enter(page, 'CONSULTANT', SETTINGS, { browser: { permission: 'denied' } })
    await expect(page.getByText('브라우저 설정에서 알림을 허용')).toBeVisible()
    await expect(page.getByRole('button', { name: '알림 받기 켜기' })).toBeDisabled()
    expect((await stubState(page)).requestCalls).toEqual([])
    expect(fake.postBodies).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])

    // 미지원 (iOS, not the installed app): guidance to add to the home screen.
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    fake = await enter(page, 'FIELD_WORKER', SETTINGS, {
      browser: { api: 'none', userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1' },
    })
    await expect(page.getByText('홈 화면에 추가')).toBeVisible()
    await expect(page.getByRole('button', { name: '알림 받기 켜기' })).toBeDisabled()
    expect(fake.postBodies).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])

    // VAPID not configured on the server (push-config answers null): explained, nothing is requested.
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    fake = await enter(page, 'FARM_OWNER', SETTINGS, { vapidKey: null })
    await expect(page.getByText('서버에 푸시 알림이 설정되지 않았')).toBeVisible()
    await expect(page.getByRole('button', { name: '알림 받기 켜기' })).toBeDisabled()
    expect((await stubState(page)).requestCalls).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PLAN-06-11-E2E (denied by the user / registration failure): 허용 거부 시 안내, 등록 실패 시 값 에코 없이 재시도', async ({ page }) => {
    const logs = watchConsole(page)
    let fake = await enter(page, 'FARM_MANAGER', SETTINGS, { browser: { requestResult: 'denied' } })
    await page.getByRole('button', { name: '알림 받기 켜기' }).click()
    await expect(page.getByText('브라우저 설정에서 알림을 허용')).toBeVisible()
    expect(fake.postBodies).toEqual([])
    expect((await stubState(page)).subscribeCalls).toEqual([])

    await page.unrouteAll({ behavior: 'ignoreErrors' })
    fake = await enter(page, 'FARM_MANAGER', SETTINGS)
    fake.rejectNextPost = true
    await page.getByRole('button', { name: '알림 받기 켜기' }).click()
    await expect(page.getByRole('alert')).toContainText('알림을 등록하지 못했습니다')
    await expectNoSecrets(page, logs)
    await expect(page.getByRole('alert')).not.toContainText('https://')
    // Retry works (same button), one registration is stored.
    await page.getByRole('button', { name: '알림 받기 켜기' }).click()
    await expect(page.getByText('구독 중')).toBeVisible()
    expect(fake.subscriptions.filter((s) => s.is_active)).toHaveLength(1)
    await expectNoSecrets(page, logs)
  })

  test('TC-FR-PLAN-06-11-E2E (devices): 다른 기기 목록과 기기별 해제는 그 기기만 해제하고 이 브라우저 구독은 건드리지 않는다', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', SETTINGS, {
      subscriptions: [{ subscription_id: SUB_OTHER, push_service: 'fcm.googleapis.com', is_active: true, created_at: '2027-05-01T00:00:00+00:00' }],
    })
    const devices = page.getByRole('list', { name: '구독된 기기' })
    await expect(devices).toContainText('fcm.googleapis.com')
    await expect(devices).toContainText('2027-05-01')
    await expect(page.getByText('미구독')).toBeVisible() // this browser is not one of them
    await page.getByRole('button', { name: /fcm\.googleapis\.com.*기기 해제/ }).click()
    await expect(devices).toHaveCount(0)
    expect(fake.calls).toContain(`DELETE /me/push-subscriptions/${SUB_OTHER}`)
    expect((await stubState(page)).unsubscribeCalls).toBe(0)
    await expect(page.getByText('구독된 기기가 없습니다')).toBeVisible()
  })

  test('TC-FR-PLAN-06-08-E2E (push settings): 모바일 — 오프라인에서 켜기를 누르면 변경이 대기하고 복구 후 한 번만 등록', async ({ page }) => {
    const logs = watchConsole(page)
    const fake = await enter(page, 'FIELD_WORKER', SETTINGS)
    await expect(page.getByText('미구독')).toBeVisible()
    fake.offline = true
    await page.getByRole('button', { name: '알림 받기 켜기' }).click()
    await expect(page.getByText('네트워크가 복구되면 자동으로 등록')).toBeVisible()
    expect(fake.postBodies).toEqual([])
    // The permission prompt happened inside the tap; the intent is kept (no second prompt, nothing lost).
    expect((await stubState(page)).requestCalls).toEqual([true])
    fake.offline = false
    await page.evaluate(() => window.dispatchEvent(new Event('online')))
    await expect(page.getByText('구독 중')).toBeVisible()
    expect(fake.postBodies).toHaveLength(1)
    expect((await stubState(page)).requestCalls).toEqual([true])
    expect(fake.subscriptions.filter((s) => s.is_active)).toHaveLength(1)
    await expectNoSecrets(page, logs)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  // One role per test case (QA-D-063, WO-231); the unauthenticated redirect is its own case. Assertions unchanged.
  for (const role of ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN'] as RoleCode[]) {
    test(`TC-FR-PLAN-06-07-E2E (push settings) [${role}]: 화면 권한 — 로그인한 모든 역할이 본인 기기 설정을 사용할 수 있다`, async ({ page }) => {
      await enter(page, role, SETTINGS)
      await expect(page.getByRole('heading', { level: 1, name: '푸시 알림 설정' })).toBeVisible()
      await expect(page.getByRole('button', { name: '알림 받기 켜기' })).toBeEnabled()
    })
  }
  test('TC-FR-PLAN-06-07-E2E (push settings) [비로그인]: 화면 권한 — 비로그인은 로그인으로 보낸다', async ({ page }) => {
    await page.goto(SETTINGS)
    await expect(page).toHaveURL(/\/login/)
  })
})

// Referenced to keep the constants importable for future specs (VAPID key bytes check is by length in the spec above).
void VAPID_KEY
