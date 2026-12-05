// @trace FR-GROW-01 FR-GROW-02 FR-GROW-03 FR-GROW-04 FR-AUTH-04 FR-AUTH-25
// SCR-GROW-01 생육조사 현황·정정 (PC, route /growth) and the role rules of SCR-GROW-M-01 / SCR-GROW-01 / SCR-GROW-02. MOCK MODE (support/fakeGrowth.ts).
// List (oldest first = a time series) left, detail panel right. Reading = GROWTH_VIEW; correcting, cancelling and adding photos = GROWTH_CREATE (no permission = the
// control is not there). FIELD_WORKER has no access to this PC screen (register GG-05): the entry lands on the mobile input screen. No create button on the list (input is the
// mobile screen). Correction and cancel need a reason; the cancel button is '생육조사 취소' (never delete). A closed month disables both with the reason.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { openSidebar, sidebar } from '../menu/support/helpers'
import { SEED_PERMISSIONS } from '../menu/support/seedPermissions'
import { C1, C2, G1, G2, G3, G4, ST, type RoleCode } from './support/fakeGrowth'
import { LIST, NEW, SUMMARY, enter, growthWrites, listReady, openRow, pickCycle, png, region } from './support/helpers'

const records = (page: Page) => region(page, '생육조사 기록')
const detail = (page: Page) => region(page, '생육조사 상세')
const correction = (page: Page) => page.getByRole('form', { name: '생육조사 정정' })
const cancelForm = (page: Page) => page.getByRole('form', { name: '생육조사 취소' })
const row = (page: Page, text: string | RegExp) => records(page).getByRole('row', { name: text })

async function sidebarToList(page: Page) {
  await openSidebar(page)
  await sidebar(page).getByRole('button', { name: '영농관리' }).click()
  await sidebar(page).getByRole('link', { name: '생육 관리' }).click()
  await expect(page).toHaveURL(/\/growth$/)
  await listReady(page)
}

