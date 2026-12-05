// @trace FR-QUAL-01 FR-QUAL-02 FR-QUAL-03 FR-QUAL-05 FR-QUAL-06
// SCR-QUAL-01 품질검사 등록·현황·정정 (PC, /quality). WO-424. MOCK MODE (support/fakeQuality.ts follows API Extended v1.10 section 4 and the real behaviour of RESULT-WO-405/406).
// Cases: TC-FR-QUAL-01-08 (flow), 02-04 (two grade systems), 03-04 (KPI basis), 05-06 and 06-06 (grade system and its unconfirmed criteria, SCR-QUAL-01 half).
// The screen is PC-only (spec: no mobile screen, no offline: "PC 미지원"), so there is no OFFLINE case; the narrow-viewport test proves the layout still holds.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, C2, D_BUYER_A, D_GRADE2, H1, Q1, err } from './support/fakeQuality'
import { LIST, cancels, createPosts, enter, openTest, patches, pickCycle, qualityReady, region, testDetail, testRow } from './support/helpers'

async function fillForm(page: import('@playwright/test').Page, v: Partial<Record<string, string>> = {}) {
  const form = region(page, '품질검사 등록')
  await form.getByLabel('수확 기록', { exact: true }).selectOption(v.harvest ?? H1)
  await form.getByLabel('검사일', { exact: true }).fill(v.date ?? '2027-10-20')
  await form.getByLabel('수분율(%)', { exact: true }).fill(v.moisture ?? '14.2')
  if (v.defect !== undefined) await form.getByLabel('불량률(%) (검사 표본 기준)', { exact: true }).fill(v.defect)
  if (v.marketable !== undefined) await form.getByLabel('상품률(%) (검사 표본 기준)', { exact: true }).fill(v.marketable)
  if (v.whole !== undefined) await form.getByLabel('완전미율(%)', { exact: true }).fill(v.whole)
  if (v.official) await form.getByLabel('공식 등급', { exact: true }).selectOption(v.official)
  if (v.buyer) await form.getByLabel('거래처 등급', { exact: true }).selectOption(v.buyer)
  return form
}

test('TC-FR-QUAL-01-08-E2E: 진입 — 작형 선택 전에는 안내, 선택하면 KPI·검사 목록·등록 폼(삭제 버튼 없음)', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await expect(page.getByText('작형을 선택하면 품질검사 현황이 표시됩니다.')).toBeVisible()
  expect(fake.calls.some((c) => c.startsWith('GET /quality-tests'))).toBe(false)
  await pickCycle(page)
  const rows = region(page, '품질검사 목록').getByRole('row')
  await expect(rows).toHaveCount(5) // header + 4 live tests (Q1 Q2 Q3 Q4)
  await expect(region(page, '품질검사 등록')).toBeVisible()
  await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
  expect(fake.urls.some((u) => u.startsWith('/api/v1/quality-tests?') && u.includes(`crop_cycle_id=${C1}`))).toBe(true)
  expect(fake.calls).toContain(`GET /crop-cycles/${C1}/quality-rates`)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-QUAL-01-08-E2E: 등록 — 수확 기록 선택 후 저장하면 요청 1건(API 필드 이름 그대로, 검사기관·성적서번호 없음), 목록에 나타난다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await expect(testRow(page, '2027-10-20')).toHaveCount(0)
  const form = await fillForm(page, { defect: '2.5', marketable: '96', whole: '71.5', official: D_GRADE2, buyer: D_BUYER_A })
  await form.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '품질검사를 등록했습니다.' })).toBeVisible()
  const posts = createPosts(fake)
  expect(posts).toHaveLength(1)
  expect(posts[0].body).toEqual({
    harvest_log_id: H1, crop_cycle_id: C1, test_date: '2027-10-20', moisture_percent: 14.2, defect_rate: 2.5, marketable_rate: 96, whole_grain_rate: 71.5,
    official_grade_detail_id: D_GRADE2, buyer_grade_detail_id: D_BUYER_A,
  })
  await expect(testRow(page, '2027-10-20')).toHaveCount(1)
  await expect(form.getByLabel('수분율(%)', { exact: true })).toHaveValue('') // the form is ready for the next entry
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-QUAL-01-08-E2E: 등록 검증 — 필수 누락·범위·검사일(수확일 이전·미래)은 필드 옆에 안내하고 요청을 보내지 않는다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  const form = region(page, '품질검사 등록')
  await form.getByLabel('검사일', { exact: true }).fill('')
  await form.getByRole('button', { name: '저장', exact: true }).click()
  await expect(form.getByText('수확 기록을 선택해 주세요.')).toBeVisible()
  await expect(form.getByText('검사일을 입력해 주세요.')).toBeVisible()
  await expect(form.getByText('수분율을 입력해 주세요.')).toBeVisible()
  await fillForm(page, { moisture: '101', defect: '-1', date: '2027-09-01' })
  await form.getByRole('button', { name: '저장', exact: true }).click()
  await expect(form.getByText('수분율은 0 이상 100 이하의 숫자여야 합니다.')).toBeVisible()
  await expect(form.getByText('불량률은 0 이상 100 이하의 숫자여야 합니다.')).toBeVisible()
  await expect(form.getByText('검사일은 수확일(2027-09-20) 이후여야 합니다.')).toBeVisible()
  await form.getByLabel('검사일', { exact: true }).fill('2027-10-21')
  await form.getByRole('button', { name: '저장', exact: true }).click()
  await expect(form.getByText('검사일은 오늘 이후일 수 없습니다.')).toBeVisible()
  expect(createPosts(fake)).toHaveLength(0)
})

