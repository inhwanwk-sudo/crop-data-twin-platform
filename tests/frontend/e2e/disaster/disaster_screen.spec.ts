// @trace FR-DISASTER-01 FR-DISASTER-02 FR-DISASTER-04 FR-DISASTER-05 FR-AUTH-04 FR-AUTH-25
// SCR-DISASTER-M-01 재해 발생 입력 (mobile, route /m/disaster/new) and SCR-DISASTER-01 재해 현황·정정·손실 (PC, route /disaster). MOCK MODE: the disaster API, the code lists,
// the crop-cycle list, /auth/me and /nav-menu-items are faked at the network boundary (support/fakeDisaster.ts, shaped like the real WO-404 backend); login uses the
// in-repo mock auth adapter. "Today" = 2027-10-20 (page.clock.setFixedTime). Both Playwright projects run every case (1280x800 and 390x844).
// Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted by WO-416). Role rules are in disaster_role.spec.ts, the unstable-network
// cases in disaster_offline.spec.ts.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { openSidebar, sidebar } from '../menu/support/helpers'
import { C1, C2, D_FLOOD, D_HEAT, D_LODGING, D_TYPHOON, L_CLOSED, L_FLOOD, L_OPEN, ME } from './support/fakeDisaster'
import { LIST, MONEY_KEYS, MONEY_WORDS, TODAY, goInApp, lastList, albumInput, cameraInput, cancels, cause, createPosts, detail, disasterCalls, enter, fillRequired, formReady, listReady, openRow, patches, photoPosts, png, pngs, region, save } from './support/helpers'

const records = (page: Page) => region(page, '재해 기록')
const lossBox = (page: Page) => region(page, '재해 손실 요약')
const lossForm = (page: Page) => page.getByRole('form', { name: '손실액 입력' })
const fixForm = (page: Page) => page.getByRole('form', { name: '재해 정정' })
const endForm = (page: Page) => page.getByRole('form', { name: '재해 종료' })
const cancelForm = (page: Page) => page.getByRole('form', { name: '재해 기록 취소' })
const row = (page: Page, text: string | RegExp) => records(page).getByRole('row', { name: text })
const modal = (page: Page) => page.getByRole('dialog', { name: '증빙 사진' })
const pickCycle = async (page: Page, cycle: string) => {
  await page.getByLabel('작형', { exact: true }).selectOption(cycle)
  await page.getByRole('button', { name: '조회' }).click()
}