test.describe('SCR-GROW-01 생육조사 현황·정정', () => {
  test('TC-FR-GROW-01-11-E2E (PC): 화면 흐름 — Sidebar → 목록(날짜순 시계열, 취소 제외) → 행 열기 → 상세 패널·작형 요약 보기', async ({ page }) => {
    const fake = await enter(page, '/forbidden', 'FARM_MANAGER')
    await sidebarToList(page)
    await expect(page.getByRole('button', { name: /등록|추가|생성/ })).toHaveCount(0) // input belongs to the mobile screen
    const dates = await records(page).getByRole('row').locator('td:first-child').allTextContents()
    expect(dates.map((d) => d.trim())).toEqual(['2027-07-10', '2027-08-05', '2027-09-02', '2027-10-05']) // oldest first, the cancelled row is left out
    for (const c of ['조사일', '생육단계', '초장(cm)', '분얼수', '엽색', '출수일', '출수율(%)', '등숙상태', '도복여부', '사진 수', '작성자'])
      await expect(records(page).getByRole('columnheader', { name: c, exact: true })).toBeAttached()
    await expect(row(page, /2027-07-10/)).toContainText('분얼기')
    await expect(row(page, /2027-07-10/)).toContainText('18')
    await expect(row(page, /2027-08-05/)).toContainText('진녹색')
    await expect(row(page, /2027-09-02/)).toContainText('2027-08-30')
    await expect(row(page, /2027-09-02/)).toContainText('60')
    await expect(row(page, /2027-10-05/)).toContainText('호숙')
    await expect(row(page, /2027-10-05/)).toContainText('아니오')
    expect(fake.urls.some((u) => u.startsWith('/api/v1/growth-observations?') && u.includes('farm_business_id=') && !u.includes('crop_cycle_id'))).toBe(true) // account-wide on entry
    await openRow(page, '2027-07-10')
    await expect(detail(page).getByRole('heading', { level: 2, name: '2027-07-10 분얼기' })).toBeVisible()
    await expect(detail(page)).toContainText('10포기 평균') // measuring method (extra_data.measure_method)
    await detail(page).getByRole('link', { name: '작형 요약 보기' }).click()
    await expect(page).toHaveURL(new RegExp(`/growth/summary\\?crop_cycle_id=${C1}`))
    await expect(page.getByRole('heading', { level: 1, name: '작형별 생육 요약' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('필터: 작형·기간은 서버 조회, 생육단계는 불러온 목록에서 거른다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await pickCycle(page, C2)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/growth-observations?') && u.includes(`crop_cycle_id=${C2}`))).toBe(true)
    await expect(page.getByText('생육조사 기록이 없습니다')).toBeVisible()
    await pickCycle(page, C1)
    await page.getByLabel('기간 시작').fill('2027-08-01')
    await page.getByLabel('기간 끝').fill('2027-09-30')
    await page.getByRole('button', { name: '조회' }).click()
    expect(fake.urls.some((u) => u.includes('from=2027-08-01') && u.includes('to=2027-09-30'))).toBe(true)
    await expect(records(page).getByRole('row')).toHaveCount(3) // header + 2
    await page.getByLabel('기간 시작').fill('')
    await page.getByLabel('기간 끝').fill('')
    await page.getByRole('button', { name: '조회' }).click()
    await expect(records(page).getByRole('row')).toHaveCount(5) // header + 4
    await page.getByLabel('생육단계', { exact: true }).selectOption({ value: ST.HEADING })
    await expect(records(page).getByRole('row')).toHaveCount(2)
    await expect(row(page, /2027-09-02/)).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('정정: 사유 필수 → 바뀐 필드와 사유만 PATCH, 목록 갱신. 변경 없음·측정값 0개는 요청하지 않는다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-07-10')
    await detail(page).getByRole('button', { name: '정정' }).click()
    const f = correction(page)
    await expect(f).toBeVisible()
    await expect(f.getByLabel('생육단계', { exact: true })).toHaveValue(ST.TILLERING)
    await expect(f.getByLabel('분얼수')).toHaveValue('18')
    await expect(f.getByLabel('측정 방법')).toHaveValue('10포기 평균')
    await f.getByLabel('분얼수').fill('20')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible() // reason is mandatory: nothing sent
    expect(growthWrites(fake)).toEqual([])
    await f.getByLabel('정정 사유').fill('현장 재측정 결과')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(growthWrites(fake)).toHaveLength(1)
    expect(growthWrites(fake)[0].key).toBe(`PATCH /growth-observations/${G1}`)
    expect(growthWrites(fake)[0].body).toEqual({ tiller_count: 20, reason: '현장 재측정 결과', expected_updated_at: '2027-07-10T01:00:00+00:00' }) // only the change + reason + version read
    await expect(row(page, /2027-07-10/)).toContainText('20')
    // nothing changed -> no request
    await openRow(page, '2027-07-10')
    await detail(page).getByRole('button', { name: '정정' }).click()
    await correction(page).getByLabel('정정 사유').fill('같은 내용')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('바뀐 내용이 없습니다')).toBeVisible()
    expect(growthWrites(fake)).toHaveLength(1)
    // every measured value cleared -> the one-value rule (ADR-0056) stops it on the screen
    await correction(page).getByLabel('분얼수').fill('')
    await correction(page).getByLabel('초장(cm)').fill('')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(correction(page).getByText('측정값을 1개 이상 입력하세요')).toBeVisible()
    expect(growthWrites(fake)).toHaveLength(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-GROW-04-04-E2E (PC): 정정에서 단계를 바꾸면 필수 항목(잠정)을 표시하고 서버 422를 필드 옆에 보인다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await openRow(page, '2027-07-10')
    await detail(page).getByRole('button', { name: '정정' }).click()
    const f = correction(page)
    await expect(f.getByText('단계별 필수 항목은 잠정 기준입니다')).toBeVisible()
    await expect(f.locator('.gr-field', { has: page.getByLabel('분얼수') }).getByText('필수(잠정)')).toBeVisible() // 분얼기
    await f.getByLabel('생육단계', { exact: true }).selectOption({ label: '출수기' })
    await expect(f.locator('.gr-field', { has: page.getByLabel('분얼수') }).getByText('필수(잠정)')).toHaveCount(0)
    await expect(f.locator('.gr-field', { has: page.getByLabel('출수율(%)') }).getByText('필수(잠정)')).toBeVisible()
    await f.getByLabel('정정 사유').fill('단계 오기입')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText("이 생육단계에서는 '출수일' 항목이 필수입니다")).toBeVisible()
    await expect(f.getByText("이 생육단계에서는 '출수율(%)' 항목이 필수입니다")).toBeVisible()
    expect(growthWrites(fake)).toHaveLength(1) // the 422 answer
    await f.getByLabel('출수일').fill('2027-07-09')
    await f.getByLabel('출수율(%)').fill('101')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('출수율은 0~100 범위여야 합니다')).toBeVisible()
    await f.getByLabel('출수율(%)').fill('5')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(fake.rows.find((r) => r.observation_id === G1)).toMatchObject({ growth_stage_detail_id: ST.HEADING, heading_rate_pct: 5, heading_date: '2027-07-09' })
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('동시 수정(409 CONCURRENT_UPDATE): 안내와 다음 행동(새로 불러오기)을 보이고 입력은 남긴다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await openRow(page, '2027-07-10')
    await detail(page).getByRole('button', { name: '정정' }).click()
    fake.rows.find((r) => r.observation_id === G1)!.updated_at = '2027-07-10T02:00:00+00:00' // someone else saved meanwhile
    await correction(page).getByLabel('초장(cm)').fill('50')
    await correction(page).getByLabel('정정 사유').fill('재확인')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert')).toContainText('다른 사용자가 먼저 수정했습니다')
    await expect(page.getByRole('button', { name: '새로 불러오기' })).toBeVisible()
    await expect(correction(page).getByLabel('정정 사유')).toHaveValue('재확인')
  })

  test('생육조사 취소: 사유 필수, 업무 이름 버튼(삭제 없음), 취소 행은 회색·취소됨, 이후 정정·취소 불가', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    await openRow(page, '2027-10-05')
    await detail(page).getByRole('button', { name: '생육조사 취소' }).click()
    const c = cancelForm(page)
    await c.getByRole('button', { name: '취소 확정' }).click()
    await expect(c.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
    expect(growthWrites(fake)).toEqual([])
    await c.getByLabel('취소 사유').fill('중복 입력')
    await c.getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '생육조사를 취소했습니다' })).toBeVisible()
    expect(growthWrites(fake)[0]).toMatchObject({ key: `POST /growth-observations/${G4}/cancel`, body: { reason: '중복 입력' } })
    await expect(row(page, /2027-10-05/)).toContainText('취소됨')
    await expect(row(page, /2027-10-05/)).toHaveClass(/is-cancelled/)
    await openRow(page, '2027-10-05')
    await expect(detail(page).getByRole('button', { name: '정정' })).toBeDisabled()
    await expect(detail(page).getByRole('button', { name: '생육조사 취소' })).toBeDisabled()
    await expect(detail(page).getByText('취소된 기록은 정정·취소할 수 없습니다')).toBeVisible()
    // a re-read leaves the cancelled row out
    await page.getByRole('button', { name: '조회' }).click()
    await expect(row(page, /2027-10-05/)).toHaveCount(0)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('마감 월: 마감 상태를 미리 조회해 정정·취소를 사유와 함께 비활성(재오픈 링크), 사진 보기는 그대로', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-09-02')
    await expect.poll(() => fake.closeStatusCalls).toContain('2027-09')
    const note = detail(page).getByText(/마감된 월의 기록이라/)
    await expect(note).toBeVisible()
    await expect(detail(page).getByRole('button', { name: '정정' })).toBeDisabled()
    await expect(detail(page).getByRole('button', { name: '생육조사 취소' })).toBeDisabled()
    await expect(detail(page).getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', /\/close\/reopen/)
    await expect(detail(page).getByRole('button', { name: '사진 보기·추가' })).toBeEnabled()
    expect(growthWrites(fake)).toEqual([])
    // an open month is not blocked
    await openRow(page, '2027-08-05')
    await expect(detail(page).getByRole('button', { name: '정정' })).toBeEnabled()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('마감 월 409(서버가 최종): 사전 조회가 열림이라 해도 정정·취소가 재오픈 요청 절차 안내로 끝나고 기록은 그대로', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    fake.closeStatusBlind = true
    await listReady(page)
    await openRow(page, '2027-09-02')
    await detail(page).getByRole('button', { name: '정정' }).click()
    await correction(page).getByLabel('출수율(%)').fill('70')
    await correction(page).getByLabel('정정 사유').fill('오기입')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
    await expect(banner).not.toContainText('저장하지 못했습니다')
    await expect(banner.getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', /\/close\/reopen/)
    expect(fake.rows.find((r) => r.observation_id === G3)!.heading_rate_pct).toBe(60)
    await detail(page).getByRole('button', { name: '생육조사 취소' }).click()
    await cancelForm(page).getByLabel('취소 사유').fill('오기입')
    await cancelForm(page).getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '재오픈' }).last()).toBeVisible()
    expect(fake.rows.find((r) => r.observation_id === G3)!.cancelled_at).toBeNull()
  })

  test('사진: 상세에서 사진 보기·추가(PC 채널, Idempotency-Key), PC 3장 상한은 미리 안내하고 서버 409도 안내', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-07-10')
    await detail(page).getByRole('button', { name: '사진 보기·추가' }).click()
    const dlg = page.getByRole('dialog', { name: '생육조사 사진' })
    await expect(dlg).toBeVisible()
    await expect(dlg.getByText('PC 등록 0/3장 · 전체 0/5장')).toBeVisible()
    for (let i = 1; i <= 3; i++) {
      await dlg.getByLabel('사진 파일 선택').setInputFiles(png)
      await dlg.getByRole('button', { name: '사진 추가' }).click()
      await expect(dlg.getByText(`PC 등록 ${i}/3장`)).toBeVisible()
    }
    const uploads = growthWrites(fake).filter((w) => /\/photos$/.test(w.key))
    expect(uploads).toHaveLength(3)
    expect(new Set(uploads.map((u) => u.headers['idempotency-key'])).size).toBe(3) // a new key per photo
    expect(fake.photos.every((p) => p.upload_channel === 'PC' && !!p.description)).toBe(true)
    await expect(dlg.getByRole('img', { name: /^생육조사 사진 1/ })).toBeVisible() // thumbnails come from GET /files/{file_id} as Blob
    expect(fake.fileCalls.length).toBeGreaterThanOrEqual(3)
    await expect(dlg.getByRole('button', { name: '사진 추가' })).toBeDisabled()
    await expect(dlg.getByText('PC에서는 3장까지 등록할 수 있습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.keyboard.press('Escape')
    await expect(dlg).toHaveCount(0)
    await expect(row(page, /2027-07-10/)).toContainText('3') // 사진 수
  })

  test('작성자 열: 본인 기록은 "나"로, 다른 사람은 "다른 작성자"로', async ({ page }) => {
    await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await expect(row(page, /2027-07-10/)).toContainText('나')
    await expect(row(page, /2027-08-05/)).toContainText('다른 작성자')
  })

  test('목록 조회 실패: 연결 오류는 다시 조회 안내(조회 조건은 유지)', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    fake.offline = true
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByRole('alert')).toContainText('연결이 불안정해 조회하지 못했습니다')
    fake.offline = false
    await page.getByRole('button', { name: '다시 조회' }).click()
    await expect(row(page, /2027-08-05/)).toBeVisible()
  })

  test('G2(다른 작성자) 기록도 관리자는 정정할 수 있다(작성자 제한은 현장작업자에게만)', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-08-05')
    await expect(detail(page).getByRole('button', { name: '정정' })).toBeEnabled()
    expect(fake.rows.some((r) => r.observation_id === G2)).toBe(true)
  })
})

