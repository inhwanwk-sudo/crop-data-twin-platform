// @trace FR-AUTH-11 FR-AUTH-24
// SCR-ACCOUNT-03/04 against the REAL backend (WO-106/106c invitation API, WO-003 auth, WO-004 authz) in a throwaway dev
// schema. Supporting evidence, no TC-ID claimed. Not matched by the default `*.spec.ts` pattern: run with a config whose
// testMatch is `**/*.real.ts` (RESULT-WO-117 gives the command). Users and their verified phone numbers come from
// E2E_USERS_JSON (throwaway users of the dev schema, process environment only, never a file):
// {"users": {"OWNER": {user_id,password}, "AM": {...}, "INVITEE": {user_id,password,phone}, "INVITEE2": {..,phone},
//            "STRANGER": {..}, "SYSADMIN": {..}, "NEWBIE": {..,phone}}}   (phone = "010-XXXX-XXXX")
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string; phone?: string }
const users = (): Record<string, Creds> => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}').users

async function loginAs(page: Page, who: string, redirect: string) {
  const c = users()[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
const phoneOf = (who: string) => users()[who].phone!
const masked = (who: string) => `010-****-${phoneOf(who).slice(-4)}`
const MANAGE = '/account/invitations'
const detail = (page: Page) => page.getByRole('region', { name: '초대 상세' })
const rowOf = (page: Page, text: string) => page.getByRole('row').filter({ hasText: text })

const links: Record<string, string> = {}

async function sendInvitation(page: Page, who: string, roleValue: string) {
  await page.getByRole('button', { name: '초대 생성' }).click()
  const form = page.getByRole('region', { name: '초대 작성' })
  await form.getByLabel('초대 휴대폰번호').fill(phoneOf(who))
  await form.getByLabel('부여 역할').selectOption(roleValue)
  await form.getByRole('button', { name: '초대 보내기' }).click()
  await expect(page.getByRole('status').filter({ hasText: '초대를 보냈습니다' })).toBeVisible()
  const text = (await detail(page).getByText(/\/invitations\/[0-9a-f-]+/).first().innerText()).trim()
  links[who] = new URL(text, 'http://x').pathname
}

test.describe.configure({ mode: 'serial' })

test('real: FARM_OWNER sends 3 invitations (FARM_MANAGER-level roles offered), numbers are masked, link is shown', async ({ page }) => {
  await loginAs(page, 'OWNER', MANAGE)
  await expect(page.getByRole('heading', { level: 1, name: '사용자 초대' })).toBeVisible()
  await expect(page.getByText('보낸 초대가 없습니다.')).toBeVisible()
  await page.getByRole('button', { name: '초대 생성' }).click()
  const options = await page.getByLabel('부여 역할').locator('option').evaluateAll((o) => o.map((x) => (x as HTMLOptionElement).value).filter(Boolean))
  expect(options).toEqual(['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT'])
  await page.getByRole('button', { name: '돌아가기' }).click()
  await sendInvitation(page, 'INVITEE', 'FIELD_WORKER')
  await sendInvitation(page, 'INVITEE2', 'CONSULTANT')
  await sendInvitation(page, 'NEWBIE', 'FARM_MANAGER')
  await expect(rowOf(page, masked('INVITEE'))).toContainText('현장작업자')
  await expect(rowOf(page, masked('INVITEE'))).toContainText('대기')
  await expect(page.locator('body')).not.toContainText(phoneOf('INVITEE'))
  // duplicate PENDING number: 409 shown under the field
  await page.getByRole('button', { name: '초대 생성' }).click()
  const form = page.getByRole('region', { name: '초대 작성' })
  await form.getByLabel('초대 휴대폰번호').fill(phoneOf('INVITEE'))
  await form.getByLabel('부여 역할').selectOption('CONSULTANT')
  await form.getByRole('button', { name: '초대 보내기' }).click()
  await expect(form.getByText('이미 대기 중인 초대가 있습니다')).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: FARM_OWNER withdraws one invitation with a reason (사유 필수), then the action is disabled', async ({ page }) => {
  await loginAs(page, 'OWNER', MANAGE)
  await rowOf(page, masked('NEWBIE')).getByRole('button', { name: masked('NEWBIE') }).click()
  await detail(page).getByRole('button', { name: '초대 취소', exact: true }).click()
  await detail(page).getByRole('button', { name: '초대 취소 확정' }).click()
  await expect(detail(page).getByText('사유를 입력해 주세요.')).toBeVisible()
  await detail(page).getByLabel('취소 사유').fill('번호를 잘못 입력했습니다')
  await detail(page).getByRole('button', { name: '초대 취소 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '초대를 취소했습니다' })).toBeVisible()
  await expect(rowOf(page, masked('NEWBIE'))).toContainText('초대 취소')
  await expect(detail(page).getByRole('button', { name: '초대 취소', exact: true })).toBeDisabled()
})

test('real: ACCOUNT_MANAGER sees only FIELD_WORKER/CONSULTANT, cannot cancel the owner\'s invitation (disabled with reason)', async ({ page }) => {
  await loginAs(page, 'AM', MANAGE)
  await expect(page.getByRole('heading', { level: 1, name: '사용자 초대' })).toBeVisible()
  await page.getByRole('button', { name: '초대 생성' }).click()
  const options = await page.getByLabel('부여 역할').locator('option').evaluateAll((o) => o.map((x) => (x as HTMLOptionElement).value).filter(Boolean))
  expect(options).toEqual(['FIELD_WORKER', 'CONSULTANT'])
  await page.getByRole('button', { name: '돌아가기' }).click()
  await rowOf(page, masked('INVITEE2')).getByRole('button', { name: masked('INVITEE2') }).click()
  await expect(detail(page).getByRole('button', { name: '초대 취소', exact: true })).toBeDisabled()
  await expect(detail(page).getByText('초대를 보낸 사용자만 취소할 수 있습니다.')).toBeVisible()
})

test('real: a stranger (other verified number) opening the link gets the 403 notice, the invitation stays pending', async ({ page }) => {
  await loginAs(page, 'STRANGER', links.INVITEE)
  await expect(page.getByRole('heading', { level: 1, name: '초대 확인' })).toBeVisible()
  await page.getByRole('button', { name: '수락' }).click()
  await expect(page.getByRole('alert')).toContainText('본인')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: the invitee accepts through the link; /auth/me then shows the new farm and role right away (no affiliation before)', async ({ page }) => {
  await loginAs(page, 'INVITEE', '/')
  await expect(page.getByRole('heading', { level: 1, name: '소속된 농가가 없습니다' })).toBeVisible()
  await page.goto(links.INVITEE) // a reload ends the in-memory session: log in again through the link
  await loginAs(page, 'INVITEE', links.INVITEE)
  await expect(page.getByRole('heading', { level: 1, name: '초대 확인' })).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
  await page.getByRole('button', { name: '수락' }).click()
  await expect(page.getByRole('status').filter({ hasText: '초대를 수락했습니다' })).toContainText('현장작업자')
  await page.getByRole('link', { name: '홈으로 이동' }).click()
  await expect(page).toHaveURL(/\/dashboard$/) // the new field worker lands on the role-specific home (WO-327)
  await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
  await expect(page.getByText('소속된 농가가 없습니다')).toHaveCount(0)
  // already accepted: a second try is a dead end with its own message
  await loginAs(page, 'INVITEE', links.INVITEE)
  await page.getByRole('button', { name: '수락' }).click()
  await expect(page.getByRole('alert')).toContainText('이미 수락한 초대입니다')
})

test('real: the second invitee declines with an optional reason; no affiliation is created', async ({ page }) => {
  await loginAs(page, 'INVITEE2', links.INVITEE2)
  await page.getByRole('button', { name: '거절' }).click()
  await page.getByLabel('거절 사유(선택)').fill('이미 다른 농가에서 일하고 있습니다')
  await page.getByRole('button', { name: '거절 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '초대를 거절했습니다' })).toBeVisible()
  await page.getByRole('link', { name: '홈으로 이동' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '소속된 농가가 없습니다' })).toBeVisible()
})

test('real: the withdrawn invitation reads as cancelled for the invitee; the owner list shows every final state', async ({ page }) => {
  await loginAs(page, 'NEWBIE', links.NEWBIE)
  await page.getByRole('button', { name: '수락' }).click()
  await expect(page.getByRole('alert')).toContainText('발송자가 초대를 취소했습니다')
  await loginAs(page, 'OWNER', MANAGE)
  await expect(rowOf(page, masked('INVITEE'))).toContainText('수락')
  await expect(rowOf(page, masked('INVITEE2'))).toContainText('거절')
  await expect(rowOf(page, masked('NEWBIE'))).toContainText('초대 취소')
})

test('real: SYS_ADMIN supervision screen: the server still answers 403 (PD-106 #2), the screen explains it', async ({ page }) => {
  await loginAs(page, 'SYSADMIN', '/account/invitations/supervision')
  await expect(page.getByRole('heading', { level: 1, name: '초대 현황 감독' })).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('조회할 권한')
  for (const name of ['초대 생성', '초대 보내기', '초대 취소', '수락', '거절']) await expect(page.getByRole('button', { name, exact: true })).toHaveCount(0)
})
