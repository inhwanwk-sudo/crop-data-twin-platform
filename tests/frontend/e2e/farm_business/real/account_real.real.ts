// @trace FR-AUTH-01 FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-09 FR-AUTH-14 FR-AUTH-15 FR-AUTH-23
// SCR-ACCOUNT-01 against the REAL backend (WO-104/105, WO-003 auth, WO-004 authz) in a throwaway dev schema. Supporting evidence, no
// TC-ID claimed. Not matched by the default `*.spec.ts` pattern: run with a config whose testMatch is `**/*.real.ts`
// (RESULT-WO-112 gives the procedure). Users come from E2E_USERS_JSON (throwaway users of the dev schema, process environment only):
// {"users": {"NOAFF","OWNER","ACCOUNT_MANAGER","SYS_ADMIN","MEMBER": {"user_id","password"}}, "member_app_user_id": "<uuid>"}.
// The tests run in order (serial): they share the accounts of one dev schema.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const env = (): { users: Record<string, Creds>; member_app_user_id: string } => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}')

async function loginAs(page: Page, who: string, redirect: string) {
  const c = env().users[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
const ACCOUNTS = '/account/farm-businesses'
const detail = (page: Page) => page.getByRole('region', { name: '영농경영계정 상세' })
const listRegion = (page: Page) => page.getByRole('region', { name: '영농경영계정 목록' })
async function selectFarm(page: Page, name: string) {
  await listRegion(page).getByRole('row').filter({ hasText: name }).getByRole('button', { name }).click()
  await expect(detail(page).getByRole('heading', { level: 2, name })).toBeVisible()
}
const tab = async (page: Page, name: string) => detail(page).getByRole('tab', { name }).click()
const status = (page: Page) => page.getByRole('status')

test.describe.configure({ mode: 'serial' })

test('real API: 소속 없는 사용자가 최초 계정을 만들면 FARM_OWNER가 자동 부여된다 (FR-AUTH-23)', async ({ page }) => {
  await loginAs(page, 'NOAFF', '/account/farm-businesses/new')
  await expect(page.getByRole('heading', { level: 1, name: '신규 영농경영계정 등록' })).toBeVisible()
  await page.getByLabel('영농경영체명').fill('실연동 첫 농장')
  await page.getByRole('radio', { name: '농업법인' }).check()
  await page.getByRole('button', { name: '등록' }).click()
  await expect(page).toHaveURL(new RegExp(`${ACCOUNTS}$`))
  await expect(status(page).filter({ hasText: 'FARM_OWNER' })).toBeVisible()
  await selectFarm(page, '실연동 첫 농장')
  await expect(detail(page).getByRole('list', { name: '내 소속 역할' })).toContainText('농장주')
  await expect(detail(page).locator('dd', { hasText: '농업법인' })).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real API: 대표 — 정보 수정(낙관적 잠금 왕복)·검증 제출 마스킹·조회·역할 부여/회수·준비 계정 전환', async ({ page }) => {
  await loginAs(page, 'OWNER', ACCOUNTS)
  await expect(listRegion(page).getByRole('row').filter({ hasText: '실연동' })).toHaveCount(3)
  // edit with reason + the real updated_at as the lock stamp
  await selectFarm(page, '실연동 1농장')
  const p = detail(page)
  await p.getByLabel('영농경영체명').fill('실연동 1농장 개명')
  await p.getByLabel('변경 사유').fill('상호 변경')
  await p.getByRole('button', { name: '계정 정보 저장' }).click()
  await expect(status(page).filter({ hasText: '저장했습니다' })).toBeVisible()
  await expect(p.getByRole('heading', { level: 2, name: '실연동 1농장 개명' })).toBeVisible()
  // a second save with the refreshed stamp works as well
  await p.getByLabel('영농경영체명').fill('실연동 1농장')
  await p.getByLabel('변경 사유').fill('원래대로')
  await p.getByRole('button', { name: '계정 정보 저장' }).click()
  await expect(p.getByRole('heading', { level: 2, name: '실연동 1농장' })).toBeVisible()
  // the new representative must be an active FARM_OWNER member: the server's field error is shown
  await p.getByLabel('새 대표자 ID').fill('nobody99')
  await p.getByLabel('이양 사유').fill('시험')
  await p.getByRole('button', { name: '대표자 이양' }).click()
  await expect(p.getByText('FARM_OWNER')).toBeVisible()

  // verification: masked only
  await tab(page, '자격 검증')
  await p.getByLabel('외부식별번호').fill('123-45-67890')
  await p.getByRole('button', { name: '검증 제출' }).click()
  await expect(status(page).filter({ hasText: '검증을 제출했습니다' })).toBeVisible()
  await expect(page.locator('body')).not.toContainText('123-45-67890')
  await expect(p.getByRole('row').filter({ hasText: '7890' })).toContainText('검증 대기')
  // WO-112c: the list (GET /farm-businesses/{id}/verifications) is loaded by itself, no lookup button
  const row = p.getByRole('row').filter({ hasText: '7890' })
  await expect(row).toBeVisible()
  await expect(row).toContainText(env().users.OWNER.user_id) // requester from the list
  await expect(row.getByRole('button', { name: '승인' })).toBeDisabled() // the requester cannot approve (AF-03)
  await expect(page.locator('body')).not.toContainText('123-45-67890')

  // roles: grant, duplicate, revoke with reason
  await tab(page, '구성원·역할')
  await expect(p.getByRole('list', { name: '구성원·역할 목록' })).toBeVisible()
  await p.getByLabel('대상 구성원').selectOption(env().member_app_user_id)
  await p.getByLabel('부여할 역할').selectOption('FARM_MANAGER')
  await expect(p.getByText('데이터 범위:')).toBeVisible()
  await p.getByRole('button', { name: '역할 부여' }).click()
  await expect(status(page).filter({ hasText: '역할을 부여했습니다' })).toBeVisible()
  await p.getByRole('button', { name: '역할 부여' }).click()
  await expect(p.getByRole('alert')).toBeVisible()
  const granted = p.getByRole('list', { name: '구성원·역할 목록' }).getByRole('listitem').filter({ hasText: '농장관리자' })
  await expect(granted).toHaveCount(1)
  await granted.getByRole('button', { name: '역할 회수' }).click()
  await p.getByLabel('회수 사유').fill('담당 변경')
  await p.getByRole('button', { name: '회수 확정' }).click()
  await expect(p.getByRole('listitem').filter({ hasText: '회수됨' })).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])

  // prep account -> formal
  await selectFarm(page, '실연동 준비농장')
  await expect(p.getByText('판매·정산·회계확정')).toBeVisible()
  await p.getByLabel('전환할 경영체 유형').selectOption('INDIVIDUAL_FARMER')
  await p.getByRole('button', { name: '정식 계정 전환' }).click()
  await p.getByRole('button', { name: '전환 확정' }).click()
  await expect(status(page).filter({ hasText: '정식 계정으로 전환했습니다' })).toBeVisible()
  await expect(p.locator('dd', { hasText: '개인 농업인' })).toBeVisible()
  await expect(p.getByRole('button', { name: '정식 계정 전환' })).toBeDisabled()
})

