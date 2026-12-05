// @trace FR-AUTH-01 FR-AUTH-02 FR-AUTH-06 FR-AUTH-07 FR-AUTH-08 FR-AUTH-09 FR-AUTH-10 FR-AUTH-14 FR-AUTH-15 FR-AUTH-17 FR-AUTH-23
// ROLE cases of WO-112 (ADR-0057/0061/0031/0041, DDL 18 seed): for every one of the seven roles the screen shows what the role may
// do, hides what it may not (no permission = not shown) and disables with a reason what is only unavailable in the current
// state. A direct URL of a role that may not open SCR-ACCOUNT-01 ends on /forbidden before any API call. MOCK MODE (see
// account_screens.spec.ts). Permissions come from /auth/me (DDL 18 seed): ACCOUNT_MANAGE/VERIFY/CONVERT = FARM_OWNER and
// ACCOUNT_MANAGER, AUTH_ROLE_GRANT = FARM_OWNER and SYS_ADMIN, ACCOUNT_CREATE = every role but the READ_ONLY CONSULTANT. The
// SYS_ADMIN opens the screen by ROLE (global read-only view, PD-31), it has no Sidebar entry (no ACCOUNT_MANAGE seed; RESULT 5).
//
// 복원본 선언 (WO-111c, QA-WO-119 §2 request): this file's eight ROLE cases were deleted by an editing mistake in WO-112c and RESTORED in the same WO
// (this is the restored copy, not the original text; the original was an untracked file and cannot be diffed). The restored cases are exactly
// TC-FR-AUTH-08-11, 09-07, 10-11 (roleCase for 7 roles + the positive variant of FARM_OWNER/ACCOUNT_MANAGER), 14-04, 15-05 (roleCase + positive variant),
// 17-11. Each is judged against its definition in docs/traceability/test_cases.csv (every role logs in; the same screen's Action is checked; a role without
// the permission sees no menu/button or a disabled button WITH the reason; the direct URL is blocked; no price/payment/profit request, axe serious/critical 0
// via roleCase), and qa re-verified them in WO-119 (JUnit: 08-11 x14, 09-07 x14, 14-04 x14, 17-11 x14, 10-11 x18, 15-05 x18, all passed).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { login } from '../menu/support/helpers'
import { FARM_1, FARM_2, farm, installFakeFarmBusiness, verification, type FakeOptions, type RoleCode } from './support/fakeFarmBusiness'
import { ACCOUNTS_URL, ALL_ROLES, FARM_1_NAME, NEW_URL, OPEN_ROLES, detail, listRegion, openAccounts, openTab, selectFarm, sidebarHasAccounts, spyMoney } from './support/helpers'

const opens = (role: string) => (OPEN_ROLES as readonly string[]).includes(role)
const JOINT_ID = 'farm-joint'
const PREP_ID = 'farm-prep'

/** Fake options for one role: the viewer holds `role` in FARM_1; the SYS_ADMIN is the platform administrator. Representative = somebody else unless `owner`. */
function as(role: RoleCode, extra: Partial<FakeOptions> = {}, owner = false): FakeOptions {
  const rep = { user_id: owner ? 'farmer01' : 'owner02', username: owner ? '김농부' : '이대표', phone_number: '010-****-5678' }
  return {
    role,
    platformAdmin: role === 'SYS_ADMIN',
    farms: [farm({ farm_business_id: FARM_1, business_name: FARM_1_NAME, representative: rep }), farm({ farm_business_id: FARM_2, business_name: '무안 영농조합 2농장', representative: rep })],
    ...extra,
  }
}

async function expectForbidden(page: Page, fakeCalls: string[]) {
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
  expect(fakeCalls.filter((c) => /farm-businesses|external-id|verifications|\/roles/.test(c))).toEqual([]) // not even the list is requested
}

/** Opens the screen as `role`; a role that may not open it must end on /forbidden. Returns true when the screen is open. */
async function enter(page: Page, role: RoleCode, options: FakeOptions): Promise<{ open: boolean; fake: Awaited<ReturnType<typeof installFakeFarmBusiness>> }> {
  const fake = await installFakeFarmBusiness(page, options)
  await openAccounts(page)
  if (!opens(role)) {
    await expectForbidden(page, fake.calls)
    expect(await seriousA11yViolations(page)).toEqual([])
    return { open: false, fake }
  }
  await expect(page.getByRole('heading', { level: 1, name: '영농경영계정 관리' })).toBeVisible()
  await selectFarm(page)
  return { open: true, fake }
}