// ---- ROLE: one role per case (QA-D-063) --------------------------------------------------------------------------------------------------------------

const MANAGERS: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER']
const NO_GROW: RoleCode[] = ['SYS_ADMIN', 'SALES_MANAGER', 'ACCOUNT_MANAGER']

async function blockedEverywhere(page: Page, fake: Awaited<ReturnType<typeof enter>>, urls: string[]) {
  for (const url of urls) {
    await page.goto(`/login?redirect=${encodeURIComponent(url)}`)
    await page.getByLabel('사용자 ID').fill('farmer01')
    await page.getByLabel('비밀번호', { exact: true }).fill('password1')
    await page.getByRole('button', { name: '로그인' }).click()
    await expect(page).toHaveURL(/\/forbidden/)
  }
  expect(fake.calls.filter((c) => /growth-observations|growth-stages|growth-summary/.test(c))).toEqual([])
}
async function menuHidden(page: Page) {
  await openSidebar(page)
  const groupBtn = sidebar(page).getByRole('button', { name: '영농관리' })
  if (await groupBtn.count()) await groupBtn.click()
  await expect(sidebar(page).getByRole('link', { name: '생육 관리' })).toHaveCount(0)
}

test.describe('화면 권한(ROLE) — SCR-GROW-M-01 · SCR-GROW-01 · SCR-GROW-02', () => {
  for (const role of MANAGERS) {
    test(`TC-FR-GROW-01-12-E2E: ${role} — Sidebar에 보이고 정정·취소·사진 추가·작형 요약 보기가 있다`, async ({ page }) => {
      await enter(page, '/forbidden', role)
      await openSidebar(page)
      await sidebar(page).getByRole('button', { name: '영농관리' }).click()
      await expect(sidebar(page).getByRole('link', { name: '생육 관리' })).toBeVisible()
      await sidebar(page).getByRole('link', { name: '생육 관리' }).click()
      await listReady(page)
      await openRow(page, '2027-08-05')
      for (const b of ['정정', '생육조사 취소', '사진 보기·추가']) await expect(detail(page).getByRole('button', { name: b })).toBeEnabled()
      await expect(detail(page).getByRole('link', { name: '작형 요약 보기' })).toBeVisible()
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }

  test('TC-FR-GROW-01-12-E2E: CONSULTANT — 조회만(정정·취소·사진 추가 없음), 입력 화면은 막힘', async ({ page }) => {
    const fake = await enter(page, LIST, 'CONSULTANT')
    await listReady(page)
    await openRow(page, '2027-08-05')
    await expect(detail(page).getByRole('heading', { level: 2 })).toBeVisible()
    for (const b of ['정정', '생육조사 취소']) await expect(detail(page).getByRole('button', { name: b })).toHaveCount(0)
    await expect(detail(page).getByRole('button', { name: '사진 보기·추가' })).toBeVisible() // viewer only
    await detail(page).getByRole('button', { name: '사진 보기·추가' }).click()
    await expect(page.getByRole('dialog', { name: '생육조사 사진' }).getByRole('button', { name: '사진 추가' })).toHaveCount(0)
    await page.keyboard.press('Escape')
    expect(growthWrites(fake)).toEqual([])
  })

  test('TC-FR-GROW-01-12-E2E: FIELD_WORKER — PC 화면 접근 없음: 직접 URL도 모바일 입력 화면으로 보내고 PC 목록을 요청하지 않는다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FIELD_WORKER')
    await expect(page).toHaveURL(/\/m\/growth\/new/)
    await expect(page.getByRole('heading', { level: 1, name: '생육조사 입력' })).toBeVisible()
    await expect(page.getByRole('heading', { level: 1, name: '생육조사 현황' })).toHaveCount(0)
    expect(fake.urls.filter((u) => u.startsWith('/api/v1/growth-observations?') && !u.includes('crop_cycle_id'))).toEqual([]) // no account-wide PC list
  })

  for (const role of NO_GROW) {
    test(`TC-FR-GROW-01-12-E2E: ${role} — 생육 메뉴 비노출, 직접 URL은 권한 없음 안내, 요청 0`, async ({ page }) => {
      const fake = await enter(page, '/forbidden', role)
      await menuHidden(page)
      await blockedEverywhere(page, fake, [LIST, SUMMARY, NEW])
    })
  }

  // SCR-GROW-02: a card is shown only to a role holding its permission (register GG-06)
  for (const role of ['FARM_OWNER', 'FARM_MANAGER', 'CONSULTANT'] as RoleCode[]) {
    test(`TC-FR-GROW-02-05-E2E: ${role} — 요약 화면의 카드는 권한(GROWTH_VIEW·HARVEST_VIEW·QUALITY_VIEW)이 있는 것만 보인다`, async ({ page }) => {
      const held = new Set(SEED_PERMISSIONS[role])
      await enter(page, `${SUMMARY}?crop_cycle_id=${C1}`, role)
      await expect(page.getByRole('heading', { level: 1, name: '작형별 생육 요약' })).toBeVisible()
      await expect(region(page, '생육 추이')).toBeVisible()
      await expect(region(page, '수확 합계')).toHaveCount(held.has('HARVEST_VIEW') ? 1 : 0)
      await expect(region(page, '품질 요약')).toHaveCount(held.has('QUALITY_VIEW') ? 1 : 0)
      // reference only: no create, correct or cancel control on a read screen
      await expect(page.getByRole('button', { name: /정정|취소|저장|삭제/ })).toHaveCount(0)
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }

  test('TC-FR-GROW-02-05-E2E: FIELD_WORKER — 요약 화면은 PC 화면이라 모바일 입력 화면으로 보내고 요약을 요청하지 않는다', async ({ page }) => {
    const fake = await enter(page, `${SUMMARY}?crop_cycle_id=${C1}`, 'FIELD_WORKER')
    await expect(page).toHaveURL(/\/m\/growth\/new/)
    expect(fake.calls.filter((c) => /growth-summary/.test(c))).toEqual([])
  })

  for (const role of ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER'] as RoleCode[]) {
    test(`TC-FR-GROW-03-05-E2E: ${role} — 입력 화면(GROWTH_CREATE)에서 저장할 수 있고 금액 필드가 없다`, async ({ page }) => {
      const fake = await enter(page, NEW, role)
      await expect(page.getByRole('heading', { level: 1, name: '생육조사 입력' })).toBeVisible()
      await page.getByLabel('작형', { exact: true }).selectOption(C1)
      await page.getByLabel('생육단계', { exact: true }).selectOption({ label: '분얼기' })
      await page.getByLabel('분얼수').fill('11')
      await page.getByRole('button', { name: '저장', exact: true }).click()
      await expect(page.getByRole('status').filter({ hasText: '생육조사를 저장했습니다' })).toBeVisible()
      expect(growthWrites(fake).filter((w) => w.key === 'POST /growth-observations')).toHaveLength(1)
      await expect(page.getByLabel(/단가|금액|비용|손실/)).toHaveCount(0)
    })
  }
  for (const role of ['CONSULTANT', 'SYS_ADMIN', 'SALES_MANAGER', 'ACCOUNT_MANAGER'] as RoleCode[]) {
    test(`TC-FR-GROW-03-05-E2E: ${role} — 입력 화면은 권한 없음 안내로 막히고 요청이 없다`, async ({ page }) => {
      const fake = await enter(page, NEW, role)
      await expect(page).toHaveURL(/\/forbidden/)
      expect(fake.calls.filter((c) => /growth-/.test(c))).toEqual([])
    })
  }

  test('TC-FR-GROW-04-05-E2E: FARM_MANAGER — 단계 규칙이 걸리는 정정 화면은 GROWTH_CREATE 역할에게만 열린다(필수 표시·정정 저장)', async ({ page }) => {
    await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-08-05')
    await detail(page).getByRole('button', { name: '정정' }).click()
    await expect(correction(page).getByLabel('초장(cm)')).toBeVisible()
    await expect(correction(page).locator('.gr-field', { has: page.getByLabel('초장(cm)') }).getByText('필수(잠정)')).toBeVisible() // 유수형성기: 초장·엽색
    await expect(correction(page).locator('.gr-field', { has: page.getByLabel('엽색') }).getByText('필수(잠정)')).toBeVisible()
  })
  test('TC-FR-GROW-04-05-E2E: CONSULTANT — 정정 폼이 열리지 않고 단계 규칙 표시도 없다(조회만)', async ({ page }) => {
    await enter(page, LIST, 'CONSULTANT')
    await listReady(page)
    await openRow(page, '2027-08-05')
    await expect(page.getByRole('form', { name: '생육조사 정정' })).toHaveCount(0)
    await expect(page.getByText('필수(잠정)')).toHaveCount(0)
  })
  test('TC-FR-GROW-04-05-E2E: FIELD_WORKER — 단계 규칙은 모바일 입력 화면에서만 보이고 PC 정정 화면은 없다', async ({ page }) => {
    await enter(page, LIST, 'FIELD_WORKER')
    await expect(page).toHaveURL(/\/m\/growth\/new/)
    await expect(page.getByRole('form', { name: '생육조사 정정' })).toHaveCount(0)
    await page.getByLabel('생육단계', { exact: true }).selectOption({ label: '분얼기' })
    await expect(page.getByText('필수(잠정)')).toBeVisible()
  })

  test('응답·화면에 금액 키가 없다(관리자 PC 목록·상세·요약)', async ({ page }) => {
    const bodies: string[] = []
    page.on('response', async (r) => {
      if (/\/api\/v1\/(growth-|crop-cycles\/[^/]+\/growth-summary)/.test(r.url()) && r.headers()['content-type']?.includes('json')) bodies.push(await r.text().catch(() => ''))
    })
    await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-08-05')
    await expect(detail(page).getByRole('heading', { level: 2 })).toBeVisible()
    await detail(page).getByRole('link', { name: '작형 요약 보기' }).click()
    await expect(region(page, '생육 추이')).toBeVisible()
    expect(bodies.length).toBeGreaterThan(2)
    for (const b of bodies) expect(b).not.toMatch(/"[a-z_]*(price|cost|amount|profit|revenue|loss)[a-z_]*"\s*:/i)
    expect(await page.locator('#main-content').innerText()).not.toMatch(/단가|손실추정|금액|손익/)
  })
})
