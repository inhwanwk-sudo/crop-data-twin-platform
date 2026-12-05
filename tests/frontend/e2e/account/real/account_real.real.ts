// @trace FR-AUTH-13 FR-AUTH-16 FR-AUTH-18 FR-AUTH-26 FR-AUTH-27 FR-AUTH-28 FR-AUTH-29
// WO-111 screens against the REAL backend (WO-103/104/116 PASS) in a throwaway dev schema. Supporting evidence, no TC-ID claimed.
// Not matched by the default `*.spec.ts` pattern: run with a config whose testMatch is `**/*.real.ts` (RESULT-WO-111 gives the
// command). The driver (outside the repo) creates the schema, seeds throwaway users, starts uvicorn with a test sender whose last
// OTP code is readable at GET /__test/otp/{phone} (the code is never shown by the screen), runs this file and drops the schema.
// E2E_USERS_JSON (process environment only): {"users": {"SYSADMIN","OWNER","WORKER","REP2","REP3","LOCKED","TEMP","TAKEN": {"user_id","password"}}}
// REP3 = a disposable farm representative of a farm the SYSADMIN does NOT belong to (QA-D-032: the SYS_ADMIN path of ADR-0171 #2 changes the target's password).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const users = (): Record<string, Creds> => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}').users
const API = 'http://127.0.0.1:8000'

async function loginWith(page: Page, c: Creds, redirect = '/forbidden') {
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
}
async function loginAs(page: Page, who: string, redirect?: string) {
  const c = users()[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await loginWith(page, c, redirect)
  await expect(page).not.toHaveURL(/\/login/)
}
const region = (page: Page, name: string) => page.getByRole('region', { name })
const stamp = () => String(Date.now()).slice(-8)

test('real: sign-up with the OTP flow (code from the test hook), duplicate ID is announced by 409, new user sees the no-affiliation notice', async ({ page, request }) => {
  const phone = `010${stamp()}`
  const id = `real${stamp()}`
  await page.goto('/login')
  await page.getByRole('link', { name: '회원가입' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '회원가입' })).toBeVisible() // the login page has a 사용자 ID field too
  await page.getByLabel('사용자 ID', { exact: true }).fill(users().TAKEN.user_id)
  await page.getByLabel('사용자 이름', { exact: true }).fill('실연동사용자')
  await page.getByLabel('휴대폰번호', { exact: true }).fill(phone)
  await page.getByLabel('비밀번호', { exact: true }).fill('real-pass-1234')
  await page.getByLabel('이용약관에 동의합니다(필수)').check()
  await page.getByLabel('개인정보 수집·이용에 동의합니다(필수)').check()
  await page.getByRole('button', { name: '인증번호 받기' }).click()
  await expect(page.getByText('인증번호를 발송했습니다')).toBeVisible()
  const code = ((await (await request.get(`${API}/__test/otp/${phone}`)).json()) as { code: string }).code
  await page.getByLabel('휴대폰 인증번호', { exact: true }).fill('000000')
  await page.getByRole('button', { name: '인증 확인' }).click()
  await expect(page.getByText('인증번호가 맞지 않거나 만료되었습니다')).toBeVisible()
  await page.getByLabel('휴대폰 인증번호', { exact: true }).fill(code)
  await page.getByRole('button', { name: '인증 확인' }).click()
  await expect(page.getByText('휴대폰 인증이 완료되었습니다')).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
  await page.getByRole('button', { name: '가입하기' }).click()
  await expect(page.getByText('이미 사용 중인 사용자 ID입니다')).toBeVisible() // 409 CONFLICT, no pre-check API
  await page.getByLabel('사용자 ID', { exact: true }).fill(id)
  await page.getByRole('button', { name: '가입하기' }).click()
  await expect(page).toHaveURL(/\/login/)
  await expect(page.getByText('가입이 완료되었습니다')).toBeVisible()
  // The new account has no affiliation and no role: login succeeds but no farm screen opens.
  await loginWith(page, { user_id: id, password: 'real-pass-1234' }, '/authority/roles')
  await expect(page.getByRole('heading', { level: 1, name: '소속된 농가가 없습니다' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: '주 메뉴' })).toHaveCount(0)
})

