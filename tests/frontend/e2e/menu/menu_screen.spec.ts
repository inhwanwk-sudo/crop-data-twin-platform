// @trace FR-MENU-01
// SCR-MENU-01 (메뉴 관리) screen flow, roles and Sidebar acceptance. MOCK MODE: the nav-menu and /auth/me
// endpoints are faked at the network boundary (support/fakeBackend.ts); login uses the in-repo mock auth adapter.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { installFakeBackend, type RoleCode } from './support/fakeBackend'
import { MENU_URL, SHELL_LANDING, expandAllGroups, login, openSidebar, sidebar, sidebarLeaves } from './support/helpers'
import { ROUTE_PERMISSION_BY_NAV_PREFIX, SEEDED_SUBMENUS, W1_SNAPSHOT, expectedGroupCount, expectedLeafCount, hiddenPrefixes } from './support/sidebarRule'

async function enterMenuScreen(page: import('@playwright/test').Page) {
  await openSidebar(page)
  await sidebar(page).getByRole('button', { name: '설정' }).click()
  await sidebar(page).getByRole('link', { name: '메뉴 관리' }).click()
  await expect(page).toHaveURL(/\/settings\/menu$/)
  await expect(page.getByRole('heading', { level: 1, name: '메뉴 관리' })).toBeVisible()
}

