// @trace FR-AUTH-01 FR-AUTH-02 FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-09 FR-AUTH-10 FR-AUTH-14 FR-AUTH-15 FR-AUTH-17 FR-AUTH-23
// SCREEN cases of WO-112 (SCR-ACCOUNT-01 영농경영계정 관리; the role grant/revoke of SCR-AUTHROLE-01 is hosted in its detail panel,
// see RESULT-WO-112 section 5). MOCK MODE: the farm-business API, /auth/me and /nav-menu-items are faked at the network boundary
// (support/fakeFarmBusiness.ts, which follows backend WO-104/105 + qa WO-116); login uses the in-repo mock auth adapter.
// Case ids are the FE cases of docs/traceability/test_cases.csv after the PD-17 re-targeting. Every test runs on desktop 1280x800
// and mobile 390x844 (playwright projects) with axe (wcag2a/2aa/21a/21aa) serious/critical = 0.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { login } from '../menu/support/helpers'
import {
  FARM_1,
  FARM_2,
  FARM_3,
  MEMBER_ID,
  VIEWER_ID,
  farm,
  installFakeFarmBusiness,
  verification,
  type Fake,
} from './support/fakeFarmBusiness'
import { ACCOUNTS_URL, FARM_1_NAME, NEW_URL, detail, expectScreen, listRegion, openAccounts, openTab, rowOf, selectFarm, spyMoney } from './support/helpers'

const FARM_2_NAME = '무안 영농조합 2농장'
const FARM_3_NAME = '신안 농업법인'
const JOINT_NAME = '무안 공동영농조직'
const PREP_NAME = '귀농 준비 농장'
const JOINT_ID = 'farm-joint'
const PREP_ID = 'farm-prep'

const threeFarms = () => [
  farm({ farm_business_id: FARM_1, business_name: FARM_1_NAME }),
  farm({ farm_business_id: FARM_2, business_name: FARM_2_NAME }),
  farm({ farm_business_id: FARM_3, business_name: FARM_3_NAME, business_type: 'CORPORATE_FARM' }),
]

async function a11y(page: Page) {
  expect(await seriousA11yViolations(page)).toEqual([])
}

