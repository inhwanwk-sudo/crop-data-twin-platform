// @trace FR-WORK-01 FR-WORK-02 FR-WORK-03 FR-WORK-05 FR-PLAN-03 FR-AUTH-04
// SCR-WORK-M-01 작업일지 빠른입력 (mobile, route /m/work/new, PD-35). MOCK MODE: the work-log sync API, the plan API, /auth/me and
// /nav-menu-items are faked at the network boundary (support/fakeWork.ts); "today" = 2027-05-10 (page.clock.setFixedTime).
// Runs in both Playwright projects (390x844 touch and 1280x800); the screen is one column on both.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, C2, EQ_TRACTOR, P1, TODAY, WC1, WC2, type RoleCode } from './support/fakeWork'
import { JPEG, NEW, blank, bytes, enter, fillMinimum, formReady, openSection, outboxRows } from './support/helpers'

const saveButton = (page: Page) => page.getByRole('button', { name: /^(저장|임시저장)$/ })
const status = (page: Page) => page.getByRole('status').filter({ hasText: /저장|전송|검토/ })

test.describe('SCR-WORK-M-01 작업일지 빠른입력', () => {
  test('TC-FR-WORK-01-04-E2E: 화면 흐름 — SCR-WORK-M-01 진입 → 작형·작업코드 선택 → 저장 → 서버 등록 완료 안내', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await expect(page.locator('#main-content').getByText('무안 영농조합 1농장')).toBeVisible() // 작형 맥락 헤더
    // The work date defaults to today; the worker only sees the cycles assigned to him.
    await expect(page.getByLabel('작업일')).toHaveValue(TODAY)
    await expect(page.getByLabel('작형').locator('option')).toContainText([C1, C2])
    await fillMinimum(page, C1, WC1)
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    // Exactly one request, a one-item batch with the client id and no price.
    expect(fake.syncBodies).toHaveLength(1)
    expect(fake.syncBodies[0]).toHaveLength(1)
    expect(fake.syncBodies[0][0]).toMatchObject({ crop_cycle_id: C1, work_code_id: WC1, log_date: TODAY, is_exception_work: false })
    expect(typeof fake.syncBodies[0][0].client_temp_id).toBe('string')
    expect(fake.logs).toHaveLength(1)
    // The saved record appears in the list at once with its sync state.
    const recent = page.getByRole('region', { name: '최근 기록' })
    await expect(recent).toContainText('파종')
    await expect(recent).toContainText('동기화 완료')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-01-04-E2E (plan): 계획 선택 상태로 열면 작형·작업코드·단위가 채워지고 저장하면 계획이 완료된다', async ({ page }) => {
    const fake = await enter(page, `${NEW}?plan_id=${P1}`)
    await formReady(page)
    await expect(page.getByLabel('작형')).toHaveValue(C1)
    await expect(page.getByLabel('작업코드')).toHaveValue(WC1)
    await expect(page.getByLabel('작업계획')).toHaveValue(P1)
    await expect(page.getByLabel('단위')).toHaveValue('kg')
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    expect(fake.syncBodies[0][0]).toMatchObject({ work_plan_id: P1, complete_plan: true, crop_cycle_id: C1, work_code_id: WC1 })
    expect(fake.plans.find((p) => p.work_plan_id === P1)?.status).toBe('COMPLETED')
  })

  test('TC-FR-WORK-01-04-E2E (errors): 필수 누락은 필드 아래에 안내하고 요청하지 않으며, 서버 field_errors도 필드 아래에 표시한다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await saveButton(page).click()
    await expect(page.getByText('작형을 선택해 주세요')).toBeVisible()
    await expect(page.getByText('작업코드를 선택해 주세요')).toBeVisible()
    expect(fake.syncCalls).toBe(0)
    // Server-side validation (a rule the screen does not know): shown under the field, the input stays, and a re-save reuses the id.
    await fillMinimum(page, C1, WC1)
    fake.itemErrors = {}
    await page.getByLabel('작업량').fill('5')
    await page.getByLabel('단위').fill('kg')
    await page.route('**/api/v1/work-logs/sync', async (route) => {
      const items = route.request().postDataJSON().items as Array<{ client_temp_id: string }>
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ results: [{ index: 0, client_temp_id: items[0].client_temp_id, status: 'ERROR', error: { status_code: 400, error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: [{ field: 'actual_qty', code: 'le', message: '작업량이 너무 큽니다' }] } }], summary: { total: 1, synced: 0, duplicate: 0, conflict: 0, error: 1 } }),
      })
    })
    await saveButton(page).click()
    await expect(page.getByText('작업량이 너무 큽니다')).toBeVisible()
    await expect(page.getByLabel('작업량')).toHaveValue('5')
    const rows = await outboxRows(page)
    expect(rows).toHaveLength(1)
    expect(rows[0]).toMatchObject({ status: 'SYNC_FAILED', failure_kind: 'VALIDATION' })
  })

  test('TC-FR-WORK-01-08-E2E: 모바일 작업일지 입력(1분 이내 목표) — 작형 확인 → 작업코드 → 저장 3단계, 소요 시간·단계 수 기록', async ({ page }, testInfo) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    const t0 = Date.now()
    let steps = 0
    await page.getByLabel('작형').selectOption(C1) // 1. 작형 확인
    steps += 1
    await page.getByLabel('작업코드').selectOption(WC2) // 2. 작업코드
    steps += 1
    await saveButton(page).click() // 3. 저장
    steps += 1
    await expect(status(page)).toContainText('저장되었습니다')
    const ms = Date.now() - t0
    testInfo.annotations.push({ type: 'NFR-WORK-01', description: `steps=${steps} elapsed_ms=${ms} (limit 60000)` })
    expect(steps).toBe(3)
    expect(ms).toBeLessThan(60_000)
    await expect(page.getByRole('region', { name: '최근 기록' })).toContainText('시비')
    expect(fake.logs).toHaveLength(1)
    // The spec's touch rules: targets >= 44 px, body text >= 16 px.
    const small = await page.evaluate(() => {
      const bad: string[] = []
      for (const el of document.querySelectorAll<HTMLElement>('#main-content button, #main-content a, #main-content select, #main-content input:not([type=checkbox]):not([type=file])')) {
        const r = el.getBoundingClientRect()
        if (r.width === 0 || r.height === 0) continue
        if (r.height < 44) bad.push(`${el.tagName}:${(el.textContent ?? el.getAttribute('aria-label') ?? '').trim().slice(0, 20)}:${Math.round(r.height)}`)
      }
      const fonts = [...document.querySelectorAll<HTMLElement>('#main-content label, #main-content p, #main-content select, #main-content input, #main-content button')]
        .filter((e) => e.getBoundingClientRect().height > 0 && parseFloat(getComputedStyle(e).fontSize) < 16)
        .map((e) => e.tagName + ':' + (e.textContent ?? '').trim().slice(0, 15))
      return { bad, fonts }
    })
    expect(small.bad).toEqual([])
    expect(small.fonts).toEqual([])
  })

  test('TC-FR-WORK-02-04-E2E: 화면 흐름 — 작업량·메모·자재·인력·장비·사진을 한 번에 기록하고 사진은 일지 등록 뒤 올라간다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await page.getByLabel('작업량').fill('12.5')
    await page.getByLabel('단위').fill('a')
    await page.getByLabel('작업 내용(메모)').fill('논두렁 정리')

    await openSection(page, /자재/)
    await page.getByRole('button', { name: '자재 추가' }).click()
    const mat = page.getByRole('group', { name: '자재 1' })
    await mat.getByLabel('자재 유형').selectOption('FERTILIZER')
    await mat.getByLabel('자재명').fill('요소비료')
    await mat.getByLabel('수량').fill('2.5')
    await mat.getByLabel('단위').fill('kg')

    await openSection(page, /인력/)
    await page.getByRole('button', { name: '인력 추가' }).click()
    const lab = page.getByRole('group', { name: '인력 1' })
    await lab.getByLabel('인력 구분').selectOption('HIRED')
    await expect(lab.getByLabel('유급')).toBeChecked() // hired labor is paid by default
    await lab.getByLabel('투입 단위').selectOption('DAYS')
    await lab.getByLabel('투입량').fill('2')

    await openSection(page, /장비/)
    await page.getByRole('button', { name: '장비 추가' }).click()
    const eq = page.getByRole('group', { name: '장비 1' })
    await expect(eq.getByLabel('장비 코드').locator('option')).toContainText(['트랙터', '콤바인'])
    await eq.getByLabel('장비 코드').selectOption(EQ_TRACTOR)
    await eq.getByLabel('사용 시간(시간)').fill('1.5')

    await openSection(page, /사진/)
    await page.getByLabel('사진 촬영·선택').setInputFiles([JPEG('a.jpg'), JPEG('b.jpg')])
    await expect(page.getByRole('list', { name: '첨부 사진' }).getByRole('listitem')).toHaveCount(2)
    await expect(page.getByText('2/5장')).toBeVisible()

    // No price / rate / amount field anywhere on the screen (FR-AUTH-04: not even for the farm owner on this screen).
    const text = await page.locator('#main-content').innerText()
    expect(text).not.toMatch(/단가|금액|일당|가격|판매|입금|손익|수익/)

    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    expect(fake.syncBodies).toHaveLength(1)
    const item = fake.syncBodies[0][0] as any
    expect(item).toMatchObject({ actual_qty: 12.5, actual_unit: 'a', details: '논두렁 정리' })
    expect(item.materials).toEqual([{ client_temp_id: expect.any(String), material_type: 'FERTILIZER', material_name: '요소비료', quantity: 2.5, unit: 'kg', unit_price_type: 'STANDARD' }])
    expect(item.labor).toEqual([{ client_temp_id: expect.any(String), labor_type: 'HIRED', paid_yn: true, work_days: 2 }])
    expect(item.equipment).toEqual([{ client_temp_id: expect.any(String), equipment_code_id: EQ_TRACTOR, ownership_type: 'OWNED', usage_hours: 1.5 }])
    expect(fake.moneyKeysSeen).toEqual([])
    // The photos are a separate request per file, after the log exists, channel MOBILE.
    await expect.poll(() => fake.photoCalls).toBe(2)
    expect(fake.logs[0].photos.map((p) => p.channel)).toEqual(['MOBILE', 'MOBILE'])
    await expect(page.getByRole('region', { name: '최근 기록' })).toContainText('사진 2장 업로드 완료')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-02-04-E2E (photo rules): 사진은 6장째와 10MB 초과를 저장 전에 막고 안내한다', async ({ page }) => {
    await enter(page, NEW)
    await formReady(page)
    await openSection(page, /사진/)
    const input = page.getByLabel('사진 촬영·선택')
    await input.setInputFiles([JPEG('1.jpg'), JPEG('2.jpg'), JPEG('3.jpg'), JPEG('4.jpg'), JPEG('5.jpg')])
    await expect(page.getByText('5/5장')).toBeVisible()
    await input.setInputFiles([JPEG('6.jpg')])
    await expect(page.getByRole('alert').filter({ hasText: '사진은 최대 5장' })).toBeVisible()
    await expect(page.getByRole('list', { name: '첨부 사진' }).getByRole('listitem')).toHaveCount(5)
    await page.getByRole('button', { name: '사진 5 행 제거' }).click()
    await input.setInputFiles([{ name: 'big.jpg', mimeType: 'image/jpeg', buffer: blank(10 * 1024 * 1024 + 1) }])
    await expect(page.getByRole('alert').filter({ hasText: '10MB' })).toBeVisible()
    await input.setInputFiles([{ name: 'doc.gif', mimeType: 'image/gif', buffer: bytes('gif') }])
    await expect(page.getByRole('alert').filter({ hasText: 'jpeg·png·heic' })).toBeVisible()
    await expect(page.getByRole('list', { name: '첨부 사진' }).getByRole('listitem')).toHaveCount(4)
  })

  test('TC-FR-WORK-02-04-E2E (exception): 예외 작업을 체크하면 계획 선택이 비활성화되고 계획 없이 저장된다', async ({ page }) => {
    const fake = await enter(page, `${NEW}?plan_id=${P1}`)
    await formReady(page)
    await expect(page.getByLabel('작업계획')).toHaveValue(P1)
    await page.getByLabel('계획에 없는 작업(예외 작업)').check()
    await expect(page.getByLabel('작업계획')).toBeDisabled()
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    expect(fake.syncBodies[0][0]).toMatchObject({ is_exception_work: true, complete_plan: false })
    expect(fake.syncBodies[0][0]).not.toHaveProperty('work_plan_id')
    expect(fake.plans.find((p) => p.work_plan_id === P1)?.status).toBe('PLANNED')
  })

  test('TC-FR-WORK-05-03-E2E: 화면 흐름 — 계획과 일지 연결: 계획을 고르면 목표량이 보이고 실적 입력 시 달성률이 표시된다 (SCR-WORK-01 PC 부분은 WO-224)', async ({ page }) => {
    const fake = await enter(page, `${NEW}?plan_id=${P1}`)
    await formReady(page)
    await expect(page.getByLabel('작업계획')).toHaveValue(P1)
    await page.getByLabel('작업량').fill('80')
    const cmp = page.getByRole('region', { name: '계획 대비 실적' })
    await expect(cmp).toContainText('계획 100 kg')
    await expect(cmp).toContainText('실적 80 kg')
    await expect(cmp).toContainText('달성률 80%')
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    expect(fake.syncBodies[0][0]).toMatchObject({ work_plan_id: P1, actual_qty: 80, actual_unit: 'kg' })
  })

  test('TC-FR-WORK-05-07-E2E: 계획 대비 실적 화면 — 계획량·실적량·달성률 표시 (모바일 입력 화면 기준)', async ({ page }) => {
    await enter(page, `${NEW}?plan_id=${P1}`)
    await formReady(page)
    const cmp = page.getByRole('region', { name: '계획 대비 실적' })
    await expect(cmp).toContainText('계획 100 kg')
    await expect(cmp).toContainText('실적을 입력하면 달성률이 표시됩니다')
    await page.getByLabel('작업량').fill('125')
    await expect(cmp).toContainText('달성률 125%')
  })
})