test('real: temporary-password login is confined to the change screen; wrong current password is refused; change ends the session', async ({ page }) => {
  const c = users().TEMP
  await loginWith(page, c)
  await expect(page).toHaveURL(/\/password-change$/)
  await expect(page.getByText('임시 비밀번호로 로그인했습니다')).toBeVisible()
  await page.evaluate(() => {
    history.pushState({}, '', '/authority/roles')
    window.dispatchEvent(new PopStateEvent('popstate'))
  })
  await expect(page).toHaveURL(/\/password-change$/)
  await page.getByLabel('현재 비밀번호', { exact: true }).fill('definitely-wrong-1')
  await page.getByLabel('새 비밀번호', { exact: true }).fill('brand-new-pass-77')
  await page.getByRole('button', { name: '비밀번호 변경', exact: true }).click()
  await expect(page.getByText('현재 비밀번호가 맞지 않습니다')).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
  await page.getByLabel('현재 비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '비밀번호 변경', exact: true }).click()
  await expect(page).toHaveURL(/\/login/)
  await expect(page.getByText('비밀번호가 변경되었습니다')).toBeVisible()
  await loginWith(page, c) // the old (temporary) password no longer works ...
  await expect(page.getByRole('alert')).toHaveText('사용자 ID 또는 비밀번호가 맞지 않습니다')
  await loginWith(page, { user_id: c.user_id, password: 'brand-new-pass-77' }) // ... the new one does, and nothing forces another change
  await expect(page).not.toHaveURL(/\/(login|password-change)/)
})

test('real: SYS_ADMIN searches users (masked phone), unlocks a locked user and issues a temporary password to a farm representative', async ({ page, browser }) => {
  await loginAs(page, 'SYSADMIN', '/admin/users')
  await expect(page.getByRole('heading', { level: 1, name: '사용자 계정 관리' })).toBeVisible()
  await expect(page.getByRole('button', { name: '조회', exact: true })).toBeDisabled()
  const locked = users().LOCKED.user_id
  await page.getByLabel('사용자ID', { exact: true }).fill(locked)
  await page.getByRole('button', { name: '조회', exact: true }).click()
  const results = region(page, '검색 결과')
  await expect(results.getByRole('row', { name: new RegExp(locked) })).toBeVisible()
  await expect(results.getByText(/^010-\*{4}-\d{4}$/)).toBeVisible() // masked by the server, shown as is
  await results.getByRole('button', { name: locked }).click()
  const d = region(page, '사용자 상세')
  await expect(d.getByText('잠김', { exact: true })).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
  await d.getByRole('button', { name: '잠금 해제' }).click()
  await expect(page.getByRole('status').filter({ hasText: '잠금을 해제했습니다' })).toBeVisible()
  await expect(d.getByText('정상', { exact: true })).toBeVisible()

  // A representative of a farm: temporary password shown once, then that user must change it at the next login.
  const rep = users().REP2
  await page.getByLabel('사용자ID', { exact: true }).fill(rep.user_id)
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await results.getByRole('button', { name: rep.user_id }).click()
  await d.getByRole('button', { name: '임시 비밀번호 발급' }).click()
  await page.getByRole('dialog', { name: '임시 비밀번호 발급' }).getByRole('button', { name: '발급', exact: true }).click()
  const shown = page.getByRole('dialog', { name: '임시 비밀번호가 발급되었습니다' })
  const temp = ((await shown.locator('.acc-secret').innerText()) ?? '').trim()
  expect(temp.length).toBeGreaterThanOrEqual(8)
  await shown.getByRole('button', { name: '닫기' }).click()
  expect(await page.content()).not.toContain(temp)

  // The same screen refuses a plain member (not a representative): the server's 403 is explained.
  await page.getByLabel('사용자ID', { exact: true }).fill(users().WORKER.user_id)
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await results.getByRole('button', { name: users().WORKER.user_id }).click()
  await d.getByRole('button', { name: '임시 비밀번호 발급' }).click()
  await page.getByRole('dialog', { name: '임시 비밀번호 발급' }).getByRole('button', { name: '발급', exact: true }).click()
  await expect(page.getByRole('alert').filter({ hasText: '이 계정에는 임시 비밀번호를 발급할 수 없습니다' })).toBeVisible()

  const ctx = await browser.newContext({ baseURL: page.url().split('/').slice(0, 3).join('/') })
  const p2 = await ctx.newPage()
  await loginWith(p2, { user_id: rep.user_id, password: temp })
  await expect(p2).toHaveURL(/\/password-change$/)
  await ctx.close()

  // ADR-0171 #2 (QA-D-032): a platform SYS_ADMIN issues to a representative of ANOTHER farm too, even though this SYS_ADMIN also holds a farm
  // membership (REP2's farm). The target is a disposable representative (REP3: representative of a farm the SYS_ADMIN does not belong to), so no later
  // test of this file depends on a password this test changes (the old probe turned OWNER's password into a temporary one and broke the next tests).
  const other = users().REP3
  await page.getByLabel('사용자ID', { exact: true }).fill(other.user_id)
  await page.getByRole('button', { name: '조회', exact: true }).click()
  await results.getByRole('button', { name: other.user_id }).click()
  await d.getByRole('button', { name: '임시 비밀번호 발급' }).click()
  await page.getByRole('dialog', { name: '임시 비밀번호 발급' }).getByRole('button', { name: '발급', exact: true }).click()
  const shown2 = page.getByRole('dialog', { name: '임시 비밀번호가 발급되었습니다' })
  await expect(shown2).toBeVisible() // issued: the SYS_ADMIN path applies whatever memberships the caller has
  const temp2 = ((await shown2.locator('.acc-secret').innerText()) ?? '').trim()
  expect(temp2.length).toBeGreaterThanOrEqual(8)
  await expect(shown2.getByRole('button', { name: /복사/ })).toHaveCount(0) // ADR-0172 #3: no clipboard copy
  await shown2.getByRole('button', { name: '닫기' }).click()
  expect(await page.content()).not.toContain(temp2)
  const ctx2 = await browser.newContext({ baseURL: page.url().split('/').slice(0, 3).join('/') })
  const p3 = await ctx2.newPage()
  await loginWith(p3, { user_id: other.user_id, password: temp2 })
  await expect(p3).toHaveURL(/\/password-change$/) // the new password was really the temporary one: a change is forced
  await ctx2.close()
})

test('real: SYS_ADMIN registers an OTP sender change; the sign-up screen shows the current notice read-only; other roles cannot open the screen', async ({ page, browser }) => {
  await loginAs(page, 'SYSADMIN', '/admin/otp-providers')
  await expect(page.getByRole('heading', { level: 1, name: 'OTP 발송 사업자 관리' })).toBeVisible()
  const name = `실연동문자${stamp()}`
  await page.getByRole('button', { name: '사업자 변경 등록' }).click()
  await page.getByLabel('사업자명', { exact: true }).fill(name)
  await page.getByLabel('위탁 고지 문구', { exact: true }).fill('실연동 시험용 위탁 고지 문구입니다.')
  await page.getByLabel('고지 버전', { exact: true }).fill('vr1')
  await page.getByLabel('적용 시작일', { exact: true }).fill(new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10))
  await page.getByRole('button', { name: '등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: /사업자를 (변경 )?등록했습니다/ })).toBeVisible()
  await expect(region(page, '사업자 변경 이력').getByRole('row', { name: new RegExp(name) })).toContainText('적용 중')
  expect(await seriousA11yViolations(page)).toEqual([])

  const ctx = await browser.newContext({ baseURL: page.url().split('/').slice(0, 3).join('/') })
  const anon = await ctx.newPage()
  await anon.goto('/signup')
  const notice = anon.getByRole('region', { name: '개인정보 처리 위탁 고지' })
  await expect(notice).toContainText(name)
  await expect(notice).toContainText('실연동 시험용 위탁 고지 문구입니다.')
  await ctx.close()

  for (const who of ['OWNER', 'WORKER']) {
    const c2 = await browser.newContext({ baseURL: page.url().split('/').slice(0, 3).join('/') })
    const p = await c2.newPage()
    await loginWith(p, users()[who], '/admin/otp-providers')
    await expect(p).toHaveURL(/\/forbidden/)
    await expect(p.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
    await c2.close()
  }
})

test('real: role/permission view for FARM_OWNER (7 roles, 5 data scopes, seed codes) and a FIELD_WORKER is turned away without any request', async ({ page, browser }) => {
  await loginAs(page, 'OWNER', '/authority/roles')
  await expect(page.getByRole('heading', { level: 1, name: '역할/권한 관리' })).toBeVisible()
  const list = region(page, '역할 목록')
  await expect(list.getByRole('row')).toHaveCount(8)
  await list.getByRole('button', { name: '현장작업자' }).click()
  const d = region(page, '역할 상세')
  await expect(d.getByText('ASSIGNED_FIELDS')).toBeVisible()
  await expect(d.getByRole('table', { name: '권한 코드' }).getByText(/PROFIT|SETTLEMENT|COST_VIEW|SALES_VIEW/)).toHaveCount(0)
  await expect(region(page, '데이터 범위 종류').getByRole('row')).toHaveCount(6)
  await expect(page.getByRole('link', { name: '사용자 계정 조회' })).toHaveCount(0) // SYS_ADMIN only
  expect(await seriousA11yViolations(page)).toEqual([])

  const c2 = await browser.newContext({ baseURL: page.url().split('/').slice(0, 3).join('/') })
  const p = await c2.newPage()
  const seen: string[] = []
  p.on('request', (r) => {
    if (/\/api\/v1\/(role-permissions|role-data-scopes|users)/.test(r.url())) seen.push(r.url())
  })
  await loginWith(p, users().WORKER, '/authority/roles')
  await expect(p).toHaveURL(/\/forbidden/)
  expect(seen).toEqual([])
  await c2.close()
})
