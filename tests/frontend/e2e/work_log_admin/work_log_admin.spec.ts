// @trace FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-10 FR-LABOR-05 FR-EQUIP-07 FR-AUTH-04
// SCR-WORK-01 작업일지 조회/수정(관리자) and SCR-WORK-02 작업일지 정정이력 (PC, WO-224). MOCK MODE: the work-log API, usage APIs,
// /auth/me and /nav-menu-items are faked at the network boundary (support/fakeWorkLog.ts); login uses the in-repo mock auth adapter.
// Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted by WO-216). The OFFLINE cases are
// mobile cases in the catalog; the PC screen has no offline mode (spec: "오프라인: PC 미지원"), so what is proven here is the part that
// belongs to these screens: a lost connection keeps what was typed, says so, and the retry saves exactly once.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, openSidebar, sidebar } from '../menu/support/helpers'
import { C1, C2, L1, L2, L3, L4, ME, OTHER, PNG, err, installFakeWorkLog, photo, type FakeWorkLog, type FPhoto, type RoleCode } from './support/fakeWorkLog'

const URL_LIST = '/work-logs'
const histUrl = (id: string) => `/work-logs/${id}/history`
const panel = (page: Page) => page.getByRole('region', { name: '작업일지 상세' })
const list = (page: Page) => page.getByRole('region', { name: '작업일지 목록' })
const dialog = (page: Page) => page.getByRole('dialog', { name: '작업일지 사진 검토' })
const editForm = (page: Page) => page.getByRole('form', { name: '작업일지 정정' })
const cancelForm = (page: Page) => page.getByRole('form', { name: '작업일지 기록 취소' })
const FLASH_NET = '입력한 내용은 그대로 남아 있'

async function enter(page: Page, role: RoleCode, opts: { permissions?: string[]; url?: string; photos?: FPhoto[] } = {}) {
  const fake = await installFakeWorkLog(page, { role, permissions: opts.permissions, photos: opts.photos })
  await login(page, opts.url ?? URL_LIST)
  return fake
}
async function openLog(page: Page, name: string | RegExp = '파종') {
  await list(page).getByRole('button', { name, exact: typeof name === 'string' }).click()
  await expect(panel(page)).toBeVisible()
}
const writes = (fake: FakeWorkLog, method: string, re: RegExp) => fake.writes.filter((w) => w.key.startsWith(method + ' ') && re.test(w.key))
const writeCalls = (fake: FakeWorkLog) => fake.calls.filter((c) => /^(PATCH|POST|PUT|DELETE) /.test(c))

