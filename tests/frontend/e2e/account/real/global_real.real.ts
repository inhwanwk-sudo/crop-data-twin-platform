// @trace FR-AUTH-01 FR-AUTH-09 FR-AUTH-13 FR-AUTH-17 FR-AUTH-08 FR-AUTH-10 FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// WO-111b / WO-112c / WO-115 against the REAL backend (ADR-0170/0171 endpoints of WO-112b, consent API of WO-108) in a throwaway dev schema.
// Supporting evidence, no TC-ID claimed. Not matched by the default `*.spec.ts` pattern: run with a config whose testMatch is `**/*.real.ts`
// (RESULT-WO-111b gives the procedure). Users come from E2E_USERS_JSON (throwaway users of the dev schema, process environment only):
// {"users": {"ADMIN","ADMIN_M","OWNER","AM","MEMBER": {"user_id","password"}}, "member_app_user_id": "<uuid>"}.
// ADMIN = platform SYS_ADMIN without any farm; ADMIN_M = platform SYS_ADMIN with a SYS_ADMIN membership; OWNER = FARM_OWNER of '실연동 1농장'
// and '실연동 공동영농'(JOINT_FARMING_ORG); AM = ACCOUNT_MANAGER; MEMBER = FIELD_WORKER of '실연동 1농장'. Serial: the tests share one schema.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const env = (): { users: Record<string, Creds>; member_app_user_id: string } => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}')

async function loginAs(page: Page, who: string, redirect = '/') {
  const c = env().users[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
const ACCOUNTS = '/account/farm-businesses'
const FARM_A = '실연동 1농장'
const FARM_J = '실연동 공동영농'
const detail = (page: Page) => page.getByRole('region', { name: '영농경영계정 상세' })
const listRegion = (page: Page) => page.getByRole('region', { name: '영농경영계정 목록' })
const queue = (page: Page) => page.getByRole('region', { name: '승인 대기(시스템 관리자)' })
async function selectFarm(page: Page, name: string) {
  await listRegion(page).getByRole('row').filter({ hasText: name }).getByRole('button', { name }).click()
  await expect(detail(page).getByRole('heading', { level: 2, name })).toBeVisible()
}
const tab = async (page: Page, name: string) => detail(page).getByRole('tab', { name }).click()
const status = (page: Page) => page.getByRole('status')
async function a11y(page: Page) {
  expect(await seriousA11yViolations(page)).toEqual([])
}

test.describe.configure({ mode: 'serial' })

test('real API (WO-111b): SYS_ADMIN without any farm gets the shell and the global screens, not the no-affiliation notice', async ({ page }) => {
  await loginAs(page, 'ADMIN')
  await expect(page.getByText('시스템 관리자(소속 농가 없음)로 로그인했습니다')).toBeVisible()
  await expect(page.getByText('소속된 농가가 없습니다')).toHaveCount(0)
  await expect(page.getByRole('navigation', { name: '주 메뉴' })).toBeVisible()
  await a11y(page)
  // global screens open (SCR-MENU-01, SCR-MASTER-05, SCR-ACCOUNT-06) ...
  for (const [path, heading] of [
    ['/settings/menu', '메뉴 관리'],
    ['/admin/users', '사용자 계정 관리'],
  ] as const) {
    await loginAs(page, 'ADMIN', path)
    await expect(page).toHaveURL(new RegExp(`${path}$`))
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
  }
  await loginAs(page, 'ADMIN', '/admin/otp-providers')
  await expect(page).toHaveURL(/\/admin\/otp-providers$/)
  await expect(page.getByRole('heading', { level: 1 })).not.toHaveText(/접근 권한이 없습니다|농가를 선택/)
  // ... and a farm-bound screen is refused with the "needs a farm" text (ADR-0163)
  await loginAs(page, 'ADMIN', '/fields')
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '농가를 선택해야 하는 화면입니다' })).toBeVisible()
  await a11y(page)
})