test('TC-FR-QUAL-01-08-E2E: 서버 필드 오류는 해당 필드 옆에 표시하고 입력은 그대로 남는다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  const form = await fillForm(page)
  fake.failNext = err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'moisture_percent', code: 'out_of_range', message: '수분율이 허용 범위를 벗어났습니다' }])
  await form.getByRole('button', { name: '저장', exact: true }).click()
  await expect(form.getByText('수분율이 허용 범위를 벗어났습니다')).toBeVisible()
  await expect(form.getByLabel('수분율(%)', { exact: true })).toHaveValue('14.2')
  await expect(form.getByLabel('검사일', { exact: true })).toHaveValue('2027-10-20')
  expect(createPosts(fake)).toHaveLength(1)
})

test('TC-FR-QUAL-01-08-E2E: 정정 — 측정값만(등급 입력 없음), 사유 필수, 바뀐 필드와 사유만 전송한다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await openTest(page, '2027-09-25')
  await testDetail(page).getByRole('button', { name: '측정값 정정', exact: true }).click()
  const form = region(page, '측정값 정정')
  await expect(form.getByLabel('공식 등급')).toHaveCount(0)
  await expect(form.getByLabel('거래처 등급')).toHaveCount(0)
  await expect(form.getByText('등급은 정정으로 바꿀 수 없습니다. 등급 변경 요청을 이용해 주세요.')).toBeVisible()
  await form.getByLabel('수분율(%)', { exact: true }).fill('13.8')
  await form.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(form.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
  expect(patches(fake)).toHaveLength(0)
  await form.getByLabel('정정 사유', { exact: true }).fill('재측정 결과 반영')
  await form.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '측정값을 정정했습니다.' })).toBeVisible()
  expect(patches(fake)).toHaveLength(1)
  expect(patches(fake)[0].key).toBe(`PATCH /quality-tests/${Q1}`)
  expect(patches(fake)[0].body).toEqual({ moisture_percent: 13.8, reason: '재측정 결과 반영', expected_updated_at: '2027-09-25T01:00:00+00:00' })
  await expect(testRow(page, '2027-09-25')).toContainText('13.8')
})

test('TC-FR-QUAL-01-08-E2E: 정정 — 같은 값이면 보내지 않고, 비운 표본 값은 null로 보낸다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await openTest(page, '2027-09-25')
  await testDetail(page).getByRole('button', { name: '측정값 정정', exact: true }).click()
  const form = region(page, '측정값 정정')
  await form.getByLabel('정정 사유', { exact: true }).fill('확인')
  await form.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByText('바뀐 내용이 없습니다. 수정한 뒤 저장해 주세요.')).toBeVisible()
  expect(patches(fake)).toHaveLength(0)
  await form.getByLabel('불량률(%)', { exact: true }).fill('')
  await form.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '측정값을 정정했습니다.' })).toBeVisible()
  expect(patches(fake)[0].body.defect_rate).toBeNull()
})

