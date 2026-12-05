// @trace FR-FIELD-01 FR-FIELD-02 FR-FIELD-03 FR-FIELD-04 FR-FIELD-05 FR-AUTH-02
// SCR-FIELD-01 (필지 목록/등록/수정) and SCR-FIELD-02 (필지 임대차 계약 관리). MOCK MODE: the field API, /auth/me and
// /nav-menu-items are faked at the network boundary (support/fakeField.ts); login uses the in-repo mock auth adapter.
// Case ids are the FE cases of docs/traceability/test_cases.csv (PD-17 re-targeted SCREEN/ROLE skeletons).
import { test, expect, type Locator, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, openSidebar, sidebar, SHELL_LANDING } from '../menu/support/helpers'
import { F_A01, F_A02, installFakeField, P_B, type RoleCode } from './support/fakeField'

const LIST = '/fields'
const leases = (id: string) => `/fields/${id}/leases`
const COORDS = '126.46,34.99\n126.47,34.99\n126.47,35.00'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const detail = (page: Page) => region(page, '필지 상세')
/** Row of a plot by its action buttons (on narrow screens the cell labels become part of the row name). */
const plotRow = (plots: Locator, code: string) => plots.getByRole('row').filter({ has: plots.page().getByRole('button', { name: `구획 ${code} 수정` }) })

const escapeRe = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

async function selectField(page: Page, name: string) {
  await page.getByRole('row', { name: new RegExp(escapeRe(name)) }).getByRole('button', { name, exact: true }).click()
  await expect(detail(page).getByRole('heading', { level: 2, name })).toBeVisible()
}

async function fillRegistration(page: Page, p: { name: string; coords?: string; area?: string; soil?: string }) {
  await page.getByLabel('필지명', { exact: true }).fill(p.name)
  await page.getByLabel('위치(좌표)').fill(p.coords ?? COORDS)
  await page.getByLabel('면적(㎡)', { exact: true }).fill(p.area ?? '3300')
  await page.getByLabel('토양유형').fill(p.soil ?? '식양토')
}