test('real API (WO-111b/112c): SYS_ADMIN without a farm lists every account, reads the members of any account read-only, queue is empty', async ({ page }) => {
  await loginAs(page, 'ADMIN', ACCOUNTS)
  await expect(page.getByText('전체 영농경영계정을 조회합니다')).toBeVisible()
  await expect(listRegion(page).getByRole('row').filter({ hasText: '실연동' })).toHaveCount(2)
  await expect(queue(page).getByText('승인 대기 중인 자기신고가 없습니다')).toBeVisible()
  await selectFarm(page, FARM_A)
  await tab(page, '구성원·역할')
  const p = detail(page)
  await expect(p.getByText('소속되지 않은 계정의 구성원·역할을 읽기 전용으로 봅니다')).toBeVisible()
  await expect(p.getByRole('button', { name: '역할 부여' })).toHaveCount(0)
  const list = p.getByRole('list', { name: '구성원·역할 목록' }).getByRole('listitem')
  await expect(list.first()).toBeVisible()
  expect(await list.count()).toBeGreaterThanOrEqual(4)
  await expect(p.getByText(/010-\*{4}-\d{4}/).first()).toBeVisible() // phone masked by the server
  await a11y(page)
})

test('real API (WO-111b): SYS_ADMIN with a farm membership sees the farm and the global screens; a plain role is refused on the OTP admin', async ({ page }) => {
  await loginAs(page, 'ADMIN_M')
  await expect(page.getByRole('banner')).toContainText(FARM_A)
  await expect(page.getByText('시스템 관리자(소속 농가 없음)')).toHaveCount(0)
  await loginAs(page, 'ADMIN_M', '/admin/otp-providers')
  await expect(page).toHaveURL(/\/admin\/otp-providers$/)
  await loginAs(page, 'MEMBER', '/admin/otp-providers')
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
})

test('real API (WO-112c): OWNER reads the members, grants by choosing a member, revokes by user_farm_role_id with a reason', async ({ page }) => {
  await loginAs(page, 'OWNER', ACCOUNTS)
  await selectFarm(page, FARM_A)
  await tab(page, '구성원·역할')
  const p = detail(page)
  const list = p.getByRole('list', { name: '구성원·역할 목록' }).getByRole('listitem')
  await expect(list.filter({ hasText: '현장작업자' })).toHaveCount(1)
  await p.getByLabel('대상 구성원').selectOption(env().member_app_user_id)
  await p.getByLabel('부여할 역할').selectOption('SALES_MANAGER')
  await p.getByRole('button', { name: '역할 부여' }).click()
  await expect(status(page).filter({ hasText: '역할을 부여했습니다' })).toBeVisible()
  const sales = list.filter({ hasText: '판매담당자' })
  await expect(sales).toHaveCount(1)
  await expect(sales).toContainText('부여됨')
  // the same role twice: the server's 409 text
  await p.getByLabel('대상 구성원').selectOption(env().member_app_user_id)
  await p.getByLabel('부여할 역할').selectOption('SALES_MANAGER')
  await p.getByRole('button', { name: '역할 부여' }).click()
  await expect(p.getByRole('alert')).toBeVisible()
  await sales.getByRole('button', { name: '역할 회수' }).click()
  await p.getByRole('button', { name: '회수 확정' }).click()
  await expect(p.getByText('사유를 입력해 주세요.')).toBeVisible()
  await p.getByLabel('회수 사유').fill('담당 변경')
  await p.getByRole('button', { name: '회수 확정' }).click()
  await expect(status(page).filter({ hasText: '역할을 회수했습니다' })).toBeVisible()
  await expect(list.filter({ hasText: '판매담당자' })).toContainText('회수됨')
  await expect(list.filter({ hasText: '판매담당자' }).getByRole('button', { name: '역할 회수' })).toBeDisabled()
  // the representative's own FARM_OWNER role cannot be revoked: the server refuses, the text says to hand over first
  const own = list.filter({ hasText: '농장주' }).first()
  await own.getByRole('button', { name: '역할 회수' }).click()
  await p.getByLabel('회수 사유').fill('시험')
  await p.getByRole('button', { name: '회수 확정' }).click()
  await expect(p.getByRole('alert').filter({ hasText: '대표자 이양' })).toBeVisible()
  await a11y(page)
})