test('TC-FR-QUAL-01-08-E2E: 품질검사 취소 — 사유 필수, 취소 후 목록에 취소됨으로 남고 삭제 버튼은 없다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await openTest(page, '2027-09-25')
  await testDetail(page).getByRole('button', { name: '품질검사 취소', exact: true }).click()
  const form = region(page, '품질검사 취소')
  await form.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(form.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
  expect(cancels(fake)).toHaveLength(0)
  await form.getByLabel('취소 사유', { exact: true }).fill('중복 등록')
  await form.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '품질검사를 취소했습니다.' })).toBeVisible()
  expect(cancels(fake)).toHaveLength(1)
  expect(cancels(fake)[0].body).toEqual({ reason: '중복 등록' })
  await expect(testRow(page, '2027-09-25')).toContainText('취소됨')
  await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
})

test('TC-FR-QUAL-01-08-E2E: 대기 중 등급 변경 요청이 있는 검사는 취소가 비활성+사유, 서버 409도 안내하고 입력을 남긴다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await openTest(page, '2027-10-06') // Q2 has a pending buyer-grade request
  await expect(testRow(page, '2027-10-06')).toContainText('등급 변경 대기')
  const cancel = testDetail(page).getByRole('button', { name: '품질검사 취소', exact: true })
  await expect(cancel).toBeDisabled()
  await expect(testDetail(page).getByText('대기 중인 등급 변경 요청이 있어 취소할 수 없습니다. 먼저 승인 또는 반려해 주세요.')).toBeVisible()
  // a request that appeared after the list was read: the server's 409 is shown and the reason stays
  await openTest(page, '2027-09-25')
  fake.changes.push({ history_id: '90000000-0000-4000-8000-0000000000ff', quality_test_id: Q1, grade_type: 'BUYER', previous_grade_detail_id: null, new_grade_detail_id: D_BUYER_A, reason: 'x', approval_status: 'PENDING', changed_by: '00000000-0000-4000-8000-0000000000a2', changed_at: '2027-10-19T01:00:00+00:00', approved_by: null, approved_at: null })
  await testDetail(page).getByRole('button', { name: '품질검사 취소', exact: true }).click()
  const form = region(page, '품질검사 취소')
  await form.getByLabel('취소 사유', { exact: true }).fill('잘못 등록')
  await form.getByRole('button', { name: '취소 확정', exact: true }).click()
  await expect(page.getByText('대기 중인 등급 변경 요청이 있어 취소할 수 없습니다. 먼저 승인 또는 반려하세요.')).toBeVisible()
  await expect(form.getByLabel('취소 사유', { exact: true })).toHaveValue('잘못 등록')
})

test('TC-FR-QUAL-01-08-E2E: 마감 월 검사는 정정할 때 409 — 마감 안내와 재오픈 요청 링크(재오픈 절차)', async ({ page }) => {
  await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await openTest(page, '2027-06-10')
  await testDetail(page).getByRole('button', { name: '측정값 정정', exact: true }).click()
  const form = region(page, '측정값 정정')
  await form.getByLabel('수분율(%)', { exact: true }).fill('13')
  await form.getByLabel('정정 사유', { exact: true }).fill('마감 후 정정 시도')
  await form.getByRole('button', { name: '정정 저장', exact: true }).click()
  const banner = page.getByText(/마감된 월의 기록이라 변경할 수 없습니다/)
  await expect(banner).toBeVisible()
  const link = page.getByRole('link', { name: '재오픈 요청 작성' })
  await expect(link).toBeVisible()
  await expect(link).toHaveAttribute('href', new RegExp(`/close/reopen\\?month=2027-06&crop_cycle_id=${C1}`))
  await expect(form.getByLabel('수분율(%)', { exact: true })).toHaveValue('13') // the input stays
})

test('TC-FR-QUAL-02-04-E2E: 공식 등급은 공식 체계 등급만, 거래처 등급은 거래처 등급만 고를 수 있다(대분류·사용 중지 코드는 선택지에 없다)', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  const form = region(page, '품질검사 등록')
  const official = await form.getByLabel('공식 등급', { exact: true }).locator('option').allTextContents()
  const buyer = await form.getByLabel('거래처 등급', { exact: true }).locator('option').allTextContents()
  expect(official.map((t) => t.replace(/\s*\(기준 미확정\)$/, ''))).toEqual(['선택 안 함', '특', '상', '보통', '규격 외'])
  expect(buyer).toEqual(['선택 안 함', 'A사 특등', 'A사 일반'])
  expect(fake.urls.some((u) => u.startsWith('/api/v1/code-details?') && u.includes('selectable=true'))).toBe(true) // active, not deprecated: the pick list for new input
})