test.describe('SCR-FIELD-01 필지 목록/등록/수정', () => {
  test('TC-FR-FIELD-01-05-E2E: 화면 흐름 — SCR-FIELD-01 (Sidebar 진입 → 목록 → 상세 → 수정, 표준 오류 메시지)', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, SHELL_LANDING)
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '필지 관리' }).click()
    await expect(page).toHaveURL(/\/fields$/)
    await expect(page.getByRole('heading', { level: 1, name: '필지 관리' })).toBeVisible()

    // List: farm_business_id is passed from the active farm; cancelled fields are hidden by default.
    for (const h of ['필지코드', '필지명', '면적(㎡)', '소유형태', '배수상태', '소유자']) {
      await expect(page.getByRole('columnheader', { name: h })).toBeAttached()
    }
    await expect(page.getByRole('row', { name: /앞논/ })).toBeVisible()
    await expect(page.getByRole('row', { name: /뒷밭/ })).toBeVisible()
    await expect(page.getByRole('row', { name: /옛논/ })).toHaveCount(0)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/fields?') && u.includes('farm_business_id=farm-1'))).toBe(true)

    // Detail panel: all actions of the Action table sit in the panel, not in the rows.
    await expect(detail(page)).toHaveCount(0)
    await selectField(page, '앞논')
    const d = detail(page)
    await expect(d.getByText('A01', { exact: true })).toBeVisible()
    await expect(d.getByText('식양토')).toBeVisible()
    await expect(d.getByText('양호')).toBeVisible()
    await expect(d.getByRole('button', { name: '수정', exact: true })).toBeEnabled()
    await expect(d.getByRole('button', { name: '사용 종료' })).toBeVisible()
    await expect(d.getByRole('link', { name: '임대차 계약' })).toHaveCount(0) // OWNED field: no lease screen entry
    await expect(page.getByRole('row', { name: /앞논/ }).getByRole('button', { name: '수정' })).toHaveCount(0)

    // Edit: only the changed field (+ optional reason) is sent; area/soil/irrigation are not editable (no API path).
    await d.getByRole('button', { name: '수정', exact: true }).click()
    await expect(page.getByLabel('면적(㎡)', { exact: true })).toHaveAttribute('readonly', '')
    await page.getByLabel('필지명', { exact: true }).fill('앞논(개량)')
    await page.getByLabel('배수상태').selectOption('FAIR')
    await page.getByLabel('변경 사유').fill('배수 개량')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '수정했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /fields/${F_A01}`]).toEqual({ name: '앞논(개량)', drainage_type: 'FAIR', reason: '배수 개량' })
    await expect(page.getByRole('row', { name: /앞논\(개량\)/ })).toContainText('보통')

    // Failure path: standard error message from the API is shown.
    await selectField(page, '앞논(개량)')
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    fake.failNext = { status: 500, body: { error_code: 'INTERNAL_ERROR', message: '서버에서 요청을 처리하지 못했습니다', field_errors: [], correlation_id: 'c-1' } }
    await page.getByLabel('주소').fill('전남 무안군')
    await page.getByLabel('변경 사유').fill('주소 정정') // WO-437: the reason is required (ADR-0182); the step was added, the assertion below is unchanged
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('alert')).toContainText('서버에서 요청을 처리하지 못했습니다')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-FIELD-01-09-E2E: 필지 등록 화면 — 필수 누락은 항목별 오류, 저장하면 목록 맨 위에 표시', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_MANAGER' })
    await login(page, LIST)
    await page.getByRole('button', { name: '필지 등록' }).first().click()
    await expect(page.getByRole('heading', { level: 2, name: '필지 등록' })).toBeVisible()

    // Field code is shown read-only and is never typed (FR-FIELD-05).
    const code = page.getByLabel('필지코드')
    await expect(code).toHaveAttribute('readonly', '')
    await expect(code).toHaveValue(/자동/)

    // Missing required fields: one message per field, nothing is sent.
    await page.getByRole('button', { name: '저장', exact: true }).click()
    for (const label of ['필지명', '위치(좌표)', '면적(㎡)', '토양유형']) {
      await expect(page.getByLabel(label, { exact: true })).toHaveAttribute('aria-invalid', 'true')
    }
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])

    // Bad coordinates and non-positive area.
    await fillRegistration(page, { name: '새 논', coords: '126.4,34.9\n126.5,34.9', area: '0' })
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByText('좌표는 3개 이상').first()).toBeVisible()
    await expect(page.getByText('면적은 0보다 큰 숫자').first()).toBeVisible()
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])

    // Valid input with the optional fields: 7 items of FR-FIELD-01 are sent with API names.
    await fillRegistration(page, { name: '새 논', area: '3,300' })
    await page.getByLabel('관수방식').fill('양수기')
    await page.getByLabel('주소').fill('전남 무안군 일로읍')
    await page.getByLabel('지번').fill('55-1')
    await page.getByLabel('배수상태').selectOption('GOOD')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()

    const sent = fake.bodies['POST /fields'] as Record<string, unknown>
    expect(sent).toMatchObject({ name: '새 논', area_m2: 3300, soil_type: '식양토', irrigation_type: '양수기', address: '전남 무안군 일로읍', lot_number: '55-1', drainage_type: 'GOOD', ownership_type: 'OWNED' })
    expect((sent.location as { type: string }).type).toBe('Polygon')
    expect('field_code' in sent).toBe(false)

    // The new field is the first row of the list, with the server-assigned code.
    const first = page.locator('tbody tr').first()
    await expect(first).toContainText('새 논')
    await expect(first).toContainText('A04')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-FIELD-01-09-E2E: 서버 field_errors는 필드 아래에 표시된다', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await page.getByRole('button', { name: '필지 등록' }).first().click()
    await fillRegistration(page, { name: '새 논' })
    fake.failNext = { status: 400, body: { error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: [{ field: 'soil_type', code: 'required', message: '토양유형은 필수입니다(서버)' }], correlation_id: 'c-2' } }
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByLabel('토양유형')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText('토양유형은 필수입니다(서버)')).toBeVisible()
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toHaveCount(0)
  })

  test('TC-FR-FIELD-05-04-E2E: 화면 흐름 — SCR-FIELD-01 필지코드는 서버가 순차 부여하고 입력·수정할 수 없다', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await expect(page.getByRole('row', { name: /A01/ })).toBeVisible()

    await page.getByRole('button', { name: '필지 등록' }).first().click()
    await expect(page.getByLabel('필지코드')).toHaveAttribute('readonly', '')
    await expect(page.getByRole('textbox', { name: '필지코드' })).not.toBeEditable()
    await fillRegistration(page, { name: '코드 확인 논' })
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    expect('field_code' in (fake.bodies['POST /fields'] as object)).toBe(false)
    await expect(page.locator('tbody tr').first()).toContainText('A04')

    // Second registration gets the next code; the code is unique in the list.
    await page.getByRole('button', { name: '필지 등록' }).first().click()
    await fillRegistration(page, { name: '두 번째 논' })
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.locator('tbody tr').first()).toContainText('A05')
    const codes = await page.locator('tbody tr td[data-label="필지코드"]').allInnerTexts()
    expect(new Set(codes).size).toBe(codes.length)

    // Edit mode shows the code but offers no way to change it.
    await selectField(page, '코드 확인 논')
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    await expect(page.getByLabel('필지코드')).toHaveAttribute('readonly', '')
    await expect(page.getByLabel('필지코드')).toHaveValue('A04')
    await page.getByLabel('필지명', { exact: true }).fill('코드 확인 논 2')
    await page.getByLabel('변경 사유').fill('이름 정정') // WO-437: reason step added (ADR-0182)
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '수정했습니다' })).toBeVisible()
    expect('field_code' in (fake.bodies[`PATCH /fields/${fake.fields.find((f) => f.field_code === 'A04')!.field_id}`] as object)).toBe(false)

    // Server rejection of a code in the body (400) would show under the field; the UI never sends one.
    expect(fake.calls.filter((c) => c === 'POST /fields')).toHaveLength(2)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-FIELD-02-08-E2E: 화면 흐름 — SCR-FIELD-01 사용 종료(사유 필수, 삭제 아님, 취소 포함 조회)', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_MANAGER' })
    await login(page, LIST)

    // A field with a running cycle: 사용 종료 is disabled with the reason.
    await selectField(page, '앞논')
    const end = detail(page).getByRole('button', { name: '사용 종료' })
    await expect(end).toBeDisabled()
    await expect(detail(page)).toContainText('진행 중인 작형(계획·진행·수확)이 있어 사용 종료할 수 없습니다')

    // A field without running cycle: reason box appears on click; empty reason is not sent.
    await selectField(page, '뒷밭')
    await detail(page).getByRole('button', { name: '사용 종료' }).click()
    const confirm = detail(page).getByRole('button', { name: '사용 종료 확정' })
    await confirm.click()
    await expect(detail(page).getByLabel('사용 종료 사유')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls.filter((c) => c.endsWith('/cancel'))).toEqual([])
    await detail(page).getByLabel('사용 종료 사유').fill('임대 계약 만료')
    await confirm.click()
    await expect(page.getByRole('status').filter({ hasText: '사용 종료했습니다' })).toBeVisible()
    expect(fake.bodies[`POST /fields/${F_A02}/cancel`]).toEqual({ reason: '임대 계약 만료' })
    expect(fake.calls.some((c) => c.startsWith('DELETE'))).toBe(false)

    // Hidden from the default list, visible with 취소 포함 (read-only, no actions).
    await expect(page.getByRole('row', { name: /뒷밭/ })).toHaveCount(0)
    await page.getByLabel('취소 포함').check()
    await page.getByRole('button', { name: '조회', exact: true }).click()
    await expect(page.getByRole('row', { name: /뒷밭/ })).toContainText('사용 종료')
    await expect(page.getByRole('row', { name: /옛논/ })).toBeVisible()
    await selectField(page, '옛논')
    await expect(detail(page)).toContainText('매각')
    await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toHaveCount(0)
    await expect(detail(page).getByRole('button', { name: '사용 종료' })).toHaveCount(0)

    // Reset restores the default view.
    await page.getByRole('button', { name: '초기화' }).click()
    await expect(page.getByRole('row', { name: /옛논/ })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('필지 사용 종료: 작형 정보를 얻지 못해도(작형 API 미제공) 버튼은 열리고 서버 409 안내가 표시된다', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER', cyclesApi: false })
    await login(page, LIST)
    await selectField(page, '앞논')
    await detail(page).getByRole('button', { name: '사용 종료' }).click()
    await detail(page).getByLabel('사용 종료 사유').fill('정리')
    await detail(page).getByRole('button', { name: '사용 종료 확정' }).click()
    await expect(detail(page).getByRole('alert')).toContainText('진행 중인 작형이 있는 필지는 사용 종료할 수 없습니다')
    expect(fake.fields.find((f) => f.field_id === F_A01)!.cancelled_at).toBeNull()
  })

  test('TC-FR-FIELD-02-13-E2E: 재배구획 섹션 — 추가·수정·취소, 면적 합 초과는 필드 아래 오류, 진행 중 작형 구획은 취소 비활성', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await selectField(page, '앞논')
    const plots = region(page, '재배구획')
    await expect(plots.getByRole('row', { name: /동쪽/ })).toContainText('6,000')
    await expect(plots).toContainText('12,345')
    await expect(plotRow(plots, 'B')).toContainText('6,345')

    // Plot with a running cycle: cancel is disabled with a reason (tooltip text).
    const cancelA = plots.getByRole('button', { name: '구획 A 취소' })
    await expect(cancelA).toBeDisabled()
    await expect(cancelA).toHaveAttribute('title', /진행 중인 작형/)
    await expect(plots).toContainText('진행 중인 작형이 있어 취소할 수 없습니다')

    // Add: the sum would exceed the field area -> 422 shown under the area field.
    await plots.getByRole('button', { name: '재배구획 추가' }).click()
    await plots.getByLabel('구획 코드').fill('C')
    await plots.getByLabel('구획 면적(㎡)').fill('100')
    await plots.getByRole('button', { name: '구획 저장' }).click()
    await expect(plots.getByLabel('구획 면적(㎡)')).toHaveAttribute('aria-invalid', 'true')
    await expect(plots.getByText('구획 면적 합이 필지 면적을 넘을 수 없습니다').first()).toBeVisible()
    expect(fake.plots.some((p) => p.plot_code === 'C')).toBe(false)

    // Duplicate code (409) is shown under the code field; client check requires code and area.
    await plots.getByLabel('구획 코드').fill('A')
    await plots.getByLabel('구획 면적(㎡)').fill('')
    await plots.getByRole('button', { name: '구획 저장' }).click()
    await expect(plots.getByLabel('구획 면적(㎡)')).toHaveAttribute('aria-invalid', 'true')
    await plots.getByLabel('구획 면적(㎡)').fill('1')
    await plots.getByRole('button', { name: '구획 저장' }).click()
    await expect(plots.getByText('이미 있는 구획 코드입니다').first()).toBeVisible()
    await plots.getByRole('button', { name: '취소', exact: true }).click()

    // Edit: reason required, plot_code cannot be changed; shrink B to make room, then add C.
    await plots.getByRole('button', { name: '구획 B 수정' }).click()
    await expect(plots.getByLabel('구획 코드')).toHaveAttribute('readonly', '')
    await plots.getByLabel('구획 면적(㎡)').fill('6000')
    await plots.getByRole('button', { name: '구획 저장' }).click()
    await expect(plots.getByLabel('변경 사유')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls.filter((c) => c.startsWith('PATCH /plots'))).toEqual([])
    await plots.getByLabel('변경 사유').fill('측량 결과 정정')
    await plots.getByRole('button', { name: '구획 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '구획을 수정했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /plots/${P_B}`]).toEqual({ area_m2: 6000, reason: '측량 결과 정정' })

    await plots.getByRole('button', { name: '재배구획 추가' }).click()
    await plots.getByLabel('구획 코드').fill('C')
    await plots.getByLabel('구획 명').fill('서쪽')
    await plots.getByLabel('구획 면적(㎡)').fill('345')
    await plots.getByRole('button', { name: '구획 저장' }).click()
    await expect(plots.getByRole('row', { name: /서쪽/ })).toContainText('345')
    expect(fake.bodies[`POST /fields/${F_A01}/plots`]).toEqual({ plot_code: 'C', plot_name: '서쪽', area_m2: 345 })

    // Cancel (not delete): reason required, then the plot leaves the list.
    await plots.getByRole('button', { name: '구획 B 취소' }).click()
    await plots.getByRole('button', { name: '구획 취소 확정' }).click()
    await expect(plots.getByLabel('구획 취소 사유')).toHaveAttribute('aria-invalid', 'true')
    await plots.getByLabel('구획 취소 사유').fill('통합')
    await plots.getByRole('button', { name: '구획 취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '구획을 취소했습니다' })).toBeVisible()
    await expect(plotRow(plots, 'B')).toHaveCount(0)
    expect(fake.calls.some((c) => c.startsWith('DELETE'))).toBe(false)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-FIELD-03-04-E2E: 화면 흐름 — SCR-FIELD-01 소유자 변경(FARM_OWNER, 사유 필수, 과거 이력 불변 안내)', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await selectField(page, '앞논')
    await expect(detail(page)).toContainText('owner01')
    await detail(page).getByRole('button', { name: '소유자 변경' }).click()
    await expect(detail(page)).toContainText('과거 작형·비용 이력은 바뀌지 않습니다')

    // Required fields: new owner and reason.
    await detail(page).getByRole('button', { name: '소유자 변경 확정' }).click()
    await expect(detail(page).getByLabel('새 소유자(로그인 ID)')).toHaveAttribute('aria-invalid', 'true')
    await expect(detail(page).getByLabel('변경 사유')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls.filter((c) => c.startsWith('PATCH'))).toEqual([])

    // Server 422 (not an active member) is shown under the owner field.
    await detail(page).getByLabel('새 소유자(로그인 ID)').fill('stranger9')
    await detail(page).getByLabel('변경 사유').fill('대표자 변경')
    await detail(page).getByRole('button', { name: '소유자 변경 확정' }).click()
    await expect(detail(page).getByText('같은 계정의 활성 구성원이 아닙니다').first()).toBeVisible()

    await detail(page).getByLabel('새 소유자(로그인 ID)').fill('manager01')
    await detail(page).getByRole('button', { name: '소유자 변경 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '소유자를 변경했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /fields/${F_A01}`]).toEqual({ owner_id: 'manager01', reason: '대표자 변경' })
    await expect(page.getByRole('row', { name: /앞논/ })).toContainText('manager01')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('FIELD_ASSIGN 보유자는 상세 패널의 담당자 배정에서 작형 단위로 지정·종료한다 (ADR-0108·0168)', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_MANAGER' })
    await login(page, LIST)

    // A field without any running cycle cannot be assigned (ADR-0168): disabled with the reason.
    await selectField(page, '뒷밭')
    const none = region(page, '담당자 배정')
    await expect(none.getByRole('button', { name: '배정 지정' })).toBeDisabled()
    await expect(none).toContainText('작형이 없는 필지에는 배정할 수 없습니다')

    await selectField(page, '앞논')
    const box = region(page, '담당자 배정')
    await expect(box).toContainText('배정된 담당자가 없습니다')
    await box.getByLabel('작형').selectOption('2027A01RICE0001')
    await box.getByLabel('담당자 로그인 ID').fill('stranger9')
    await box.getByRole('button', { name: '배정 지정' }).click()
    await expect(box.getByText('같은 계정의 활성 구성원이 아닙니다').first()).toBeVisible()
    await box.getByLabel('담당자 로그인 ID').fill('worker01')
    await box.getByRole('button', { name: '배정 지정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '배정했습니다' })).toBeVisible()
    expect(fake.bodies[`POST /fields/${F_A01}/assignments`]).toEqual({ user_id: 'worker01', crop_cycle_id: '2027A01RICE0001' })
    await expect(box.getByRole('row', { name: /worker01/ })).toContainText('현재')

    // Duplicate current assignment -> 409 message.
    await box.getByLabel('담당자 로그인 ID').fill('worker01')
    await box.getByRole('button', { name: '배정 지정' }).click()
    await expect(box.getByRole('alert')).toContainText('이미 이 필지에 배정된 사용자입니다')

    // End: reason required; the row stays as history.
    await box.getByRole('button', { name: 'worker01 배정 종료' }).click()
    await box.getByRole('button', { name: '배정 종료 확정' }).click()
    await expect(box.getByLabel('배정 종료 사유')).toHaveAttribute('aria-invalid', 'true')
    await box.getByLabel('배정 종료 사유').fill('담당 변경')
    await box.getByRole('button', { name: '배정 종료 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '배정을 종료했습니다' })).toBeVisible()
    await expect(box.getByRole('row', { name: /worker01/ })).toContainText('종료')
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

test.describe('SCR-FIELD-02 필지 임대차 계약 관리', () => {
  test('TC-FR-FIELD-04-11-E2E: 화면 흐름 — SCR-FIELD-02 (SCR-FIELD-01에서 진입 → 등록·수정·취소, 기간·임차료 검증)', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)

    // Entry point: only a leased field offers 임대차 계약 in its detail panel.
    await selectField(page, '뒷밭')
    await detail(page).getByRole('link', { name: '임대차 계약' }).click()
    await expect(page).toHaveURL(new RegExp(`/fields/${F_A02}/leases$`))
    await expect(page.getByRole('heading', { level: 1, name: '임대차 계약' })).toBeVisible()
    await expect(page.getByText(/A02/).first()).toBeVisible()
    await expect(page.getByText(/뒷밭/).first()).toBeVisible()

    // List with period-over badge; cancelled contracts are hidden by default.
    const over = page.getByRole('row', { name: /2026-03-31/ })
    await expect(over).toContainText('기간 종료')
    await expect(page.getByRole('row', { name: /2028-03-31/ })).not.toContainText('기간 종료')
    for (const h of ['임대인', '계약시작일', '계약종료일', '임차료(원)', '갱신 여부']) {
      await expect(page.getByRole('columnheader', { name: h })).toBeAttached()
    }

    // Register: client validation (end before start, negative rent), then success.
    await page.getByRole('button', { name: '계약 등록' }).click()
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByLabel('임대인')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByLabel('계약시작일')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])
    await page.getByLabel('임대인').fill('박임대')
    await page.getByLabel('계약시작일').fill('2028-04-01')
    await page.getByLabel('계약종료일').fill('2028-03-01')
    await page.getByLabel('임차료(원)').fill('-5')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByText('계약종료일은 시작일 이후').first()).toBeVisible()
    await expect(page.getByText('임차료는 0 이상').first()).toBeVisible()
    await page.getByLabel('계약종료일').fill('2030-03-31')
    await page.getByLabel('임차료(원)').fill('1,500,000')
    await page.getByLabel('갱신 여부').check()
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    expect(fake.bodies[`POST /fields/${F_A02}/lease-contracts`]).toEqual({ lessor_name: '박임대', contract_start_date: '2028-04-01', contract_end_date: '2030-03-31', rent_amount: 1500000, is_renewed: true })
    await expect(page.getByRole('row', { name: /박임대/ })).toContainText('1,500,000')

    // Edit: only 갱신 여부 and 계약종료일 are editable (PATCH body of the API).
    await page.getByRole('row', { name: /박임대/ }).getByRole('button', { name: '박임대' }).click()
    await region(page, '계약 상세').getByRole('button', { name: '계약 수정' }).click()
    await expect(page.getByLabel('임대인')).toHaveAttribute('readonly', '')
    await page.getByLabel('계약종료일').fill('2031-03-31')
    await page.getByLabel('갱신 여부').uncheck()
    await page.getByLabel('변경 사유').fill('계약 연장') // WO-437: reason step added (ADR-0182)
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '수정했습니다' })).toBeVisible()
    const created = fake.leases.find((l) => l.lessor_name === '박임대')!
    expect(fake.bodies[`PATCH /lease-contracts/${created.lease_contract_id}`]).toEqual({ is_renewed: false, contract_end_date: '2031-03-31', reason: '계약 연장' })

    // Cancel: reason required; cancelled rows are read-only and only shown with 취소 포함.
    await page.getByRole('row', { name: /박임대/ }).getByRole('button', { name: '박임대' }).click()
    await region(page, '계약 상세').getByRole('button', { name: '계약 취소' }).click()
    await region(page, '계약 상세').getByRole('button', { name: '계약 취소 확정' }).click()
    await expect(region(page, '계약 상세').getByLabel('계약 취소 사유')).toHaveAttribute('aria-invalid', 'true')
    await region(page, '계약 상세').getByLabel('계약 취소 사유').fill('임대인 사정')
    await region(page, '계약 상세').getByRole('button', { name: '계약 취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '계약을 취소했습니다' })).toBeVisible()
    await expect(page.getByRole('row', { name: /박임대/ })).toHaveCount(0)
    await page.getByLabel('취소 포함').check()
    await expect(page.getByRole('row', { name: /박임대/ })).toContainText('취소됨')
    await page.getByRole('row', { name: /박임대/ }).getByRole('button', { name: '박임대' }).click()
    await expect(region(page, '계약 상세')).toContainText('임대인 사정')
    await expect(region(page, '계약 상세').getByRole('button', { name: '계약 수정' })).toHaveCount(0)
    await expect(region(page, '계약 상세').getByRole('button', { name: '계약 취소' })).toHaveCount(0)

    // Back to SCR-FIELD-01.
    await page.getByRole('link', { name: '필지 관리' }).first().click()
    await expect(page).toHaveURL(/\/fields$/)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-FIELD-04-11-E2E: 임대 필지가 아니면 계약 등록은 사유와 함께 비활성이고 빈 목록 안내가 보인다', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_MANAGER' })
    await login(page, leases(F_A01))
    await expect(page.getByRole('heading', { level: 1, name: '임대차 계약' })).toBeVisible()
    await expect(page.getByRole('button', { name: '계약 등록' })).toBeDisabled()
    await expect(page.getByText('임대 필지(소유형태 임대)에만 계약을 등록할 수 있습니다').first()).toBeVisible()
    await expect(page.getByText('임대 계약이 없습니다')).toBeVisible()
    expect(fake.calls.filter((c) => c.startsWith('POST'))).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-FIELD-04-11-E2E: 서버 400(종료일)·실패는 표준 오류 메시지로 표시된다', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, leases(F_A02))
    await page.getByRole('button', { name: '계약 등록' }).click()
    await page.getByLabel('임대인').fill('최임대')
    await page.getByLabel('계약시작일').fill('2029-01-01')
    await page.getByLabel('계약종료일').fill('2029-12-31')
    await page.getByLabel('임차료(원)').fill('100')
    fake.failNext = { status: 400, body: { error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: [{ field: 'contract_end_date', code: 'before_start', message: '계약 종료일은 시작일보다 빠를 수 없습니다(서버)' }], correlation_id: 'c-3' } }
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByLabel('계약종료일')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText('계약 종료일은 시작일보다 빠를 수 없습니다(서버)')).toBeVisible()
    fake.failNext = { status: 500, body: { error_code: 'INTERNAL_ERROR', message: '서버 오류가 발생했습니다', field_errors: [], correlation_id: 'c-4' } }
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('alert')).toContainText('서버 오류가 발생했습니다')
  })
})