test('real API (WO-112c): OWNER submits a self declaration of the joint farming organisation; the list shows it pending, approval is not offered to him', async ({ page }) => {
  await loginAs(page, 'OWNER', ACCOUNTS)
  await selectFarm(page, FARM_J)
  await tab(page, '자격 검증')
  const p = detail(page)
  await p.getByLabel('검증 유형').selectOption('SELF_DECLARATION')
  await p.getByLabel('외부식별번호').fill('JOINT-0001')
  await p.getByRole('button', { name: '검증 제출' }).click()
  await expect(status(page).filter({ hasText: '검증을 제출했습니다' })).toBeVisible()
  const row = p.getByRole('row').filter({ hasText: '대표자 자기신고' })
  await expect(row).toContainText('검증 대기')
  await expect(row).toContainText(env().users.OWNER.user_id)
  await expect(row.getByRole('button', { name: '승인' })).toBeDisabled()
  await expect(page.locator('body')).not.toContainText('JOINT-0001') // no identifier is shown back
  await expect(page.getByRole('region', { name: '승인 대기(시스템 관리자)' })).toHaveCount(0)
  await a11y(page)
})

test('real API (WO-112c): the platform SYS_ADMIN sees the self declaration in the pending queue and approves it', async ({ page }) => {
  await loginAs(page, 'ADMIN', ACCOUNTS)
  const row = queue(page).getByRole('row').filter({ hasText: FARM_J })
  await expect(row).toBeVisible()
  await expect(row).toContainText('대표자 자기신고')
  await expect(row).toContainText(env().users.OWNER.user_id)
  await a11y(page)
  await row.getByRole('button', { name: '승인' }).click()
  await expect(status(page).filter({ hasText: '자기신고를 승인했습니다' })).toBeVisible()
  await expect(queue(page).getByText('승인 대기 중인 자기신고가 없습니다')).toBeVisible()
  await selectFarm(page, FARM_J)
  await expect(detail(page).getByText('승인')).toBeVisible()
})

test('real API (WO-112c): ACCOUNT_MANAGER gets the verification list but no member list (explained)', async ({ page }) => {
  await loginAs(page, 'AM', ACCOUNTS)
  await selectFarm(page, FARM_A)
  const p = detail(page)
  await expect(p.getByRole('tab', { name: '구성원·역할' })).toHaveCount(0)
  await expect(p.getByText('구성원·역할 목록은 역할 부여 권한(농장주)이 있는 사용자만 볼 수 있습니다')).toBeVisible()
  await tab(page, '자격 검증')
  await expect(p.getByText('이 계정의 검증 내역이 없습니다')).toBeVisible()
  await a11y(page)
})

test('real API (WO-115): OWNER grants and revokes a consent with a reason and sees the history (no edit, no delete)', async ({ page }) => {
  await loginAs(page, 'OWNER', ACCOUNTS)
  await selectFarm(page, FARM_A)
  await tab(page, '데이터 이용 동의')
  const panel = detail(page).getByRole('tabpanel')
  await expect(panel.getByRole('heading', { level: 3, name: '데이터 이용 범위' })).toBeVisible()
  const s = panel.getByRole('region', { name: '익명통계 활용 동의' })
  await expect(s.getByText('현재 상태: 미동의')).toBeVisible()
  await s.getByRole('button', { name: '동의 부여' }).click()
  await s.getByRole('button', { name: '부여 확정' }).click()
  await expect(s.getByText('동의 사유를 입력해 주세요.')).toBeVisible()
  await s.getByLabel('동의 사유').fill('실연동 통계 동의')
  await s.getByRole('button', { name: '부여 확정' }).click()
  await expect(panel.getByRole('status').filter({ hasText: '동의를 기록했습니다' })).toBeVisible()
  await expect(s.getByText('현재 상태: 동의함')).toBeVisible()
  await s.getByRole('button', { name: '동의 철회' }).click()
  await s.getByLabel('철회 사유').fill('실연동 철회')
  await s.getByRole('button', { name: '철회 확정' }).click()
  await expect(panel.getByRole('status').filter({ hasText: '철회를 기록했습니다' })).toBeVisible()
  await expect(s.getByText('현재 상태: 철회함')).toBeVisible()
  const history = panel.getByRole('table', { name: '동의 이력' })
  const rows = history.locator('tbody tr')
  await expect(rows).toHaveCount(2)
  await expect(rows.nth(0)).toContainText('동의 철회')
  await expect(rows.nth(0)).toContainText('실연동 철회')
  await expect(rows.nth(1)).toContainText('동의 부여')
  await expect(rows.nth(1)).toContainText('실연동 통계 동의')
  await expect(history.getByRole('button')).toHaveCount(0)
  await a11y(page)
})