test.describe('SCR-WORK-01 작업일지 조회/수정(관리자), SCR-WORK-02 정정이력', () => {
  test('TC-FR-WORK-06-13-E2E: 화면 흐름 — SCR-WORK-01 (Sidebar → 목록·필터 → 행 열기 → 상세 9필드·계획 대비 → 이력 보기)', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER', { url: '/forbidden' })
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '작업 관리' }).click()
    await expect(page).toHaveURL(/\/work-logs$/)
    await expect(page.getByRole('heading', { level: 1, name: '작업일지' })).toBeVisible()
    // no create button: input happens on SCR-WORK-M-01 only (CG-19); cancelled logs are not in the list
    await expect(page.getByRole('button', { name: /등록|생성|추가/ })).toHaveCount(0)
    await expect(list(page).getByRole('row')).toHaveCount(5) // header + 4 live logs
    expect(fake.urls.some((u) => u.startsWith('/api/v1/work-logs?') && u.includes('farm_business_id=farm-1'))).toBe(true)
    // context header: account name until a cycle is chosen, then the cycle
    await expect(page.getByText('영농경영계정: 무안 영농조합 1농장')).toBeVisible()

    await page.getByLabel('작형', { exact: true }).selectOption(C2)
    await page.getByRole('button', { name: '조회' }).click()
    await expect(list(page).getByRole('row')).toHaveCount(2)
    await expect(page.getByText(`작형: ${C2}`).first()).toBeVisible()
    expect(fake.urls.some((u) => u.includes(`crop_cycle_id=${C2}`))).toBe(true)
    await page.getByRole('button', { name: '초기화' }).click()
    await expect(list(page).getByRole('row')).toHaveCount(5)

    await openLog(page, '파종')
    const p = panel(page)
    await expect(p.getByRole('heading', { level: 2, name: '파종 · 2027-05-09' })).toBeVisible()
    for (const [t, v] of [['작형', C1], ['작업코드', 'W-SEED'], ['작업일', '2027-05-09'], ['계획 작업량', '20 kg'], ['실적 작업량', '10 kg'], ['작성자', '김농부'], ['동기화 상태', '동기화 완료'], ['작업내용', '못자리 파종'], ['분류', '정상']]) {
      await expect(p.getByRole('term').filter({ hasText: new RegExp(`^${t}$`) })).toBeVisible()
      await expect(p).toContainText(v)
    }
    await expect(p.getByText('50% (실적 10 / 계획 20 kg)')).toBeVisible() // 계획 대비 실적
    await expect(p.getByRole('button', { name: '정정', exact: true })).toBeEnabled()
    await expect(p.getByRole('button', { name: '기록 취소' })).toBeEnabled()
    await expect(p.getByRole('link', { name: '이력 보기' })).toHaveAttribute('href', `/work-logs/${L1}/history`)
    expect(await seriousA11yViolations(page)).toEqual([])

    // a log of a closed-period or other author is just as readable; empty filter result has its own wording
    await page.getByLabel('작업일', { exact: true }).fill('2020-01-01')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByText('조건에 맞는 작업일지가 없습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-05-03-E2E: 화면 흐름 — SCR-WORK-01 계획 대비 실적(계획 작업량·실적 작업량·달성률, 계획 외 작업 구분)', async ({ page }) => {
    await enter(page, 'FARM_MANAGER')
    await openLog(page, '파종')
    const p = panel(page)
    await expect(p.getByRole('term').filter({ hasText: /^계획 작업량$/ })).toBeVisible()
    await expect(p).toContainText('20 kg')
    await expect(p).toContainText('10 kg')
    await expect(p.getByText('50% (실적 10 / 계획 20 kg)')).toBeVisible()
    await expect(p).toContainText('계획 (완료)')
    await openLog(page, '방제')
    await expect(panel(page).getByText('계획 외 작업', { exact: true }).first()).toBeVisible()
    await expect(list(page).getByText('계획 외').first()).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-05-07-E2E: 계획 대비 실적 화면 (SCR-WORK-01: 계획량·실적량·달성률 표시; SCR-PLAN-01 몫은 WO-222)', async ({ page }) => {
    await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    await expect(panel(page)).toContainText('계획 작업량')
    await expect(panel(page)).toContainText('20 kg')
    await expect(panel(page)).toContainText('실적 작업량')
    await expect(panel(page).getByText(/^50%/)).toBeVisible()
  })

  // QA-D-063 (WO-229/WO-231): the former single case with one browser context per role is split into one case per role; assertions unchanged.
  // A reload ends the in-memory session, so every role logs in with the screen URL as the redirect target (= direct URL entry).
  for (const role of ['FARM_OWNER', 'FARM_MANAGER'] as const) {
    test(`TC-FR-WORK-06-14-E2E [${role}]: 화면 권한 — 관리자(FO·FM)만 메뉴·화면`, async ({ page }) => {
      await enter(page, role, { url: URL_LIST })
      await expect(page.getByRole('heading', { level: 1, name: '작업일지' }), role).toBeVisible()
      await expandAllGroups(page)
      await expect(sidebar(page).getByText('작업 관리', { exact: true }), role).toHaveCount(1)
    })
  }
  for (const role of ['FIELD_WORKER', 'ACCOUNT_MANAGER', 'SALES_MANAGER', 'CONSULTANT'] as const) {
    test(`TC-FR-WORK-06-14-E2E [${role}]: 화면 권한 — 그 밖의 역할은 메뉴 비노출·직접 URL 차단`, async ({ page }) => {
      const fake = await enter(page, role, { url: URL_LIST })
      await expect(page, role).toHaveURL(/\/forbidden/)
      await expandAllGroups(page)
      await expect(sidebar(page).getByText('작업 관리', { exact: true }), role).toHaveCount(0)
      expect(fake.calls.filter((c) => c.includes('/work-logs')), role).toEqual([])
    })
  }
  test('TC-FR-WORK-06-14-E2E [WORK_LOG_UPDATE 없는 FARM_MANAGER]: 화면 권한 — 권한 없는 버튼은 숨김', async ({ page }) => {
    // a manager without WORK_LOG_UPDATE: read only, edit/cancel/resolve are hidden (not disabled); FW-style money is not requested without COST_VIEW
    const perms = ['WORK_LOG_VIEW', 'WORK_PLAN_UPDATE', 'CROP_CYCLE_VIEW', 'LABOR_VIEW', 'MATERIAL_VIEW', 'EQUIPMENT_VIEW']
    await enter(page, 'FARM_MANAGER', { permissions: perms })
    await openLog(page, '방제')
    await expect(panel(page).getByRole('button', { name: '정정', exact: true })).toHaveCount(0)
    await expect(panel(page).getByRole('button', { name: '기록 취소' })).toHaveCount(0)
    await expect(panel(page).getByRole('button', { name: /값 유지/ })).toHaveCount(0)
    await expect(panel(page).getByRole('link', { name: '이력 보기' })).toBeVisible()
  })

  test('TC-FR-WORK-06-15-E2E: 모바일 — 네트워크 불안정 시 입력 보존·재시도 (정정 저장 중 단절 → 입력 유지·안내 → 복구 후 1건만 저장)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: '정정', exact: true }).click()
    await editForm(page).getByLabel('작업내용').fill('못자리 파종 (현장 확인 후 정정)')
    await editForm(page).getByLabel('정정 사유').fill('현장 확인 결과 반영')
    fake.offline = true
    await editForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText(FLASH_NET, { exact: false })).toBeVisible()
    await expect(editForm(page).getByLabel('작업내용')).toHaveValue('못자리 파종 (현장 확인 후 정정)')
    await expect(editForm(page).getByLabel('정정 사유')).toHaveValue('현장 확인 결과 반영')
    expect(fake.applied).toEqual([])
    fake.offline = false
    await editForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('작업일지를 정정했습니다.')).toBeVisible()
    expect(fake.applied.filter((k) => k.startsWith('PATCH /work-logs/'))).toHaveLength(1)
    expect(fake.logs.find((l) => l.work_log_id === L1)?.details).toBe('못자리 파종 (현장 확인 후 정정)')
    expect(fake.history.filter((h) => h.work_log_id === L1)).toHaveLength(1)
  })

  test('TC-FR-WORK-06-17-E2E: PC 작업일지 화면에서 수정 (행 선택 → 정정 → 변경 미리보기 → 사유 → 저장 → 이력 화면에 전후 값)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: '정정', exact: true }).click()
    const f = editForm(page)
    // nothing changed yet: the save is refused on the client with a clear message, no request
    await f.getByLabel('정정 사유').fill('사유만 입력')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('바꾼 값이 없습니다')).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    // reason required once something changed
    await f.getByLabel('정정 사유').fill('')
    await f.getByLabel('작업내용').fill('못자리 파종 (정정)')
    await f.getByLabel('분류').fill('재작업')
    const preview = page.getByRole('region', { name: '변경 미리보기' })
    await expect(preview).toContainText('작업내용')
    await expect(preview).toContainText('못자리 파종')
    await expect(preview).toContainText('못자리 파종 (정정)')
    await expect(preview).toContainText('정상')
    await expect(preview).toContainText('재작업')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
    await f.getByLabel('정정 사유').fill('현장 확인')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('작업일지를 정정했습니다.')).toBeVisible()
    const body = fake.bodies[`PATCH /work-logs/${L1}`]
    expect(body).toMatchObject({ details: '못자리 파종 (정정)', category: '재작업', reason: '현장 확인' })
    expect(body.expected_updated_at).toBe('2027-05-09T01:00:00+00:00')
    await expect(panel(page)).toContainText('못자리 파종 (정정)')
    await expect(panel(page)).toContainText('재작업')
    await expect(editForm(page)).toHaveCount(0)

    await panel(page).getByRole('link', { name: '이력 보기' }).click()
    await expect(page).toHaveURL(new RegExp(`/work-logs/${L1}/history$`))
    await expect(page.getByRole('heading', { level: 1, name: '작업일지 정정이력' })).toBeVisible()
    const items = page.getByRole('list', { name: '정정 이력' }).getByRole('listitem')
    await expect(items).toHaveCount(2)
    await items.filter({ hasText: '작업내용' }).getByRole('button').click()
    await expect(items.filter({ hasText: '작업내용' })).toContainText('못자리 파종 (정정)')
    await expect(items.filter({ hasText: '작업내용' })).toContainText('변경 전')
    await expect(items.filter({ hasText: '작업내용' })).toContainText('현장 확인')
    await expect(items.filter({ hasText: '작업내용' })).toContainText('김농부')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-07-10-E2E: 화면 흐름 — SCR-WORK-01 → SCR-WORK-02, 마감된 월은 정정 시 재오픈 안내(일반 오류 문구 아님)·이후 버튼 비활성+사유', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await openLog(page, '시비')
    await panel(page).getByRole('button', { name: '정정', exact: true }).click()
    await editForm(page).getByLabel('작업내용').fill('밑거름 (정정)')
    await editForm(page).getByLabel('정정 사유').fill('오기')
    await editForm(page).getByRole('button', { name: '정정 저장' }).click()
    const guide = page.getByRole('alert').filter({ hasText: '재오픈' })
    await expect(guide).toBeVisible()
    await expect(guide).toContainText('마감')
    await expect(guide).toContainText('재오픈을 요청')
    await expect(page.getByText('저장에 실패했습니다')).toHaveCount(0)
    expect(fake.applied).toEqual([])
    // the screen now knows the month is closed: actions stay visible but disabled with the reason
    await editForm(page).getByRole('button', { name: '돌아가기' }).click()
    const edit = panel(page).getByRole('button', { name: '정정', exact: true })
    await expect(edit).toBeDisabled()
    await expect(edit).toHaveAttribute('title', /재오픈/)
    await expect(panel(page).getByRole('button', { name: '기록 취소' })).toBeDisabled()
    await expect(panel(page).getByText(/마감된 기간.*재오픈/).first()).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])

    // SCR-WORK-02 and the way back keeps the log open
    await panel(page).getByRole('link', { name: '이력 보기' }).click()
    await expect(page.getByText('정정 이력이 없습니다')).toBeVisible()
    await expect(page.getByText(`작형: ${C1}`).first()).toBeVisible()
    await page.getByRole('link', { name: '작업일지로 돌아가기' }).click()
    await expect(page).toHaveURL(/\/work-logs/)
    await expect(panel(page).getByRole('heading', { level: 2, name: '시비 · 2027-04-20' })).toBeVisible()
  })

  test('TC-FR-WORK-07-11-E2E: 화면 권한 — 본인 정정은 모바일 경로, 이 화면은 FO·FM만 (FW·CO 직접 URL 차단, 정정 버튼은 WORK_LOG_UPDATE 보유자에게만)', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): several browser contexts (one per role) in one case; triple the budget (no assertion changed)
    const fake = await enter(page, 'FIELD_WORKER', { url: URL_LIST })
    await expect(page).toHaveURL(/\/forbidden/)
    expect(fake.calls.filter((c) => /work-logs/.test(c))).toEqual([])
    expect(writeCalls(fake)).toEqual([])
    // the history screen (SCR-WORK-02) is closed to the same role
    const ctx = await page.context().browser()!.newContext({ viewport: page.viewportSize() ?? undefined, locale: 'ko-KR', hasTouch: true })
    const pg = await ctx.newPage()
    const fake2 = await enter(pg, 'FIELD_WORKER', { url: histUrl(L1) })
    await expect(pg).toHaveURL(/\/forbidden/)
    expect(fake2.calls.filter((c) => /work-logs/.test(c))).toEqual([])
    await ctx.close()
  })

  test('TC-FR-WORK-07-12-E2E: 모바일 — 네트워크 불안정 시 입력 보존·재시도 (기록 취소 중 단절 → 사유 유지 → 복구 후 1건만 취소)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '마늘 파종')
    await panel(page).getByRole('button', { name: '기록 취소' }).click()
    await cancelForm(page).getByLabel('취소 사유').fill('중복 입력')
    fake.offline = true
    await cancelForm(page).getByRole('button', { name: '기록 취소 확정' }).click()
    await expect(page.getByText(FLASH_NET, { exact: false })).toBeVisible()
    await expect(cancelForm(page).getByLabel('취소 사유')).toHaveValue('중복 입력')
    fake.offline = false
    await cancelForm(page).getByRole('button', { name: '기록 취소 확정' }).click()
    await expect(page.getByText('작업일지를 취소했습니다.')).toBeVisible()
    expect(fake.applied.filter((k) => k.endsWith('/cancel'))).toHaveLength(1)
    // cancelled rows leave the default list
    await expect(list(page).getByRole('button', { name: '마늘 파종', exact: true })).toHaveCount(0)
  })

  test('TC-FR-WORK-08-03-E2E: 화면 흐름 — SCR-WORK-01, SCR-WORK-02 (변경 필드·전/후 값·수정자·수정일시·수정사유, 빈 상태, 재시도)', async ({ page }) => {
    const fake = await installFakeWorkLog(page, { role: 'FARM_OWNER' })
    fake.history.push(
      { history_id: 'e0000000-0000-4000-8000-0000000000a1', work_log_id: L1, changed_field: 'details', before_value: '파종', after_value: '못자리 파종', change_reason: '현장 확인', changed_by: ME, changed_at: '2027-05-10T01:30:00+00:00' },
      { history_id: 'e0000000-0000-4000-8000-0000000000a2', work_log_id: L1, changed_field: 'category', before_value: null, after_value: '정상', change_reason: '분류 누락', changed_by: OTHER, changed_at: '2027-05-11T02:00:00+00:00' },
    )
    await login(page, histUrl(L1))
    await expect(page.getByRole('heading', { level: 1, name: '작업일지 정정이력' })).toBeVisible()
    await expect(page.getByText(`작형: ${C1}`).first()).toBeVisible()
    const items = page.getByRole('list', { name: '정정 이력' }).getByRole('listitem')
    await expect(items).toHaveCount(2)
    // collapsed rows show field, time and who; opening shows before/after and the reason (read only, no edit action)
    await expect(items.nth(0)).toContainText('작업내용')
    await expect(items.nth(0)).toContainText('2027-05-10 10:30')
    await expect(items.nth(0)).toContainText('김농부')
    await expect(items.nth(1)).toContainText('분류')
    await expect(items.nth(1)).toContainText('박일꾼')
    const open = items.nth(1).getByRole('button')
    await expect(open).toHaveAttribute('aria-expanded', 'false')
    await open.click()
    await expect(open).toHaveAttribute('aria-expanded', 'true')
    await expect(items.nth(1)).toContainText('(없음)') // before_value null
    await expect(items.nth(1)).toContainText('정상')
    await expect(items.nth(1)).toContainText('분류 누락')
    await expect(page.getByRole('button', { name: /수정|삭제|취소/ })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])

    await page.getByRole('link', { name: '작업일지로 돌아가기' }).click()
    await expect(panel(page).getByRole('heading', { level: 2, name: '파종 · 2027-05-09' })).toBeVisible()
    // a log without corrections
    await list(page).getByRole('button', { name: '마늘 파종', exact: true }).click()
    await panel(page).getByRole('link', { name: '이력 보기' }).click()
    await expect(page.getByText('정정 이력이 없습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-08-04-E2E: 화면 권한 — 이력은 FO·FM만, FW·AM·SM·CO는 직접 URL 차단·이력 요청 0건, 읽기 전용(수정·삭제 버튼 없음)', async ({ page, browser }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): several browser contexts (one per role) in one case; triple the budget (no assertion changed)
    for (const role of ['FIELD_WORKER', 'ACCOUNT_MANAGER', 'SALES_MANAGER', 'CONSULTANT'] as const) {
      const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined, locale: 'ko-KR', hasTouch: true })
      const pg = await ctx.newPage()
      const fake = await enter(pg, role, { url: histUrl(L1) })
      await expect(pg, role).toHaveURL(/\/forbidden/)
      expect(fake.calls.filter((c) => /history/.test(c)), role).toEqual([])
      await ctx.close()
    }
    await enter(page, 'FARM_MANAGER', { url: histUrl(L1) })
    await expect(page.getByRole('heading', { level: 1, name: '작업일지 정정이력' })).toBeVisible()
    await expect(page.getByRole('button', { name: /수정|삭제|정정|취소/ })).toHaveCount(0)
  })

  test('TC-FR-WORK-08-05-E2E: 모바일 — 네트워크 불안정 시 재시도 (이력 조회 실패 → 안내·재시도 버튼 → 복구 후 표시)', async ({ page }) => {
    const fake = await installFakeWorkLog(page, { role: 'FARM_OWNER' })
    fake.history.push({ history_id: 'e0000000-0000-4000-8000-0000000000a1', work_log_id: L1, changed_field: 'details', before_value: 'a', after_value: 'b', change_reason: '오기', changed_by: ME, changed_at: '2027-05-10T01:30:00+00:00' })
    await login(page, URL_LIST)
    await openLog(page, '파종')
    fake.offline = true
    await panel(page).getByRole('link', { name: '이력 보기' }).click() // client-side navigation: the session survives
    await expect(page).toHaveURL(new RegExp(`/work-logs/${L1}/history$`))
    const retry = page.getByRole('button', { name: '다시 시도' })
    await expect(retry).toBeVisible()
    await expect(page.getByRole('alert')).toContainText('이력')
    fake.offline = false
    await retry.click()
    await expect(page.getByRole('list', { name: '정정 이력' }).getByRole('listitem')).toHaveCount(1)
  })

  test('TC-FR-WORK-10-12-E2E: 화면 흐름 — SCR-WORK-01 사진 보기 모달(썸네일 그리드, /files/{file_id}로만 요청, PC 추가, 취소, Esc·포커스 복귀)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    const open = panel(page).getByRole('button', { name: /사진 보기/ })
    await expect(open).toContainText('(2)')
    await open.click()
    const d = dialog(page)
    await expect(d).toBeVisible()
    await expect(d.getByRole('button', { name: '닫기' })).toBeFocused() // CMP-CPX-009: focus on the close button when opened
    await expect(d.getByRole('img')).toHaveCount(2)
    await expect.poll(async () => d.getByRole('img').evaluateAll((els) => els.every((e) => (e as HTMLImageElement).complete && (e as HTMLImageElement).naturalWidth > 0))).toBe(true)
    // images are fetched only by file_id through the API; never a relative key or a static path
    const fileUrls = fake.urls.filter((u) => u.includes('/files/'))
    expect(fileUrls.length).toBeGreaterThanOrEqual(2)
    for (const u of fileUrls) expect(u).toMatch(/^\/api\/v1\/files\/d0000000-0000-4000-8000-0{11}[12]$/) // exactly the id: no query, no key
    expect(fake.urls.some((u) => /file_url|\.jpg|\.png|uploads\//.test(u))).toBe(false)
    expect(await seriousA11yViolations(page)).toEqual([])

    // PC upload: channel PC is sent, the new photo appears
    await d.getByLabel('사진 파일 선택').setInputFiles({ name: 'field.png', mimeType: 'image/png', buffer: PNG })
    await d.getByLabel('사진 설명(선택)').fill('논두렁')
    await d.getByRole('button', { name: '사진 추가' }).click()
    await expect(d.getByRole('img')).toHaveCount(3)
    expect(fake.photos.filter((p) => p.upload_channel === 'PC' && !p.cancelled_at)).toHaveLength(2)
    await expect(open).toContainText('(3)')

    // cancel one with a reason (no physical delete): it leaves the grid, /files answers 404 for it afterwards
    await d.getByRole('button', { name: '사진 1 취소' }).click()
    const cf = d.getByRole('form', { name: '사진 취소' })
    await cf.getByRole('button', { name: '사진 취소 확정' }).click()
    await expect(cf.getByText('사유를 입력해 주세요.')).toBeVisible()
    await cf.getByLabel('사진 취소 사유').fill('초점이 맞지 않음')
    await cf.getByRole('button', { name: '사진 취소 확정' }).click()
    await expect(d.getByRole('img')).toHaveCount(2)
    expect(fake.photos.find((p) => p.description === '사진 1')?.cancel_reason).toBe('초점이 맞지 않음')

    await page.keyboard.press('Escape')
    await expect(dialog(page)).toHaveCount(0)
    await expect(open).toBeFocused()
  })

  test('TC-FR-WORK-10-13-E2E: 화면 권한 — 사진 취소는 일지 작성자·등록자만(관리자는 비활성+사유), 추가는 WORK_LOG_CREATE 보유자만 보임', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): several browser contexts (one per role) in one case; triple the budget (no assertion changed)
    const photos = [photo(1, { work_log_id: L3, created_by: OTHER }), photo(2, { work_log_id: L1, created_by: OTHER })]
    const fake = await enter(page, 'FARM_MANAGER', { photos })
    // L3: written by someone else, photo by someone else -> a manager may look, not cancel
    await openLog(page, '방제')
    await panel(page).getByRole('button', { name: /사진 보기/ }).click()
    const d = dialog(page)
    const cancel = d.getByRole('button', { name: '사진 1 취소' })
    await expect(cancel).toBeDisabled()
    await expect(cancel).toHaveAttribute('title', /작성자/)
    await expect(d.getByText(/일지 작성자 또는 사진 등록자만/).first()).toBeVisible()
    await page.keyboard.press('Escape')
    // L1: I wrote the log -> I may cancel a photo someone else added
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: /사진 보기/ }).click()
    await expect(dialog(page).getByRole('button', { name: '사진 1 취소' })).toBeEnabled()
    expect(fake.writes).toEqual([])
    await page.keyboard.press('Escape')

    // read-only manager: no upload, no cancel control at all
    const ctx2 = await page.context().browser()!.newContext({ viewport: page.viewportSize() ?? undefined, locale: 'ko-KR', hasTouch: true })
    const pg = await ctx2.newPage()
    await enter(pg, 'FARM_MANAGER', { permissions: ['WORK_LOG_VIEW', 'WORK_PLAN_UPDATE', 'CROP_CYCLE_VIEW'], photos })
    await openLog(pg, '파종')
    await panel(pg).getByRole('button', { name: /사진 보기/ }).click()
    await expect(dialog(pg).getByRole('button', { name: '사진 추가' })).toHaveCount(0)
    await expect(dialog(pg).getByRole('button', { name: /사진 \d+ 취소/ })).toHaveCount(0)
    await ctx2.close()
  })

  test('TC-FR-WORK-10-14-E2E: 모바일 — 네트워크 불안정 시 입력 보존·재시도 (PC 사진 업로드 중 단절 → 선택·설명 유지 → 복구 후 1장만 등록)', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: /사진 보기/ }).click()
    const d = dialog(page)
    await d.getByLabel('사진 파일 선택').setInputFiles({ name: 'field.png', mimeType: 'image/png', buffer: PNG })
    await d.getByLabel('사진 설명(선택)').fill('논두렁')
    fake.offline = true
    await d.getByRole('button', { name: '사진 추가' }).click()
    await expect(d.getByText(FLASH_NET, { exact: false })).toBeVisible()
    await expect(d.getByLabel('사진 설명(선택)')).toHaveValue('논두렁')
    await expect(d.getByText('field.png')).toBeVisible()
    expect(fake.photos).toHaveLength(2)
    fake.offline = false
    await d.getByRole('button', { name: '사진 추가' }).click()
    await expect(d.getByRole('img')).toHaveCount(3)
    expect(fake.photos).toHaveLength(3)
  })

  test('TC-FR-WORK-10-18-E2E: PC/모바일 사진 첨부 UI (채널 배지, PC 3장·합산 5장 안내, 형식·크기 검사)', async ({ page }) => {
    const pc = (n: number, o: Partial<FPhoto> = {}) => photo(n, { upload_channel: 'PC', ...o })
    // 1 mobile + 2 PC: room left
    const fake = await enter(page, 'FARM_OWNER', { photos: [photo(1), pc(2), pc(3)] })
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: /사진 보기/ }).click()
    const d = dialog(page)
    await expect(d.getByText('PC 등록 2/3장 · 전체 3/5장')).toBeVisible()
    await expect(d.getByText('모바일', { exact: true })).toHaveCount(1)
    await expect(d.getByText('PC', { exact: true })).toHaveCount(2)
    // client-side checks: gif refused, nothing sent
    await d.getByLabel('사진 파일 선택').setInputFiles({ name: 'x.gif', mimeType: 'image/gif', buffer: PNG })
    await d.getByRole('button', { name: '사진 추가' }).click()
    await expect(d.getByText(/jpeg·png·heic/)).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    await d.getByLabel('사진 파일 선택').setInputFiles({ name: 'ok.png', mimeType: 'image/png', buffer: PNG })
    await d.getByRole('button', { name: '사진 추가' }).click()
    await expect(d.getByText('PC 등록 3/3장 · 전체 4/5장')).toBeVisible()
    // PC limit reached: add stays visible, disabled with the reason (ADR-0150), even though the total (4/5) has room
    const add = d.getByRole('button', { name: '사진 추가' })
    await expect(add).toBeDisabled()
    await expect(d.getByText(/PC에서는 최대 3장/)).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.keyboard.press('Escape')
    await expect(dialog(page)).toHaveCount(0)

    // total 5: the total limit is the reason (the modal reads the list again every time it opens)
    fake.photos.splice(0, fake.photos.length, photo(1), photo(2), photo(3), photo(4), photo(5))
    await panel(page).getByRole('button', { name: /사진 보기/ }).click()
    await expect(dialog(page).getByRole('button', { name: '사진 추가' })).toBeDisabled()
    await expect(dialog(page).getByText(/최대 5장/).first()).toBeVisible()
  })

  test('TC-FR-LABOR-05-06-E2E: 화면 흐름 — SCR-WORK-01 인력 투입 정정(사유 필수·인건비 재계산 표시), 마감 월은 재오픈 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    const labor = page.getByRole('region', { name: '인력 투입', exact: true })
    await expect(labor.getByRole('table')).toContainText('가족')
    await expect(labor.getByRole('table')).toContainText('120,000원') // management basis
    await labor.getByRole('button', { name: '가족' }).click()
    await labor.getByRole('button', { name: '인력 정정' }).click()
    const form = labor.getByRole('form', { name: '인력 투입 정정' })
    await form.getByLabel('작업일수').fill('2')
    await form.getByRole('button', { name: '정정 저장' }).click()
    await expect(form.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
    expect(writes(fake, 'PATCH', /labor-usages/)).toHaveLength(0)
    await form.getByLabel('정정 사유').fill('이틀 작업으로 정정')
    await form.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('인력 투입을 정정했습니다.')).toBeVisible()
    expect(fake.bodies['PATCH /labor-usages/b0000000-0000-4000-8000-000000000001']).toMatchObject({ work_days: 2, reason: '이틀 작업으로 정정' })
    await expect(labor.getByRole('table')).toContainText('240,000원') // recalculated by the server, shown from its answer
    expect(await seriousA11yViolations(page)).toEqual([])

    // closed month: the server answers 409 CLOSED_PERIOD -> the reopen guidance, the correction is not applied
    await openLog(page, '시비')
    const l2 = page.getByRole('region', { name: '인력 투입', exact: true })
    await l2.getByRole('button', { name: '고용' }).click()
    await l2.getByRole('button', { name: '인력 정정' }).click()
    await l2.getByRole('form', { name: '인력 투입 정정' }).getByLabel('작업일수').fill('3')
    await l2.getByRole('form', { name: '인력 투입 정정' }).getByLabel('정정 사유').fill('정정')
    await l2.getByRole('form', { name: '인력 투입 정정' }).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '재오픈' }).first()).toBeVisible()
    expect(fake.usages.labor.find((u) => u.work_log_id === L2)?.work_days).toBe(1)
  })

  test('TC-FR-EQUIP-07-06-E2E: 화면 흐름 — SCR-WORK-01 장비 사용 정정(사유 필수·장비비 재계산 표시), 마감 월은 재오픈 안내', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    const eq = page.getByRole('region', { name: '장비 사용', exact: true })
    await expect(eq.getByRole('table')).toContainText('트랙터')
    await expect(eq.getByRole('table')).toContainText('30,000')
    await eq.getByRole('button', { name: '트랙터' }).click()
    await eq.getByRole('button', { name: '장비 정정' }).click()
    const form = eq.getByRole('form', { name: '장비 사용 정정' })
    await form.getByLabel('사용시간(시간)').fill('5')
    await form.getByRole('button', { name: '정정 저장' }).click()
    await expect(form.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
    await form.getByLabel('정정 사유').fill('5시간 사용')
    await form.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('장비 사용을 정정했습니다.')).toBeVisible()
    expect(fake.bodies['PATCH /equipment-usages/c0000000-0000-4000-8000-000000000001']).toMatchObject({ usage_hours: 5, reason: '5시간 사용' })
    await expect(eq.getByRole('table')).toContainText('50,000')
    expect(await seriousA11yViolations(page)).toEqual([])

    await openLog(page, '시비')
    const e2 = page.getByRole('region', { name: '장비 사용', exact: true })
    await e2.getByRole('button', { name: '드론' }).click()
    await e2.getByRole('button', { name: '장비 정정' }).click()
    const f2 = e2.getByRole('form', { name: '장비 사용 정정' })
    await f2.getByLabel('사용시간(시간)').fill('2')
    await f2.getByLabel('정정 사유').fill('정정')
    await f2.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '재오픈' }).first()).toBeVisible()
    expect(fake.usages.equipment.find((u) => u.work_log_id === L2)?.usage_hours).toBe(1)
  })
})