test.describe('FR-MENU-01 SCR-MENU-01', () => {
  test('TC-FR-MENU-01-11-E2E: 화면 흐름 — SCR-MENU-01 (등록 → 수정 → 사용중지(사유 필수), 표준 오류 메시지)', async ({ page }) => {
    const fake = await installFakeBackend(page, { role: 'FARM_OWNER' })
    await login(page, SHELL_LANDING)
    await enterMenuScreen(page)

    // List: group tab shows the 7 seeded groups with the screen-spec fields.
    const groupTab = page.getByRole('tab', { name: '그룹 관리' })
    await expect(groupTab).toHaveAttribute('aria-selected', 'true')
    const rows = page.getByRole('row').filter({ has: page.getByRole('button', { name: /수정/ }) })
    await expect(rows).toHaveCount(7)
    await expect(page.getByRole('columnheader', { name: '그룹명' })).toBeAttached()
    await expect(page.getByRole('columnheader', { name: '정렬순서' })).toBeAttached()
    await expect(page.getByRole('columnheader', { name: '사용여부' })).toBeAttached()

    // Sub-menu tab: register a new sub-menu (조회→등록 흐름).
    await page.getByRole('tab', { name: '하위메뉴 관리' }).click()
    await expect(page.getByRole('columnheader', { name: '연결 Screen 접두사' })).toBeAttached()
    await expect(page.getByRole('columnheader', { name: 'Permission 코드' })).toBeAttached()
    await page.getByRole('button', { name: '하위메뉴 등록' }).click()
    const save = page.getByRole('button', { name: '저장', exact: true })

    // Client validation: required name + integer sort order; nothing is sent.
    await save.click()
    await expect(page.getByLabel('하위메뉴명')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByLabel('소속 그룹')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toHaveLength(0)

    await page.getByLabel('소속 그룹').selectOption({ label: '설정' })
    await page.getByLabel('하위메뉴명').fill('테스트 메뉴')
    await page.getByLabel('연결 Screen 접두사').fill('SCR-TEST')
    await page.getByLabel('정렬순서').fill('9')
    await save.click()
    await expect(page.getByRole('status')).toContainText('등록했습니다')
    await expect(page.getByRole('row', { name: /테스트 메뉴/ })).toBeVisible()

    // Duplicate name -> server field error is shown under the field (standard error model).
    await page.getByRole('button', { name: '하위메뉴 등록' }).click()
    await page.getByLabel('소속 그룹').selectOption({ label: '설정' })
    await page.getByLabel('하위메뉴명').fill('테스트 메뉴')
    await page.getByLabel('정렬순서').fill('10')
    await save.click()
    const nameField = page.getByLabel('하위메뉴명')
    await expect(nameField).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText('같은 위치에 같은 이름의 활성 메뉴가 이미 있습니다').first()).toBeVisible()
    await page.getByRole('button', { name: '취소', exact: true }).click()

    // Edit: only changed fields are sent; parent group is not editable.
    const row = page.getByRole('row', { name: /테스트 메뉴/ })
    await row.getByRole('button', { name: /수정/ }).click()
    await expect(page.getByLabel('소속 그룹')).toBeDisabled()
    await page.getByLabel('정렬순서').fill('12')
    await save.click()
    await expect(page.getByRole('status')).toContainText('수정했습니다')
    await expect(page.getByRole('row', { name: /테스트 메뉴/ })).toContainText('12')
    expect(fake.items.find((i) => i.menu_key === '테스트 메뉴')?.sort_order).toBe(12)

    // Deactivate: reason is mandatory (no physical delete; ADR-0019/0057).
    await page.getByRole('row', { name: /테스트 메뉴/ }).getByRole('button', { name: /더보기/ }).click()
    await page.getByRole('menuitem', { name: '사용중지' }).click()
    const dialog = page.getByRole('dialog', { name: /사용중지/ })
    await expect(dialog).toBeVisible()
    await dialog.getByRole('button', { name: '사용중지' }).click()
    await expect(dialog.getByLabel('사유')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls.filter((c) => c.endsWith('/deactivate'))).toHaveLength(0)
    await dialog.getByLabel('사유').fill('테스트 종료')
    await dialog.getByRole('button', { name: '사용중지' }).click()
    await expect(page.getByRole('status')).toContainText('사용중지했습니다')
    await expect(page.getByRole('row', { name: /테스트 메뉴/ })).toHaveCount(0)
    const gone = fake.items.find((i) => i.menu_key === '테스트 메뉴')
    expect(gone?.is_active).toBe(false)
    expect(gone?.deactivate_reason).toBe('테스트 종료')
    expect(fake.calls.some((c) => c.startsWith('DELETE'))).toBe(false)

    // Failure path: a 409 shows the standard message and reloads the list.
    await page.getByRole('tab', { name: '그룹 관리' }).click()
    fake.failNext = { status: 409, body: { error_code: 'INVALID_STATE_TRANSITION', message: '이미 사용중지된 메뉴입니다', field_errors: [], correlation_id: 'c-1' } }
    await page.getByRole('row', { name: /설정/ }).getByRole('button', { name: /수정/ }).click()
    await page.getByLabel('정렬순서').fill('77')
    await save.click()
    await expect(page.getByRole('alert')).toContainText('이미 사용중지된 메뉴입니다')

    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MENU-01-11-E2E: 그룹 등록·사용중지 경고(하위메뉴가 함께 보이지 않음) 흐름', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await installFakeBackend(page, { role: 'SYS_ADMIN' })
    await login(page, SHELL_LANDING)
    await enterMenuScreen(page)
    await page.getByRole('button', { name: '그룹 등록' }).click()
    await page.getByLabel('그룹명').fill('신규 그룹')
    await page.getByLabel('아이콘').fill('⭐')
    await page.getByLabel('정렬순서').fill('8')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status')).toContainText('등록했습니다')
    expect(fake.items.some((i) => i.menu_key === '신규 그룹' && i.parent_id === null)).toBe(true)

    await page.getByRole('row', { name: /영농관리/ }).getByRole('button', { name: /더보기/ }).click()
    await page.getByRole('menuitem', { name: '사용중지' }).click()
    const dialog = page.getByRole('dialog', { name: /사용중지/ })
    await expect(dialog).toContainText('하위메뉴 7개')
    await dialog.getByLabel('사유').fill('구조 개편')
    await dialog.getByRole('button', { name: '사용중지' }).click()
    await expect(page.getByRole('status')).toContainText('사용중지했습니다')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  const DENIED: RoleCode[] = ['FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT']

  for (const role of DENIED) {
    test(`TC-FR-MENU-01-12-E2E: 화면 권한 — ${role}는 메뉴 관리가 보이지 않고 URL 직접 진입도 차단된다`, async ({ page }) => {
      test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
      const fake = await installFakeBackend(page, { role })
      const priced: string[] = []
      page.on('request', (r) => {
        if (/\/api\/v1\/(sales|settlements|profit|payments)/.test(r.url())) priced.push(r.url())
      })
      await login(page, SHELL_LANDING)
      await expandAllGroups(page)
      await expect(sidebar(page).getByText('메뉴 관리')).toHaveCount(0)
      await expect(sidebar(page).getByRole('button', { name: '설정' })).toHaveCount(0)

      // Direct URL: log in again through the redirect (tokens live in memory only), then the guard blocks.
      await page.goto(MENU_URL)
      await expect(page).toHaveURL(/\/login/)
      await page.getByLabel('사용자 ID').fill('farmer01')
      await page.getByLabel('비밀번호', { exact: true }).fill('password1')
      await page.getByRole('button', { name: '로그인' }).click()
      await expect(page).toHaveURL(/\/forbidden/)
      await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
      await expect(page.getByRole('button', { name: /등록|수정|사용중지/ })).toHaveCount(0)
      expect(fake.calls.filter((c) => c !== 'GET /nav-menu-items' && c !== 'GET /auth/me')).toEqual([])

      // Sensitive data (판매단가·입금액·손익 values) is never fetched or rendered by the shell.
      expect(priced).toEqual([])
      const text = await page.locator('body').innerText()
      expect(text).not.toMatch(/판매\s*단가|입금액|순이익|수익률/)
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }

  for (const role of ['FARM_OWNER', 'SYS_ADMIN'] as RoleCode[]) {
    test(`TC-FR-MENU-01-12-E2E: 화면 권한 — ${role}는 메뉴 관리 진입과 등록·수정·사용중지 버튼이 보인다`, async ({ page }) => {
      await installFakeBackend(page, { role })
      await login(page, MENU_URL)
      await expect(page).toHaveURL(/\/settings\/menu$/)
      await expect(page.getByRole('button', { name: '그룹 등록' })).toBeEnabled()
      const row = page.getByRole('row', { name: /설정/ })
      await expect(row.getByRole('button', { name: /수정/ })).toBeEnabled()
      await row.getByRole('button', { name: /더보기/ }).click()
      await expect(page.getByRole('menuitem', { name: '사용중지' })).toBeVisible()
    })
  }

  // TC-FR-MENU-01-15 (corrected 2026-11-20, QA-D-034): sub-menu count = seeded 26 - sub-menus whose screen route needs a permission the
  // role lacks (rule in support/sidebarRule.ts); groups: a group whose every sub-menu is hidden disappears (TC-12). The W1 numbers
  // (FARM_OWNER 25, SYS_ADMIN 24, FARM_MANAGER 22, FIELD_WORKER 22) are checked as a snapshot of the rule.
  test('TC-FR-MENU-01-15-E2E: Sidebar가 메뉴 트리로 구성되고 권한 없는 항목은 보이지 않음 (FARM_OWNER, 사용중지 후 정확히 1 감소)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await installFakeBackend(page, { role: 'FARM_OWNER' })
    const served: number[] = []
    page.on('response', async (r) => {
      if (r.request().method() === 'GET' && /\/api\/v1\/nav-menu-items$/.test(r.url())) {
        const body = (await r.json()) as { items: Array<{ children: unknown[] }> }
        served.push(body.items.reduce((n, g) => n + g.children.length, 0))
      }
    })
    await login(page, SHELL_LANDING)
    await expandAllGroups(page)

    // Tree from the API: 7 seeded groups, 26 sub-menus in sort_order; the Sidebar shows 26 minus the screens FARM_OWNER may not open.
    const groups = sidebar(page).locator('button[aria-expanded]')
    await expect(groups).toHaveCount(expectedGroupCount('FARM_OWNER'))
    await expect(groups).toHaveText([/홈/, /영농관리/, /생산관리/, /판매·정산/, /경영관리/, /기준정보관리/, /설정/])
    const before = expectedLeafCount('FARM_OWNER')
    expect(before).toBe(W1_SNAPSHOT.FARM_OWNER)
    await expect(sidebarLeaves(page)).toHaveCount(before)
    await expect(sidebar(page).getByText('OTP 발송 사업자')).toHaveCount(0) // SCR-MASTER-05 needs OTP_PROVIDER_MANAGE (SYS_ADMIN only)
    expect(fake.calls.filter((c) => c === 'GET /nav-menu-items').length).toBeGreaterThanOrEqual(1)
    expect(served[0]).toBe(SEEDED_SUBMENUS) // the API answer itself is not permission-filtered

    // Deactivate one VISIBLE sub-menu in SCR-MENU-01 -> the visible count drops by exactly 1.
    await sidebar(page).getByRole('link', { name: '메뉴 관리' }).click()
    await page.getByRole('tab', { name: '하위메뉴 관리' }).click()
    await page.getByRole('row', { name: /시장위험/ }).getByRole('button', { name: /더보기/ }).click()
    await page.getByRole('menuitem', { name: '사용중지' }).click()
    const dialog = page.getByRole('dialog', { name: /사용중지/ })
    await dialog.getByLabel('사유').fill('사용 안 함')
    await dialog.getByRole('button', { name: '사용중지' }).click()
    await expect(page.getByRole('status')).toContainText('사용중지했습니다')
    await expandAllGroups(page)
    await expect(sidebar(page).getByText('시장위험')).toHaveCount(0)
    await expect(sidebarLeaves(page)).toHaveCount(before - 1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  for (const role of ['SYS_ADMIN', 'FARM_MANAGER', 'FIELD_WORKER'] as RoleCode[]) {
    test(`TC-FR-MENU-01-15-E2E: ${role}의 Sidebar는 시드 26에서 권한 없는 화면 항목을 뺀 수만큼 보인다`, async ({ page }) => {
      await installFakeBackend(page, { role })
      await login(page, SHELL_LANDING)
      await expandAllGroups(page)
      const expected = expectedLeafCount(role)
      expect(expected).toBe(W1_SNAPSHOT[role])
      await expect(sidebar(page).locator('button[aria-expanded]')).toHaveCount(expectedGroupCount(role))
      await expect(sidebarLeaves(page)).toHaveCount(expected)
      // Each screen route that needs a permission shows up exactly when the role holds it (per-role visibility is not weakened to a count).
      // WO-428: visible = route permission held AND not excluded for a field-worker-only user (SCR-PEST, SCR-GROW). Original: held.has(code) alone.
      const hidden = new Set(hiddenPrefixes(role))
      const names: Record<string, string> = { 'SCR-FIELD': '필지 관리', 'SCR-CYCLE': '작형 관리', 'SCR-PLAN': '영농계획', 'SCR-WORK': '작업 관리', 'SCR-EQUIP': '장비 관리', 'SCR-LABOR': '인력 관리', 'SCR-MATERIAL': '자재 관리', 'SCR-COST': '비용 관리', 'SCR-MASTER': '기준정보 코드 관리', 'SCR-ACCOUNT': '계정/권한 관리', 'SCR-AUTHROLE': '사용자·권한', 'SCR-MASTER-05': 'OTP 발송 사업자', 'SCR-MENU': '메뉴 관리', 'SCR-HARV': '수확 관리', 'SCR-GROW': '생육 관리', 'SCR-PEST': '병해충 관리', 'SCR-DISASTER': '재해 관리', 'SCR-QUAL': '품질 관리', 'SCR-RISK': '시장위험', 'SCR-STORE': '저장 관리', 'SCR-SALE': '판매 관리', 'SCR-SETTLE': '정산 관리', 'SCR-PROFIT': '손익 분석', 'SCR-CLOSE': '마감 관리' }
      for (const [prefix, code] of Object.entries(ROUTE_PERMISSION_BY_NAV_PREFIX)) {
        await expect(sidebar(page).getByText(names[prefix], { exact: true }), `${prefix} / ${code}`).toHaveCount(hidden.has(prefix) ? 0 : 1)
      }
      if (role !== 'SYS_ADMIN') await expect(sidebar(page).getByText('OTP 발송 사업자')).toHaveCount(0)
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }

  test('TC-FR-MENU-01-15-E2E (WO-428): FIELD_WORKER 에게만 병해충·생육 PC 메뉴가 숨겨지고(현장 화면은 모바일), 같은 조회 권한을 가진 다른 역할은 그대로 본다', async ({ page }) => {
    test.slow()
    const cases: Array<[RoleCode, number]> = [['FIELD_WORKER', 0], ['CONSULTANT', 1], ['FARM_MANAGER', 1], ['FARM_OWNER', 1]]
    for (const [role, shown] of cases) {
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      await installFakeBackend(page, { role })
      await login(page, SHELL_LANDING)
      await expandAllGroups(page)
      await expect(sidebar(page).getByText('병해충 관리', { exact: true }), role).toHaveCount(shown)
      await expect(sidebar(page).getByText('생육 관리', { exact: true }), role).toHaveCount(shown)
      if (role === 'FIELD_WORKER') {
        // the other field-worker screens stay: the rule excludes exactly two sub-menus
        for (const n of ['재해 관리', '저장 관리', '수확 관리']) await expect(sidebar(page).getByText(n, { exact: true })).toHaveCount(1)
        await expect(sidebarLeaves(page)).toHaveCount(W1_SNAPSHOT.FIELD_WORKER)
      }
    }
  })

  test('TC-FR-MENU-01-15-E2E: permission_code가 있는 항목은 권한 없는 역할에게 보이지 않고, 메뉴는 하드코딩이 아니라 API 응답에서 온다', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const { seedItems } = await import('./support/fakeBackend')
    const items = seedItems()
    const group = items.find((i) => i.menu_key === '영농관리')!
    items.push({
      ...group,
      nav_menu_id: '00000000-0000-4000-8000-0000000000aa',
      parent_id: group.nav_menu_id,
      menu_key: '관리자 전용 항목',
      icon: null,
      screen_prefix: 'SCR-ONLYADMIN',
      sort_order: 99,
      permission_code: 'AUTH_ROLE_GRANT',
    })
    items.find((i) => i.menu_key === '필지 관리')!.menu_key = '밭 관리(서버에서 바뀐 이름)'

    for (const role of ['FARM_OWNER', 'FARM_MANAGER'] as RoleCode[]) {
      const p = await page.context().newPage()
      await installFakeBackend(p, { role, items: structuredClone(items) })
      await login(p, SHELL_LANDING)
      await expandAllGroups(p)
      await expect(sidebar(p).getByText('밭 관리(서버에서 바뀐 이름)')).toBeVisible()
      await expect(sidebar(p).getByText('필지 관리', { exact: true })).toHaveCount(0)
      await expect(sidebar(p).getByText('관리자 전용 항목')).toHaveCount(role === 'FARM_OWNER' ? 1 : 0)
      // The 설정 group holds only 메뉴 관리, which needs NAV_MENU_MANAGE: no empty group is shown to other roles.
      await expect(sidebar(p).getByRole('button', { name: '설정' })).toHaveCount(role === 'FARM_OWNER' ? 1 : 0)
      await p.close()
    }
  })
})
