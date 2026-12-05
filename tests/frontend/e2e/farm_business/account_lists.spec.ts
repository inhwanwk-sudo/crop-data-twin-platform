// @trace FR-AUTH-01 FR-AUTH-08 FR-AUTH-09 FR-AUTH-10 FR-AUTH-17
// WO-112c (ADR-0170 #1/#2): SCR-ACCOUNT-01 is wired to the real lists: GET /farm-businesses/{id}/members (role revoke by user_farm_role_id,
// grant target picked from the members), GET /farm-businesses/{id}/verifications (the WO-112 external-id workaround is gone) and the platform
// SYS_ADMIN's pending queue GET /verifications?status=PENDING (approve / reject; the requester cannot decide his own request). MOCK MODE:
// the API is faked at the network boundary (support/fakeFarmBusiness.ts, shapes from RESULT-WO-112b). No TC- prefix: the defined cases
// (TC-FR-AUTH-01-07, 14-03, 17-10, ...) are claimed in account_screens.spec.ts / account_roles.spec.ts; these are supporting tests.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { FARM_1, MEMBER_ID, OWNER2_ID, VIEWER_ID, farm, installFakeFarmBusiness, verification } from './support/fakeFarmBusiness'
import { FARM_1_NAME, detail, openAccounts, openTab, selectFarm, spyMoney } from './support/helpers'

const JOINT_ID = 'farm-joint'
const JOINT_NAME = '무안 공동영농조직'
const JOINT2_ID = 'farm-joint-2'
const JOINT2_NAME = '신안 공동영농조직'

async function a11y(page: Page) {
  expect(await seriousA11yViolations(page)).toEqual([])
}

const queue = (page: Page) => page.getByRole('region', { name: '승인 대기(시스템 관리자)' })
const jointFarms = () => [
  farm({ farm_business_id: JOINT_ID, business_name: JOINT_NAME, business_type: 'JOINT_FARMING_ORG' }),
  farm({ farm_business_id: JOINT2_ID, business_name: JOINT2_NAME, business_type: 'JOINT_FARMING_ORG' }),
]
const selfDecl = (id: string, farmId: string, requester: string) =>
  verification({ verification_id: id, farm_business_id: farmId, verification_type: 'SELF_DECLARATION', external_id_value_masked: null, requester })

test.describe('members list (ADR-0170 #1)', () => {
  test('the grant target is chosen from the ACTIVE members; an invited member is listed without a role and cannot be picked', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {})
    fake.membersOf(FARM_1).push({ farm_business_id: FARM_1, app_user_id: 'u-invited', user_id: 'invited01', display_name: '초대중', phone_number: '010-****-9999', status: 'INVITED', roles: [] })
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '구성원·역할')
    const p = detail(page)
    await expect(p.getByLabel('대상 구성원').locator('option:not([value=""])')).toHaveCount(3) // the invited one is not offered
    await expect(p.getByRole('list', { name: '역할이 없는 구성원' })).toContainText('초대중')
    await expect(p.getByRole('list', { name: '역할이 없는 구성원' })).toContainText('초대 중')
    await expect(p.getByText('010-****-5678')).toBeVisible() // masked phone as the server sends it
    await a11y(page)
  })

  test('a failed list shows the server message with a retry; the retry reads the list again', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {})
    await openAccounts(page)
    await selectFarm(page)
    fake.failList = { status: 500, body: { error_code: 'INTERNAL_ERROR', message: '서버 오류가 발생했습니다', field_errors: [], correlation_id: 'c' } }
    await openTab(page, '구성원·역할')
    const p = detail(page)
    await expect(p.getByRole('alert').filter({ hasText: '서버 오류가 발생했습니다' })).toBeVisible()
    await p.getByRole('button', { name: '다시 시도' }).click()
    await expect(p.getByRole('list', { name: '구성원·역할 목록' }).getByRole('listitem')).toHaveCount(3)
    await a11y(page)
  })

  test('a role revoked elsewhere shows as 회수됨 with a disabled revoke after the list is read again', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {})
    fake.membersOf(FARM_1).find((m) => m.app_user_id === MEMBER_ID)!.roles[0].status = 'REVOKED'
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '구성원·역할')
    const row = detail(page).getByRole('listitem').filter({ hasText: '이구성' })
    await expect(row).toContainText('회수됨')
    await expect(row.getByRole('button', { name: '역할 회수' })).toBeDisabled()
  })

  test('ACCOUNT_MANAGER: no member tab, no members request, the info tab explains why the list is missing', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, { role: 'ACCOUNT_MANAGER' })
    await openAccounts(page)
    await selectFarm(page)
    const p = detail(page)
    await expect(p.getByRole('tab', { name: '구성원·역할' })).toHaveCount(0)
    await expect(p.getByText('구성원·역할 목록은 역할 부여 권한(농장주)이 있는 사용자만 볼 수 있습니다')).toBeVisible()
    expect(fake.calls.some((c) => c.endsWith('/members'))).toBe(false)
    await a11y(page)
  })

  test('FARM_OWNER sees no explanation of a missing list (the list is there)', async ({ page }) => {
    await installFakeFarmBusiness(page, { role: 'FARM_OWNER' })
    await openAccounts(page)
    await selectFarm(page)
    await expect(detail(page).getByText('구성원·역할 목록은 역할 부여 권한')).toHaveCount(0)
    await expect(detail(page).getByRole('tab', { name: '구성원·역할' })).toBeVisible()
  })

  test('SYS_ADMIN without a farm reads the members of any account read-only (no grant form, revoke disabled)', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, { role: 'SYS_ADMIN', platformAdmin: true, memberships: [] })
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '구성원·역할')
    const p = detail(page)
    await expect(p.getByText('소속되지 않은 계정의 구성원·역할을 읽기 전용으로 봅니다')).toBeVisible()
    await expect(p.getByRole('button', { name: '역할 부여' })).toHaveCount(0)
    const row = p.getByRole('listitem').filter({ hasText: '이구성' })
    await expect(row).toBeVisible()
    await expect(row.getByRole('button', { name: '역할 회수' })).toBeDisabled()
    expect(fake.calls).toContain(`GET /farm-businesses/${FARM_1}/members`)
    expect(fake.writes).toEqual([])
    await a11y(page)
  })
})