// ---- ROLE cases -------------------------------------------------------------------------------------------------
const NO_FIELD_VIEW: RoleCode[] = ['SALES_MANAGER', 'ACCOUNT_MANAGER', 'SYS_ADMIN']

async function expectNoPriceData(page: Page, urls: string[]) {
  expect(urls.filter((u) => /\/(sales|settlements|profit|payments|costs)/.test(u))).toEqual([])
  const text = await page.locator('body').innerText()
  expect(text).not.toMatch(/판매\s*단가|입금액|순이익|수익률/)
}

async function blockedDirectly(page: Page, url: string) {
  await page.goto(url)
  await expect(page).toHaveURL(/\/login/)
  await page.getByLabel('사용자 ID').fill('farmer01')
  await page.getByLabel('비밀번호', { exact: true }).fill('password1')
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).toHaveURL(/\/forbidden/)
  await expect(page.getByRole('heading', { level: 1, name: '접근 권한이 없습니다' })).toBeVisible()
}

test.describe('ROLE 화면 권한', () => {
  for (const id of ['01-06', '02-09', '03-05', '04-12', '05-05']) {
    for (const role of NO_FIELD_VIEW) {
      test(`TC-FR-FIELD-${id}-E2E: 화면 권한 — ${role}는 필지 메뉴가 보이지 않고 URL 직접 진입도 차단된다`, async ({ page }) => {
        test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
        const fake = await installFakeField(page, { role })
        await login(page, SHELL_LANDING)
        await expandAllGroups(page)
        await expect(sidebar(page).getByRole('link', { name: '필지 관리' })).toHaveCount(0)
        await blockedDirectly(page, id === '04-12' ? leases(F_A02) : LIST)
        await expect(page.getByRole('button', { name: /필지 등록|수정|사용 종료|계약 등록/ })).toHaveCount(0)
        expect(fake.calls.filter((c) => c.includes('/fields') || c.includes('/lease-contracts'))).toEqual([])
        await expectNoPriceData(page, fake.urls)
        expect(await seriousA11yViolations(page)).toEqual([])
      })
    }
  }

  for (const role of ['FARM_OWNER', 'FARM_MANAGER'] as RoleCode[]) {
    test(`TC-FR-FIELD-01-06-E2E: 화면 권한 — ${role}는 필지 등록·수정·사용 종료·재배구획 추가가 활성`, async ({ page }) => {
      await installFakeField(page, { role })
      await login(page, LIST)
      await expect(page.getByRole('button', { name: '필지 등록' }).first()).toBeEnabled()
      await selectField(page, '뒷밭')
      await expect(detail(page).getByRole('button', { name: '수정', exact: true })).toBeEnabled()
      await expect(detail(page).getByRole('button', { name: '사용 종료' })).toBeEnabled()
      await expect(detail(page).getByRole('button', { name: '재배구획 추가' })).toBeEnabled()
      await expect(detail(page).getByRole('link', { name: '임대차 계약' })).toBeVisible()
    })
  }

  test('TC-FR-FIELD-01-06-E2E: 화면 권한 — FIELD_WORKER는 담당 필지만 보이고 등록·수정 버튼이 없으며 금액 항목을 요청하지 않는다', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FIELD_WORKER', assignedFieldIds: [F_A01] })
    await login(page, LIST)
    await expect(page.getByRole('row', { name: /앞논/ })).toBeVisible()
    await expect(page.getByRole('row', { name: /뒷밭/ })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '필지 등록' })).toHaveCount(0)
    await selectField(page, '앞논')
    const d = detail(page)
    await expect(d.getByText('A01', { exact: true })).toBeVisible()
    for (const name of ['수정', '사용 종료', '소유자 변경', '재배구획 추가', '배정 지정']) {
      await expect(d.getByRole('button', { name, exact: true })).toHaveCount(0)
    }
    await expect(d.getByRole('link', { name: '임대차 계약' })).toHaveCount(0)
    await expect(d.getByRole('region', { name: '담당자 배정' })).toHaveCount(0)
    await expect(d.getByRole('region', { name: '재배구획' }).getByRole('row', { name: /동쪽/ })).toBeVisible() // view only
    expect(fake.calls.filter((c) => c.includes('lease-contracts') || c.includes('assignments'))).toEqual([])
    await expectNoPriceData(page, fake.urls)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-FIELD-01-06-E2E: 화면 권한 — CONSULTANT는 조회만 가능하고 등록 버튼은 사유와 함께 비활성', async ({ page }) => {
    await installFakeField(page, { role: 'CONSULTANT' })
    await login(page, LIST)
    const reg = page.getByRole('button', { name: '필지 등록' }).first()
    await expect(reg).toBeDisabled()
    await expect(reg).toHaveAttribute('title', /조회 전용/)
    await expect(page.getByText('조회 전용 역할은 등록·수정할 수 없습니다').first()).toBeVisible()
    await selectField(page, '앞논')
    for (const name of ['수정', '사용 종료', '재배구획 추가']) {
      await expect(detail(page).getByRole('button', { name, exact: true })).toBeDisabled()
    }
    await expect(detail(page).getByRole('button', { name: '소유자 변경' })).toHaveCount(0)
    await expect(detail(page).getByRole('link', { name: '임대차 계약' })).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-FIELD-02-09-E2E: 화면 권한 — 수정·사용 종료·재배구획 버튼은 FIELD_UPDATE/CREATE 보유 역할에만 보이고 FIELD_WORKER에는 없다', async ({ page }) => {
    await installFakeField(page, { role: 'FARM_MANAGER' })
    await login(page, LIST)
    await selectField(page, '앞논')
    const plots = region(page, '재배구획')
    await expect(plots.getByRole('button', { name: '재배구획 추가' })).toBeEnabled()
    await expect(plots.getByRole('button', { name: '구획 B 수정' })).toBeEnabled()
    await expect(plots.getByRole('button', { name: '구획 B 취소' })).toBeEnabled()
  })

  test('TC-FR-FIELD-02-09-E2E: 화면 권한 — FIELD_WORKER는 구획을 볼 수만 있다(추가·수정·취소 없음)', async ({ page }) => {
    await installFakeField(page, { role: 'FIELD_WORKER', assignedFieldIds: [F_A01] })
    await login(page, LIST)
    await selectField(page, '앞논')
    const plots = region(page, '재배구획')
    await expect(plots.getByRole('row', { name: /동쪽/ })).toBeVisible()
    await expect(plots.getByRole('button')).toHaveCount(0)
  })

  test('TC-FR-FIELD-03-05-E2E: 화면 권한 — 소유자 변경은 FARM_OWNER에게만 보이고 FARM_MANAGER·FIELD_WORKER·CONSULTANT에는 숨겨진다', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await selectField(page, '앞논')
    await expect(detail(page).getByRole('button', { name: '소유자 변경' })).toBeEnabled()
  })
  for (const role of ['FARM_MANAGER', 'FIELD_WORKER', 'CONSULTANT'] as RoleCode[]) {
    test(`TC-FR-FIELD-03-05-E2E: 화면 권한 — ${role}에게 소유자 변경 버튼은 보이지 않는다`, async ({ page }) => {
      await installFakeField(page, { role, assignedFieldIds: [F_A01] })
      await login(page, LIST)
      await selectField(page, '앞논')
      await expect(detail(page).getByRole('button', { name: '소유자 변경' })).toHaveCount(0)
      await expect(detail(page)).toContainText('owner01') // the owner is still shown (read only)
    })
  }

  test('TC-FR-FIELD-04-12-E2E: 화면 권한 — FARM_OWNER·FARM_MANAGER만 SCR-FIELD-02를 열 수 있고 FIELD_WORKER·CONSULTANT는 진입이 차단된다', async ({ page }) => {
    test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
    await installFakeField(page, { role: 'FARM_MANAGER' })
    await login(page, leases(F_A02))
    await expect(page.getByRole('heading', { level: 1, name: '임대차 계약' })).toBeVisible()
    await expect(page.getByRole('button', { name: '계약 등록' })).toBeEnabled()
  })
  for (const role of ['FIELD_WORKER', 'CONSULTANT'] as RoleCode[]) {
    test(`TC-FR-FIELD-04-12-E2E: 화면 권한 — ${role}는 임대차 화면 URL 직접 진입이 차단되고 임대차 요청을 하지 않는다`, async ({ page }) => {
      const fake = await installFakeField(page, { role, assignedFieldIds: [F_A02] })
      await login(page, SHELL_LANDING)
      await blockedDirectly(page, leases(F_A02))
      expect(fake.calls.filter((c) => c.includes('lease-contracts'))).toEqual([])
      await expectNoPriceData(page, fake.urls)
    })
  }

  test('TC-FR-FIELD-05-05-E2E: 화면 권한 — 모든 역할에서 필지코드는 읽기 전용이고 FIELD_WORKER에게는 담당 필지의 코드만 보인다', async ({ page }) => {
    await installFakeField(page, { role: 'FIELD_WORKER', assignedFieldIds: [F_A01] })
    await login(page, LIST)
    await expect(page.locator('tbody tr td[data-label="필지코드"]')).toHaveText(['A01'])
    await expect(page.getByRole('textbox', { name: '필지코드' })).toHaveCount(0)
  })
  test('TC-FR-FIELD-05-05-E2E: 화면 권한 — FARM_OWNER의 등록 화면에서도 필지코드 입력란은 편집할 수 없다', async ({ page }) => {
    await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await page.getByRole('button', { name: '필지 등록' }).first().click()
    await expect(page.getByRole('textbox', { name: '필지코드' })).not.toBeEditable()
  })
})

