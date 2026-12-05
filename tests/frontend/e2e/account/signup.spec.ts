// @trace FR-AUTH-26 FR-AUTH-27
// SCR-ACCOUNT-05 (사용자 회원가입, PC+모바일). MOCK MODE: /auth/otp/*, /auth/signup and /auth/otp-provider-notice are
// faked at the network boundary (support/fakeAccount.ts, shapes of the REAL backend, ADR-0169). Case ids are the FE cases
// of docs/traceability/test_cases.csv (current rows after the PD-17 re-targeting).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { GOOD_CODE, installAccountFake, type AccountFake } from './support/fakeAccount'
import { ALL_ROLES, SIGNUP, loginAs } from './support/helpers'

const label = (page: Page, name: string) => page.getByLabel(name, { exact: true })

async function fillIdentity(page: Page, p: { userId?: string; username?: string; phone?: string } = {}) {
  await label(page, '사용자 ID').fill(p.userId ?? 'newfarmer1')
  await label(page, '사용자 이름').fill(p.username ?? '홍길동')
  await label(page, '휴대폰번호').fill(p.phone ?? '010-1234-5678')
}

async function verifyPhone(page: Page, code = GOOD_CODE) {
  await page.getByRole('button', { name: '인증번호 받기' }).click()
  await expect(page.getByText('인증번호를 발송했습니다')).toBeVisible()
  await label(page, '휴대폰 인증번호').fill(code)
  await page.getByRole('button', { name: '인증 확인' }).click()
}

async function fillRest(page: Page) {
  await label(page, '비밀번호').fill('password-ok1')
}

async function agreeMandatory(page: Page) {
  await page.getByLabel('이용약관에 동의합니다(필수)').check()
  await page.getByLabel('개인정보 수집·이용에 동의합니다(필수)').check()
}

async function openSignup(page: Page): Promise<AccountFake> {
  const fake = await installAccountFake(page, { role: 'FARM_OWNER' })
  await page.goto(SIGNUP)
  await expect(page.getByRole('heading', { level: 1, name: '회원가입' })).toBeVisible()
  return fake
}