test('real API: 회계담당자 — 대표가 제출한 검증을 조회·승인한다(요청자 판정은 서버 감사 기록)', async ({ page }) => {
  await loginAs(page, 'ACCOUNT_MANAGER', ACCOUNTS)
  await expect(listRegion(page).getByRole('row').filter({ hasText: '실연동' })).toHaveCount(2) // own accounts only
  await selectFarm(page, '실연동 1농장')
  await expect(detail(page).getByRole('tab', { name: '구성원·역할' })).toHaveCount(0)
  await tab(page, '자격 검증')
  const row = detail(page).getByRole('row').filter({ hasText: '7890' })
  await expect(row).toContainText('검증 대기')
  await row.getByRole('button', { name: '승인' }).click()
  await expect(status(page).filter({ hasText: '검증을 승인했습니다' })).toBeVisible()
  await expect(row).toContainText('승인')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real API: 시스템관리자 — 전체 계정 읽기 전용, 현장작업자 — URL 차단', async ({ page }) => {
  await loginAs(page, 'SYS_ADMIN', ACCOUNTS)
  await expect(page.getByText('전체 영농경영계정을 조회합니다')).toBeVisible()
  expect(await listRegion(page).getByRole('row').filter({ hasText: '실연동' }).count()).toBeGreaterThanOrEqual(4)
  await selectFarm(page, '실연동 첫 농장')
  await expect(detail(page).getByText('읽기 전용')).toBeVisible()
  await expect(detail(page).getByRole('button', { name: '계정 정보 저장' })).toHaveCount(0)
  expect(await seriousA11yViolations(page)).toEqual([])

  await loginAs(page, 'MEMBER', ACCOUNTS)
  await expect(page).toHaveURL(/\/forbidden/)
})

