// @trace FR-PEST-02 FR-PEST-03 FR-PEST-01 FR-AUTH-04
// AI pest advice: the request on SCR-PEST-M-01, the display on every AI surface (mobile card, PC detail summary, SCR-PEST-02) and the review on SCR-PEST-02.
// MOCK MODE (support/fakePest.ts, shaped like the real WO-403 backend incl. the stub-mode 503 AI_UNAVAILABLE and the 429 limits). NFR-PEST-01: every surface shows
// the fixed '참고용' banner, the confidence badge (A/B/C), the disclaimer and the review-status badge, above the advice text. Values of agrochemicals stay marked
// '미검토' until the review status is REVIEWED (FR-PEST-03). Requester != reviewer (ADR-0103 #5). The advice request carries no body at all (the server builds the
// six allowed items from the record id; the screen sends no free text, field or money). Each role case is one test (QA-D-063).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, P2, R1, R2, R_OWN, UNREVIEWED_LABEL, type RoleCode } from './support/fakePest'
import { LIST, NEW, REFERENCE_BANNER, REVIEW, enter, fillMobile, formReady, openRow, pestWrites, roleRegion } from './support/helpers'

const save = (page: Page) => page.getByRole('button', { name: '저장', exact: true })
const askAdvice = (page: Page) => page.getByRole('button', { name: 'AI 조언 받기' })
const aiRegion = (page: Page) => page.getByRole('region', { name: 'AI 조언 결과' })
const card = (scope: ReturnType<Page['locator']> | Page) => scope.getByRole('region', { name: 'AI 조언(참고용)' })
const reviewDetail = (page: Page) => roleRegion(page, 'AI 조언 상세')
const pendingList = (page: Page) => roleRegion(page, 'AI 조언 검토 대기')
const reviewForm = (page: Page) => page.getByRole('form', { name: 'AI 조언 검토' })

/** Every mark of NFR-PEST-01 inside one card, visible, and above the advice text. */
async function expectMarks(c: ReturnType<typeof card>, conf: 'A' | 'B' | 'C', status: string) {
  await expect(c.getByText(REFERENCE_BANNER, { exact: true })).toBeVisible()
  await expect(c.getByText(`신뢰도 ${conf}`, { exact: true })).toBeVisible()
  await expect(c.getByText('확정 진단이나 방제 지시가 아닙니다')).toBeVisible()
  await expect(c.getByText(status, { exact: true }).first()).toBeVisible()
  const banner = await c.getByText(REFERENCE_BANNER, { exact: true }).boundingBox()
  const body = await c.locator('.ai-advice-text').first().boundingBox()
  if (banner && body) expect(banner.y).toBeLessThan(body.y)
}

async function savedRecord(page: Page, area = '30') {
  await formReady(page)
  await page.getByLabel('작형', { exact: true }).selectOption(C1)
  await fillMobile(page, { pest: '도열병', severity: '보통', area })
  await save(page).click()
  await expect(page.getByRole('status').filter({ hasText: '병해충 기록을 저장했습니다' })).toBeVisible()
}