test.describe('SCR-DISASTER-M-01 재해 발생 입력 (모바일)', () => {
  test('TC-FR-DISASTER-01-14-E2E: 화면 흐름 — SCR-DISASTER-M-01 (작형·재해유형·피해증상·피해면적·증빙사진 → 저장 → 멀티파트 1건 → 홈 복귀, 금액 필드 없음)', async ({ page }) => {
    const fake = await enter(page, '/m/disaster/new', 'FIELD_WORKER')
    await formReady(page)
    await expect(page.getByLabel('시작일', { exact: true })).toHaveValue(TODAY) // default today
    await expect(page.getByLabel('종료일', { exact: true })).toHaveValue('') // empty = in progress
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await cause(page, '태풍').check()
    await page.getByLabel('피해증상', { exact: true }).selectOption({ label: '도복' })
    await page.getByLabel('피해면적(㎡)', { exact: true }).fill('1200')
    await cameraInput(page).setInputFiles(png('camera-1.png'))
    await albumInput(page).setInputFiles([png('album-1.png'), png('album-2.png')])
    await expect(page.getByText('증빙사진 3/5장')).toBeVisible()
    await expect(page.getByRole('list', { name: '선택한 증빙사진' }).getByRole('listitem')).toHaveCount(3)
    await save(page).click()
    await expect(page.getByRole('status').filter({ hasText: '재해 기록을 저장했습니다' })).toBeVisible()
    await expect(page).toHaveURL(/\/m\/home$/) // back to SCR-HOME-M-01

    const sent = createPosts(fake)
    expect(sent).toHaveLength(1)
    expect(sent[0].body).toMatchObject({ crop_cycle_id: C1, disaster_detail_id: D_TYPHOON, symptom_detail_id: D_LODGING, start_date: TODAY, damaged_area_m2: '1200', channel: 'MOBILE' })
    expect(sent[0].body.end_date ?? '').toBe('') // not filled = in progress
    expect(sent[0].files.map((f) => f.name)).toEqual(['evidence_photos', 'evidence_photos', 'evidence_photos'])
    for (const k of MONEY_KEYS) expect(Object.keys(sent[0].body)).not.toContain(k) // no money field for a field worker
    expect(fake.rows.filter((r) => r.crop_cycle_id === C1 && r.start_date === TODAY && r.created_by === ME)).toHaveLength(1)
  })

  test('TC-FR-DISASTER-01-14-E2E (required): 증빙사진 0장·피해면적 없음은 필드 아래 오류로 막히고 요청이 없다, 6번째 사진은 막힌다(1~5장)', async ({ page }) => {
    const fake = await enter(page, '/m/disaster/new', 'FIELD_WORKER')
    await formReady(page)
    await save(page).click()
    for (const msg of ['작형을 선택해 주세요.', '재해 유형을 선택해 주세요.', '피해면적을 입력해 주세요.', '증빙사진을 1장 이상 첨부해 주세요.']) await expect(page.getByText(msg)).toBeVisible()
    expect(createPosts(fake)).toEqual([])
    const area = page.getByLabel('피해면적(㎡)', { exact: true })
    await expect(area).toHaveAttribute('aria-invalid', 'true')
    expect(await page.locator(`[id="${await area.getAttribute('aria-describedby')}"]`).textContent()).toContain('피해면적을 입력해 주세요.')

    await fillRequired(page, { photos: 5 })
    await expect(page.getByText('증빙사진 5/5장')).toBeVisible()
    await albumInput(page).setInputFiles(pngs(1)) // the 6th
    await expect(page.getByText('증빙사진은 최대 5장까지 첨부할 수 있습니다.')).toBeVisible()
    await expect(page.getByRole('list', { name: '선택한 증빙사진' }).getByRole('listitem')).toHaveCount(5)
    // one photo removed -> a 6th can be added again
    await page.getByRole('button', { name: '사진 5 제외' }).click()
    await expect(page.getByText('증빙사진 4/5장')).toBeVisible()
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    await save(page).click()
    await expect(page).toHaveURL(/\/m\/home$/)
    const sent = createPosts(fake)
    expect(sent).toHaveLength(1)
    expect(sent[0].files).toHaveLength(4)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DISASTER-01-14-E2E (period): 종료일은 시작일 이후, 비우면 진행 중 / 피해면적은 0 이상 숫자 / 시작일은 오늘 이후 불가', async ({ page }) => {
    const fake = await enter(page, '/m/disaster/new', 'FARM_MANAGER')
    await formReady(page)
    await fillRequired(page)
    await page.getByLabel('시작일', { exact: true }).fill('2027-10-10')
    await page.getByLabel('종료일', { exact: true }).fill('2027-10-09')
    await page.getByLabel('종료일', { exact: true }).blur()
    await expect(page.getByText('종료일은 시작일 이후여야 합니다.')).toBeVisible()
    await save(page).click()
    expect(createPosts(fake)).toEqual([])
    await page.getByLabel('종료일', { exact: true }).fill('2027-10-10') // the same day = a one-day disaster
    await expect(page.getByText('종료일은 시작일 이후여야 합니다.')).toHaveCount(0)
    const area = page.getByLabel('피해면적(㎡)', { exact: true })
    await area.fill('-1')
    await area.blur()
    await expect(page.getByText('피해면적은 0 이상이어야 합니다.')).toBeVisible()
    await area.fill('abc')
    await area.blur()
    await expect(page.getByText('피해면적은 숫자로 입력해 주세요.')).toBeVisible()
    await area.fill('0')
    await page.getByLabel('시작일', { exact: true }).fill('2027-10-21')
    await page.getByLabel('시작일', { exact: true }).blur()
    await expect(page.getByText('시작일은 오늘 이후일 수 없습니다.')).toBeVisible()
    await page.getByLabel('시작일', { exact: true }).fill('2027-10-10')
    await save(page).click()
    await expect(page).toHaveURL(/\/m\/home$/)
    const sent = createPosts(fake)
    expect(sent).toHaveLength(1)
    expect(sent[0].body).toMatchObject({ start_date: '2027-10-10', end_date: '2027-10-10', damaged_area_m2: '0' })
  })

  test('TC-FR-DISASTER-04-06-E2E: 화면 흐름 — 재해 유형 5종(원인)과 피해증상(생육장해 소속만)이 따로 선택되고, 같은 요청에 함께 실린다', async ({ page }) => {
    const fake = await enter(page, '/m/disaster/new', 'FARM_OWNER')
    await formReady(page)
    // cause = the five detail codes of DISASTER_TYPE, never a group (WEATHER / GROWTH_DAMAGE); grouped under their group name
    const radios = page.getByRole('radiogroup', { name: '재해유형' }).getByRole('radio')
    await expect(radios).toHaveCount(5)
    expect((await radios.evaluateAll((els) => els.map((e) => (e as HTMLInputElement).labels?.[0]?.textContent?.trim()))).sort()).toEqual(['가뭄', '도복', '침수', '태풍', '폭염'])
    // symptom = only the codes under GROWTH_DAMAGE (a cause such as 태풍 is not a symptom): the select offers 도복 and the empty choice
    const symptom = page.getByLabel('피해증상', { exact: true })
    expect(await symptom.locator('option').allTextContents()).toEqual(['선택 안 함', '도복'])
    await fillRequired(page, { cause: '태풍' })
    await symptom.selectOption({ label: '도복' })
    await save(page).click()
    await expect(page).toHaveURL(/\/m\/home$/)
    expect(createPosts(fake)[0].body).toMatchObject({ disaster_detail_id: D_TYPHOON, symptom_detail_id: D_LODGING })
  })

  test('TC-FR-DISASTER-04-06-E2E (no symptom): 피해증상은 선택 사항 — 고르지 않으면 요청에 증상 필드가 없다', async ({ page }) => {
    const fake = await enter(page, '/m/disaster/new', 'FARM_OWNER')
    await formReady(page)
    await fillRequired(page, { cause: '침수' })
    await save(page).click()
    await expect(page).toHaveURL(/\/m\/home$/)
    const body = createPosts(fake)[0].body
    expect(body.disaster_detail_id).toBe(D_FLOOD)
    expect(body.symptom_detail_id ?? '').toBe('')
  })

  test('TC-FR-DISASTER-05-06-E2E: 화면 흐름 — 대분류(기상재해/생육장해)는 선택지가 아니라 구분 제목이고, 서버 422(대분류·증상 소속 위반)는 해당 필드 옆에 표시된다', async ({ page }) => {
    const fake = await enter(page, '/m/disaster/new', 'FARM_MANAGER')
    await formReady(page)
    const group = page.getByRole('radiogroup', { name: '재해유형' })
    await expect(group.getByText('기상재해', { exact: true })).toBeVisible()
    await expect(group.getByText('생육장해', { exact: true })).toBeVisible()
    await expect(group.getByRole('radio', { name: '기상재해', exact: true })).toHaveCount(0)
    await expect(group.getByRole('radio', { name: '생육장해', exact: true })).toHaveCount(0)
    // the server judges the classification; its 422 lands beside the field and the input stays
    await fillRequired(page, { cause: '폭염' })
    fake.failNext = { status: 422, body: { error_code: 'UNPROCESSABLE', message: '피해증상은 생육장해(GROWTH_DAMAGE) 소속 코드여야 합니다', field_errors: [{ field: 'symptom_detail_id', code: 'not_growth_damage', message: '피해증상은 생육장해(GROWTH_DAMAGE) 소속 코드여야 합니다' }], correlation_id: 'x' } }
    await save(page).click()
    const symptom = page.getByLabel('피해증상', { exact: true })
    await expect(symptom).toHaveAttribute('aria-invalid', 'true')
    await expect(page.locator(`[id="${await symptom.getAttribute('aria-describedby')}"]`)).toContainText('생육장해(GROWTH_DAMAGE) 소속 코드여야 합니다')
    await expect(cause(page, '폭염')).toBeChecked()
    await expect(page.getByLabel('피해면적(㎡)', { exact: true })).toHaveValue('1200')
    await expect(page.getByText('증빙사진 1/5장')).toBeVisible()
    expect(fake.rows.some((r) => r.disaster_detail_id === D_HEAT && r.start_date === TODAY)).toBe(false)
    await save(page).click() // the same input, sent again, is accepted
    await expect(page).toHaveURL(/\/m\/home$/)
    expect(createPosts(fake)).toHaveLength(2)
  })

  test('TC-FR-DISASTER-01-14-E2E (closed): 마감 월 날짜로 저장하면 409 → 재오픈 요청 절차 안내(일반 오류가 아님), 입력 유지', async ({ page }) => {
    const fake = await enter(page, '/m/disaster/new', 'FARM_MANAGER')
    await formReady(page)
    await fillRequired(page, { photos: 2 })
    await page.getByLabel('시작일', { exact: true }).fill('2027-06-10')
    await save(page).click()
    const alert = page.getByRole('alert')
    await expect(alert).toContainText('마감된 월')
    await expect(alert).toContainText('재오픈')
    await expect(alert).not.toContainText('저장하지 못했습니다')
    await expect(page.getByRole('link', { name: '재오픈 요청 작성' }).or(page.getByRole('button', { name: '재오픈 요청 작성' }))).toHaveCount(1)
    await expect(page.getByLabel('피해면적(㎡)', { exact: true })).toHaveValue('1200')
    await expect(page.getByText('증빙사진 2/5장')).toBeVisible()
    expect(fake.rows.some((r) => r.start_date === '2027-06-10')).toBe(false)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DISASTER-01-20-E2E (mobile): 모바일 입력 화면에는 손실추정액 입력칸이 어느 역할에게도 없다(요청에도 없음)', async ({ page }) => {
    const fake = await enter(page, '/m/disaster/new', 'FARM_OWNER')
    await formReady(page)
    await expect(page.getByLabel(/손실/)).toHaveCount(0)
    await expect(page.getByText(MONEY_WORDS)).toHaveCount(0)
    await fillRequired(page)
    await save(page).click()
    await expect(page).toHaveURL(/\/m\/home$/)
    for (const k of MONEY_KEYS) expect(Object.keys(createPosts(fake)[0].body)).not.toContain(k)
  })
})