test('TC-FR-QUAL-02-04-E2E: 공식·거래처 등급을 따로 등록하면 목록의 두 열에 따로 표시된다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  const form = await fillForm(page, { date: '2027-10-18', buyer: D_BUYER_A })
  await form.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '품질검사를 등록했습니다.' })).toBeVisible()
  expect(createPosts(fake)[0].body.official_grade_detail_id).toBeUndefined() // an empty grade is not sent
  const row = testRow(page, '2027-10-18')
  await expect(row.getByRole('cell').nth(1)).toHaveText('-') // 공식 등급
  await expect(row.getByRole('cell').nth(2)).toContainText('A사 특등') // 거래처 등급
})

test('TC-FR-QUAL-02-04-E2E: 정정 폼에는 등급 입력이 없고, 등급 변경은 \'등급 변경 요청\'(해당 검사의 SCR-QUAL-02)로 이어진다', async ({ page }) => {
  await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await openTest(page, '2027-09-25')
  const link = testDetail(page).getByRole('link', { name: '등급 변경 요청', exact: true })
  await expect(link).toHaveAttribute('href', `/quality/grade-changes?test=${Q1}`)
  await link.click()
  await expect(page).toHaveURL(new RegExp(`/quality/grade-changes\\?test=${Q1}$`))
  await expect(page.getByRole('heading', { level: 1, name: '품질등급 변경 승인' })).toBeVisible()
})

test('TC-FR-QUAL-03-04-E2E: KPI는 수확 기록(원물) 기준이고, 검사 표본 값은 \'참고(표본 기준)\'로 따로 표시되어 섞이지 않는다', async ({ page }) => {
  await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  const kpi = region(page, '상품화율·불량률 KPI')
  await expect(kpi).toBeVisible()
  await expect(kpi.getByText('수확 기록(원물) 기준', { exact: false })).toBeVisible()
  await expect(kpi.getByText('54.8%', { exact: true })).toBeVisible() // 3890 / 7100
  await expect(kpi.getByText('3.0%', { exact: true })).toBeVisible() // 210 / 7100
  await expect(kpi.getByText('상품량 미입력 1건, 비상품량 미입력 1건은 0으로 계산한 값입니다.')).toBeVisible()
  const sample = region(page, '참고(표본 기준)')
  await expect(sample).toBeVisible()
  await expect(sample.getByText('검사 표본 기준 값입니다. 상품화율·불량률 KPI에 합산하지 않습니다.')).toBeVisible()
  await expect(sample.getByText('검사 4건')).toBeVisible()
  await expect(sample.getByText('95.3%')).toBeVisible() // 평균 상품률 (95 + 96 + 95) / 3
  await expect(sample.getByText('2.7%')).toBeVisible() // 평균 불량률 (3 + 2 + 3) / 3
  await expect(sample.getByText('71.7%')).toBeVisible() // 평균 완전미율
  await expect(sample.getByText('15.0%')).toBeVisible() // 평균 수분율
  // the two sets never mix: no sample figure in the KPI card, no harvest figure in the sample card
  await expect(kpi).not.toContainText('95.3%')
  await expect(sample).not.toContainText('54.8%')
})

test('TC-FR-QUAL-03-04-E2E: 수확 기록이 없는 작형은 KPI를 확정값처럼 쓰지 않고 이유를 안내한다', async ({ page }) => {
  await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page, C2)
  const kpi = region(page, '상품화율·불량률 KPI')
  await expect(kpi.getByText('수확 기록이 없어 상품화율·불량률을 산출할 수 없습니다.')).toBeVisible()
  await expect(kpi.getByText('%')).toHaveCount(0)
  await expect(region(page, '참고(표본 기준)').getByText('검사 표본 값이 없습니다.')).toBeVisible()
  await expect(page.getByText('이 작형에는 등록된 품질검사가 없습니다. 위 등록 폼에서 등록해 주세요.')).toBeVisible()
})

