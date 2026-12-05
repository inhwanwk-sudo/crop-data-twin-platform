// @trace FR-GROW-02 FR-AUTH-04
// SCR-GROW-02 작형별 생육·수확·품질 요약 (PC, route /growth/summary[?crop_cycle_id=]). MOCK MODE (support/fakeGrowth.ts; GET /crop-cycles/{id}/growth-summary shaped like the real
// WO-401 answer: series, latest_by_stage, harvest|null, quality|null, is_reference_only). The three cards sit side by side; every number is the server's value (no calculation,
// no forecast on the screen); missing harvest or quality data is shown as 'none' (NULL-safe); a card without its permission is hidden (register GG-06).
// OFFLINE (TC-FR-GROW-02-06): the summary is a PC read screen ('오프라인: PC 미지원'); the case is proven as "what is already on the screen stays, a new read fails with a retry,
// nothing is queued" — see RESULT-WO-421 for the not-applicable rationale of the mobile offline skeleton.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, C2 } from './support/fakeGrowth'
import { SUMMARY, enter, listReady, openRow, region } from './support/helpers'

test.describe('SCR-GROW-02 작형별 생육·수확·품질 요약', () => {
  test('TC-FR-GROW-02-04-E2E: 화면 흐름 — SCR-GROW-01 작형 요약 보기 → 생육·수확·품질을 나란히(서버 값 그대로, 예측 없음)', async ({ page }) => {
    const fake = await enter(page, '/growth', 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-07-10')
    await region(page, '생육조사 상세').getByRole('link', { name: '작형 요약 보기' }).click()
    await expect(page).toHaveURL(new RegExp(`/growth/summary\\?crop_cycle_id=${C1}`))
    await expect(page.getByLabel('작형', { exact: true })).toHaveValue(C1)
    await expect(page.getByText('참고자료이며 예측값이 아닙니다')).toBeVisible()
    expect(fake.calls.filter((c) => c === `GET /crop-cycles/${C1}/growth-summary`)).toHaveLength(1)

    // growth: chart (with a data table as its text form), stage timeline = the latest values per stage
    const growth = region(page, '생육 추이')
    await expect(growth.getByRole('img', { name: /초장/ })).toBeVisible()
    await expect(growth.getByRole('img', { name: /분얼수/ })).toBeVisible()
    const timeline = region(page, '생육단계 타임라인')
    await expect(timeline).toContainText('분얼기')
    await expect(timeline).toContainText('유수형성기')
    await expect(timeline).toContainText('출수기')
    await expect(timeline).toContainText('등숙기')
    const table = growth.getByRole('table', { name: '생육조사 시계열' })
    await expect(table.getByRole('row')).toHaveCount(5) // header + 4 live observations (the cancelled one is not in the series)
    await expect(table).toContainText('2027-07-10')

    // harvest totals: the server's numbers, thousands separated, nothing computed on the screen
    const harvest = region(page, '수확 합계')
    await expect(harvest).toContainText('5,200.5')
    await expect(harvest).toContainText('4,100')
    await expect(harvest).toContainText('3,700')
    await expect(harvest).toContainText('200')
    await expect(harvest).toContainText('2건')
    await expect(harvest).toContainText('2027-10-10')

    // quality summary: the latest test; a value the server has not got is shown as 없음
    const quality = region(page, '품질 요약')
    await expect(quality).toContainText('2027-10-19')
    await expect(quality).toContainText('15.2')
    await expect(quality).toContainText('92.5')
    await expect(quality).toContainText('1등')
    await expect(quality.locator('.gr-kv', { hasText: '불량률' })).toContainText('없음')
    await expect(quality.locator('.gr-kv', { hasText: '거래처 등급' })).toContainText('없음')
    await expect(quality).toContainText('검사 2건')

    // no forecast, no money anywhere on the screen
    const text = await page.locator('#main-content').innerText()
    expect(text).not.toMatch(/예상 ?수확|예측 ?수확량|예측 ?품질|단가|금액|손익|매출/)
    // secondary actions of the spec
    await expect(page.getByRole('link', { name: '수확 현황 보기' })).toHaveAttribute('href', /\/harvest/)
    await expect(page.getByRole('link', { name: '생육조사 현황으로' })).toHaveAttribute('href', /\/growth/)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('작형 선택: 목록에서 고른 작형을 읽고, 다른 작형을 고르면 그 작형의 요약으로 바뀐다. 작형이 없으면 선택 안내', async ({ page }) => {
    const fake = await enter(page, SUMMARY, 'FARM_OWNER')
    await expect(page.getByRole('heading', { level: 1, name: '작형별 생육 요약' })).toBeVisible()
    await expect(page.getByText('작형을 선택해 주세요')).toBeVisible()
    expect(fake.calls.filter((c) => /growth-summary/.test(c))).toEqual([])
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await expect(region(page, '수확 합계')).toContainText('5,200.5')
    await page.getByLabel('작형', { exact: true }).selectOption(C2)
    await expect(region(page, '생육 추이')).toContainText('생육조사 기록이 없습니다')
    expect(fake.calls.filter((c) => /growth-summary/.test(c))).toEqual([`GET /crop-cycles/${C1}/growth-summary`, `GET /crop-cycles/${C2}/growth-summary`])
  })

  test('NULL-safe: 수확·품질 기록이 없는 작형은 오류가 아니라 "없음" 안내, 수확 현황 보기 연결은 유지', async ({ page }) => {
    await enter(page, `${SUMMARY}?crop_cycle_id=${C2}`, 'FARM_MANAGER')
    await expect(region(page, '생육 추이')).toContainText('생육조사 기록이 없습니다')
    await expect(region(page, '수확 합계')).toContainText('수확 기록이 없습니다')
    await expect(region(page, '품질 요약')).toContainText('품질검사 기록이 없습니다')
    await expect(page.getByRole('alert')).toHaveCount(0)
    await expect(page.getByRole('link', { name: '수확 현황 보기' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('NULL-safe(2): 수확은 있고 품질만 없거나(품질 null), 품질 검사에 값이 하나도 없어도 화면이 열린다', async ({ page }) => {
    const fake = await enter(page, `${SUMMARY}?crop_cycle_id=${C2}`, 'FARM_OWNER')
    await expect(region(page, '수확 합계')).toContainText('수확 기록이 없습니다')
    fake.quality = null
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await expect(region(page, '수확 합계')).toContainText('5,200.5')
    await expect(region(page, '품질 요약')).toContainText('품질검사 기록이 없습니다')
    fake.quality = { test_count: 1, latest: { quality_test_id: 'q2', harvest_log_id: null, test_date: '2027-10-19', moisture_percent: null, defect_rate: null, marketable_rate: null, whole_grain_rate: null, official_grade: null, buyer_grade: null } }
    await page.getByLabel('작형', { exact: true }).selectOption(C2)
    await expect(region(page, '수확 합계')).toContainText('수확 기록이 없습니다')
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    const q = region(page, '품질 요약')
    await expect(q).toContainText('2027-10-19')
    for (const l of ['수분', '불량률', '상품화율', '완전미율', '공식 등급', '거래처 등급']) await expect(q.locator('.gr-kv', { hasText: l })).toContainText('없음')
  })

  test('TC-FR-GROW-02-06-E2E: OFFLINE — 이미 불러온 요약은 끊겨도 그대로이고, 새로 읽기는 안내와 함께 실패하며 복구 후 다시 읽으면 보인다(큐 없음)', async ({ page }) => {
    const fake = await enter(page, `${SUMMARY}?crop_cycle_id=${C1}`, 'FARM_MANAGER')
    await expect(region(page, '수확 합계')).toContainText('5,200.5')
    fake.offline = true
    await page.getByLabel('작형', { exact: true }).selectOption(C2)
    await expect(page.getByRole('alert')).toContainText('연결이 불안정해 조회하지 못했습니다')
    await expect(page.getByLabel('작형', { exact: true })).toHaveValue(C2) // the choice is kept for the retry
    fake.offline = false
    await page.getByRole('button', { name: '다시 조회' }).click()
    await expect(region(page, '생육 추이')).toContainText('생육조사 기록이 없습니다')
    await expect(page.getByRole('alert')).toHaveCount(0)
    expect(fake.writes).toEqual([]) // a read screen: nothing was written or queued
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-GROW-02-06-E2E (loaded data stays): 요약을 연 뒤 연결이 끊겨도 화면의 값은 사라지지 않는다', async ({ page }) => {
    await enter(page, `${SUMMARY}?crop_cycle_id=${C1}`, 'FARM_OWNER')
    await expect(region(page, '수확 합계')).toContainText('5,200.5')
    await page.context().setOffline(true)
    await expect(region(page, '수확 합계')).toContainText('5,200.5')
    await expect(region(page, '생육 추이').getByRole('table', { name: '생육조사 시계열' })).toContainText('2027-07-10')
    await page.context().setOffline(false)
  })
})