// QA-D-031 / FR-AUTH-28 (WO-111c): the representative issues a temporary password to a member of his farm on SCR-ACCOUNT-01 (real API: POST
// /users/{id}/password-reset, ADR-0169 #1 / ADR-0172 #1). LAST in the file on purpose: it replaces MEMBER's password with a temporary one.
test('real API: 대표 — 구성원·역할 탭에서 같은 농가 구성원에게 임시 비밀번호 발급(1회 표시, 복사 버튼 없음), 다른 농장주는 비활성+사유, 받은 구성원은 변경을 강제당한다', async ({ page, browser }) => {
  await loginAs(page, 'OWNER', ACCOUNTS)
  await selectFarm(page, '실연동 1농장')
  await tab(page, '구성원·역할')
  const p = detail(page)
  await expect(p.getByRole('list', { name: '구성원·역할 목록' })).toBeVisible()
  const owner = env().users.OWNER.user_id
  const member = env().users.MEMBER.user_id
  const button = (loginId: string) => p.getByRole('button', { name: new RegExp(`\\(${loginId}\\) 임시 비밀번호 발급$`) })
  await expect(button(owner)).toBeDisabled() // an owner (the representative himself) is never a target (ADR-0172 #1)
  await expect(p.getByText('농장주(대표자 포함)에게는 발급할 수 없습니다').first()).toBeVisible()
  await expect(button(member)).toBeEnabled()
  expect(await seriousA11yViolations(page)).toEqual([])
  await button(member).click()
  await page.getByRole('dialog', { name: '임시 비밀번호 발급' }).getByRole('button', { name: '발급', exact: true }).click()
  const shown = page.getByRole('dialog', { name: '임시 비밀번호가 발급되었습니다' })
  await expect(shown).toBeVisible()
  const temp = ((await shown.locator('.acc-secret').innerText()) ?? '').trim()
  expect(temp.length).toBeGreaterThanOrEqual(8)
  await expect(shown.getByRole('button', { name: /복사/ })).toHaveCount(0) // ADR-0172 #3
  const stored = await page.evaluate(() => JSON.stringify({ l: { ...localStorage }, s: { ...sessionStorage }, c: document.cookie, u: location.href }))
  expect(stored).not.toContain(temp)
  await shown.getByRole('button', { name: '닫기' }).click()
  expect(await page.content()).not.toContain(temp)

  const ctx = await browser.newContext({ baseURL: page.url().split('/').slice(0, 3).join('/') })
  const p2 = await ctx.newPage()
  await p2.goto('/login')
  await p2.getByLabel('사용자 ID').fill(member)
  await p2.getByLabel('비밀번호', { exact: true }).fill(temp)
  await p2.getByRole('button', { name: '로그인' }).click()
  await expect(p2).toHaveURL(/\/password-change$/) // the member must change it at the first login
  await ctx.close()
})