test.describe('WO-224 보충 (케이스 ID 없음): 충돌 해결·취소 연쇄·자재 정정·동시 수정·금액 비노출', () => {
  test('동기화 충돌: 로컬/서버 값 비교 → 서버 값 유지(사유 선택) / 로컬 값 유지, 충돌 필드는 정정 불가, 해결 후 이력에 남음', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await list(page).getByRole('button', { name: '방제' }).click()
    const p = panel(page)
    await expect(p.getByText('충돌 검토 대기').first()).toBeVisible()
    const c = p.getByRole('region', { name: '동기화 충돌 해결' })
    await expect(c.getByRole('row', { name: /작업내용/ })).toContainText('로컬 쪽 내용')
    await expect(c.getByRole('row', { name: /작업내용/ })).toContainText('서버 쪽 내용')
    await expect(c.getByRole('row', { name: /실적 작업량/ })).toContainText('12')
    // the conflicting field cannot be corrected meanwhile
    await p.getByRole('button', { name: '정정', exact: true }).click()
    await editForm(page).getByLabel('작업내용').fill('다른 내용')
    await editForm(page).getByLabel('정정 사유').fill('사유')
    await expect(editForm(page).getByText(/충돌/).first()).toBeVisible()
    await editForm(page).getByRole('button', { name: '돌아가기' }).click()
    expect(await seriousA11yViolations(page)).toEqual([])

    await c.getByLabel('해결 사유(선택)').fill('현장 확인: 로컬이 맞음')
    await c.getByRole('button', { name: '로컬 값 유지' }).click()
    await expect(page.getByText('동기화 충돌을 해결했습니다.')).toBeVisible()
    expect(fake.bodies[`POST /work-logs/${L3}/resolve-conflict`]).toMatchObject({ resolution: 'KEEP_LOCAL', reason: '현장 확인: 로컬이 맞음' })
    await expect(p).toContainText('로컬 쪽 내용')
    await expect(p).toContainText('12 kg')
    await expect(p.getByRole('region', { name: '동기화 충돌 해결' })).toHaveCount(0)
    expect(fake.history.filter((h) => h.work_log_id === L3)).toHaveLength(2)
  })

  test('동기화 충돌: 서버 값 유지는 사유 없이도 해결, 같은 값을 다시 해결하면 서버 안내(409)를 그대로 보여 줌, 동기화 상태 필터로 검토 큐', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await page.getByLabel('동기화 상태').selectOption('SYNC_FAILED')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(list(page).getByRole('row')).toHaveCount(2)
    expect(fake.urls.some((u) => u.includes('sync_status=SYNC_FAILED'))).toBe(true)
    await expect(list(page).getByText('충돌 검토 대기')).toBeVisible()
    await list(page).getByRole('button', { name: '방제' }).click()
    await panel(page).getByRole('button', { name: '서버 값 유지' }).click()
    await expect(page.getByText('동기화 충돌을 해결했습니다.')).toBeVisible()
    expect(fake.bodies[`POST /work-logs/${L3}/resolve-conflict`]).toEqual({ resolution: 'KEEP_SERVER', expected_updated_at: '2027-05-09T01:00:00+00:00' })
    expect(fake.logs.find((l) => l.work_log_id === L3)?.details).toBe('서버 쪽 내용')
  })

  test('검토 큐 딥링크: /work-logs?sync_status=SYNC_FAILED 는 동기화 실패 필터가 켜진 채 열리고 충돌 건만 보임', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER', { url: '/work-logs?sync_status=SYNC_FAILED' })
    await expect(page.getByLabel('동기화 상태')).toHaveValue('SYNC_FAILED')
    await expect(list(page).getByRole('row')).toHaveCount(2)
    await expect(list(page).getByRole('button', { name: '방제', exact: true })).toBeVisible()
    expect(fake.urls.filter((u) => u.startsWith('/api/v1/work-logs?')).every((u) => u.includes('sync_status=SYNC_FAILED'))).toBe(true)
  })

  test('기록 취소: 사유 필수, 연쇄 결과(자재·인력·장비·사진·계획 되돌림) 안내, 취소된 기록은 정정·취소 비활성', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: '기록 취소' }).click()
    const f = cancelForm(page)
    await expect(f).toContainText('투입')
    await expect(f).toContainText('삭제가 아닙니다')
    await f.getByRole('button', { name: '기록 취소 확정' }).click()
    await expect(f.getByText('사유를 입력해 주세요.')).toBeVisible()
    expect(writeCalls(fake)).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
    await f.getByLabel('취소 사유').fill('다른 필지 기록')
    await f.getByRole('button', { name: '기록 취소 확정' }).click()
    const done = page.getByRole('status').filter({ hasText: '작업일지를 취소했습니다.' })
    await expect(done).toContainText('자재 투입 1건, 인력 투입 1건, 장비 사용 1건, 사진 2장도 함께 취소')
    await expect(done).toContainText('작업계획을 예정으로 되돌렸습니다')
    expect(fake.bodies[`POST /work-logs/${L1}/cancel`]).toMatchObject({ reason: '다른 필지 기록' })
    // the row left the list; the panel keeps showing the cancelled log (GET by id), with nothing left to do on it
    await expect(panel(page)).toContainText('취소됨')
    await expect(panel(page)).toContainText('다른 필지 기록')
    await expect(panel(page).getByRole('button', { name: '정정', exact: true })).toBeDisabled()
    await expect(panel(page).getByRole('button', { name: '기록 취소' })).toBeDisabled()
    await expect(list(page).getByRole('button', { name: '파종', exact: true })).toHaveCount(0)
  })

  test('QA-D-057 취소 포함 조회: WORK_PLAN_UPDATE 보유자(FO·FM)에게만 필터가 보이고, 켜면 include_cancelled=true 로 조회해 취소 행을 표시·읽기 전용으로 보여 준다', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    const toggle = page.getByRole('form', { name: '작업일지 조회 조건' }).getByLabel('취소 포함')
    await expect(toggle).not.toBeChecked()
    await expect(list(page).getByRole('button', { name: '파종', exact: true })).toBeVisible()
    expect(fake.urls.some((u) => u.includes('include_cancelled'))).toBe(false) // default list asks for live logs only
    // cancel 파종 first, then look for it in the list
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: '기록 취소' }).click()
    await cancelForm(page).getByLabel('취소 사유').fill('다른 필지 기록')
    await cancelForm(page).getByRole('button', { name: '기록 취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '작업일지를 취소했습니다.' })).toBeVisible()
    await expect(list(page).getByRole('button', { name: '파종', exact: true })).toHaveCount(0)
    await toggle.check()
    await page.getByRole('button', { name: '조회', exact: true }).click()
    const row = list(page).getByRole('row').filter({ has: page.getByRole('button', { name: '파종', exact: true }) })
    await expect(row).toBeVisible()
    await expect(row).toContainText('취소됨')
    expect(fake.urls.some((u) => u.includes('/work-logs?') && u.includes('include_cancelled=true'))).toBe(true)
    await row.getByRole('button', { name: '파종', exact: true }).click()
    await expect(panel(page)).toContainText('취소됨')
    await expect(panel(page).getByRole('button', { name: '정정', exact: true })).toBeDisabled()
    await expect(panel(page).getByRole('button', { name: '기록 취소' })).toBeDisabled()
    expect(await seriousA11yViolations(page)).toEqual([])
    await toggle.uncheck()
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(list(page).getByRole('button', { name: '파종', exact: true })).toHaveCount(0)
  })

  // The filter is also gated on WORK_PLAN_UPDATE in the page, but the route guard of SCR-WORK-01 already requires it, so a user without it never reaches the page
  // (covered by TC-FR-WORK-07-11-E2E); no separate 'hidden' case is possible at the UI level.

  test('QA-D-064 인력 정정의 하루 환산 시간: FARM_MANAGER 는 labor-settings 로 읽고 계정 상세(/farm-businesses/{id})는 요청하지 않는다', async ({ page }) => {
    const fake = await enter(page, 'FARM_MANAGER')
    await openLog(page, '파종')
    await expect(page.getByRole('region', { name: '인력 투입', exact: true }).getByRole('table')).toContainText('가족')
    await expect.poll(() => fake.calls.includes('GET /farm-businesses/farm-1/labor-settings')).toBe(true)
    expect(fake.calls).not.toContain('GET /farm-businesses/farm-1')
  })

  test('자재 투입 정정: 수량 0 = 취소 정정, 사유 필수, 금액은 COST_VIEW가 있을 때만 표시', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): several browser contexts (one per role) in one case; triple the budget (no assertion changed)
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    const mat = page.getByRole('region', { name: '자재 투입', exact: true })
    await expect(mat.getByRole('table')).toContainText('신동진 종자')
    await expect(mat.getByRole('table')).toContainText('60,000')
    await mat.getByRole('button', { name: '신동진 종자' }).click()
    await mat.getByRole('button', { name: '자재 정정' }).click()
    const form = mat.getByRole('form', { name: '투입 수정' })
    await form.getByLabel('수량').fill('25')
    await form.getByLabel('정정 사유').fill('수량 재확인')
    await form.getByRole('button', { name: /저장|정정/ }).last().click()
    await expect(page.getByText('투입을 정정했습니다.')).toBeVisible()
    expect(fake.bodies['PATCH /material-usages/a0000000-0000-4000-8000-000000000001']).toMatchObject({ quantity: 25, reason: '수량 재확인' })
    await expect(mat.getByRole('table')).toContainText('75,000')

    // without COST_VIEW no amount is shown and none is requested to be shown
    const ctx = await page.context().browser()!.newContext({ viewport: page.viewportSize() ?? undefined, locale: 'ko-KR', hasTouch: true })
    const pg = await ctx.newPage()
    await enter(pg, 'FARM_MANAGER', { permissions: ['WORK_LOG_VIEW', 'WORK_LOG_UPDATE', 'WORK_PLAN_UPDATE', 'CROP_CYCLE_VIEW', 'MATERIAL_VIEW', 'LABOR_VIEW', 'EQUIPMENT_VIEW'] })
    await openLog(pg, '파종')
    await expect(pg.getByRole('region', { name: '자재 투입', exact: true }).getByRole('table')).toContainText('신동진 종자')
    await expect(pg.getByRole('region', { name: '자재 투입', exact: true })).not.toContainText('원')
    await expect(pg.getByRole('region', { name: '인력 투입', exact: true })).not.toContainText('원')
    await expect(pg.getByRole('region', { name: '장비 사용', exact: true })).not.toContainText('원')
    // read permission only: no correction buttons
    await expect(pg.getByRole('button', { name: /자재 정정|인력 정정|장비 정정/ })).toHaveCount(0)
    await ctx.close()
  })

  test('동시 수정(낙관적 잠금): 다른 곳에서 먼저 바뀌면 안내와 함께 최신값을 다시 불러오고 입력한 사유는 유지', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: '정정', exact: true }).click()
    await editForm(page).getByLabel('작업내용').fill('내 수정')
    await editForm(page).getByLabel('정정 사유').fill('내 사유')
    fake.logs.find((l) => l.work_log_id === L1)!.updated_at = '2027-05-09T05:00:00+00:00' // someone else saved meanwhile
    await editForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '다른 곳에서 먼저 수정' })).toBeVisible()
    expect(fake.applied).toEqual([])
    await expect(editForm(page).getByLabel('정정 사유')).toHaveValue('내 사유')
    // the retry uses the fresh stamp and goes through
    await editForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('작업일지를 정정했습니다.')).toBeVisible()
    expect(fake.bodies[`PATCH /work-logs/${L1}`].expected_updated_at).toBe('2027-05-09T05:00:00+00:00')
  })

  test('서버 거절 문구: 같은 값(no_change)·권한 없음·알 수 없는 오류는 그대로 안내하고 입력을 지우지 않음', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    await panel(page).getByRole('button', { name: '정정', exact: true }).click()
    await editForm(page).getByLabel('작업내용').fill('x')
    await editForm(page).getByLabel('정정 사유').fill('r')
    fake.failNext = err(500, 'INTERNAL_ERROR', '서버 오류가 발생했습니다')
    await editForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '서버 오류가 발생했습니다' })).toBeVisible()
    await expect(editForm(page).getByLabel('작업내용')).toHaveValue('x')
    fake.failNext = err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다')
    await editForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '권한' })).toBeVisible()
    expect(fake.applied).toEqual([])
  })

  test('작성자 이름을 알 수 없으면 "작성자(이름 확인 불가)"이고, 로그인 사용자는 본인 이름으로 표시', async ({ page }) => {
    await enter(page, 'FARM_OWNER', { permissions: ['WORK_LOG_VIEW', 'WORK_LOG_UPDATE', 'WORK_PLAN_UPDATE', 'CROP_CYCLE_VIEW'] }) // no FIELD_ASSIGN: no name book
    await openLog(page, '파종')
    await expect(panel(page)).toContainText('김농부')
    await openLog(page, '방제')
    await expect(panel(page)).toContainText('작성자(이름 확인 불가)')
  })

  test('금액 비노출: 이 화면에는 판매단가·입금액·손익이 없고, 단가·금액은 COST_VIEW 보유자의 투입 목록에서만', async ({ page }) => {
    const fake = await enter(page, 'FARM_OWNER')
    await openLog(page, '파종')
    await expect(page.getByRole('main')).not.toContainText(/판매단가|입금|손익|순이익/)
    expect(fake.urls.some((u) => /sales|settlement|profit|payments/.test(u))).toBe(false)
    void L4
  })
})