test.describe('SCR-PEST-M-01 AI 조언 요청·표시', () => {
  test('TC-FR-PEST-02-05-E2E: 화면 흐름 — SCR-PEST-M-01 저장 → AI 조언 받기(본문 없음) → 조언 카드 → SCR-PEST-02에서 같은 조언 확인', async ({ page }) => {
    const fake = await enter(page, NEW, 'FARM_MANAGER')
    await savedRecord(page)
    await askAdvice(page).dblclick() // a double tap sends one request
    const region = aiRegion(page)
    await expectMarks(card(region), 'B', '초안')
    await expect(card(region)).toContainText('도열병이 의심됩니다')
    expect(fake.adviceRequests).toHaveLength(1)
    // Nothing but the record id leaves the screen: no body, no query, no free text, no field, no money.
    expect(fake.adviceRequests[0].body).toBeNull()
    expect(fake.adviceRequests[0].url).toMatch(/^\/api\/v1\/pest-logs\/[0-9a-f-]{36}\/ai-advice$/)
    // to SCR-PEST-02 (PC, review authority): the same advice
    await region.getByRole('link', { name: '검토 화면에서 확인' }).click()
    await expect(page).toHaveURL(/\/pest\/ai-reviews\?response_id=/)
    await expect(page.getByRole('heading', { level: 1, name: 'AI 조언 검토' })).toBeVisible()
    await expectMarks(card(reviewDetail(page)), 'B', '초안')
    await expect(card(reviewDetail(page))).toContainText('도열병이 의심됩니다')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('조언 응답 지연: 로딩 표시 후 카드가 나타난다, 진행 중에는 버튼이 비활성(더블클릭 방지)', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    fake.ai.delayMs = 900
    await savedRecord(page)
    await askAdvice(page).click()
    await expect(askAdvice(page)).toBeDisabled()
    await expect(page.getByText('AI 조언을 만드는 중입니다')).toBeVisible()
    await expectMarks(card(aiRegion(page)), 'B', '초안')
    expect(fake.adviceRequests).toHaveLength(1)
  })

  test('조언 재사용(200 reused): 다시 받기를 누르면 방금 받은 조언을 다시 보여 준다는 안내와 함께 같은 표시 규칙', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await savedRecord(page)
    await askAdvice(page).click()
    await expectMarks(card(aiRegion(page)), 'B', '초안')
    await page.getByRole('button', { name: '조언 다시 받기' }).click()
    await expect(page.getByText('방금 받은 조언을 다시 보여 드립니다')).toBeVisible()
    await expectMarks(card(aiRegion(page)), 'B', '초안')
    expect(fake.advices.filter((a) => a.created_at.startsWith('2027-10-20'))).toHaveLength(1)
  })

  test('스텁 모드·AI 불가(503 AI_UNAVAILABLE): 안내를 보이고 병해충 기록은 그대로, 조언 카드는 만들지 않으며 다시 시도할 수 있다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    fake.ai.mode = 'unavailable'
    await savedRecord(page)
    await askAdvice(page).click()
    const alert = page.getByRole('alert').filter({ hasText: '지금은 AI 조언을 받을 수 없습니다' })
    await expect(alert).toBeVisible()
    await expect(alert).toContainText('병해충 기록은 그대로')
    await expect(card(page)).toHaveCount(0) // no card = nothing that could look like an advice
    await expect(page.getByRole('status').filter({ hasText: '병해충 기록을 저장했습니다' })).toBeVisible() // the saved record is untouched
    expect(fake.rows.filter((r) => r.damaged_area_m2 === 30)).toHaveLength(1)
    // retry works once the model is back
    fake.ai.mode = 'ok'
    await alert.getByRole('button', { name: '다시 시도' }).click()
    await expectMarks(card(aiRegion(page)), 'B', '초안')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('월 사용 한도 도달(503 AI_BUDGET_REACHED): 같은 안내(내부 한도는 설명하지 않는다), 기록은 영향 없음', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    fake.ai.mode = 'budget'
    await savedRecord(page)
    await askAdvice(page).click()
    await expect(page.getByRole('alert')).toContainText('AI 조언을 받을 수 없습니다')
    await expect(card(page)).toHaveCount(0)
  })

  test('호출 제한(429): 분당 제한은 잠시 후 다시, 일일 제한은 내일 다시 — 서버 문구를 그대로 안내하고 5xx 오류로 보이지 않는다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    fake.ai.mode = 'rate'
    await savedRecord(page)
    await askAdvice(page).click()
    const alert = page.getByRole('alert').filter({ hasText: '너무 잦습니다' })
    await expect(alert).toContainText('잠시 후 다시 시도해 주세요')
    await expect(alert).not.toContainText('오류')
    await expect(card(page)).toHaveCount(0)
    await expect(askAdvice(page)).toBeEnabled()
    fake.ai.mode = 'rate_daily'
    await askAdvice(page).click()
    await expect(page.getByRole('alert').filter({ hasText: '내일 다시 시도해 주세요' })).toBeVisible()
  })

  test('진행 중 409: 이미 요청 중이라는 안내', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    fake.ai.mode = 'inflight'
    await savedRecord(page)
    await askAdvice(page).click()
    await expect(page.getByRole('alert')).toContainText('이미 요청하는 중')
  })

  test('마감 월 409: 조언 요청도 재오픈 요청 절차를 안내한다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    fake.ai.mode = 'closed'
    await savedRecord(page)
    await askAdvice(page).click()
    await expect(page.getByRole('alert').filter({ hasText: '마감' })).toContainText('재오픈')
  })

  test('TC-FR-PEST-02-07-E2E: OFFLINE — 연결이 없으면 조언 요청 버튼이 사유와 함께 비활성, 복구 후 요청하면 1건만', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await savedRecord(page)
    await page.context().setOffline(true)
    await expect(askAdvice(page)).toBeDisabled()
    await expect(page.getByText('연결이 없어 AI 조언을 요청할 수 없습니다')).toBeVisible()
    expect(fake.adviceRequests).toEqual([])
    await page.context().setOffline(false)
    await expect(askAdvice(page)).toBeEnabled()
    await askAdvice(page).click()
    await expectMarks(card(aiRegion(page)), 'B', '초안')
    expect(fake.adviceRequests).toHaveLength(1)
  })

  test('TC-FR-PEST-02-07-E2E (drop): 요청 중 연결이 끊기면 다시 시도 안내, 기록·입력은 그대로, 다시 시도하면 조언이 한 번만 만들어진다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await savedRecord(page)
    fake.ai.mode = 'network'
    await askAdvice(page).click()
    const alert = page.getByRole('alert').filter({ hasText: '연결' })
    await expect(alert).toContainText('다시 시도')
    await expect(page.getByRole('status').filter({ hasText: '병해충 기록을 저장했습니다' })).toBeVisible()
    fake.ai.mode = 'ok'
    await alert.getByRole('button', { name: '다시 시도' }).click()
    await expectMarks(card(aiRegion(page)), 'B', '초안')
    expect(fake.advices.filter((a) => a.requested_by !== '' && a.created_at.startsWith('2027-10-20'))).toHaveLength(1)
  })

  test('TC-FR-PEST-03-08-E2E: OFFLINE — 받아 둔 조언 카드는 연결이 끊겨도 모든 표시(참고용·신뢰도·면책·미검토)가 그대로, 의견 보내기만 막힌다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    fake.ai.tags = true
    fake.ai.text = '수화제를 1000배로 희석하세요. 도열병이 의심됩니다.'
    await savedRecord(page)
    await askAdvice(page).click()
    const c = card(aiRegion(page))
    await expectMarks(c, 'C', '공식 근거 필요')
    await page.context().setOffline(true)
    await expectMarks(c, 'C', '공식 근거 필요')
    await expect(c.locator('mark', { hasText: '1000배' })).toBeVisible()
    await expect(page.getByRole('button', { name: '도움됨' })).toBeDisabled()
    await expect(page.getByText('연결이 없어 의견을 보낼 수 없습니다')).toBeVisible()
    await page.context().setOffline(false)
    await page.getByRole('button', { name: '도움됨' }).click()
    await expect(page.getByRole('status').filter({ hasText: '의견을 보냈습니다' })).toBeVisible()
    expect(fake.feedback).toHaveLength(1)
    expect(fake.feedback[0].rating).toBe('HELPFUL')
  })

  test('조언 피드백: 도움됨 / 도움 안 됨 한 번만, 보낸 뒤에는 비활성', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await savedRecord(page)
    await askAdvice(page).click()
    await expect(card(aiRegion(page))).toBeVisible()
    await page.getByRole('button', { name: '도움 안 됨' }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '의견을 보냈습니다' })).toBeVisible()
    expect(fake.feedback).toEqual([{ response_id: expect.any(String), rating: 'NOT_HELPFUL', comment: null }])
    await expect(page.getByRole('button', { name: '도움됨' })).toBeDisabled()
  })
})