test.describe('verification list (ADR-0170 #2)', () => {
  test('the account list shows requester and processor; the requester cannot decide his own request, others can (reload after the decision)', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      verifications: [
        verification({ verification_id: 'v-mine', farm_business_id: FARM_1, requester: VIEWER_ID, verification_type: 'BUSINESS_REG_NO', external_id_value_masked: '***-**-*1111' }),
        verification({ verification_id: 'v-other', farm_business_id: FARM_1, requester: OWNER2_ID, verification_type: 'CORP_REG_NO', external_id_value_masked: '******-***4567' }),
      ],
    })
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '자격 검증')
    const p = detail(page)
    const mine = p.getByRole('row').filter({ hasText: '***-**-*1111' })
    const other = p.getByRole('row').filter({ hasText: '******-***4567' })
    await expect(mine).toContainText('farmer01')
    await expect(mine.getByRole('button', { name: '승인' })).toBeDisabled()
    await expect(mine.getByText('요청자 본인은 승인·반려할 수 없습니다')).toBeVisible()
    await expect(other.getByRole('button', { name: '승인' })).toBeEnabled()
    await other.getByRole('button', { name: '승인' }).click()
    await expect(page.getByRole('status').filter({ hasText: '검증을 승인했습니다' })).toBeVisible()
    await expect(p.getByRole('row').filter({ hasText: '******-***4567' })).toContainText('승인')
    await expect(p.getByRole('row').filter({ hasText: '******-***4567' }).getByRole('button', { name: '승인' })).toHaveCount(0)
    expect(fake.calls.filter((c) => c === `GET /farm-businesses/${FARM_1}/verifications`).length).toBeGreaterThanOrEqual(2)
    await a11y(page)
  })

  test('a role without ACCOUNT_VERIFY makes no list request and is told where to look', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, { role: 'SYS_ADMIN', platformAdmin: true, memberships: [] })
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '자격 검증')
    await expect(detail(page).getByText('승인 대기 목록에서 처리합니다')).toBeVisible()
    expect(fake.calls.some((c) => /\/farm-businesses\/[^/]+\/verifications$/.test(c))).toBe(false)
  })
})