test.describe('SCR-ACCOUNT-05 사용자 회원가입', () => {
  test('TC-FR-AUTH-26-04-E2E: 화면 흐름 — SCR-ACCOUNT-05 (로그인의 회원가입 → 9개 항목·OTP → 가입 → 로그인 화면)', async ({ page }) => {
    const fake = await installAccountFake(page, { role: 'FARM_OWNER' })
    await page.goto('/login')
    await page.getByRole('link', { name: '회원가입' }).click()
    await expect(page).toHaveURL(/\/signup$/)
    await expect(page.getByRole('heading', { level: 1, name: '회원가입' })).toBeVisible()
    // Not logged in: no header, no menu (ADR-0062 excluded screen).
    await expect(page.locator('header, nav')).toHaveCount(0)

    // All nine items are on the form; the primary action stays disabled with a reason until they are met.
    for (const l of ['사용자 ID', '사용자 이름', '휴대폰번호', '휴대폰 인증번호', '비밀번호', '이메일']) {
      await expect(label(page, l)).toBeVisible()
    }
    await expect(page.getByLabel('이용약관에 동의합니다(필수)')).not.toBeChecked()
    await expect(page.getByLabel('개인정보 수집·이용에 동의합니다(필수)')).not.toBeChecked()
    await expect(page.getByLabel('마케팅 정보 수신에 동의합니다(선택)')).not.toBeChecked()
    const submit = page.getByRole('button', { name: '가입하기' })
    await expect(submit).toBeDisabled()
    await expect(page.getByText('필수 항목과 휴대폰 인증을 모두 완료하면 가입할 수 있습니다')).toBeVisible()

    // user_id format is checked on blur (A-22); password has no confirm field (ADR-0092 decision 9).
    await label(page, '사용자 ID').fill('AB')
    await label(page, '사용자 ID').blur()
    await expect(page.getByText('사용자 ID는 영문 소문자·숫자 4~20자로 입력해 주세요')).toBeVisible()
    await expect(page.getByLabel(/비밀번호 확인/)).toHaveCount(0)

    await fillIdentity(page)
    await fillRest(page)
    await agreeMandatory(page)
    await expect(submit).toBeDisabled() // phone not verified yet
    await verifyPhone(page)
    await expect(page.getByText('휴대폰 인증이 완료되었습니다')).toBeVisible()
    await expect(label(page, '휴대폰번호')).toHaveAttribute('readonly', '') // number locked after verification
    await expect(submit).toBeEnabled()
    expect(await seriousA11yViolations(page)).toEqual([])

    await label(page, '이메일').fill('farmer@example.com')
    await page.getByLabel('마케팅 정보 수신에 동의합니다(선택)').check()
    await submit.click()

    // Success: back on the login screen with the completion notice; sign-up creates no role or farm.
    await expect(page).toHaveURL(/\/login/)
    await expect(page.getByText('가입이 완료되었습니다')).toBeVisible()
    const body = fake.bodies['POST /auth/signup'][0] as Record<string, unknown>
    expect(Object.keys(body).sort()).toEqual(
      ['email', 'marketing_agreed', 'password', 'phone_number', 'privacy_agreed', 'signup_token', 'terms_agreed', 'user_id', 'username'].sort(),
    )
    expect(body).toMatchObject({ user_id: 'newfarmer1', username: '홍길동', phone_number: '01012345678', terms_agreed: true, privacy_agreed: true, marketing_agreed: true })
    expect(String(body.signup_token)).toMatch(/^tok_/)
    expect(Object.keys(body).filter((k) => /role|farm|primary/i.test(k))).toEqual([])
    // OTP request/verify carry digits-only numbers; the code is never shown on screen or kept in web storage/URL.
    expect(fake.bodies['POST /auth/otp/send'][0]).toEqual({ phone_number: '01012345678' })
    expect(fake.bodies['POST /auth/otp/verify'][0]).toEqual({ phone_number: '01012345678', code: GOOD_CODE })
    const stored = await page.evaluate(() => JSON.stringify({ l: { ...localStorage }, s: { ...sessionStorage }, u: location.href }))
    expect(stored).not.toContain('tok_')
    expect(stored).not.toContain(GOOD_CODE)
  })

  test('TC-FR-AUTH-26-05-E2E: 화면 권한 — 가입 화면은 비로그인 전용(로그인 상태의 모든 역할은 진입하지 않고 홈으로), 가입으로 역할이 생기지 않는다', async ({ page }) => {
    test.slow() // QA-D-033: the 5-7 role login loop runs inside this one test; triple the budget so parallel load cannot time it out (assertions unchanged)
    await installAccountFake(page, { role: 'FARM_OWNER' })
    // Anonymous: reachable, and nothing in the request can choose a role (checked in the 26-04 body test).
    await page.goto(SIGNUP)
    await expect(page.getByRole('heading', { level: 1, name: '회원가입' })).toBeVisible()
    for (const role of ALL_ROLES) {
      const p = await page.context().newPage()
      await installAccountFake(p, { role })
      await loginAs(p, 'farmer01', 'password1')
      await expect(p).not.toHaveURL(/\/login/)
      // In-app navigation (tokens are memory-only, a reload would log out): the route sends a logged-in user home.
      await p.evaluate(() => {
        history.pushState({}, '', '/signup')
        window.dispatchEvent(new PopStateEvent('popstate'))
      })
      await expect(p.getByRole('heading', { level: 1, name: '회원가입' })).toHaveCount(0)
      await expect(p).not.toHaveURL(/\/signup/)
      await p.close()
    }
  })

  test('TC-FR-AUTH-26-09-E2E: 가입 화면 — 동의 거부 시 버튼 비활성, 중복 ID는 가입 시점 409로 즉시 안내(사전 중복 확인 API 없음, ADR-0169 #6)', async ({ page }) => {
    // CASE/SPEC CONFLICT (reported to qa in RESULT-WO-111): the case text says "사용자 ID 포커스 아웃 시 중복 확인", but
    // ADR-0169 #6 forbids a pre-check API (account enumeration) and says the duplicate is announced by the sign-up 409.
    const fake = await openSignup(page)
    await fillIdentity(page, { userId: 'taken01' })
    await fillRest(page)
    await verifyPhone(page)
    await expect(page.getByText('휴대폰 인증이 완료되었습니다')).toBeVisible()
    const submit = page.getByRole('button', { name: '가입하기' })

    // Consent refusal: either mandatory consent missing keeps the button disabled; the marketing consent does not matter.
    await expect(submit).toBeDisabled()
    await page.getByLabel('이용약관에 동의합니다(필수)').check()
    await expect(submit).toBeDisabled()
    await page.getByLabel('개인정보 수집·이용에 동의합니다(필수)').check()
    await expect(submit).toBeEnabled()
    await page.getByLabel('이용약관에 동의합니다(필수)').uncheck()
    await expect(submit).toBeDisabled()
    await page.getByLabel('이용약관에 동의합니다(필수)').check()
    await page.getByLabel('마케팅 정보 수신에 동의합니다(선택)').check()
    await page.getByLabel('마케팅 정보 수신에 동의합니다(선택)').uncheck()
    await expect(submit).toBeEnabled()

    // Leaving the user_id field makes no request (no pre-check API); the duplicate is announced right under the field.
    await label(page, '사용자 ID').focus()
    await label(page, '사용자 이름').focus()
    expect(fake.calls.filter((c) => !c.startsWith('GET /auth/otp-provider-notice') && !c.startsWith('POST /auth/otp'))).toEqual([])
    await submit.click()
    await expect(page.getByText('이미 사용 중인 사용자 ID입니다')).toBeVisible()
    await expect(label(page, '사용자 ID')).toHaveAttribute('aria-invalid', 'true')
    await expect(page).toHaveURL(/\/signup$/)
    // The phone verification survives a 409 (the server leaves it unconsumed): fix the ID and sign up without a new OTP.
    await label(page, '사용자 ID').fill('freshid1')
    await submit.click()
    await expect(page).toHaveURL(/\/login/)
    expect(fake.bodies['POST /auth/otp/send']).toHaveLength(1)
    expect(fake.bodies['POST /auth/signup']).toHaveLength(2)
  })

  test('OTP rules: send limits, 3-minute timer, 1-minute resend, 5 failures, expiry of the confirmation (FR-AUTH-27)', async ({ page }) => {
    await page.clock.install()
    const fake = await openSignup(page)
    await label(page, '휴대폰번호').fill('010-1234-5678')
    // The send button needs a valid number; a rate limit (429) shows the server's guidance and leaves the form usable.
    fake.failNext['POST /auth/otp/send'] = { status: 429, error_code: 'RATE_LIMITED', message: '하루 인증번호 요청 횟수를 초과했습니다' }
    await page.getByRole('button', { name: '인증번호 받기' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '하루 인증번호 요청 횟수를 초과했습니다' })).toBeVisible()

    await page.getByRole('button', { name: '인증번호 받기' }).click()
    await expect(page.getByText('인증번호를 발송했습니다')).toBeVisible()
    await expect(page.getByText(/남은 시간 [0-3]:\d\d/)).toBeVisible()
    // Resend only after 1 minute.
    const resend = page.getByRole('button', { name: /인증번호 다시 받기/ })
    await expect(resend).toBeDisabled()
    await page.clock.fastForward(61_000)
    await expect(resend).toBeEnabled()
    // 3 minutes after the first send the code is expired: verifying is blocked and a new code is asked for.
    await page.clock.fastForward(130_000)
    await expect(page.getByText('인증번호가 만료되었습니다. 인증번호를 다시 받아 주세요')).toBeVisible()
    await expect(page.getByRole('button', { name: '인증 확인' })).toBeDisabled()

    // Five wrong codes: the number's code is void; the user must request a new one.
    await resend.click()
    for (let i = 0; i < 5; i++) {
      await label(page, '휴대폰 인증번호').fill('000000')
      await page.getByRole('button', { name: '인증 확인' }).click()
      if (i < 4) await expect(page.getByText('인증번호가 맞지 않거나 만료되었습니다')).toBeVisible()
    }
    await expect(page.getByText('인증번호를 5회 잘못 입력해 인증번호가 무효가 되었습니다. 인증번호를 다시 받아 주세요')).toBeVisible()
    await expect(page.getByRole('button', { name: '인증 확인' })).toBeDisabled()
    expect(fake.wrongCodes).toBe(5)
  })

  test('confirmed phone expires after 30 minutes (signup_window): the user verifies again, a rejected token (422) resets the verification', async ({ page }) => {
    await page.clock.install()
    const fake = await openSignup(page)
    await fillIdentity(page)
    await fillRest(page)
    await agreeMandatory(page)
    await verifyPhone(page)
    await expect(page.getByRole('button', { name: '가입하기' })).toBeEnabled()
    await page.clock.fastForward(31 * 60_000)
    await expect(page.getByText('휴대폰 인증 유효시간이 지났습니다. 다시 인증해 주세요')).toBeVisible()
    await expect(page.getByRole('button', { name: '가입하기' })).toBeDisabled()
    await expect(label(page, '휴대폰번호')).not.toHaveAttribute('readonly', '')

    await page.getByRole('button', { name: '인증번호 받기' }).click()
    await label(page, '휴대폰 인증번호').fill(GOOD_CODE)
    await page.getByRole('button', { name: '인증 확인' }).click()
    await expect(page.getByRole('button', { name: '가입하기' })).toBeEnabled()
    fake.failNext['POST /auth/signup'] = { status: 422, error_code: 'UNPROCESSABLE', message: '휴대폰번호 인증이 필요합니다', field: 'phone_number', code: 'phone_not_verified' }
    await page.getByRole('button', { name: '가입하기' }).click()
    await expect(page.getByText('휴대폰 인증이 만료되었거나 유효하지 않습니다. 다시 인증해 주세요')).toBeVisible()
    await expect(page.getByRole('button', { name: '가입하기' })).toBeDisabled()
  })

  test('offline: sign-up and OTP show the connect-and-retry notice; a network failure never loses the typed values', async ({ page }) => {
    const fake = await openSignup(page)
    await label(page, '휴대폰번호').fill('010-1234-5678')
    await page.route('**/api/v1/auth/otp/send', (r) => r.abort('failed'))
    await page.getByRole('button', { name: '인증번호 받기' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '인터넷 연결 후 다시 시도해 주세요' })).toBeVisible()
    await expect(label(page, '휴대폰번호')).toHaveValue('010-1234-5678')
    expect(fake.bodies['POST /auth/signup']).toBeUndefined()
  })

  test('mobile layout: one column, 44px touch targets, numeric keypad and one-time-code autofill for the code (A-23)', async ({ page }, info) => {
    await openSignup(page)
    await expect(label(page, '휴대폰번호')).toHaveAttribute('inputmode', 'numeric')
    await expect(label(page, '휴대폰 인증번호')).toHaveAttribute('inputmode', 'numeric')
    await expect(label(page, '휴대폰 인증번호')).toHaveAttribute('autocomplete', 'one-time-code')
    await expect(label(page, '사용자 ID')).toHaveAttribute('autocomplete', 'username')
    await expect(label(page, '비밀번호')).toHaveAttribute('autocomplete', 'new-password')
    expect(await seriousA11yViolations(page)).toEqual([])
    if (info.project.name === 'mobile-chromium') {
      for (const b of [page.getByRole('button', { name: '가입하기' }), page.getByRole('button', { name: '인증번호 받기' }), page.getByRole('link', { name: '로그인 화면으로 돌아가기' })]) {
        const box = await b.boundingBox()
        expect(box?.height ?? 0).toBeGreaterThanOrEqual(44)
      }
      const widths = await page.getByRole('main').evaluate((m) => m.scrollWidth <= m.clientWidth + 1)
      expect(widths).toBe(true)
    }
  })
})