test.describe('SCR-PEST-02 AI 조언 검토 — 미검토 수치와 검토', () => {
  test('TC-FR-PEST-03-06-E2E: 화면 흐름 — SCR-PEST-M-01 조언(미검토 수치 표시) → SCR-PEST-02 검토 대기 → 검토 완료(출처 필수) → 확정 표시와 이력', async ({ page }) => {
    const fake = await enter(page, NEW, 'FARM_OWNER')
    fake.ai.tags = true
    fake.ai.text = '수화제를 1000배로 희석하세요. 도열병이 의심됩니다.'
    await savedRecord(page)
    await askAdvice(page).click()
    const mc = card(aiRegion(page))
    await expectMarks(mc, 'C', '공식 근거 필요')
    // unreviewed agrochemical values are marked inside the text, never shown like confirmed values
    await expect(mc.locator('mark', { hasText: '수화제' })).toBeVisible()
    await expect(mc.locator('mark', { hasText: '1000배' })).toBeVisible()
    await expect(mc).toContainText('미검토')
    await expect(mc).toContainText('확정값 아님')
    await expect(mc).not.toContainText('검토 완료(출처')

    // The record is the viewer's own request, so SCR-PEST-02 shows it with every mark but the review stays with another reviewer.
    await aiRegion(page).getByRole('link', { name: '검토 화면에서 확인' }).click()
    await expect(page).toHaveURL(/\/pest\/ai-reviews\?response_id=/)
    await expectMarks(card(reviewDetail(page)), 'C', '공식 근거 필요')
    await expect(reviewForm(page).getByRole('button', { name: '검토상태 변경' })).toBeDisabled()
  })

  test('TC-FR-PEST-03-06-E2E (review): 검토 대기 목록에서 다른 사람의 조언을 열어 REVIEWED로 바꾸면 출처가 붙은 검토 완료 표시와 이력이 생긴다', async ({ page }) => {
    const fake = await enter(page, REVIEW, 'FARM_MANAGER')
    await expect(page.getByRole('heading', { level: 1, name: 'AI 조언 검토' })).toBeVisible()
    expect(fake.urls.some((u) => u.startsWith('/api/v1/approvals/pending?') && u.includes('type=PEST_DISEASE_APPROVE'))).toBe(true)
    // only advice of other people that is not yet REVIEWED is waiting (own request R_OWN and REVIEWED R2 are not in the list)
    await expect(pendingList(page).getByRole('button')).toHaveCount(1)
    await pendingList(page).getByRole('button').first().click()
    const d = reviewDetail(page)
    await expectMarks(card(d), 'B', '초안')
    await expect(card(d).locator('mark', { hasText: '1000배' })).toBeVisible()
    await expect(card(d)).toContainText(UNREVIEWED_LABEL.slice(0, 8)) // '미검토 - 공식'
    const f = reviewForm(page)
    await f.getByLabel('검토상태').selectOption('REVIEWED')
    await f.getByRole('button', { name: '검토상태 변경' }).click()
    await expect(f.getByText('사유를 입력해 주세요.')).toBeVisible()
    await expect(f.getByText('기관명을 입력해 주세요.')).toBeVisible() // REVIEWED needs source_ref: institution, document, date
    await expect(f.getByText('자료명을 입력해 주세요.')).toBeVisible()
    await expect(f.getByText('확인일을 입력해 주세요.')).toBeVisible()
    expect(pestWrites(fake)).toEqual([]) // nothing sent
    await f.getByLabel('사유').fill('센터 회신 확인')
    await f.getByLabel('기관명').fill('무안 농업기술센터')
    await f.getByLabel('자료명').fill('벼 병해충 방제 지침')
    await f.getByLabel('확인일').fill('2027-10-19')
    await f.getByRole('button', { name: '검토상태 변경' }).click()
    await expect(page.getByRole('status').filter({ hasText: '검토상태를 변경했습니다' })).toBeVisible()
    expect(pestWrites(fake)[0]).toMatchObject({
      key: `PATCH /ai-responses/${R1}/review`,
      body: { review_status: 'REVIEWED', reason: '센터 회신 확인', source_ref: { institution: '무안 농업기술센터', document_name: '벼 병해충 방제 지침', confirmed_date: '2027-10-19' }, expected_updated_at: '2027-10-12T02:00:00+00:00' },
    })
    // only now the values are shown as confirmed, with the source
    await expectMarks(card(d), 'B', '검토 완료')
    await expect(card(d)).toContainText('검토 완료(출처: 무안 농업기술센터 · 벼 병해충 방제 지침 · 2027-10-19)')
    await expect(card(d)).not.toContainText('확정값 아님')
    await expect(card(d)).toContainText(REFERENCE_BANNER) // the banner and disclaimer stay after the review too
    // history
    const h = d.getByRole('region', { name: '검토 이력' })
    await expect(h).toContainText('초안')
    await expect(h).toContainText('검토 완료')
    await expect(h).toContainText('센터 회신 확인')
    await expect(h).toContainText('무안 농업기술센터')
    // the pending list no longer holds it
    await expect(pendingList(page).getByRole('button')).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('검토상태를 REVIEWED 밖으로(공식 근거 필요 / 농업기술센터 검토 필요) 바꾸는 데는 사유만 필요하고 source_ref는 보내지 않는다', async ({ page }) => {
    const fake = await enter(page, `${REVIEW}?response_id=${R1}`, 'FARM_OWNER')
    const f = reviewForm(page)
    await expect(f.getByLabel('기관명')).toHaveCount(0) // source_ref fields appear only for REVIEWED
    await f.getByLabel('검토상태').selectOption('LOCAL_CENTER_REVIEW_REQUIRED')
    await f.getByLabel('사유').fill('센터에 문의함')
    await f.getByRole('button', { name: '검토상태 변경' }).click()
    await expect(page.getByRole('status').filter({ hasText: '검토상태를 변경했습니다' })).toBeVisible()
    expect(pestWrites(fake)[0].body).toEqual({ review_status: 'LOCAL_CENTER_REVIEW_REQUIRED', reason: '센터에 문의함', expected_updated_at: '2027-10-12T02:00:00+00:00' })
    await expectMarks(card(reviewDetail(page)), 'B', '농업기술센터 검토 필요')
    // the same status again is refused by the server with a clear message
    await f.getByLabel('검토상태').selectOption('LOCAL_CENTER_REVIEW_REQUIRED')
    await f.getByLabel('사유').fill('다시')
    await f.getByRole('button', { name: '검토상태 변경' }).click()
    await expect(page.getByRole('alert')).toContainText('이미 같은 검토 상태')
  })

  test('TC-FR-PEST-03-06-E2E (requester): 요청자 본인의 조언은 검토 버튼이 사유와 함께 비활성, 서버 403도 같은 안내', async ({ page }) => {
    const fake = await enter(page, `${REVIEW}?response_id=${R_OWN}`, 'FARM_MANAGER')
    const f = reviewForm(page)
    await expect(f.getByRole('button', { name: '검토상태 변경' })).toBeDisabled()
    await expect(f.getByText('본인이 요청한 AI 조언은 검토할 수 없습니다')).toBeVisible()
    await expect(f.getByText('요청자와 검토자는 달라야')).toBeVisible()
    expect(pestWrites(fake)).toEqual([])
    // the card is still fully marked
    await expectMarks(card(reviewDetail(page)), 'C', '초안')
  })

  test('TC-FR-PEST-03-06-E2E (403): 서버가 본인 요청을 403으로 거절하면 안내 문구와 함께 상태는 그대로', async ({ page }) => {
    const fake = await enter(page, `${REVIEW}?response_id=${R1}`, 'FARM_OWNER')
    const f = reviewForm(page)
    await expect(f.getByRole('button', { name: '검토상태 변경' })).toBeEnabled() // the screen read it as someone else's request
    fake.advices.find((a) => a.response_id === R1)!.requested_by = '00000000-0000-4000-8000-0000000000f1' // the server knows it is mine
    await f.getByLabel('검토상태').selectOption('OFFICIAL_SOURCE_REQUIRED')
    await f.getByLabel('사유').fill('근거 필요')
    await f.getByRole('button', { name: '검토상태 변경' }).click()
    await expect(page.getByRole('alert')).toContainText('본인이 요청한 AI 조언은 검토할 수 없습니다')
    expect(fake.advices.find((a) => a.response_id === R1)!.review_status).toBe('DRAFT')
  })

  test('마감 월 검토 409: 재오픈 요청 안내(링크 포함), 상태는 그대로', async ({ page }) => {
    const fake = await enter(page, `${REVIEW}?response_id=${R1}`, 'FARM_OWNER')
    fake.rows.find((r) => r.pest_log_id === P2)!.occurred_date = '2027-09-12'
    const f = reviewForm(page)
    await f.getByLabel('검토상태').selectOption('OFFICIAL_SOURCE_REQUIRED')
    await f.getByLabel('사유').fill('근거 필요')
    await f.getByRole('button', { name: '검토상태 변경' }).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
    await expect(banner.getByRole('link', { name: '재오픈 요청 작성' })).toBeVisible()
  })

  test('검토 대기가 없으면 안내', async ({ page }) => {
    const fake = await enter(page, REVIEW, 'FARM_OWNER')
    await expect(pendingList(page).getByRole('button')).toHaveCount(1)
    fake.advices.forEach((a) => (a.review_status = 'REVIEWED'))
    await page.getByRole('button', { name: '새로 고침' }).click()
    await expect(page.getByText('검토 대기 중인 AI 조언이 없습니다')).toBeVisible()
  })

  test('조언 의견(PC): 도움됨 / 도움 안 됨 + 코멘트를 보낸다', async ({ page }) => {
    const fake = await enter(page, `${REVIEW}?response_id=${R2}`, 'FARM_OWNER')
    const d = reviewDetail(page)
    await expectMarks(card(d), 'A', '검토 완료')
    await d.getByLabel('의견 메모(선택)').fill('현장 상황과 맞았습니다')
    await d.getByRole('button', { name: '도움됨' }).click()
    await expect(page.getByRole('status').filter({ hasText: '의견을 보냈습니다' })).toBeVisible()
    expect(fake.feedback).toEqual([{ response_id: R2, rating: 'HELPFUL', comment: '현장 상황과 맞았습니다' }])
  })
})

// ---- ROLE: one role per case ---------------------------------------------------------------------------------------------------------------------------

const REVIEWERS: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER']
test.describe('화면 권한(ROLE) — AI 조언', () => {
  for (const role of REVIEWERS) {
    test(`TC-FR-PEST-02-06-E2E: ${role} — SCR-PEST-02 검토 영역·검토 대기 목록이 있고 AI 조언을 요청·조회할 수 있다`, async ({ page }) => {
      await enter(page, `${REVIEW}?response_id=${R1}`, role)
      await expect(reviewForm(page)).toBeVisible()
      await expect(reviewForm(page).getByRole('button', { name: '검토상태 변경' })).toBeEnabled()
      await expect(pendingList(page).getByRole('button')).toHaveCount(1)
      await expectMarks(card(reviewDetail(page)), 'B', '초안')
    })
    test(`TC-FR-PEST-03-07-E2E: ${role} — 검토상태를 바꿀 수 있고 요청자 본인 조언만 사유와 함께 비활성`, async ({ page }) => {
      await enter(page, `${REVIEW}?response_id=${R_OWN}`, role)
      await expect(reviewForm(page).getByRole('button', { name: '검토상태 변경' })).toBeDisabled()
      await expect(reviewForm(page)).toContainText('본인이 요청한')
    })
  }

  test('TC-FR-PEST-02-06-E2E: CONSULTANT — AI 조언은 조회만(검토 영역·검토 대기 목록 비노출), 모든 표시는 그대로', async ({ page }) => {
    const fake = await enter(page, `${REVIEW}?response_id=${R1}`, 'CONSULTANT')
    await expectMarks(card(reviewDetail(page)), 'B', '초안')
    await expect(page.getByRole('form', { name: 'AI 조언 검토' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '검토상태 변경' })).toHaveCount(0)
    await expect(pendingList(page).getByRole('button')).toHaveCount(0)
    expect(pestWrites(fake)).toEqual([])
  })
  test('TC-FR-PEST-03-07-E2E: CONSULTANT — 검토 UI 자체가 없고 PATCH 요청도 없다', async ({ page }) => {
    const fake = await enter(page, `${REVIEW}?response_id=${R1}`, 'CONSULTANT')
    await expect(reviewDetail(page)).toBeVisible()
    await expect(page.getByLabel('검토상태')).toHaveCount(0)
    expect(fake.writes.filter((w) => w.key.startsWith('PATCH'))).toEqual([])
  })

  test('TC-FR-PEST-02-06-E2E: FIELD_WORKER — SCR-PEST-02는 막힘(모바일 입력 화면으로), 모바일 카드에서는 조언 조회·요청·의견만, 검토 영역 없음', async ({ page }) => {
    const fake = await enter(page, REVIEW, 'FIELD_WORKER')
    await expect(page).not.toHaveURL(/ai-reviews/)
    await expect(page.getByRole('form', { name: 'AI 조언 검토' })).toHaveCount(0)
    expect(fake.urls.filter((u) => u.startsWith('/api/v1/approvals'))).toEqual([])
    await savedRecord(page)
    await askAdvice(page).click()
    await expectMarks(card(aiRegion(page)), 'B', '초안')
    await expect(aiRegion(page).getByRole('link', { name: '검토 화면에서 확인' })).toHaveCount(0) // the field worker has no PC review screen
    await expect(page.getByLabel('검토상태')).toHaveCount(0)
  })
  test('TC-FR-PEST-03-07-E2E: FIELD_WORKER — 검토 요청(PATCH)을 보내는 화면 요소가 어디에도 없다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await savedRecord(page)
    await askAdvice(page).click()
    await expect(card(aiRegion(page))).toBeVisible()
    await expect(page.getByRole('button', { name: /검토/ })).toHaveCount(0)
    expect(fake.writes.filter((w) => w.key.startsWith('PATCH'))).toEqual([])
  })

  for (const role of ['SYS_ADMIN', 'SALES_MANAGER', 'ACCOUNT_MANAGER'] as RoleCode[]) {
    test(`TC-FR-PEST-02-06-E2E: ${role} — AI 조언 화면은 권한 없음 안내, 요청 0`, async ({ page }) => {
      const fake = await enter(page, REVIEW, role)
      await expect(page).toHaveURL(/\/forbidden/)
      expect(fake.calls.filter((c) => /ai-responses|approvals|pest-logs/.test(c))).toEqual([])
    })
  }
})

// ---- NFR-PEST-01: every AI surface carries the marks ---------------------------------------------------------------------------------------------------

test.describe('NFR-PEST-01 모든 AI 표면의 상시 표시 (WO-422 지원 증거, 릴리스 게이트 행은 qa·W5)', () => {
  test('PC 병해충 상세의 요약 카드: 초안·검토 완료 각각에 참고용·신뢰도·면책·검토 상태', async ({ page }) => {
    await enter(page, LIST, 'FARM_MANAGER')
    await openRow(page, '2027-10-12')
    await expectMarks(card(roleRegion(page, '병해충 상세')), 'B', '초안')
    await expect(card(roleRegion(page, '병해충 상세'))).toContainText('확정값 아님')
    await openRow(page, '2027-10-15')
    await expectMarks(card(roleRegion(page, '병해충 상세')), 'A', '검토 완료')
    await expect(card(roleRegion(page, '병해충 상세'))).toContainText('검토 완료(출처: 무안 농업기술센터')
  })

  test('SCR-PEST-02: 직접 연 조언과 검토 대기 목록에서 연 조언', async ({ page }) => {
    await enter(page, `${REVIEW}?response_id=${R1}`, 'FARM_MANAGER')
    await expectMarks(card(reviewDetail(page)), 'B', '초안')
    await pendingList(page).getByRole('button').first().click()
    await expectMarks(card(reviewDetail(page)), 'B', '초안')
  })

  test('조언이 없을 때·실패했을 때는 카드 자체가 없다(참고용 표시 없는 조언 본문이 나타나지 않는다)', async ({ page }) => {
    await enter(page, LIST, 'FARM_MANAGER')
    await openRow(page, '2027-10-10') // no advice
    await expect(card(roleRegion(page, '병해충 상세'))).toHaveCount(0)
    await expect(roleRegion(page, '병해충 상세')).toContainText('아직 AI 조언이 없습니다')
  })

  test('조언 응답에 면책 문구나 신뢰도가 빠져 있어도 화면이 고정 문구로 보완한다(상시 표시)', async ({ page }) => {
    const fake = await enter(page, `${REVIEW}?response_id=${R1}`, 'FARM_MANAGER')
    expect(fake.advices.length).toBeGreaterThan(0)
    await page.route(`**/api/v1/ai-responses/${R1}`, (r) =>
      r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ response_id: R1, pest_log_id: P2, crop_cycle_id: C1, advice: { summary: '요약만 있습니다', probable_causes: [], checks: [] }, confidence_level: null, review_status: 'DRAFT', status_tags: [], review_source: null, requested_by: null }) }),
    )
    await page.getByRole('button', { name: '새로 고침' }).click()
    await pendingList(page).getByRole('button').first().click()
    const c = card(reviewDetail(page))
    await expect(c.getByText(REFERENCE_BANNER, { exact: true })).toBeVisible()
    await expect(c.getByText('신뢰도 확인 불가')).toBeVisible()
    await expect(c.getByText('확정 진단이나 방제 지시가 아닙니다')).toBeVisible()
  })
})