test.describe('SYS_ADMIN pending queue (BMD-0016, ADR-0170 #2)', () => {
  test('lists the non-corporate self declarations of all accounts with the account name; approve removes the row', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      role: 'SYS_ADMIN',
      platformAdmin: true,
      memberships: [],
      farms: jointFarms(),
      verifications: [selfDecl('v-a', JOINT_ID, OWNER2_ID), selfDecl('v-b', JOINT2_ID, OWNER2_ID)],
    })
    const money = spyMoney(page)
    await openAccounts(page)
    const q = queue(page)
    await expect(q.getByRole('row').filter({ hasText: JOINT_NAME })).toBeVisible()
    await expect(q.getByRole('row').filter({ hasText: JOINT2_NAME })).toContainText('owner02')
    await expect(q.getByRole('row').filter({ hasText: JOINT_NAME })).toContainText('대표자 자기신고')
    expect(fake.urls).toContain('GET /verifications?status=PENDING')
    await a11y(page)
    await q.getByRole('row').filter({ hasText: JOINT_NAME }).getByRole('button', { name: '승인' }).click()
    await expect(page.getByRole('status').filter({ hasText: '자기신고를 승인했습니다' })).toBeVisible()
    await expect(q.getByRole('row').filter({ hasText: JOINT_NAME })).toHaveCount(0)
    await expect(q.getByRole('row').filter({ hasText: JOINT2_NAME })).toBeVisible()
    expect(fake.writes.at(-1)).toMatchObject({ call: 'POST /verifications/v-a/approve' })
    expect(money).toEqual([])
  })

  test('reject needs a reason (400 text from the form), then removes the row and sends the reason', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      role: 'SYS_ADMIN',
      platformAdmin: true,
      memberships: [],
      farms: jointFarms(),
      verifications: [selfDecl('v-a', JOINT_ID, OWNER2_ID)],
    })
    await openAccounts(page)
    const q = queue(page)
    await q.getByRole('button', { name: '반려' }).click()
    await q.getByRole('button', { name: '반려 확정' }).click()
    await expect(q.getByText('사유를 입력해 주세요.')).toBeVisible()
    expect(fake.writes).toEqual([]) // nothing is sent without a reason
    await q.getByLabel('반려 사유').fill('증빙 부족')
    await q.getByRole('button', { name: '반려 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '자기신고를 반려했습니다' })).toBeVisible()
    await expect(q.getByText('승인 대기 중인 자기신고가 없습니다')).toBeVisible()
    expect(fake.writes.at(-1)).toMatchObject({ call: 'POST /verifications/v-a/reject', body: { reason: '증빙 부족' } })
    await a11y(page)
  })

  test('the requester cannot approve or reject his own request: disabled with the reason, no request', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      role: 'SYS_ADMIN',
      platformAdmin: true,
      memberships: [],
      farms: jointFarms(),
      verifications: [selfDecl('v-own', JOINT_ID, VIEWER_ID)],
    })
    await openAccounts(page)
    const row = queue(page).getByRole('row').filter({ hasText: JOINT_NAME })
    await expect(row.getByRole('button', { name: '승인' })).toBeDisabled()
    await expect(row.getByRole('button', { name: '반려' })).toBeDisabled()
    await expect(row.getByText('요청자 본인은 승인·반려할 수 없습니다')).toBeVisible()
    expect(fake.writes).toEqual([])
    await a11y(page)
  })

  test('a server refusal (403) of the decision is shown, the row stays', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      role: 'SYS_ADMIN',
      platformAdmin: true,
      memberships: [],
      farms: jointFarms(),
      verifications: [selfDecl('v-a', JOINT_ID, OWNER2_ID)],
    })
    await openAccounts(page)
    fake.failNext = { status: 403, body: { error_code: 'PERMISSION_DENIED', message: '처리 권한이 없습니다', field_errors: [], correlation_id: 'c' } }
    await queue(page).getByRole('button', { name: '승인' }).click()
    await expect(queue(page).getByRole('alert').filter({ hasText: '처리 권한이 없습니다' })).toBeVisible()
    await expect(queue(page).getByRole('row').filter({ hasText: JOINT_NAME })).toBeVisible()
  })

  test('an empty queue and a failed queue are explained (retry reads again)', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, { role: 'SYS_ADMIN', platformAdmin: true, memberships: [], farms: jointFarms(), verifications: [] })
    fake.failList = { status: 500, body: { error_code: 'INTERNAL_ERROR', message: '서버 오류가 발생했습니다', field_errors: [], correlation_id: 'c' } }
    await openAccounts(page)
    const q = queue(page)
    await expect(q.getByRole('alert').filter({ hasText: '서버 오류가 발생했습니다' })).toBeVisible()
    await q.getByRole('button', { name: '다시 시도' }).click()
    await expect(q.getByText('승인 대기 중인 자기신고가 없습니다')).toBeVisible()
  })

  test('no queue and no request for roles that are not the platform administrator', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, { role: 'FARM_OWNER' })
    await openAccounts(page)
    await expect(page.getByRole('heading', { level: 1, name: '영농경영계정 관리' })).toBeVisible()
    await expect(page.getByRole('region', { name: '승인 대기(시스템 관리자)' })).toHaveCount(0)
    expect(fake.calls.some((c) => c === 'GET /verifications')).toBe(false)
    await expect(page.getByText(FARM_1_NAME).first()).toBeVisible()
  })
})