async function a11y(page: Page) {
  expect(await seriousA11yViolations(page)).toEqual([])
}

function roleCase(tc: string, title: string, run: (page: Page, role: RoleCode, open: boolean, fake: Awaited<ReturnType<typeof installFakeFarmBusiness>>) => Promise<void>, options: (role: RoleCode) => FakeOptions = (r) => as(r)) {
  for (const role of ALL_ROLES) {
    test(`${tc}-E2E: 화면 권한 — ${title}: ${role}`, async ({ page }) => {
      test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
      const money = spyMoney(page)
      const { open, fake } = await enter(page, role, options(role))
      if (open) await run(page, role, open, fake)
      expect(money).toEqual([])
      await a11y(page)
    })
  }
}

test.describe('ROLE: SCR-ACCOUNT-01 영농경영계정 관리', () => {
  roleCase('TC-FR-AUTH-01-08', '역할 부여·회수(구성원·역할 탭)는 AUTH_ROLE_GRANT 보유자만', async (page, role) => {
    const tab = detail(page).getByRole('tab', { name: '구성원·역할' })
    if (role === 'FARM_OWNER' || role === 'SYS_ADMIN') {
      await tab.click()
      // SYS_ADMIN is the only role that may grant SYS_ADMIN (API), the owner is offered the other six
      await expect(detail(page).getByLabel('부여할 역할').locator('option:not([value=""])')).toHaveCount(role === 'SYS_ADMIN' ? 7 : 6)
      await expect(detail(page).getByRole('button', { name: '역할 부여' })).toBeEnabled()
    } else {
      await expect(tab).toHaveCount(0)
      await expect(detail(page).getByRole('button', { name: '역할 부여' })).toHaveCount(0)
    }
  })

  for (const role of ALL_ROLES) {
    test(`TC-FR-AUTH-02-03-E2E: 화면 권한 — 사이드바 항목·URL 직접 진입: ${role}`, async ({ page }) => {
      test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
      const fake = await installFakeFarmBusiness(page, as(role))
      await login(page, '/forbidden') // a shell page every role may open: look at the Sidebar first
      const linked = await sidebarHasAccounts(page)
      expect(linked).toBe(role === 'FARM_OWNER' || role === 'ACCOUNT_MANAGER') // ACCOUNT_MANAGE decides; SYS_ADMIN has no Sidebar entry
      await login(page, ACCOUNTS_URL) // tokens live in memory: a reload logs out, so enter by URL through a new login
      if (!opens(role)) await expectForbidden(page, fake.calls)
      else await expect(page.getByRole('heading', { level: 1, name: '영농경영계정 관리' })).toBeVisible()
      await a11y(page)
    })
  }

  roleCase('TC-FR-AUTH-06-06', '계정 정보 저장은 ACCOUNT_MANAGE 보유자만(시스템관리자는 읽기 전용)', async (page, role) => {
    const p = detail(page)
    if (role === 'SYS_ADMIN') {
      await expect(p.getByText('읽기 전용')).toBeVisible()
      await expect(p.getByRole('button', { name: '계정 정보 저장' })).toHaveCount(0)
      await expect(p.getByLabel('변경 사유')).toHaveCount(0)
    } else {
      await expect(p.getByRole('button', { name: '계정 정보 저장' })).toBeEnabled()
      await expect(p.getByLabel('영농경영체명')).toBeEditable()
    }
  })

  roleCase('TC-FR-AUTH-07-09', '신규 등록은 ACCOUNT_CREATE, 대표자 이양은 현재 대표자만(그 외는 사유와 함께 비활성)', async (page, role) => {
    await expect(page.getByRole('button', { name: '신규 영농경영계정 등록' })).toBeEnabled() // FO, AM and SYS_ADMIN hold ACCOUNT_CREATE
    const transfer = detail(page).getByRole('button', { name: '대표자 이양' })
    if (role === 'SYS_ADMIN') await expect(transfer).toHaveCount(0)
    else if (role === 'FARM_OWNER') await expect(transfer).toBeEnabled() // the viewer is the representative (as(.., owner))
    else {
      await expect(transfer).toBeDisabled()
      await expect(detail(page).getByText('현재 대표자만')).toBeVisible()
    }
  }, (r) => as(r, {}, r === 'FARM_OWNER'))

  roleCase('TC-FR-AUTH-08-11', '검증 제출은 ACCOUNT_VERIFY 보유자만(시스템관리자는 현재 상태만 본다)', async (page, role) => {
    await openTab(page, '자격 검증')
    const p = detail(page)
    await expect(p.getByText('현재 검증 상태')).toBeVisible()
    if (role === 'SYS_ADMIN') {
      await expect(p.getByRole('button', { name: '검증 제출' })).toHaveCount(0)
      await expect(p.getByText('현재 상태만 볼 수 있습니다')).toBeVisible()
    } else {
      await expect(p.getByRole('button', { name: '검증 제출' })).toBeEnabled()
    }
  })

  roleCase('TC-FR-AUTH-09-07', '내 소속 역할은 본인 소속 계정만(시스템관리자는 전체 계정을 읽기 전용으로)', async (page, role) => {
    const rows = listRegion(page).getByRole('row').filter({ hasText: '농장' })
    await expect(rows).toHaveCount(role === 'SYS_ADMIN' ? 2 : 1) // FARM_2 is not the viewer's account unless SYS_ADMIN
    const mine = detail(page).getByRole('list', { name: '내 소속 역할' }).getByRole('listitem')
    await expect(mine).toHaveCount(1)
    await expect(mine.first()).toContainText(role === 'FARM_OWNER' ? '농장주' : role === 'SYS_ADMIN' ? '시스템관리자' : '회계담당자')
  })

  roleCase('TC-FR-AUTH-10-11', '비법인 자기신고 유형은 공동영농조직·ACCOUNT_VERIFY 보유자에게만', async (page, role) => {
    await openTab(page, '자격 검증')
    const type = detail(page).getByLabel('검증 유형')
    if (role === 'SYS_ADMIN') await expect(type).toHaveCount(0)
    else await expect(type.locator('option', { hasText: '자기신고' })).toHaveCount(0) // FARM_1 is not a joint farming organisation
  })
  for (const role of ['FARM_OWNER', 'ACCOUNT_MANAGER'] as RoleCode[]) {
    test(`TC-FR-AUTH-10-11-E2E: 화면 권한 — 공동영농조직 계정의 자기신고 유형: ${role}`, async ({ page }) => {
      test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
      await installFakeFarmBusiness(page, { role, farms: [farm({ farm_business_id: JOINT_ID, business_name: '무안 공동영농조직', business_type: 'JOINT_FARMING_ORG' })], memberships: [{ farm_business_id: JOINT_ID, role_code: role }] })
      await openAccounts(page)
      await selectFarm(page, '무안 공동영농조직')
      await openTab(page, '자격 검증')
      await expect(detail(page).getByLabel('검증 유형').locator('option')).toHaveText(['법인등록번호(법인격 보유)', '대표자 자기신고(비법인)'])
      await detail(page).getByLabel('검증 유형').selectOption('SELF_DECLARATION')
      await expect(detail(page).getByText('시스템 관리자가 수동으로 승인')).toBeVisible()
      await a11y(page)
    })
  }

  roleCase('TC-FR-AUTH-14-04', '식별정보(마스킹) 조회는 ACCOUNT_VERIFY 보유자만(목록 API, 원문 없음)', async (page, role, _o, fake) => {
    await openTab(page, '자격 검증')
    const listCall = `GET /farm-businesses/${FARM_1}/verifications`
    if (role === 'SYS_ADMIN') {
      await expect(detail(page).getByRole('table')).toHaveCount(0)
      await expect(detail(page).getByText('검증 내역은 검증 권한(농장주·회계담당자)이 있는 역할만 볼 수 있습니다')).toBeVisible()
      expect(fake.calls).not.toContain(listCall) // no ACCOUNT_VERIFY: the list is not even requested
    } else {
      await expect(detail(page).getByText('이 계정의 검증 내역이 없습니다')).toBeVisible()
      expect(fake.calls).toContain(listCall)
    }
    expect(fake.calls.filter((c) => c.includes('/external-id'))).toEqual([]) // WO-112 workaround is gone
  })

  roleCase('TC-FR-AUTH-15-05', '정식 계정 전환은 ACCOUNT_CONVERT 보유자만, 정식 계정은 사유와 함께 비활성', async (page, role) => {
    const convert = detail(page).getByRole('button', { name: '정식 계정 전환' })
    if (role === 'SYS_ADMIN') await expect(convert).toHaveCount(0)
    else {
      await expect(convert).toBeDisabled() // FARM_1 is a formal account
      await expect(detail(page).getByText('준비 계정만 전환할 수 있습니다')).toBeVisible()
    }
  })
  for (const role of ['FARM_OWNER', 'ACCOUNT_MANAGER'] as RoleCode[]) {
    test(`TC-FR-AUTH-15-05-E2E: 화면 권한 — 준비 계정 전환 가능: ${role}`, async ({ page }) => {
      test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
      await installFakeFarmBusiness(page, { role, farms: [farm({ farm_business_id: PREP_ID, business_name: '귀농 준비 농장', business_type: 'FARM_STARTUP_PREP' })], memberships: [{ farm_business_id: PREP_ID, role_code: role }] })
      await openAccounts(page)
      await selectFarm(page, '귀농 준비 농장')
      await detail(page).getByLabel('전환할 경영체 유형').selectOption('CORPORATE_FARM')
      await expect(detail(page).getByRole('button', { name: '정식 계정 전환' })).toBeEnabled()
      await a11y(page)
    })
  }

  roleCase('TC-FR-AUTH-17-11', '검증 승인·반려는 요청자 본인 불가, 자기신고는 시스템관리자만(사유와 함께 비활성)', async (page, role, _o, fake) => {
    await openTab(page, '자격 검증')
    const p = detail(page)
    const queue = page.getByRole('region', { name: '승인 대기(시스템 관리자)' })
    if (role === 'SYS_ADMIN') {
      await expect(p.getByRole('table')).toHaveCount(0) // no ACCOUNT_VERIFY: decisions of this account are not offered in the tab
      // WO-111c (QA-WO-119 §1, TC-FR-AUTH-17-11): the SYS_ADMIN decides non-corporate self declarations in the approval queue
      // (GET /verifications?status=PENDING): the pending self declaration is listed with the account name, both decisions are available
      // (the requester is somebody else), and a rejection without a reason is refused by the form (nothing is sent).
      await expect(queue).toBeVisible()
      expect(fake.urls).toContain('GET /verifications?status=PENDING')
      const pending = queue.getByRole('row').filter({ hasText: FARM_1_NAME })
      await expect(pending).toContainText('대표자 자기신고')
      await expect(pending.getByRole('button', { name: '승인' })).toBeEnabled()
      await expect(pending.getByRole('button', { name: '반려' })).toBeEnabled()
      await pending.getByRole('button', { name: '반려' }).click()
      await queue.getByRole('button', { name: '반려 확정' }).click()
      await expect(queue.getByText('사유를 입력해 주세요.')).toBeVisible()
      expect(fake.writes).toEqual([])
      return
    }
    // The queue is for the SYS_ADMIN only: no region, not even the request, for every other role (FIELD_WORKER included).
    await expect(queue).toHaveCount(0)
    expect(fake.calls).not.toContain('GET /verifications')
    const normal = p.getByRole('row').filter({ hasText: '***-**-*7890' })
    await expect(normal.getByRole('button', { name: '승인' })).toBeEnabled()
    await expect(normal.getByRole('button', { name: '반려' })).toBeEnabled()
    const self = p.getByRole('row').filter({ hasText: '대표자 자기신고' })
    await expect(self.getByRole('button', { name: '승인' })).toBeDisabled()
    await expect(self.getByText('시스템 관리자만')).toBeVisible()
    expect(fake.writes).toEqual([])
  }, (r) =>
    as(r, {
      farms: [farm({ farm_business_id: FARM_1, business_name: FARM_1_NAME, business_type: 'JOINT_FARMING_ORG' })],
      verifications: [
        verification({ verification_id: 'v-n', farm_business_id: FARM_1 }),
        verification({ verification_id: 'v-s', farm_business_id: FARM_1, verification_type: 'SELF_DECLARATION', external_id_value_masked: null }),
      ],
    }),
  )

  for (const role of ALL_ROLES) {
    test(`TC-FR-AUTH-23-05-E2E: 화면 권한 — 신규 영농경영계정 등록 진입: ${role}`, async ({ page }) => {
      const fake = await installFakeFarmBusiness(page, as(role))
      await login(page, NEW_URL)
      if (role === 'CONSULTANT') {
        await expect(page).toHaveURL(/\/forbidden/) // READ_ONLY: the server refuses creation too (PD-26)
        expect(fake.writes).toEqual([])
      } else {
        await expect(page).toHaveURL(new RegExp(`${NEW_URL}$`))
        await expect(page.getByRole('button', { name: '등록' })).toBeDisabled()
      }
      await a11y(page)
    })
  }
  test('TC-FR-AUTH-23-05-E2E: 화면 권한 — 소속 없는 사용자는 최초 계정을 만들 수 있다', async ({ page }) => {
    await installFakeFarmBusiness(page, { memberships: [], farms: [] })
    await login(page, NEW_URL)
    await expect(page.getByRole('heading', { level: 1, name: '신규 영농경영계정 등록' })).toBeVisible()
    await a11y(page)
  })
})