test.describe('SCREEN: SCR-ACCOUNT-01 영농경영계정 관리', () => {
  test('TC-FR-AUTH-02-02-E2E: 화면 흐름 — 목록은 데이터 범위로 걸러진다(대표·회계담당은 본인 소속만, 시스템관리자는 전체)', async ({ page }) => {
    const money = spyMoney(page)
    const fake = await installFakeFarmBusiness(page, {
      farms: threeFarms(),
      memberships: [
        { farm_business_id: FARM_1, role_code: 'FARM_OWNER' },
        { farm_business_id: FARM_2, role_code: 'ACCOUNT_MANAGER' },
      ],
    })
    await openAccounts(page)
    await expectScreen(page)
    await expect(listRegion(page).getByRole('row').filter({ hasText: '농장' })).toHaveCount(2)
    await expect(rowOf(page, FARM_3_NAME)).toHaveCount(0)
    expect(fake.urls.filter((u) => u.startsWith('GET /farm-businesses'))).toEqual(['GET /farm-businesses'])
    expect(money).toEqual([])
    await a11y(page)
  })

  test('TC-FR-AUTH-02-02-E2E: 화면 흐름 — 시스템관리자는 전체 계정을 읽기 전용으로 본다', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, { role: 'SYS_ADMIN', platformAdmin: true, farms: threeFarms() })
    await openAccounts(page)
    await expectScreen(page)
    await expect(page.getByText('전체 영농경영계정을 조회합니다')).toBeVisible()
    await expect(listRegion(page).getByRole('row').filter({ hasText: /농장|법인/ })).toHaveCount(3)
    await selectFarm(page, FARM_3_NAME)
    await expect(detail(page).getByText('읽기 전용')).toBeVisible()
    await expect(detail(page).getByRole('button', { name: '계정 정보 저장' })).toHaveCount(0)
    expect(fake.calls.filter((c) => c.startsWith('GET /farm-businesses/'))).toEqual([]) // detail comes from the list row
    await a11y(page)
  })

  test('TC-FR-AUTH-06-05-E2E: 화면 흐름 — 계정 정보를 보고 사유와 함께 수정한다(낙관적 잠금 포함), 준비 계정은 제한 안내', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      farms: [farm({ farm_business_id: FARM_1, business_name: FARM_1_NAME }), farm({ farm_business_id: PREP_ID, business_name: PREP_NAME, business_type: 'FARM_STARTUP_PREP' })],
      memberships: [{ farm_business_id: FARM_1, role_code: 'FARM_OWNER' }, { farm_business_id: PREP_ID, role_code: 'FARM_OWNER' }],
    })
    await openAccounts(page)
    await selectFarm(page)
    const p = detail(page)
    await expect(p.getByRole('tab', { name: '계정 정보' })).toHaveAttribute('aria-selected', 'true')
    await expect(p.locator('dd', { hasText: '개인 농업인' })).toBeVisible()
    await expect(p.getByText('김농부')).toBeVisible() // representative
    // reason is required
    await p.getByLabel('영농경영체명').fill('무안 영농조합 새이름')
    await p.getByRole('button', { name: '계정 정보 저장' }).click()
    await expect(p.getByText('변경 사유를 입력해 주세요.')).toBeVisible()
    expect(fake.writes).toEqual([])
    await p.getByLabel('변경 사유').fill('상호 변경')
    await p.getByRole('button', { name: '계정 정보 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '저장했습니다' })).toBeVisible()
    expect(fake.writes).toHaveLength(1)
    expect(fake.writes[0].call).toBe(`PATCH /farm-businesses/${FARM_1}`)
    expect(fake.writes[0].body).toEqual({ business_name: '무안 영농조합 새이름', reason: '상호 변경', expected_updated_at: '2026-11-19T09:00:00+00:00' })
    await expect(rowOf(page, '새이름')).toHaveCount(1)
    // a stale stamp (somebody else saved first) is explained, not "save failed"
    fake.farms.find((f) => f.farm_business_id === FARM_1)!.updated_at = '2026-11-19T12:00:00+00:00'
    await p.getByLabel('영농경영체명').fill('또 다른 이름')
    await p.getByLabel('변경 사유').fill('재변경')
    await p.getByRole('button', { name: '계정 정보 저장' }).click()
    await expect(p.getByRole('alert').filter({ hasText: '다시 불러' })).toBeVisible()
    // prep account: restricted-function notice (FR-AUTH-06)
    await selectFarm(page, PREP_NAME)
    await expect(p.getByText('판매·정산·회계확정')).toBeVisible()
    await expect(p.getByText('정식 계정으로 전환')).toBeVisible()
    await a11y(page)
  })

  test('TC-FR-AUTH-07-08-E2E: 화면 흐름 — 5종 경영체 유형, 대표자 표시, 대표자 이양은 사유 필수·현재 대표자만', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {})
    await openAccounts(page)
    await selectFarm(page)
    const p = detail(page)
    await expect(p.getByText('대표자', { exact: true }).first()).toBeVisible()
    await expect(p.getByText('김농부')).toBeVisible()
    // the five types are the options of the create form
    await page.getByRole('button', { name: '신규 영농경영계정 등록' }).click()
    const radios = p.getByRole('radiogroup', { name: '경영체 유형' }).getByRole('radio')
    await expect(radios).toHaveCount(5)
    await expect(p.getByRole('radio', { name: '귀농·창농 준비자' })).toBeVisible()
    await selectFarm(page)
    // owner transfer: the new representative must be an active FARM_OWNER (server), reason required
    await p.getByLabel('새 대표자 ID').fill('owner02')
    await p.getByRole('button', { name: '대표자 이양' }).click()
    await expect(p.getByText('이양 사유를 입력해 주세요.')).toBeVisible()
    expect(fake.writes).toEqual([])
    await p.getByLabel('새 대표자 ID').fill('stranger9')
    await p.getByLabel('이양 사유').fill('세대 교체')
    await p.getByRole('button', { name: '대표자 이양' }).click()
    await expect(p.getByText('활성 FARM_OWNER 구성원이어야 합니다')).toBeVisible()
    await p.getByLabel('새 대표자 ID').fill('owner02')
    await p.getByRole('button', { name: '대표자 이양' }).click()
    await expect(page.getByRole('status').filter({ hasText: '대표자를 이양했습니다' })).toBeVisible()
    const body = fake.writes.at(-1)!.body
    expect(body).toMatchObject({ representative_user_id: 'owner02', reason: '세대 교체' })
    await expect(p.getByText('이대표')).toBeVisible()
    // after the hand-over this user is no longer the representative: the action stays visible but disabled with the reason
    await expect(p.getByRole('button', { name: '대표자 이양' })).toBeDisabled()
    await expect(p.getByText('현재 대표자만')).toBeVisible()
    await a11y(page)
  })

  test('TC-FR-AUTH-08-10-E2E: 화면 흐름 — 검증 제출 후 외부식별번호는 마스킹으로만 보인다', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {})
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '자격 검증')
    const p = detail(page)
    await p.getByLabel('검증 유형').selectOption('FARM_BUSINESS_REG_NO')
    await p.getByLabel('외부식별번호').fill('12')
    await p.getByRole('button', { name: '검증 제출' }).click()
    await expect(p.getByText('외부식별번호는 영문·숫자·하이픈 4~30자로 입력해 주세요.')).toBeVisible()
    expect(fake.writes).toEqual([])
    await p.getByLabel('외부식별번호').fill('123-45-67890')
    await p.getByRole('button', { name: '검증 제출' }).click()
    await expect(page.getByRole('status').filter({ hasText: '검증을 제출했습니다' })).toBeVisible()
    expect(fake.writes[0].body).toEqual({ verification_type: 'FARM_BUSINESS_REG_NO', external_id_value: '123-45-67890' })
    // the raw value is gone from the form and from the page; only the masked value is shown
    await expect(p.getByLabel('외부식별번호')).toHaveValue('')
    await expect(page.locator('body')).not.toContainText('123-45-67890')
    await expect(p.getByRole('row').filter({ hasText: '***-**-*7890' })).toBeVisible()
    await expect(p.getByRole('row').filter({ hasText: '검증 대기' })).toBeVisible()
    await a11y(page)
  })

  test('TC-FR-AUTH-09-06-E2E: 화면 흐름 — 여러 계정에 서로 다른 역할로 소속, 한 계정의 두 역할은 역할별 행으로 표시한다', async ({ page }) => {
    await installFakeFarmBusiness(page, {
      farms: threeFarms(),
      memberships: [
        { farm_business_id: FARM_1, role_code: 'FARM_OWNER' },
        { farm_business_id: FARM_1, role_code: 'ACCOUNT_MANAGER' },
        { farm_business_id: FARM_2, role_code: 'ACCOUNT_MANAGER' },
      ],
    })
    await openAccounts(page)
    await expect(listRegion(page).getByRole('row').filter({ hasText: '농장' })).toHaveCount(2)
    await selectFarm(page)
    const mine = detail(page).getByRole('list', { name: '내 소속 역할' }).getByRole('listitem')
    await expect(mine).toHaveCount(2) // one row per role, never a merged union
    await expect(mine.nth(0)).toContainText('농장주')
    await expect(mine.nth(0)).toContainText('ALL_FARM')
    await expect(mine.nth(1)).toContainText('회계담당자')
    await expect(mine.nth(1)).toContainText('FINANCIAL_DATA')
    await selectFarm(page, FARM_2_NAME)
    await expect(detail(page).getByRole('list', { name: '내 소속 역할' }).getByRole('listitem')).toHaveCount(1)
    await a11y(page)
  })

  test('TC-FR-AUTH-10-10-E2E: 화면 흐름 — 공동영농조직은 법인(법인등록번호)과 비법인(자기신고)으로 나뉘어 검증한다', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      farms: [farm({ farm_business_id: FARM_1, business_name: FARM_1_NAME }), farm({ farm_business_id: JOINT_ID, business_name: JOINT_NAME, business_type: 'JOINT_FARMING_ORG' })],
      memberships: [{ farm_business_id: FARM_1, role_code: 'FARM_OWNER' }, { farm_business_id: JOINT_ID, role_code: 'FARM_OWNER' }],
    })
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '자격 검증')
    const types = detail(page).getByLabel('검증 유형').locator('option')
    await expect(types).toContainText(['농업경영체 등록번호', '사업자등록번호', '법인등록번호', '주민등록정보'])
    await expect(detail(page).getByLabel('검증 유형').locator('option', { hasText: '자기신고' })).toHaveCount(0)
    await selectFarm(page, JOINT_NAME)
    await openTab(page, '자격 검증')
    const p = detail(page)
    await expect(p.getByLabel('검증 유형').locator('option')).toHaveText(['법인등록번호(법인격 보유)', '대표자 자기신고(비법인)'])
    await p.getByLabel('검증 유형').selectOption('SELF_DECLARATION')
    await expect(p.getByText('시스템 관리자가 수동으로 승인')).toBeVisible()
    await p.getByLabel('검증 유형').selectOption('CORP_REG_NO')
    await p.getByLabel('외부식별번호').fill('110111-1234567')
    await p.getByRole('button', { name: '검증 제출' }).click()
    await expect(page.getByRole('status').filter({ hasText: '검증을 제출했습니다' })).toBeVisible()
    expect(fake.writes[0].body).toMatchObject({ verification_type: 'CORP_REG_NO' })
    await a11y(page)
  })

  test('TC-FR-AUTH-14-03-E2E: 화면 흐름 — 검증 내역은 목록 API로 열 때 불러오고 마스킹된 값·요청자만 보인다(식별정보 원문 조회·external-id 우회 없음)', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      verifications: [verification({ verification_id: 'v-1', farm_business_id: FARM_1, verification_status: 'APPROVED' })],
    })
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '자격 검증')
    const p = detail(page)
    const row = p.getByRole('row').filter({ hasText: '***-**-*7890' })
    await expect(row).toBeVisible()
    await expect(row).toContainText('승인')
    await expect(row).toContainText('owner02') // requester (login id) comes from the list
    expect(fake.calls).toContain(`GET /farm-businesses/${FARM_1}/verifications`)
    expect(fake.calls.some((c) => c.includes('/external-id'))).toBe(false) // WO-112 workaround removed
    expect(fake.lookups).toBe(0)
    await expect(p.getByRole('button', { name: '검증 내역 조회' })).toHaveCount(0)
    await expect(page.locator('body')).not.toContainText('123-45-67890')
    await a11y(page)
  })

  test('TC-FR-AUTH-15-04-E2E: 화면 흐름 — 준비 계정을 정식 4종 유형 중 하나로 전환하고, 전환 후에는 되돌릴 수 없다', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      farms: [farm({ farm_business_id: PREP_ID, business_name: PREP_NAME, business_type: 'FARM_STARTUP_PREP' })],
      memberships: [{ farm_business_id: PREP_ID, role_code: 'FARM_OWNER' }],
    })
    await openAccounts(page)
    await selectFarm(page, PREP_NAME)
    const p = detail(page)
    await expect(p.getByRole('button', { name: '정식 계정 전환' })).toBeDisabled() // no target type chosen yet
    const target = p.getByLabel('전환할 경영체 유형')
    await expect(target.locator('option', { hasText: '귀농·창농 준비자' })).toHaveCount(0)
    await target.selectOption('INDIVIDUAL_BUSINESS_FARMER')
    await p.getByRole('button', { name: '정식 계정 전환' }).click()
    await p.getByRole('button', { name: '전환 확정' }).click() // irreversible: asks once more
    await expect(page.getByRole('status').filter({ hasText: '정식 계정으로 전환했습니다' })).toBeVisible()
    expect(fake.writes[0]).toMatchObject({ call: `POST /farm-businesses/${PREP_ID}/convert`, body: { business_type: 'INDIVIDUAL_BUSINESS_FARMER' } })
    await expect(p.locator('dd', { hasText: '개인사업자 농업인' })).toBeVisible()
    await expect(p.getByRole('button', { name: '정식 계정 전환' })).toBeDisabled()
    await expect(p.getByText('준비 계정만 전환할 수 있습니다')).toBeVisible()
    await a11y(page)
  })

  test('TC-FR-AUTH-17-10-E2E: 화면 흐름 — 비법인 자기신고를 제출하면 대기로 남고, 승인·반려는 시스템 관리자만 한다', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {
      farms: [farm({ farm_business_id: JOINT_ID, business_name: JOINT_NAME, business_type: 'JOINT_FARMING_ORG' })],
      memberships: [{ farm_business_id: JOINT_ID, role_code: 'FARM_OWNER' }],
    })
    await openAccounts(page)
    await selectFarm(page, JOINT_NAME)
    await openTab(page, '자격 검증')
    const p = detail(page)
    await p.getByLabel('검증 유형').selectOption('SELF_DECLARATION')
    await p.getByLabel('외부식별번호').fill('JOINT-0001')
    await p.getByRole('button', { name: '검증 제출' }).click()
    await expect(page.getByRole('status').filter({ hasText: '검증을 제출했습니다' })).toBeVisible()
    expect(fake.writes[0].body).toMatchObject({ verification_type: 'SELF_DECLARATION' })
    const row = p.getByRole('row').filter({ hasText: '대표자 자기신고' })
    await expect(row).toContainText('검증 대기')
    // a self declaration is decided by the system administrator only: visible but disabled with the reason
    await expect(row.getByRole('button', { name: '승인' })).toBeDisabled()
    await expect(row.getByRole('button', { name: '반려' })).toBeDisabled()
    await expect(row.getByText('시스템 관리자만')).toBeVisible()
    await a11y(page)
  })

  test('TC-FR-AUTH-23-04-E2E: 화면 흐름 — 소속이 없는 사용자가 최초 계정을 만들면 FARM_OWNER가 자동 부여되고 권한을 다시 읽는다', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, { memberships: [], farms: [] })
    await login(page, NEW_URL)
    await expect(page).toHaveURL(new RegExp(`${NEW_URL}$`)) // outside the shell: a user without affiliation sees only 'no affiliation' there
    await expect(page.getByRole('heading', { level: 1, name: '신규 영농경영계정 등록' })).toBeVisible()
    const register = page.getByRole('button', { name: '등록' })
    await expect(register).toBeDisabled() // required fields first
    await page.getByLabel('영농경영체명').fill('무안 첫 농장')
    await page.getByRole('radio', { name: '농업법인' }).check()
    await expect(register).toBeEnabled()
    const meBefore = fake.calls.filter((c) => c === 'GET /auth/me').length
    await register.click()
    await expect(page).toHaveURL(new RegExp(`${ACCOUNTS_URL}$`))
    expect(fake.writes[0]).toMatchObject({ call: 'POST /farm-businesses', body: { business_name: '무안 첫 농장', business_type: 'CORPORATE_FARM' } })
    expect(Object.keys(fake.writes[0].body).sort()).toEqual(['business_name', 'business_type']) // no role, no representative
    await expect(page.getByRole('status').filter({ hasText: 'FARM_OWNER' })).toBeVisible()
    expect(fake.calls.filter((c) => c === 'GET /auth/me').length).toBeGreaterThan(meBefore)
    await expect(rowOf(page, '무안 첫 농장')).toBeVisible()
    await a11y(page)
  })

  test('TC-FR-AUTH-01-07-E2E: 화면 흐름 — 구성원·역할 목록, 구성원 선택 후 역할 부여·중복 안내·회수(사유 필수)·대표자 회수 불가 안내(SCR-AUTHROLE-01 기능)', async ({ page }) => {
    const fake = await installFakeFarmBusiness(page, {})
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, '구성원·역할')
    const p = detail(page)
    // the list (ADR-0170 #1): one line per role row, masked phone, no raw UUID typing
    const list = p.getByRole('list', { name: '구성원·역할 목록' }).getByRole('listitem')
    await expect(list).toHaveCount(3)
    await expect(list.filter({ hasText: '이구성' })).toContainText('010-****-1234')
    await expect(list.filter({ hasText: '이구성' })).toContainText('현장작업자')
    expect(fake.calls).toContain(`GET /farm-businesses/${FARM_1}/members`)
    // role choices are the seven roles minus SYS_ADMIN (only a system administrator grants it); the target is picked from the active members
    await expect(p.getByLabel('부여할 역할').locator('option:not([value=""])')).toHaveCount(6)
    await expect(p.getByLabel('대상 구성원').locator('option:not([value=""])')).toHaveCount(3)
    await p.getByRole('button', { name: '역할 부여' }).click()
    await expect(p.getByText('역할을 부여할 구성원을 선택해 주세요.')).toBeVisible()
    await expect(p.getByText('부여할 역할을 선택해 주세요.')).toBeVisible()
    await p.getByLabel('대상 구성원').selectOption(MEMBER_ID)
    await p.getByLabel('부여할 역할').selectOption('FARM_MANAGER')
    await expect(p.getByText('데이터 범위: ALL_FARM')).toBeVisible()
    await p.getByRole('button', { name: '역할 부여' }).click()
    await expect(page.getByRole('status').filter({ hasText: '역할을 부여했습니다' })).toBeVisible()
    expect(fake.writes.at(-1)).toMatchObject({ call: `POST /users/${MEMBER_ID}/roles`, body: { role_code: 'FARM_MANAGER', farm_business_id: FARM_1, data_scope_code: 'ALL_FARM' } })
    // the list is read again: a second line for the same user, never merged
    const granted = list.filter({ hasText: '이구성' })
    await expect(granted).toHaveCount(2)
    const manager = granted.filter({ hasText: '농장관리자' })
    await expect(manager).toContainText('부여됨')
    // the same role twice is explained
    await p.getByLabel('대상 구성원').selectOption(MEMBER_ID)
    await p.getByLabel('부여할 역할').selectOption('FARM_MANAGER')
    await p.getByRole('button', { name: '역할 부여' }).click()
    await expect(p.getByRole('alert').filter({ hasText: '이미 부여된 역할입니다' })).toBeVisible()
    // revoke: reason required; the id that revokes is the user_farm_role_id of THIS line
    await manager.getByRole('button', { name: '역할 회수' }).click()
    await p.getByRole('button', { name: '회수 확정' }).click()
    await expect(p.getByText('사유를 입력해 주세요.')).toBeVisible()
    // the representative's FARM_OWNER role cannot be revoked: the explanation says to hand over first
    fake.failNext = { status: 409, body: { error_code: 'INVALID_STATE_TRANSITION', message: '대표자의 FARM_OWNER 역할은 회수할 수 없습니다', field_errors: [], correlation_id: 'c' } }
    await p.getByLabel('회수 사유').fill('담당 변경')
    await p.getByRole('button', { name: '회수 확정' }).click()
    await expect(p.getByRole('alert').filter({ hasText: '대표자 이양' })).toBeVisible()
    await p.getByRole('button', { name: '회수 확정' }).click()
    await expect(granted.filter({ hasText: '농장관리자' })).toContainText('회수됨')
    expect(fake.writes.at(-1)!.body).toEqual({ reason: '담당 변경' })
    expect(fake.writes.at(-1)!.call).toMatch(new RegExp(`^POST /users/${MEMBER_ID}/roles/[^/]+/revoke$`))
    await expect(granted.filter({ hasText: '농장관리자' }).getByRole('button', { name: '역할 회수' })).toBeDisabled()
    await a11y(page)
  })
})