test.describe('SCR-DISASTER-01 재해 현황·정정·손실 (PC)', () => {
  test('TC-FR-DISASTER-01-14-E2E (list): 화면 흐름 — SCR-DISASTER-01 (Sidebar → 목록 → 진행 중 배지·손실액 미입력 → 행 열기 → 상세 패널), PC에는 생성 버튼이 없다', async ({ page }) => {
    const fake = await enter(page, '/forbidden', 'FARM_MANAGER')
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '재해 관리' }).click()
    await expect(page).toHaveURL(/\/disaster$/)
    await listReady(page)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/disaster-logs'))).toBe(true)
    // newest start date first; the server answer without the cancelled rows
    const dates = await records(page).getByRole('row').locator('td:first-child').allTextContents()
    expect(dates.map((d) => d.trim())).toEqual(['2027-10-05', '2027-10-01', '2027-09-10', '2027-08-01', '2027-07-15', '2027-06-05'])
    for (const c of ['시작일', '재해유형', '피해증상', '기간', '피해면적(㎡)', '손실추정액', '사진', '작성자', '상태']) await expect(records(page).getByRole('columnheader', { name: c, exact: true })).toBeAttached()
    // a disaster without an end date is 'in progress' (badge text, not colour alone), a loss not yet entered is marked
    await expect(row(page, /2027-09-10/)).toContainText('진행 중')
    await expect(row(page, /2027-09-10/)).toContainText('미입력')
    await expect(row(page, /2027-08-01/)).toContainText('종료')
    await expect(row(page, /2027-08-01/)).toContainText('3,000,000')
    await expect(row(page, /2027-09-10/)).toContainText('도복') // the symptom is its own column
    await expect(row(page, /2027-09-10/)).toContainText('다른 사용자')
    await expect(row(page, /2027-08-01/)).toContainText('본인')
    // the input of a disaster is the mobile screen (spec: no create button in the list header)
    await expect(page.getByRole('button', { name: /재해 (기록 )?(등록|추가|생성)/ })).toHaveCount(0)
    await expect(page.getByRole('link', { name: /재해 (기록 )?(등록|추가|생성)/ })).toHaveCount(0)
    await expect(page.getByText('재해 기록 입력은 모바일 화면에서 합니다')).toBeVisible()
    // row open = detail panel with the photos' count and the channel split
    await openRow(page, '2027-09-10')
    await expect(detail(page).getByRole('heading', { level: 2, name: '태풍 · 2027-09-10' })).toBeVisible()
    await expect(detail(page)).toContainText('2027-09-10 ~ 진행 중')
    await expect(detail(page)).toContainText('1,200')
    await expect(detail(page)).toContainText('도복')
    await expect(detail(page)).toContainText('증빙사진 2/5장')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DISASTER-01-14-E2E (filters): 필터 — 작형·재해유형·기간·진행 중·손실액 미입력이 서버 조회 조건으로 전달되고 목록이 좁혀진다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await expect(records(page).getByRole('row')).toHaveCount(1 + 6)
    await page.getByLabel('진행 중만 보기').check()
    await page.getByRole('button', { name: '조회' }).click()
    await expect(records(page).getByRole('row')).toHaveCount(1 + 3) // L_OPEN, L_MINE_OPEN, L_FULL
    expect(lastList(fake)).toContain('ongoing=true')
    await page.getByLabel('진행 중만 보기').uncheck()
    await page.getByLabel('손실액 미입력만 보기').check()
    await page.getByRole('button', { name: '조회' }).click()
    await expect(records(page).getByRole('row')).toHaveCount(1 + 3)
    expect(lastList(fake)).toContain('loss_missing=true')
    await page.getByLabel('손실액 미입력만 보기').uncheck()
    await page.getByLabel('재해유형', { exact: true }).selectOption({ label: '침수' })
    await page.getByRole('button', { name: '조회' }).click()
    await expect(records(page).getByRole('row')).toHaveCount(1 + 2)
    expect(lastList(fake)).toContain(`disaster_detail_id=${D_FLOOD}`)
    await page.getByLabel('재해유형', { exact: true }).selectOption({ label: '전체' })
    await pickCycle(page, C2)
    await expect(records(page).getByRole('row')).toHaveCount(1 + 1)
    expect(lastList(fake)).toContain(`crop_cycle_id=${C2}`)
    await pickCycle(page, '')
    await page.getByLabel('기간 시작', { exact: true }).fill('2027-09-01')
    await page.getByLabel('기간 끝', { exact: true }).fill('2027-09-30')
    await page.getByRole('button', { name: '조회' }).click()
    expect(lastList(fake)).toContain('date_from=2027-09-01')
    expect(lastList(fake)).toContain('date_to=2027-09-30')
    await expect(records(page).getByRole('row')).toHaveCount(1 + 1) // the period overlap is the server's judgement (an ongoing disaster that started before the end counts)
    // an empty answer is an explained empty state
    await page.getByLabel('기간 시작', { exact: true }).fill('2028-01-01')
    await page.getByLabel('기간 끝', { exact: true }).fill('2028-01-31')
    await page.getByLabel('진행 중만 보기').uncheck()
    await page.getByLabel('재해유형', { exact: true }).selectOption({ label: '가뭄' })
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByText('조건에 맞는 재해 기록이 없습니다.')).toBeVisible()
  })

  test('TC-FR-DISASTER-01-14-E2E (loss): 손실액 입력 — 처음 입력은 사유 없이 PATCH(금액만), 입력 후 같은 버튼은 비활성+사유, 변경은 정정(사유 필수)', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-09-10')
    const input = detail(page).getByRole('button', { name: '손실액 입력' })
    await expect(input).toBeEnabled()
    await input.click()
    await expect(lossForm(page).getByLabel('손실추정액(원)')).toBeVisible()
    await lossForm(page).getByLabel('손실추정액(원)').fill('-5')
    await lossForm(page).getByRole('button', { name: '손실액 저장' }).click()
    await expect(lossForm(page).getByText('손실추정액은 0 이상이어야 합니다.')).toBeVisible()
    expect(patches(fake)).toEqual([])
    await lossForm(page).getByLabel('손실추정액(원)').fill('2,500,000')
    await lossForm(page).getByRole('button', { name: '손실액 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '손실액을 입력했습니다' })).toBeVisible()
    expect(patches(fake)).toHaveLength(1)
    expect(patches(fake)[0].body).toEqual({ estimated_loss_amount: 2500000 }) // no reason: the first estimate (ADR-0056)
    await expect(row(page, /2027-09-10/)).toContainText('2,500,000')
    await expect(detail(page).getByRole('button', { name: '손실액 입력' })).toBeDisabled()
    await expect(detail(page).getByRole('button', { name: '손실액 입력' })).toHaveAttribute('title', /정정/)
    // changing the value is a correction: reason required
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    await fixForm(page).getByLabel('손실추정액(원)').fill('2,800,000')
    await fixForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(fixForm(page).getByText('정정 사유를 입력해 주세요.')).toBeVisible()
    expect(patches(fake)).toHaveLength(1)
    await fixForm(page).getByLabel('정정 사유').fill('보험사 사정 결과 반영')
    await fixForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(patches(fake)).toHaveLength(2)
    expect(patches(fake)[1].body).toEqual({ estimated_loss_amount: 2800000, reason: '보험사 사정 결과 반영' }) // changed fields + reason only
    expect(fake.rows.find((r) => r.disaster_log_id === L_OPEN)!.estimated_loss_amount).toBe(2800000)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DISASTER-01-14-E2E (correct): 정정 — 재해유형·피해증상·시작일·피해면적을 사유와 함께 고치고, 피해증상은 생육장해 소속만 고를 수 있다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await openRow(page, '2027-08-01')
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    const symptom = fixForm(page).getByLabel('피해증상', { exact: true })
    expect(await symptom.locator('option').allTextContents()).toEqual(['선택 안 함', '도복'])
    await fixForm(page).getByLabel('피해면적(㎡)', { exact: true }).fill('650')
    await symptom.selectOption({ label: '도복' })
    await fixForm(page).getByLabel('정정 사유').fill('현장 재측량')
    await fixForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(patches(fake)).toHaveLength(1)
    expect(patches(fake)[0].body).toEqual({ damaged_area_m2: 650, symptom_detail_id: D_LODGING, reason: '현장 재측량' })
    await expect(row(page, /2027-08-01/)).toContainText('650')
    // nothing changed: no request, a hint
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    await fixForm(page).getByLabel('정정 사유').fill('그냥')
    await fixForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('바뀐 내용이 없습니다.')).toBeVisible()
    expect(patches(fake)).toHaveLength(1)
  })

  test('TC-FR-DISASTER-01-14-E2E (end): 재해 종료 — 진행 중 재해에 종료일을 넣는 별도 동작(사유 필수), 시작일보다 이르면 막힌다, 종료 뒤 배지가 바뀐다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-09-10')
    await expect(row(page, /2027-09-10/)).toContainText('진행 중')
    await detail(page).getByRole('button', { name: '재해 종료' }).click()
    await endForm(page).getByLabel('종료일').fill('2027-09-09')
    await endForm(page).getByLabel('종료 사유').fill('비가 그침')
    await endForm(page).getByRole('button', { name: '종료 확정' }).click()
    await expect(endForm(page).getByText('종료일은 시작일 이후여야 합니다.')).toBeVisible()
    expect(patches(fake)).toEqual([])
    await endForm(page).getByLabel('종료일').fill('2027-09-12')
    await endForm(page).getByLabel('종료 사유').fill('')
    await endForm(page).getByRole('button', { name: '종료 확정' }).click()
    await expect(endForm(page).getByText('종료 사유를 입력해 주세요.')).toBeVisible()
    expect(patches(fake)).toEqual([])
    await endForm(page).getByLabel('종료 사유').fill('비가 그침')
    await endForm(page).getByRole('button', { name: '종료 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '재해를 종료했습니다' })).toBeVisible()
    expect(patches(fake)).toHaveLength(1)
    expect(patches(fake)[0].body).toEqual({ end_date: '2027-09-12', reason: '비가 그침' })
    await expect(row(page, /2027-09-10/)).toContainText('종료')
    await expect(row(page, /2027-09-10/)).not.toContainText('진행 중')
    await expect(detail(page)).toContainText('2027-09-10 ~ 2027-09-12')
    await expect(detail(page).getByRole('button', { name: '재해 종료' })).toBeDisabled() // already ended
    await expect(detail(page).getByRole('button', { name: '재해 종료' })).toHaveAttribute('title', /이미 종료/)
  })

  test('TC-FR-DISASTER-01-14-E2E (cancel): 재해 기록 취소 — 사유 필수, 회색 취소됨 표시, 합계에서 빠진다, 삭제 버튼은 어디에도 없다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await pickCycle(page, C1)
    await expect(lossBox(page)).toContainText('3,100,000') // 3,000,000 (flood) + 100,000 (heat, closed month)
    await openRow(page, '2027-08-01')
    await detail(page).getByRole('button', { name: '재해 기록 취소' }).click()
    await cancelForm(page).getByRole('button', { name: '취소 확정' }).click()
    await expect(cancelForm(page).getByText('취소 사유를 입력해 주세요.')).toBeVisible()
    expect(cancels(fake)).toEqual([])
    await cancelForm(page).getByLabel('취소 사유').fill('중복 입력')
    await cancelForm(page).getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '재해 기록을 취소했습니다' })).toBeVisible()
    expect(cancels(fake)).toHaveLength(1)
    expect(cancels(fake)[0].body).toEqual({ reason: '중복 입력' })
    await expect(row(page, /2027-08-01/)).toContainText('취소됨')
    await expect(lossBox(page)).toContainText('100,000') // re-read from the server: the cancelled one is out of the total
    await expect(lossBox(page)).not.toContainText('3,100,000')
    await expect(detail(page).getByRole('button', { name: '재해 기록 취소' })).toBeDisabled()
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    await expect(page.getByRole('link', { name: /삭제/ })).toHaveCount(0)
    // the next read leaves it out
    await page.getByRole('button', { name: '조회' }).click()
    await expect(row(page, /2027-08-01/)).toHaveCount(0)
  })

  test('TC-FR-DISASTER-01-14-E2E (closed): 마감 월 기록 정정·취소는 409 → 재오픈 요청 절차 안내(일반 오류가 아님), 기록은 그대로', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-06-05')
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    await fixForm(page).getByLabel('피해면적(㎡)', { exact: true }).fill('150')
    await fixForm(page).getByLabel('정정 사유').fill('재측량')
    await fixForm(page).getByRole('button', { name: '정정 저장' }).click()
    const alert = page.getByRole('alert')
    await expect(alert).toContainText('마감된 월')
    await expect(alert).toContainText('재오픈')
    await expect(alert).not.toContainText('저장하지 못했습니다')
    await expect(page.getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', /\/close\/reopen\?/)
    await expect(fixForm(page).getByLabel('피해면적(㎡)', { exact: true })).toHaveValue('150') // input stays
    expect(fake.rows.find((r) => r.disaster_log_id === L_CLOSED)!.damaged_area_m2).toBe(100)
    await detail(page).getByRole('button', { name: '재해 기록 취소' }).click()
    await cancelForm(page).getByLabel('취소 사유').fill('실수')
    await cancelForm(page).getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '재오픈' })).toBeVisible()
    expect(fake.rows.find((r) => r.disaster_log_id === L_CLOSED)!.cancelled_at).toBeNull()
  })

  test('TC-FR-DISASTER-02-04-E2E: 화면 흐름 — SCR-DISASTER-01 작형별 재해 손실 합계 카드(재해유형별 합계·추정치 배지, 손실 요인(참고), 순이익 재차감 표현 없음)', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await expect(lossBox(page)).toContainText('작형을 선택하면 재해 손실 합계를 볼 수 있습니다.')
    expect(fake.urls.some((u) => u.includes('/disaster-loss'))).toBe(false)
    await pickCycle(page, C1)
    const box = lossBox(page)
    await expect(box.getByRole('heading', { level: 2, name: '재해 손실 합계' })).toBeVisible()
    await expect(box).toContainText('3,100,000')
    expect(fake.urls.some((u) => u.includes(`/crop-cycles/${C1}/disaster-loss`))).toBe(true)
    await expect(box.getByRole('heading', { level: 2, name: '재해 손실 합계' })).toBeVisible()
    await expect(box.getByText('추정치', { exact: true }).first()).toBeVisible() // is_estimate: an estimate badge, in text
    await expect(box).toContainText('3,100,000') // the server total, not re-added on the screen
    await expect(box).toContainText('손실 요인(참고)')
    // by type (server rows): 침수 3,000,000 (2 records, one without an estimate), 태풍 0 (1), 폭염 100,000 (2)
    await expect(box.getByRole('row', { name: /침수/ })).toContainText('3,000,000')
    await expect(box.getByRole('row', { name: /태풍/ })).toContainText('0')
    await expect(box.getByRole('row', { name: /폭염/ })).toContainText('100,000')
    await expect(box).toContainText('손실액 미입력 3건') // unestimated_count of the server: not in the totals
    // ADR-0055: the loss is a reference factor, never deducted from net profit again
    const text = (await page.locator('main, body').first().innerText()).replace(/\s+/g, ' ')
    expect(text).not.toMatch(/순이익(에서|을)? ?(다시 )?(차감|뺀|뺍)(?!하지|되지|않)/)
    await expect(box).toContainText('순이익에서 다시 차감하지 않습니다')
    await expect(box.getByRole('link', { name: '손익 화면에서 손실 요인 보기' })).toHaveAttribute('href', new RegExp(`/profit\\?crop_cycle_id=${C1}`))
    // after a new estimate the card is re-read from the server (not patched on the screen)
    await openRow(page, '2027-10-01')
    await detail(page).getByRole('button', { name: '손실액 입력' }).click()
    await lossForm(page).getByLabel('손실추정액(원)').fill('400000')
    await lossForm(page).getByRole('button', { name: '손실액 저장' }).click()
    await expect(box).toContainText('3,500,000')
    await expect(box).toContainText('손실액 미입력 2건')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DISASTER-01-20-E2E: 재해 기록 화면 — 사진 보기 모달(이미지·채널 배지·5/3장 안내)과 PC 사진 추가(channel=PC, 설명 필수, Idempotency-Key, 4번째 PC 사진은 막힘)', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-10-01') // L_MINE_OPEN: 4 photos, 2 of them PC
    await expect(detail(page)).toContainText('증빙사진 4/5장')
    await detail(page).getByRole('button', { name: '사진 보기' }).click()
    await expect(modal(page)).toBeVisible()
    await expect(modal(page).getByRole('img')).toHaveCount(4)
    await expect(modal(page).locator('img[src^="blob:"]')).toHaveCount(4) // fetched by file_id through the API client (token), shown from a Blob
    await expect(modal(page).getByText('PC', { exact: true })).toHaveCount(2)
    await expect(modal(page).getByText('모바일', { exact: true })).toHaveCount(2)
    await expect(modal(page)).toContainText('전체 5장까지, PC에서는 3장까지')
    expect(fake.calls.filter((c) => c.startsWith('GET /files/')).length).toBe(4)
    // add a photo on the PC: description required, channel PC, one Idempotency-Key per user action
    await modal(page).getByLabel('사진 파일').setInputFiles(png('pc-1.png'))
    await modal(page).getByRole('button', { name: '사진 추가' }).click()
    await expect(modal(page).getByText('사진 설명을 입력해 주세요.')).toBeVisible()
    expect(photoPosts(fake)).toEqual([])
    await modal(page).getByLabel('사진 설명').fill('피해 논 전경')
    await modal(page).getByRole('button', { name: '사진 추가' }).click()
    await expect(modal(page).getByText('사진을 추가했습니다.')).toBeVisible()
    expect(photoPosts(fake)).toHaveLength(1)
    expect(photoPosts(fake)[0].body).toMatchObject({ channel: 'PC', description: '피해 논 전경' })
    expect(photoPosts(fake)[0].files).toHaveLength(1)
    expect(photoPosts(fake)[0].headers['idempotency-key']).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
    await expect(modal(page).getByRole('img')).toHaveCount(5)
    await expect(modal(page)).toContainText('5/5장')
    // full: the add controls are disabled with the reason, nothing more is sent
    await expect(modal(page).getByRole('button', { name: '사진 추가' })).toBeDisabled()
    await expect(modal(page)).toContainText('이 기록의 증빙사진은 5장이라 더 추가할 수 없습니다.')
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.keyboard.press('Escape')
    await expect(modal(page)).toHaveCount(0)
    await expect(detail(page)).toContainText('증빙사진 5/5장') // the panel follows the modal
  })

  test('TC-FR-DISASTER-01-20-E2E (pc limit): PC 채널 사진은 기록당 3장 — 이미 3장이면 추가가 사유와 함께 막히고, 서버가 409(PC_PHOTO_LIMIT)를 주면 안내한다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await openRow(page, '2027-08-01') // L_FLOOD: 3 photos, 1 PC -> two more PC photos are allowed
    await detail(page).getByRole('button', { name: '사진 보기' }).click()
    for (const name of ['pc-a.png', 'pc-b.png']) {
      await modal(page).getByLabel('사진 파일').setInputFiles(png(name))
      await modal(page).getByLabel('사진 설명').fill(name)
      await modal(page).getByRole('button', { name: '사진 추가' }).click()
      await expect(modal(page).getByText('사진을 추가했습니다.')).toBeVisible()
    }
    await expect(modal(page)).toContainText('5/5장')
    expect(fake.photos.filter((p) => p.disaster_log_id === L_FLOOD && p.upload_channel === 'PC')).toHaveLength(3)
    await page.keyboard.press('Escape')
    // L_MINE_OPEN already has 2 PC photos; make the server say the PC limit is reached although the screen thought there was room
    await openRow(page, '2027-10-01')
    await detail(page).getByRole('button', { name: '사진 보기' }).click()
    await modal(page).getByLabel('사진 파일').setInputFiles(png('late.png'))
    await modal(page).getByLabel('사진 설명').fill('늦은 사진')
    fake.failNext = { status: 409, body: { error_code: 'CONFLICT', message: 'PC에서는 재해 기록당 사진을 3장까지 등록할 수 있습니다.', field_errors: [{ field: 'channel', code: 'PC_PHOTO_LIMIT', message: 'PC 채널 사진은 3장까지입니다' }], correlation_id: 'x' } }
    await modal(page).getByRole('button', { name: '사진 추가' }).click()
    await expect(modal(page).getByRole('alert')).toContainText('PC에서는 재해 기록당 사진을 3장까지')
    await expect(modal(page).getByLabel('사진 설명')).toHaveValue('늦은 사진') // input kept
  })

  test('TC-FR-DISASTER-01-20-E2E (full): 이미 5장인 기록은 사진 추가가 처음부터 비활성+사유다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-10-05') // L_FULL
    await detail(page).getByRole('button', { name: '사진 보기' }).click()
    await expect(modal(page).getByRole('button', { name: '사진 추가' })).toBeDisabled()
    await expect(modal(page)).toContainText('5장이라 더 추가할 수 없습니다')
    expect(photoPosts(fake)).toEqual([])
  })

  test('TC-FR-DISASTER-01-14-E2E (leak): 서버가 금액을 잘못 보내도 FIELD_WORKER 화면에는 손실액이 나오지 않는다(화면 쪽 방어)', async ({ page }) => {
    const fake = await enter(page, '/forbidden', 'FIELD_WORKER')
    fake.leakMoney = true
    await goInApp(page, LIST)
    await listReady(page)
    await openRow(page, '2027-08-01')
    await expect(detail(page)).toBeVisible()
    await expect(page.getByText('3,000,000')).toHaveCount(0)
    await expect(page.getByText(MONEY_WORDS)).toHaveCount(0)
  })

  test('TC-FR-DISASTER-01-14-E2E (error): 서버 오류·권한 오류는 표준 안내로 나온다(조회 실패 → 다시 조회)', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    fake.offline = true
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByRole('alert')).toContainText('연결')
    await expect(records(page).getByRole('row', { name: /2027-09-10/ })).toBeVisible() // the last answer stays
    fake.offline = false
    await page.getByRole('button', { name: '다시 조회' }).click()
    await expect(page.getByRole('alert')).toHaveCount(0)
    expect(disasterCalls(fake).length).toBeGreaterThan(0)
  })
})

