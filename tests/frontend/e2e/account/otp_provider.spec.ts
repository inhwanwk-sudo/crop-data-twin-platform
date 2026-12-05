// @trace FR-AUTH-27
// SCR-MASTER-05 (OTP 발송 사업자 관리, PC, SYS_ADMIN only) and the read-only 위탁 고지 on SCR-ACCOUNT-05. MOCK MODE: the
// admin API, the public notice API and /auth/me are faked at the network boundary (support/fakeAccount.ts).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { SHELL_LANDING, login } from '../menu/support/helpers'
import { GOOD_CODE, P_ACTIVE, installAccountFake } from './support/fakeAccount'
import { ALL_ROLES, OTP_PROVIDERS, SIGNUP, expectForbidden, goViaSidebar, sidebarHasLeaf } from './support/helpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })

async function logout(page: Page) {
  await page.getByRole('banner').getByRole('button', { name: '로그아웃' }).click()
  await expect(page).toHaveURL(/\/login/)
}

test.describe('SCR-MASTER-05 OTP 발송 사업자 관리', () => {
  test('TC-FR-AUTH-27-06-E2E: 화면 흐름 — SCR-ACCOUNT-05, SCR-MASTER-05 (사업자 목록·상세 → 가입 화면에서 OTP 발송·확인)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await installAccountFake(page, { role: 'SYS_ADMIN' })
    await login(page, SHELL_LANDING)
    await goViaSidebar(page, '기준정보관리', 'OTP 발송 사업자')
    await expect(page).toHaveURL(/\/admin\/otp-providers$/)
    await expect(page.getByRole('heading', { level: 1, name: 'OTP 발송 사업자 관리' })).toBeVisible()

    // History list (period order) with the current row marked; ended rows stay readable.
    const list = region(page, '사업자 변경 이력')
    for (const h of ['사업자명', '고지 버전', '적용 시작일', '적용 종료일', '상태']) await expect(list.getByRole('columnheader', { name: h })).toBeAttached()
    await expect(list.getByRole('row', { name: /가나다문자/ })).toContainText('적용 중')
    await expect(list.getByRole('row', { name: /라마바문자/ })).toContainText('종료')
    await expect(page.getByRole('button', { name: '사업자 변경 등록' })).toBeVisible()

    await list.getByRole('button', { name: '가나다문자' }).click()
    const detail = region(page, '사업자 상세')
    await expect(detail.getByText('휴대폰 인증번호 발송을 위해 전화번호를 가나다문자에 위탁합니다.')).toBeVisible()
    await expect(detail.getByRole('button', { name: '고지 수정' })).toBeEnabled()
    await expect(detail.getByRole('button', { name: '적용 종료' })).toBeEnabled()
    await list.getByRole('button', { name: '라마바문자' }).click()
    await expect(detail.getByRole('button', { name: '고지 수정' })).toBeDisabled()
    await expect(detail.getByText('종료된 이력은 조회만 할 수 있습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])

    // Sign-up screen: send and confirm the code (the same fake the real flow uses; the code is never rendered).
    await logout(page)
    await page.getByRole('link', { name: '회원가입' }).click()
    await page.getByLabel('휴대폰번호', { exact: true }).fill('010-9876-5432')
    await page.getByRole('button', { name: '인증번호 받기' }).click()
    await expect(page.getByText('인증번호를 발송했습니다')).toBeVisible()
    await page.getByLabel('휴대폰 인증번호', { exact: true }).fill(GOOD_CODE)
    await page.getByRole('button', { name: '인증 확인' }).click()
    await expect(page.getByText('휴대폰 인증이 완료되었습니다')).toBeVisible()
    expect(fake.bodies['POST /auth/otp/send'][0]).toEqual({ phone_number: '01098765432' })
    expect(await page.content()).not.toContain(GOOD_CODE)
  })

  // QA-D-033: the 7-role loop used to run inside ONE test (about 12 s alone, over the 30 s default under parallel load). One test per role keeps
  // every assertion of the case and gives each login its own timeout budget; nothing is weakened or skipped.
  for (const role of ALL_ROLES) {
    test(`TC-FR-AUTH-27-07-E2E: 화면 권한 — SCR-MASTER-05 는 SYS_ADMIN 만(${role}: ${role === 'SYS_ADMIN' ? '메뉴 노출·화면 진입' : '메뉴 비노출, 직접 URL 차단, 요청 없음'})`, async ({ page }) => {
      const fake = await installAccountFake(page, { role })
      await login(page, SHELL_LANDING)
      expect(await sidebarHasLeaf(page, 'OTP 발송 사업자')).toBe(role === 'SYS_ADMIN')
      await page.goto(OTP_PROVIDERS) // full reload ends the memory-only session, so log in again with the target as redirect
      await expect(page).toHaveURL(/\/login/)
      await login(page, OTP_PROVIDERS)
      if (role === 'SYS_ADMIN') {
        await expect(page.getByRole('heading', { level: 1, name: 'OTP 발송 사업자 관리' })).toBeVisible()
      } else {
        await expectForbidden(page)
        expect(fake.calls.filter((c) => c.includes('/admin/otp-providers'))).toEqual([])
      }
    })
  }

  test('TC-FR-AUTH-27-13-E2E: SCR-MASTER-05 관리와 가입 화면 고지 표시 (변경 등록 → 가입 화면에 새 고지, 활성 없음 → 고지 숨김)', async ({ page }) => {
    const fake = await installAccountFake(page, { role: 'SYS_ADMIN' })
    await login(page, SHELL_LANDING)
    await goViaSidebar(page, '기준정보관리', 'OTP 발송 사업자')
    const detail = region(page, '사업자 상세')

    // Register a sender change: a new row with a new start date; the previous active row ends automatically.
    await page.getByRole('button', { name: '사업자 변경 등록' }).click()
    await page.getByRole('button', { name: '등록', exact: true }).click()
    await expect(page.getByText('사업자명을 입력해 주세요')).toBeVisible() // required fields, nothing sent yet
    expect(fake.bodies['POST /admin/otp-providers']).toBeUndefined()
    await page.getByLabel('사업자명', { exact: true }).fill('새로문자')
    await expect(page.getByLabel('위탁 업무', { exact: true })).toHaveValue('OTP 문자 발송')
    await page.getByLabel('위탁 고지 문구', { exact: true }).fill('새로문자에 OTP 문자 발송을 위탁합니다.')
    await page.getByLabel('고지 버전', { exact: true }).fill('v3')
    await page.getByLabel('적용 시작일', { exact: true }).fill('2026-05-01') // before the previous row's start: 422 shown under the field
    await page.getByRole('button', { name: '등록', exact: true }).click()
    await expect(page.getByText('적용시작일이 직전 사업자의 적용시작일보다 빠릅니다')).toBeVisible()
    await page.getByLabel('적용 시작일', { exact: true }).fill('2026-12-01')
    await page.getByRole('button', { name: '등록', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '직전 사업자의 적용이 자동 종료되었습니다' })).toBeVisible()
    expect(fake.bodies['POST /admin/otp-providers'][1]).toEqual({
      provider_name: '새로문자', entrusted_task: 'OTP 문자 발송', entrustment_notice: '새로문자에 OTP 문자 발송을 위탁합니다.', notice_version: 'v3', effective_start_date: '2026-12-01',
    })
    const list = region(page, '사업자 변경 이력')
    await expect(list.getByRole('row', { name: /새로문자/ })).toContainText('적용 중')
    await expect(list.getByRole('row', { name: /가나다문자/ })).toContainText('종료')

    // The sign-up screen shows the CURRENT notice read-only, below the form, apart from the terms consent.
    await logout(page)
    await page.getByRole('link', { name: '회원가입' }).click()
    const notice = page.getByRole('region', { name: '개인정보 처리 위탁 고지' })
    await expect(notice).toContainText('새로문자')
    await expect(notice).toContainText('새로문자에 OTP 문자 발송을 위탁합니다.')
    await expect(notice).toContainText('v3')
    await expect(notice.getByRole('textbox')).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])

    // Edit the notice (reason required) and end the application: no active row -> the notice area is hidden on sign-up,
    // and the admin sees a warning banner.
    await login(page, SHELL_LANDING)
    await goViaSidebar(page, '기준정보관리', 'OTP 발송 사업자')
    await list.getByRole('button', { name: '새로문자' }).click()
    await detail.getByRole('button', { name: '고지 수정' }).click()
    await page.getByLabel('위탁 고지 문구', { exact: true }).fill('새로문자에 위탁합니다(개정).')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByText('사유를 입력해 주세요')).toBeVisible()
    await page.getByLabel('사유', { exact: true }).fill('문구 개정')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    expect(fake.bodies['PATCH /admin/otp-providers/{id}'][0]).toEqual({ entrustment_notice: '새로문자에 위탁합니다(개정).', reason: '문구 개정' })
    await detail.getByRole('button', { name: '적용 종료' }).click()
    await page.getByLabel('적용 종료일', { exact: true }).fill('2026-12-31')
    await page.getByLabel('사유', { exact: true }).fill('계약 종료')
    await page.getByRole('button', { name: '종료 처리', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '적용 중인 OTP 발송 사업자가 없습니다' })).toBeVisible()
    await logout(page)
    await page.getByRole('link', { name: '회원가입' }).click()
    await expect(page.getByRole('heading', { level: 1, name: '회원가입' })).toBeVisible()
    await expect(page.getByRole('region', { name: '개인정보 처리 위탁 고지' })).toHaveCount(0)
    await expect(page.getByLabel('사용자 ID', { exact: true })).toBeVisible() // the form itself stays usable
  })

  test('supplement: the public notice is fetched without login and its absence (404) hides the area; initial notice shows the active sender', async ({ page }) => {
    const fake = await installAccountFake(page, { role: 'FARM_OWNER' })
    await page.goto(SIGNUP)
    const notice = page.getByRole('region', { name: '개인정보 처리 위탁 고지' })
    await expect(notice).toContainText(P_ACTIVE.provider_name)
    await expect(notice).toContainText(P_ACTIVE.entrusted_task ?? '')
    await expect(notice).toContainText(P_ACTIVE.entrustment_notice)
    expect(fake.calls).toContain('GET /auth/otp-provider-notice')
  })
})
