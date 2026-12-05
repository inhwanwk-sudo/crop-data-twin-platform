// @trace FR-AUTH-03 FR-AUTH-04 FR-AUTH-12 FR-AUTH-19 FR-WORK-09 FR-AUTH-22
// WO-327 supplement (STATE memo 98/99): (1) closed-period guidance on the PC screens links to the reopen request of SCR-CLOSE-02,
// (2) a login lands on the role-specific home (/dashboard), (3) the home approval cards use the real routes of the settlement and close screens.
// MOCK MODE (fakes at the network boundary). Case ids are the FE cases of WO-327 / the WO the behaviour belongs to; nothing is weakened.
import { test, expect } from '@playwright/test'
import { installFakeBackend } from '../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../menu/support/seedPermissions'
import { login } from '../menu/support/helpers'
import { enter, type RoleCode } from '../cost/support/helpers'
import { installFakeProfit } from '../profit/support/fakeProfit'

test.describe('로그인 후 자동 랜딩 (STATE 메모 99)', () => {
  for (const role of ['FARM_OWNER', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'FIELD_WORKER'] as RoleCode[]) {
    test(`TC-FR-AUTH-12-02-E2E: ${role} — 로그인하면 / 에서 역할별 홈(/dashboard)으로 이동한다`, async ({ page }) => {
      await installFakeProfit(page, { role })
      await login(page)
      await expect(page).toHaveURL(/\/dashboard$/)
      await expect(page.getByRole('heading', { level: 1, name: '홈 대시보드' })).toBeVisible()
    })
  }
  test('TC-FR-AUTH-12-02-E2E: 대시보드 권한이 없는 SYS_ADMIN은 / 에 남아 안내를 본다(막다른 forbidden으로 보내지 않는다)', async ({ page }) => {
    await installFakeBackend(page, { role: 'SYS_ADMIN', memberships: [] })
    await login(page)
    await expect(page).toHaveURL(/\/$/)
    await expect(page.getByRole('heading', { level: 1, name: '로그인되었습니다' })).toBeVisible()
  })
})

test.describe('홈 승인 카드 링크 = 실제 라우트 (STATE 메모 99-3)', () => {
  test('TC-FR-AUTH-19-02-E2E: 대표 — 승인 카드는 판매 확정 /sales, 정산 확정 /settlements, 재오픈 승인 /close/reopen?close_period_id= 로 연결된다', async ({ page }) => {
    const items = [
      { type: 'SALES_CONFIRM', target_id: '90000000-0000-4000-8000-000000000001', title: '판매 확정 대기 - 무안농협 1000', crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', amount: 1, requested_at: '2027-05-09T10:00:00+09:00', requested_by: 'x' },
      { type: 'SETTLEMENT_CONFIRM', target_id: '90000000-0000-4000-8000-000000000002', title: '정산 확정 대기 - 대구청과 500', crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', amount: 1, requested_at: '2027-05-09T10:00:00+09:00', requested_by: 'x' },
      { type: 'CLOSE_PERIOD_REOPEN', target_id: 'a0000000-0000-4000-8000-000000000009', title: '마감 재오픈 요청 - 2027-04', crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', amount: null, requested_at: '2027-05-09T10:00:00+09:00', requested_by: 'x' },
    ]
    await installFakeProfit(page, { role: 'FARM_OWNER', approvals: items })
    await login(page, '/dashboard')
    const approvals = page.getByRole('region', { name: '승인 대기' })
    await expect(approvals.getByRole('link', { name: /판매 확정 대기/ })).toHaveAttribute('href', /^\/sales\?/)
    await expect(approvals.getByRole('link', { name: /정산 확정 대기/ })).toHaveAttribute('href', /^\/settlements(\?|$)/)
    await expect(approvals.getByRole('link', { name: /마감 재오픈 요청/ })).toHaveAttribute('href', /^\/close\/reopen\?close_period_id=a0000000-0000-4000-8000-000000000009$/)
  })
})

test.describe('마감 안내 → 재오픈 요청 링크 (STATE 메모 98, PC 화면)', () => {
  for (const role of ['FARM_MANAGER', 'FARM_OWNER'] as RoleCode[]) {
    test(`TC-FR-WORK-09-04-E2E: ${role} — 마감 월 비용 등록은 409 → 재오픈 요청 작성 링크(SCR-CLOSE-02)가 안내에 붙는다`, async ({ page }) => {
      await enter(page, role, { url: '/cost/new?crop_cycle_id=2027-A01-RICE-KOS-TG-0001' })
      const form = page.getByRole('form', { name: '기타 비용 등록' })
      await form.getByLabel('비용 항목').selectOption({ label: '관수비' })
      await form.getByLabel('금액(원)').fill('45000')
      await form.getByLabel('발생일').fill('2027-04-20')
      await form.getByRole('button', { name: '저장', exact: true }).click()
      const alert = page.getByRole('alert').filter({ hasText: '마감' })
      await expect(alert).toContainText('재오픈')
      await expect(alert.getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', /^\/close\/reopen/)
    })
  }
  test('TC-FR-WORK-09-04-E2E: 재오픈 요청 권한만 없는 사용자(농장 관리자 권한에서 CLOSE_PERIOD_REOPEN_REQUEST 제외)에게는 링크가 보이지 않고 관리자에게 요청하라는 문구만 나온다', async ({ page }) => {
    // no seed role has COST_CREATE without the reopen request: the permission list of /auth/me is cut by that one code
    await enter(page, 'FARM_MANAGER', { url: '/cost/new?crop_cycle_id=2027-A01-RICE-KOS-TG-0001', permissions: SEED_PERMISSIONS.FARM_MANAGER.filter((c) => c !== 'CLOSE_PERIOD_REOPEN_REQUEST') })
    const form = page.getByRole('form', { name: '기타 비용 등록' })
    await form.getByLabel('비용 항목').selectOption({ label: '관수비' })
    await form.getByLabel('금액(원)').fill('45000')
    await form.getByLabel('발생일').fill('2027-04-20')
    await form.getByRole('button', { name: '저장', exact: true }).click()
    const alert = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(alert).toContainText('재오픈')
    await expect(alert.getByRole('link', { name: '재오픈 요청 작성' })).toHaveCount(0)
  })
})
