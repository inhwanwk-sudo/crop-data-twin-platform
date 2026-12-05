// @trace FR-MASTER-01 FR-MASTER-04 FR-MASTER-05 FR-MASTER-06 FR-MASTER-07 FR-MASTER-08 FR-MASTER-10
// SCR-MASTER-01 (코드 관리) and SCR-MASTER-03 (표준작업코드) screen flows. MOCK MODE: the master-data API and /auth/me are
// faked at the network boundary (master/support/masterFake.ts, WO-101 behaviour); login uses the in-repo mock auth adapter.
// Case rows are the PD-17 re-targeted ones of docs/traceability/test_cases.csv.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { CODES_URL, WORK_CODES_URL, dataRows, expectOnScreen, openScreen, selectCategory } from './support/helpers'
import { installMasterFake } from './support/masterFake'

const status = (page: import('@playwright/test').Page) => page.locator('.master-status')

test.describe('SCR-MASTER-01 / SCR-MASTER-03 flows', () => {
  test('TC-FR-MASTER-01-20-E2E: 화면 흐름 — SCR-MASTER-01, SCR-MASTER-03 (목록 → 등록 → 오류 → 작업코드 등록)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'FARM_OWNER' })
    await openScreen(page, CODES_URL)
    await expectOnScreen(page, CODES_URL, '기준정보 코드 관리')

    // 대분류 tab: 12 seeded categories with code, name and in-use flag.
    await expect(page.getByRole('tab', { name: '대분류 관리' })).toHaveAttribute('aria-selected', 'true')
    await expect(dataRows(page)).toHaveCount(12)
    await expect(page.getByRole('columnheader', { name: '대분류 코드' })).toBeAttached()
    await expect(page.getByRole('columnheader', { name: '대분류 명칭' })).toBeAttached()

    // 상세코드 tab: a category must be chosen first; the add button explains why it is disabled until then.
    await page.getByRole('tab', { name: '상세코드 관리' }).click()
    await expect(page.getByRole('button', { name: '상세코드 추가' })).toBeDisabled()
    await expect(page.getByText('대분류를 먼저 선택해 주세요.').first()).toBeVisible()
    await selectCategory(page, 'CROP_CATEGORY')
    await expect(dataRows(page)).toHaveCount(3)

    await page.getByRole('button', { name: '상세코드 추가' }).click()
    const save = page.getByRole('button', { name: '저장', exact: true })
    await save.click()
    await expect(page.getByLabel('상세코드', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByLabel('상세코드명')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.writes).toHaveLength(0)

    await page.getByLabel('상세코드', { exact: true }).fill('PULSE')
    await page.getByLabel('상세코드명').fill('두류')
    await save.click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(dataRows(page)).toHaveCount(4)
    const created = fake.writes.find((w) => w.call === 'POST /code-details')!
    expect(created.body).toMatchObject({ detail_code: 'PULSE', detail_name: '두류' })
    expect(created.body).not.toHaveProperty('review_status')

    // Duplicate code: the server field error is shown under the field (standard error model).
    await page.getByRole('button', { name: '상세코드 추가' }).click()
    await page.getByLabel('상세코드', { exact: true }).fill('PULSE')
    await page.getByLabel('상세코드명').fill('두류 2')
    await save.click()
    await expect(page.getByLabel('상세코드', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText('이미 등록된 값입니다').first()).toBeVisible()
    await page.getByRole('button', { name: '취소', exact: true }).click()

    // SCR-MASTER-03: 표준작업코드.
    await page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '작업코드' }).click()
    await expectOnScreen(page, WORK_CODES_URL, '표준작업코드 관리')
    await expect(dataRows(page)).toHaveCount(2)
    await page.getByRole('button', { name: '작업코드 추가' }).click()
    await save.click()
    for (const l of ['작업코드', '작업명', '작업영역', '생육단계']) await expect(page.getByLabel(l, { exact: true })).toHaveAttribute('aria-invalid', 'true')
    await page.getByLabel('작업코드', { exact: true }).fill('WC_WEEDING')
    await page.getByLabel('작업명').fill('논둑 제초')
    await page.getByLabel('작업영역').selectOption({ label: '제초' })
    await page.getByLabel('생육단계').selectOption({ label: '분얼기' })
    await save.click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(page.getByRole('row', { name: /WC_WEEDING/ })).toContainText('제초')
    expect(fake.writes.find((w) => w.call === 'POST /work-codes')!.body).toMatchObject({ work_code: 'WC_WEEDING', work_name: '논둑 제초' })

    // Edit + deactivate (reason required) + failure message.
    await page.getByRole('row', { name: /WC_WEEDING/ }).getByRole('button', { name: /WC_WEEDING/ }).click()
    await page.getByRole('button', { name: '수정', exact: true }).click()
    await page.getByLabel('작업명').fill('논둑 제초(1차)')
    fake.failNext = { status: 409, body: { error_code: 'INVALID_STATE_TRANSITION', message: '작업계획·작업일지가 쓰는 작업코드의 값은 변경할 수 없습니다.', field_errors: [], correlation_id: 'c-1' } }
    await save.click()
    await expect(page.getByRole('alert')).toContainText('작업계획·작업일지가 쓰는 작업코드')
    await save.click()
    await expect(status(page)).toContainText('수정했습니다')
    await page.getByRole('button', { name: '사용 중지', exact: true }).click()
    const dialog = page.getByRole('dialog', { name: /사용 중지/ })
    await dialog.getByRole('button', { name: '사용 중지' }).click()
    await expect(dialog.getByLabel('사유')).toHaveAttribute('aria-invalid', 'true')
    await dialog.getByLabel('사유').fill('중복 정리')
    await dialog.getByRole('button', { name: '사용 중지' }).click()
    await expect(status(page)).toContainText('사용 중지했습니다')
    await expect(page.getByRole('row', { name: /WC_WEEDING/ })).toHaveCount(0)
    expect(fake.writes.find((w) => w.call.startsWith('PATCH /work-codes') && w.body.is_active === false)!.body).toMatchObject({ is_active: false, reason: '중복 정리' })
    expect(fake.calls.some((c) => c.startsWith('DELETE'))).toBe(false)

    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MASTER-01-25-E2E: 코드 관리 화면에서 등록→수정→사용중지 (SCR-MASTER-01/02, 사용중지 행은 신규 선택 목록에서 제외·이력에는 남음)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'FARM_OWNER' })
    await openScreen(page, CODES_URL)
    await selectCategory(page, 'WORK_AREA')
    await expect(dataRows(page)).toHaveCount(15)

    // 등록
    await page.getByRole('button', { name: '상세코드 추가' }).click()
    await page.getByLabel('상세코드', { exact: true }).fill('SPRAY')
    await page.getByLabel('상세코드명').fill('방제 보조')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(page.getByRole('row', { name: /SPRAY/ })).toContainText('잠정')

    // 수정 (이름)
    await page.getByRole('row', { name: /SPRAY/ }).getByRole('button', { name: /SPRAY/ }).click()
    await page.getByRole('button', { name: '수정', exact: true }).click()
    await page.getByLabel('상세코드명').fill('방제 보조 작업')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('수정했습니다')
    await expect(page.getByRole('row', { name: /SPRAY/ })).toContainText('방제 보조 작업')
    const patch = fake.writes.find((w) => w.call.startsWith('PATCH /code-details'))!
    expect(patch.body).toEqual({ detail_name: '방제 보조 작업' })

    // 사용 중지(사유 필수)
    await page.getByRole('button', { name: '사용 중지', exact: true }).click()
    const dialog = page.getByRole('dialog', { name: /사용 중지/ })
    await dialog.getByLabel('사유').fill('폐지된 작업')
    await dialog.getByRole('button', { name: '사용 중지' }).click()
    await expect(status(page)).toContainText('사용 중지했습니다')
    await expect(page.getByRole('row', { name: /SPRAY/ })).toHaveCount(0) // gone from the usable list
    await expect(dataRows(page)).toHaveCount(15)

    // ...but the record and its history remain.
    await page.getByLabel('사용 중지 항목 포함').check()
    const row = page.getByRole('row', { name: /SPRAY/ })
    await expect(row).toContainText('사용 중지')
    await row.getByRole('button', { name: /SPRAY/ }).click()
    const history = page.getByRole('region', { name: '변경 이력' })
    await expect(history).toContainText('등록')
    await expect(history).toContainText('수정')
    await expect(history).toContainText('사용 중지')
    await expect(history).toContainText('폐지된 작업')
    await expect(page.getByRole('button', { name: '수정', exact: true })).toHaveCount(0) // 사용 중지 rows cannot be edited

    // New-input pick lists (work-code form) no longer offer it, while an active one is still there.
    await page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '작업코드' }).click()
    await page.getByRole('button', { name: '작업코드 추가' }).click()
    const options = page.getByLabel('작업영역')
    await expect(options.locator('option', { hasText: '방제 보조 작업' })).toHaveCount(0)
    await expect(options.locator('option', { hasText: '이앙' })).toHaveCount(1)
    expect(fake.calls.some((c) => c.startsWith('DELETE'))).toBe(false)

    // SCR-MASTER-02: the same pattern for a crop (등록 → 수정 → 사용 종료).
    await page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '작물·품종' }).click()
    await expect(page.getByRole('heading', { level: 1, name: '작물·품종 관리' })).toBeVisible()
    await page.getByRole('button', { name: '작물 추가' }).click()
    await page.getByLabel('작물코드').fill('RICE')
    await page.getByLabel('작물명').fill('쌀')
    await page.getByLabel('작물 대분류').selectOption({ label: '식량작물' })
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByText('이미 등록된 값입니다').first()).toBeVisible() // RICE is seeded
    await page.getByRole('button', { name: '취소', exact: true }).click()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MASTER-06-04-E2E: 화면 흐름 — SCR-MASTER-01 (대분류 1 : 상세코드 N, 소속 대분류는 읽기 전용으로 자동 전달)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'FARM_OWNER' })
    await openScreen(page, CODES_URL)
    await selectCategory(page, 'WORK_AREA')
    await expect(dataRows(page)).toHaveCount(15)
    await expect(page.getByRole('row', { name: /LAND_PREP/ })).toBeVisible()
    await page.getByLabel('대분류', { exact: true }).selectOption({ label: '벼 생육단계 (GROWTH_STAGE)' })
    await expect(dataRows(page)).toHaveCount(10)
    await expect(page.getByRole('row', { name: /육묘기/ })).toBeVisible()
    await expect(page.getByRole('row', { name: /LAND_PREP/ })).toHaveCount(0) // a WORK_AREA code is not in this category

    await page.getByRole('row', { name: /육묘기/ }).getByRole('button').click()
    const panel = page.getByRole('region', { name: '상세코드 상세' })
    await expect(panel).toContainText('소속 대분류')
    await expect(panel).toContainText('GROWTH_STAGE')

    await page.getByRole('button', { name: '상세코드 추가' }).click()
    // The category is context, not an input: shown as read-only text and sent automatically.
    await expect(page.getByRole('textbox', { name: '소속 대분류' })).toHaveCount(0)
    await expect(page.getByRole('combobox', { name: '소속 대분류' })).toHaveCount(0)
    await expect(page.getByText('소속 대분류').first()).toBeVisible()
    await page.getByLabel('상세코드', { exact: true }).fill('TEST_STAGE')
    await page.getByLabel('상세코드명').fill('시험기')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('등록했습니다')
    const growth = fake.cats.find((c) => c.category_group === 'GROWTH_STAGE')!
    expect(fake.writes.find((w) => w.call === 'POST /code-details')!.body.category_id).toBe(growth.category_id)
    await expect(dataRows(page)).toHaveCount(11)
  })

  test('TC-FR-MASTER-06-07-E2E: 코드 관리 화면에서 대분류 선택 후 상세코드 목록 표시 (parent_detail_id 계층은 들여쓰기)', async ({ page }) => {
    await installMasterFake(page, { role: 'FARM_MANAGER' })
    await openScreen(page, CODES_URL)
    await selectCategory(page, 'COST_CATEGORY')
    await expect(dataRows(page)).toHaveCount(14)
    const parent = page.getByRole('row', { name: /MATERIAL\b/ }).first()
    await expect(parent).toHaveAttribute('data-depth', '0')
    const child = page.getByRole('row', { name: /FERTILIZER/ })
    await expect(child).toHaveAttribute('data-depth', '1')
    // children follow their parent directly
    const order = await dataRows(page).evaluateAll((rs) => rs.map((r) => `${r.getAttribute('data-depth')}:${r.querySelector('button')?.textContent?.trim()}`))
    const iParent = order.findIndex((s) => s.endsWith(':MATERIAL'))
    expect(order[iParent + 1]).toMatch(/^1:/)
    const indentLeft = async (loc: import('@playwright/test').Locator) => (await loc.locator('td').first().evaluate((el) => parseFloat(getComputedStyle(el.querySelector('.master-indent')!).paddingLeft)))
    expect(await indentLeft(child)).toBeGreaterThan(await indentLeft(parent))

    await selectCategory(page, 'EQUIPMENT_TYPE')
    await expect(dataRows(page)).toHaveCount(9)
    await expect(dataRows(page).locator(':scope[data-depth="1"]')).toHaveCount(7)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MASTER-04-04-E2E: 화면 흐름 — SCR-MASTER-01 (기준정보 변경 이력 조회)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'FARM_OWNER' })
    await openScreen(page, CODES_URL)
    await selectCategory(page, 'CULTIVATION_TYPE')
    await page.getByRole('row', { name: /TRANSPLANT_GENERAL/ }).getByRole('button', { name: /TRANSPLANT_GENERAL/ }).click()
    await page.getByRole('button', { name: '수정', exact: true }).click()
    await page.getByLabel('상세코드명').fill('일반 이앙')
    await page.getByLabel('검토상태').selectOption({ label: '검토됨' })
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('수정했습니다')
    const history = page.getByRole('region', { name: '변경 이력' })
    await expect(history).toContainText('수정')
    await expect(history).toContainText('상세코드명: 일반이앙 → 일반 이앙')
    await expect(history).toContainText('검토상태: 잠정 → 검토됨')
    expect(fake.calls).toContain(`GET /code-details/${(fake.details.find((d) => d.detail_code === 'TRANSPLANT_GENERAL') as { detail_id: string }).detail_id}/history`)
    // A code with no recorded change says so instead of an empty box.
    await page.getByRole('row', { name: /DIRECT_DRY/ }).getByRole('button', { name: /DIRECT_DRY/ }).click()
    await expect(page.getByRole('region', { name: '변경 이력' })).toContainText('기록된 변경 이력이 없습니다')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MASTER-05-04-E2E: 화면 흐름 — SCR-MASTER-01 (상세코드 값은 불변, 표시명만 수정, 사용 중지 후에도 이력 유지)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'SYS_ADMIN' })
    await openScreen(page, CODES_URL)
    await selectCategory(page, 'COST_CATEGORY')
    await page.getByRole('row', { name: /PACKAGING/ }).getByRole('button', { name: /PACKAGING/ }).click()
    await page.getByRole('button', { name: '수정', exact: true }).click()
    const code = page.getByLabel('상세코드', { exact: true })
    await expect(code).toHaveValue('PACKAGING')
    await expect(code).toHaveAttribute('readonly', '')
    await expect(page.getByText('상세코드는 변경할 수 없습니다').first()).toBeVisible()
    await page.getByLabel('상세코드명').fill('포장·라벨비')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('수정했습니다')
    // New display name, same code in the list; the request carried the name only.
    await expect(page.getByRole('row', { name: /PACKAGING/ })).toContainText('포장·라벨비')
    expect(fake.writes.find((w) => w.call.startsWith('PATCH /code-details'))!.body).toEqual({ detail_name: '포장·라벨비' })
    // The history still names the old value.
    await expect(page.getByRole('region', { name: '변경 이력' })).toContainText('포장비 → 포장·라벨비')
    // 사용 종료 (DEPRECATED) leaves the usable list but stays visible with the toggle.
    await page.getByRole('button', { name: '수정', exact: true }).click()
    await page.getByLabel('검토상태').selectOption({ label: '사용 종료' })
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('수정했습니다')
    await expect(page.getByRole('row', { name: /PACKAGING/ })).toHaveCount(0) // out of the usable list...
    await page.getByLabel('사용 중지 항목 포함').check()
    await expect(page.getByRole('row', { name: /PACKAGING/ })).toContainText('사용 종료') // ...but still there for history
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MASTER-07-09-E2E: 화면 흐름 — SCR-MASTER-01 (대분류 등록·수정, 코드는 불변, 사용여부 변경 사유)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'FARM_OWNER' })
    await openScreen(page, CODES_URL)
    await expect(page.getByRole('tab', { name: '대분류 관리' })).toHaveAttribute('aria-selected', 'true')
    await page.getByRole('button', { name: '대분류 추가' }).click()
    const save = page.getByRole('button', { name: '저장', exact: true })
    await save.click()
    await expect(page.getByLabel('대분류 코드')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByLabel('대분류 명칭')).toHaveAttribute('aria-invalid', 'true')
    expect(fake.writes).toHaveLength(0)
    await page.getByLabel('대분류 코드').fill('FERTILIZER_TYPE')
    await page.getByLabel('대분류 명칭').fill('비료 종류')
    await page.getByLabel('설명').fill('비료 분류 목록')
    await save.click()
    await expect(status(page)).toContainText('등록했습니다')
    expect(fake.writes[0]).toEqual({ call: 'POST /code-categories', body: { category_group: 'FERTILIZER_TYPE', category_code: 'FERTILIZER_TYPE', category_name: '비료 종류', description: '비료 분류 목록' } })
    await expect(dataRows(page)).toHaveCount(13)

    // 수정: the code is locked, name/description/in-use are editable.
    await page.getByRole('row', { name: /FERTILIZER_TYPE/ }).getByRole('button', { name: /FERTILIZER_TYPE/ }).click()
    await page.getByRole('button', { name: '수정', exact: true }).click()
    await expect(page.getByLabel('대분류 코드')).toHaveAttribute('readonly', '')
    await page.getByLabel('대분류 명칭').fill('비료 유형')
    await save.click()
    await expect(status(page)).toContainText('수정했습니다')
    expect(fake.writes[1]).toEqual({ call: expect.stringMatching(/^PATCH \/code-categories\//), body: { category_name: '비료 유형' } })

    // 사용여부 -> 미사용 needs a reason (API rule); then the row shows the flag.
    await page.getByRole('button', { name: '수정', exact: true }).click()
    await page.getByLabel('미사용').check()
    await save.click()
    await expect(page.locator('#f-cat-reason')).toHaveAttribute('aria-invalid', 'true')
    await page.locator('#f-cat-reason').fill('미사용 분류')
    await save.click()
    await expect(page.getByRole('row', { name: /FERTILIZER_TYPE/ })).toContainText('미사용')
    expect(fake.writes[2].body).toEqual({ is_active: false, reason: '미사용 분류' })
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MASTER-08-04-E2E: 화면 흐름 — SCR-MASTER-01 (생육단계 10종·비용항목 14종 조회)', async ({ page }) => {
    await installMasterFake(page, { role: 'SYS_ADMIN' })
    await openScreen(page, CODES_URL)
    await selectCategory(page, 'GROWTH_STAGE')
    await expect(dataRows(page)).toHaveCount(10)
    await expect(page.getByRole('row', { name: /유수형성기/ })).toBeVisible() // added stage
    await expect(page.getByText('정산기')).toHaveCount(0) // excluded: duplicates crop_cycle.status
    await selectCategory(page, 'COST_CATEGORY')
    await expect(dataRows(page)).toHaveCount(14)
    for (const n of ['품질검사비', '포장비', '운송비', '기타비용']) await expect(page.getByRole('row', { name: new RegExp(n) })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MASTER-10-04-E2E: 화면 흐름 — SCR-MASTER-01 (재배방식 4종은 잠정 표시, 하이픈 금지 안내)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'FARM_OWNER' })
    await openScreen(page, CODES_URL)
    await selectCategory(page, 'CULTIVATION_TYPE')
    await expect(dataRows(page)).toHaveCount(4)
    for (const c of ['TRANSPLANT_GENERAL', 'TRANSPLANT_ECO', 'DIRECT_DRY', 'DIRECT_WET']) {
      await expect(page.getByRole('row', { name: new RegExp(c) })).toContainText('잠정')
      await expect(page.getByRole('row', { name: new RegExp(c) })).not.toContainText('승인')
    }
    await expect(page.getByText('현장 검증 전 잠정값').first()).toBeVisible()

    await page.getByRole('button', { name: '상세코드 추가' }).click()
    await expect(page.getByText('하이픈(-)은 사용할 수 없습니다').first()).toBeVisible() // guidance before typing
    await page.getByLabel('상세코드', { exact: true }).fill('DIRECT-SEED')
    await page.getByLabel('상세코드명').fill('직파')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByLabel('상세코드', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    expect(fake.writes).toHaveLength(0)

    // Same guidance when the server answers the 400 field error itself (value passes the client check).
    await page.getByLabel('상세코드', { exact: true }).fill('DIRECT_SEED')
    fake.failNext = { status: 400, body: { error_code: 'VALIDATION_FAILED', message: '하이픈(-)은 사용할 수 없습니다(crop_cycle_id 구성요소, ADR-0159)', field_errors: [{ field: 'detail_code', code: 'hyphen_not_allowed', message: '하이픈(-)은 사용할 수 없습니다(crop_cycle_id 구성요소, ADR-0159)' }], correlation_id: 'c-2' } }
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByLabel('상세코드', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    await expect(page.locator('#f-detail-code-error')).toContainText('crop_cycle_id 구성요소')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(page.getByRole('row', { name: /DIRECT_SEED/ })).toContainText('잠정') // new values start provisional
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})