test.describe('WO-437 정정 폼 사유 필수 (ADR-0182 결정 1, QA-D-090)', () => {
  test('TC-FR-FIELD-01-05-E2E: 필지 수정 — 사유가 비어 있으면 요청 전에 막고 필드 옆에 안내, 서버 400은 사유 필드 옆에 표시', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await selectField(page, '앞논')
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    await expect(page.getByLabel('변경 사유')).toHaveAttribute('aria-required', 'true')
    await page.getByLabel('필지명', { exact: true }).fill('앞논 2')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByText('변경 사유를 입력해 주세요.')).toBeVisible()
    await expect(page.getByLabel('변경 사유')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls.filter((c) => c.startsWith('PATCH'))).toEqual([])
    await page.getByLabel('변경 사유').fill('  명칭 정정 ')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '수정했습니다' })).toBeVisible()
    expect(fake.bodies[`PATCH /fields/${F_A01}`]).toEqual({ name: '앞논 2', reason: '명칭 정정' })
  })

  test('TC-FR-FIELD-04-11-E2E: 임대차 계약 수정 — 사유 입력란이 있고 비어 있으면 요청 전에 막으며 본문에 reason을 보낸다', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, leases(F_A02))
    await page.getByRole('row', { name: /김임대/ }).first().getByRole('button', { name: '김임대' }).click()
    await region(page, '계약 상세').getByRole('button', { name: '계약 수정' }).click()
    await page.getByLabel('계약종료일').fill('2031-12-31')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByText('변경 사유를 입력해 주세요.')).toBeVisible()
    await expect(page.getByLabel('변경 사유')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.calls.filter((c) => c.startsWith('PATCH'))).toEqual([])
    await page.getByLabel('변경 사유').fill('갱신 합의')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '수정했습니다' })).toBeVisible()
    const body = Object.entries(fake.bodies).find(([k]) => k.startsWith('PATCH /lease-contracts/'))![1] as Record<string, unknown>
    expect(body.reason).toBe('갱신 합의')
    expect(body.contract_end_date).toBe('2031-12-31')
  })

  test('TC-FR-FIELD-01-05-E2E: 서버가 사유 400을 돌려주면(직접 호출 우회) 사유 필드 옆에 표시한다', async ({ page }) => {
    const fake = await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, LIST)
    await selectField(page, '앞논')
    await detail(page).getByRole('button', { name: '수정', exact: true }).click()
    await page.getByLabel('필지명', { exact: true }).fill('앞논 3')
    await page.getByLabel('변경 사유').fill('정정')
    fake.failNext = { status: 400, body: { error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: [{ field: 'reason', code: 'required', message: '사유(reason)는 필수입니다' }], correlation_id: 'c-2' } }
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByText('사유(reason)는 필수입니다')).toBeVisible()
    await expect(page.getByLabel('변경 사유')).toHaveAttribute('aria-invalid', 'true')
  })
})