test('TC-FR-QUAL-03-04-E2E: 등록 폼의 불량률·상품률은 검사 표본 기준임을 라벨로 밝히고, 등록 뒤 표본 건수만 늘며 KPI는 수확 기록 값 그대로다', async ({ page }) => {
  await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  const form = await fillForm(page, { defect: '5', marketable: '90', date: '2027-10-19' })
  await expect(form.getByLabel('불량률(%) (검사 표본 기준)', { exact: true })).toBeVisible()
  await expect(form.getByLabel('상품률(%) (검사 표본 기준)', { exact: true })).toBeVisible()
  await form.getByRole('button', { name: '저장', exact: true }).click()
  await expect(region(page, '참고(표본 기준)').getByText('검사 5건')).toBeVisible()
  await expect(region(page, '상품화율·불량률 KPI').getByText('54.8%', { exact: true })).toBeVisible()
})

test('TC-FR-QUAL-05-06-E2E: [SCR-QUAL-01] 등급은 코드 목록(QUALITY_GRADE_SYSTEM)에서 오고 체계별로 나뉘며, 이 화면에는 등급 코드를 만들거나 지우는 버튼이 없다', async ({ page }) => {
  const fake = await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  expect(fake.calls).toContain('GET /code-categories')
  expect(fake.urls.some((u) => u.startsWith('/api/v1/code-categories') && u.includes('QUALITY_GRADE_SYSTEM'))).toBe(true)
  const form = region(page, '품질검사 등록')
  // the group rows (공식 등급 / 거래처 등급) are the field labels, never choices
  for (const name of ['공식 등급', '거래처 등급']) {
    const texts = await form.getByLabel(name, { exact: true }).locator('option').allTextContents()
    expect(texts).not.toContain('공식 등급')
    expect(texts).not.toContain('거래처 등급')
  }
  await expect(page.getByText('등급 체계(대분류·상세코드)는 기준정보 코드 관리에서 시스템관리자가 관리합니다.')).toBeVisible()
  await expect(page.getByRole('button', { name: /등급 (추가|코드)|코드 (추가|등록|삭제)/ })).toHaveCount(0)
})

test('TC-FR-QUAL-06-06-E2E: [SCR-QUAL-01] 공식 등급 4단계가 코드 순서대로 나오고, 정량 기준이 확정되지 않은 등급은 \'기준 미확정\'으로 표시된다', async ({ page }) => {
  await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  const form = region(page, '품질검사 등록')
  const official = await form.getByLabel('공식 등급', { exact: true }).locator('option').allTextContents()
  expect(official).toEqual(['선택 안 함', '특 (기준 미확정)', '상 (기준 미확정)', '보통 (기준 미확정)', '규격 외 (기준 미확정)'])
  const buyer = await form.getByLabel('거래처 등급', { exact: true }).locator('option').allTextContents()
  expect(buyer.some((t) => t.includes('기준 미확정'))).toBe(false) // an approved code needs no mark
  await expect(page.getByText('등급별 정량 기준은 공식 기준서 확인 전까지 확정값이 아닙니다. 등급은 측정값으로 자동 판정하지 않고 사람이 선택합니다.')).toBeVisible()
  // the list shows an unconfirmed grade with the mark too, never as a plain confirmed value
  await expect(testRow(page, '2027-09-25').getByRole('cell').nth(1)).toContainText('상')
  await expect(testRow(page, '2027-09-25').getByRole('cell').nth(1)).toContainText('기준 미확정')
  await expect(testRow(page, '2027-10-06').getByRole('cell').nth(2)).not.toContainText('기준 미확정') // buyer grade A (approved)
})

test('TC-FR-QUAL-01-08-E2E: 반응형 — 좁은 화면에서도 페이지가 가로로 넘치지 않고(표는 자체 스크롤) 작은 화면에서 검사 목록을 열 수 있다', async ({ page }) => {
  await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await openTest(page, '2027-09-25')
  await expect(testDetail(page)).toBeVisible()
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  expect(overflow).toBeLessThanOrEqual(1)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-QUAL-01-08-E2E: 상세 — 검사 정보와 등급(읽기 전용)을 보여 주고 행 작업은 정정·등급 변경 요청·품질검사 취소뿐이다', async ({ page }) => {
  await enter(page, LIST)
  await qualityReady(page)
  await pickCycle(page)
  await openTest(page, '2027-10-12')
  const d = testDetail(page)
  await expect(d).toContainText('보통') // official grade GRADE2
  await expect(d).toContainText('검사일')
  await expect(d.getByRole('button')).toHaveText(['측정값 정정', '품질검사 취소'])
  await expect(d.getByRole('link', { name: '등급 변경 요청', exact: true })).toBeVisible()
})