const WORKERS: Array<{ role: RoleCode; allowed: boolean }> = [
  { role: 'FARM_OWNER', allowed: true },
  { role: 'FARM_MANAGER', allowed: true },
  { role: 'FIELD_WORKER', allowed: true },
  { role: 'SALES_MANAGER', allowed: false },
  { role: 'ACCOUNT_MANAGER', allowed: false },
  { role: 'CONSULTANT', allowed: false },
  { role: 'SYS_ADMIN', allowed: false },
]

/** One role per test case (QA-D-063, WO-231): the assertions are those of the former 7-role loop, applied to one role each. */
async function roleCheck(page: Page, url: string, heading: string, { role, allowed }: { role: RoleCode; allowed: boolean }) {
  const fake = await enter(page, url, { role })
  if (allowed) {
    await expect(page.getByRole('heading', { level: 1, name: heading }), role).toBeVisible()
    // No sensitive money element for any role on this screen, and none was requested.
    const text = await page.locator('#main-content').innerText()
    expect(text, role).not.toMatch(/판매\s*단가|입금|손익|순이익|수익률|단가|금액/)
    expect(fake.urls.filter((u) => /sales|settlement|profit|payment|cost/.test(u)), role).toEqual([])
    expect(fake.moneyKeysSeen, role).toEqual([])
  } else {
    await expect(page.getByRole('heading', { level: 1, name: heading }), role).toHaveCount(0)
    await expect(page).toHaveURL(/\/forbidden/)
  }
}

test.describe('화면 권한 (ROLE)', () => {
  for (const id of ['01-05', '02-05', '03-05']) {
    for (const w of WORKERS) {
      test(`TC-FR-WORK-${id}-E2E [${w.role}]: 화면 권한 — FO·FM·FW 만 SCR-WORK-M-01 에 들어갈 수 있고 나머지 역할은 직접 URL 도 차단, 금액 요소 없음`, async ({ page }) => {
        await roleCheck(page, NEW, '작업일지 입력', w)
      })
    }
  }
  for (const w of WORKERS) {
    test(`TC-FR-WORK-04-05-E2E [${w.role}]: 화면 권한 — SCR-WORK-M-02 도 같은 규칙(본인 항목만, 권한 없는 역할 차단)`, async ({ page }) => {
      await roleCheck(page, '/m/work/conflicts', '동기화 상태·충돌 확인', w)
    })
    test(`TC-FR-WORK-05-04-E2E [${w.role}]: 화면 권한 — 계획 연결 입력도 같은 규칙, 권한 없는 역할은 계획 링크로도 진입 불가`, async ({ page }) => {
      await roleCheck(page, `${NEW}?plan_id=${P1}`, '작업일지 입력', w)
    })
  }

  test('TC-FR-WORK-02-05-E2E: 화면 권한 — 자재·인력·장비 구간은 해당 CREATE 권한이 있을 때만 보인다(없으면 비노출), 금액 입력란은 어떤 역할에도 없다', async ({ page }) => {
    const base = ['WORK_LOG_CREATE', 'WORK_PLAN_VIEW', 'CROP_CYCLE_VIEW', 'CODE_MASTER_VIEW']
    const fake = await enter(page, NEW, { role: 'FIELD_WORKER', permissions: [...base, 'MATERIAL_CREATE'] })
    await formReady(page)
    await expect(page.locator('summary', { hasText: /자재/ })).toBeVisible()
    await expect(page.locator('summary', { hasText: /인력/ })).toHaveCount(0)
    await expect(page.locator('summary', { hasText: /장비/ })).toHaveCount(0)
    await expect(page.locator('summary', { hasText: /사진/ })).toBeVisible() // WORK_LOG_CREATE
    expect(fake.moneyKeysSeen).toEqual([])
    // Without WORK_PLAN_VIEW there is no plan list: the plan select is hidden, the rest still works.
    await page.unrouteAll({ behavior: 'ignoreErrors' })
    await page.context().clearCookies()
    await page.goto('/login')
    await enter(page, NEW, { role: 'FIELD_WORKER', permissions: ['WORK_LOG_CREATE', 'CROP_CYCLE_VIEW', 'CODE_MASTER_VIEW', 'LABOR_CREATE', 'EQUIPMENT_CREATE'] })
    await formReady(page)
    await expect(page.getByLabel('작업계획')).toHaveCount(0)
    await expect(page.locator('summary', { hasText: /인력/ })).toBeVisible()
    await expect(page.locator('summary', { hasText: /장비/ })).toBeVisible()
    await expect(page.locator('summary', { hasText: /자재/ })).toHaveCount(0)
  })

  test('TC-FR-WORK-02-05-E2E (FM proxy entry): 농장 관리자도 같은 화면으로 대리 입력하고 모든 구간을 본다', async ({ page }) => {
    const fake = await enter(page, NEW, { role: 'FARM_MANAGER' })
    await formReady(page)
    for (const s of [/자재/, /인력/, /장비/, /사진/]) await expect(page.locator('summary', { hasText: s })).toBeVisible()
    await fillMinimum(page, C1, WC1)
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    expect(fake.logs).toHaveLength(1)
    expect(fake.moneyKeysSeen).toEqual([])
  })
})
