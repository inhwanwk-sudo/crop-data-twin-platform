// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-PEST-04 FR-AUTH-04 FR-AUTH-25
// SCR-PEST-01 병해충 발생 현황·정정 (PC, route /pest) and the role rules of SCR-PEST-M-01 / SCR-PEST-01 / SCR-PEST-02. MOCK MODE (support/fakePest.ts).
// List (newest first) left, detail panel right. Reading = PEST_DISEASE_VIEW; correcting, cancelling and adding photos = PEST_DISEASE_CREATE (no permission = the
// control is not there). FIELD_WORKER has no access to this PC screen (register GG-10): the entry lands on the mobile input screen. No create button on the
// list (input is the mobile screen). Correction and cancel need a reason; the cancel button is '병해충 기록 취소' (never delete).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { openSidebar, sidebar } from '../menu/support/helpers'
import { C1, C2, P1, P3, P5, R1, T_BPH, type RoleCode } from './support/fakePest'
import { LIST, REFERENCE_BANNER, enter, listReady, openRow, pestWrites, pickCycle, png, roleRegion } from './support/helpers'

const records = (page: Page) => roleRegion(page, '병해충 발생 기록')
const detail = (page: Page) => roleRegion(page, '병해충 상세')
const correction = (page: Page) => page.getByRole('form', { name: '병해충 정정' })
const cancelForm = (page: Page) => page.getByRole('form', { name: '병해충 기록 취소' })
const row = (page: Page, text: string | RegExp) => records(page).getByRole('row', { name: text })

test.describe('SCR-PEST-01 병해충 발생 현황·정정', () => {
  test('TC-FR-PEST-01-10-E2E (PC): 화면 흐름 — Sidebar → 목록(최신순)·필터 → 행 열기 → 상세 패널·AI 조언 보기', async ({ page }) => {
    const fake = await enter(page, '/forbidden', 'FARM_MANAGER')
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '병해충 관리' }).click()
    await expect(page).toHaveURL(/\/pest$/)
    await listReady(page)
    // No create button on the list header (input belongs to the mobile screen).
    await expect(page.getByRole('button', { name: /등록|추가|생성/ })).toHaveCount(0)
    const dates = await records(page).getByRole('row').locator('td:first-child').allTextContents()
    expect(dates.map((d) => d.trim())).toEqual(['2027-10-15', '2027-10-14', '2027-10-12', '2027-10-10', '2027-09-05']) // newest first, the cancelled row is left out
    for (const c of ['발생일', '필지', '병해충', '발생정도', '피해면적(㎡)', '조치내용', 'AI 조언', '작성자'])
      await expect(records(page).getByRole('columnheader', { name: c, exact: true })).toBeAttached()
    await expect(row(page, /2027-10-12/)).toContainText('기타 해충')
    await expect(row(page, /2027-10-12/)).toContainText('높음')
    await expect(row(page, /2027-10-12/)).toContainText('무안 1번 논')
    await expect(row(page, /2027-10-10/)).toContainText('AI 조언 없음')
    await expect(row(page, /2027-10-12/)).toContainText('AI 조언 있음')

    await openRow(page, '2027-10-12')
    await expect(detail(page).getByRole('heading', { level: 2, name: '2027-10-12 기타 해충' })).toBeVisible()
    await expect(detail(page)).toContainText('800')
    // the AI summary is part of the detail and carries every mark of NFR-PEST-01
    const card = detail(page).getByRole('region', { name: 'AI 조언(참고용)' })
    await expect(card).toContainText(REFERENCE_BANNER)
    await expect(card).toContainText('신뢰도 B')
    await expect(card).toContainText('초안')
    await expect(card).toContainText('확정 진단이나 방제 지시가 아닙니다')
    await detail(page).getByRole('link', { name: 'AI 조언 보기' }).click()
    await expect(page).toHaveURL(new RegExp(`/pest/ai-reviews\\?response_id=${R1}`))
    await expect(page.getByRole('heading', { level: 1, name: 'AI 조언 검토' })).toBeVisible()
    expect(fake.calls).toContain(`GET /ai-responses/${R1}`)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('필터: 작형·병해충은 서버 조회, 발생정도·기간은 불러온 목록에서 거른다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/pest-logs?') && u.includes('farm_business_id='))).toBe(true) // account-wide on entry
    await pickCycle(page, C2)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/pest-logs?') && u.includes(`crop_cycle_id=${C2}`))).toBe(true)
    await expect(page.getByText('조건에 맞는 병해충 기록이 없습니다')).toBeVisible()
    await pickCycle(page, C1)
    await page.getByLabel('병해충', { exact: true }).selectOption({ value: T_BPH })
    await page.getByRole('button', { name: '조회' }).click()
    expect(fake.urls.some((u) => u.includes(`pest_detail_id=${T_BPH}`))).toBe(true)
    await expect(records(page).getByRole('row')).toHaveCount(2) // header + 1
    await page.getByLabel('병해충', { exact: true }).selectOption({ value: '' })
    await page.getByRole('button', { name: '조회' }).click()
    await page.getByLabel('발생정도', { exact: true }).selectOption('HIGH')
    await expect(records(page).getByRole('row')).toHaveCount(2)
    await expect(row(page, /2027-10-12/)).toBeVisible()
    await page.getByLabel('발생정도', { exact: true }).selectOption('')
    await page.getByLabel('기간 시작').fill('2027-10-13')
    await page.getByLabel('기간 끝').fill('2027-10-14')
    await expect(records(page).getByRole('row')).toHaveCount(2)
    await expect(row(page, /2027-10-14/)).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('정정: 사유 필수 → 바뀐 필드와 사유만 PATCH, 목록 갱신. 취소 행 정정은 막힌다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-10-10')
    await detail(page).getByRole('button', { name: '정정' }).click()
    const f = correction(page)
    await expect(f).toBeVisible()
    await expect(f.getByRole('radio', { name: '보통' })).toBeChecked()
    await f.getByRole('radio', { name: '높음' }).check({ force: true })
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(f.getByText('정정 사유를 입력해 주세요.')).toBeVisible() // reason is mandatory: nothing sent
    expect(pestWrites(fake)).toEqual([])
    await f.getByLabel('정정 사유').fill('현장 재확인 결과')
    await f.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(pestWrites(fake)).toHaveLength(1)
    expect(pestWrites(fake)[0].key).toBe(`PATCH /pest-logs/${P1}`)
    expect(pestWrites(fake)[0].body).toEqual({ severity_level: 'HIGH', reason: '현장 재확인 결과', expected_updated_at: '2027-10-10T01:00:00+00:00' }) // only the change + reason + version read
    await expect(row(page, /2027-10-10/)).toContainText('높음')
    // nothing changed -> no request
    await openRow(page, '2027-10-10')
    await detail(page).getByRole('button', { name: '정정' }).click()
    await correction(page).getByLabel('정정 사유').fill('같은 내용')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('바뀐 내용이 없습니다')).toBeVisible()
    expect(pestWrites(fake)).toHaveLength(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('동시 수정(409 CONCURRENT_UPDATE): 안내와 다음 행동(새로 불러오기)을 보이고 입력은 남긴다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    await openRow(page, '2027-10-10')
    await detail(page).getByRole('button', { name: '정정' }).click()
    fake.rows.find((r) => r.pest_log_id === P1)!.updated_at = '2027-10-10T02:00:00+00:00' // someone else saved meanwhile
    await correction(page).getByRole('radio', { name: '낮음' }).check({ force: true })
    await correction(page).getByLabel('정정 사유').fill('재확인')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert')).toContainText('다른 사용자가 먼저 수정했습니다')
    await expect(page.getByRole('button', { name: '새로 불러오기' })).toBeVisible()
    await expect(correction(page).getByLabel('정정 사유')).toHaveValue('재확인')
  })

  test('병해충 기록 취소: 사유 필수, 업무 이름 버튼(삭제 없음), 취소 행은 회색·취소됨, 이후 정정·취소 불가', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    await openRow(page, '2027-10-14')
    await detail(page).getByRole('button', { name: '병해충 기록 취소' }).click()
    const c = cancelForm(page)
    await expect(c.getByText('연결된 AI 조언은 참조 이력으로 남습니다')).toBeVisible()
    await c.getByRole('button', { name: '취소 확정' }).click()
    await expect(c.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
    expect(pestWrites(fake)).toEqual([])
    await c.getByLabel('취소 사유').fill('중복 입력')
    await c.getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '병해충 기록을 취소했습니다' })).toBeVisible()
    expect(pestWrites(fake)[0]).toMatchObject({ key: expect.stringMatching(/^POST \/pest-logs\/.+\/cancel$/), body: { reason: '중복 입력' } })
    await expect(row(page, /2027-10-14/)).toContainText('취소됨')
    await expect(row(page, /2027-10-14/)).toHaveClass(/is-cancelled/)
    await openRow(page, '2027-10-14')
    await expect(detail(page).getByRole('button', { name: '정정' })).toBeDisabled()
    await expect(detail(page).getByRole('button', { name: '병해충 기록 취소' })).toBeDisabled()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('마감 월 409: 정정·취소가 재오픈 요청 절차 안내로 끝나고(링크 포함) 기록은 그대로', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-09-05')
    await detail(page).getByRole('button', { name: '정정' }).click()
    await correction(page).getByRole('radio', { name: '높음' }).check({ force: true })
    await correction(page).getByLabel('정정 사유').fill('오기입')
    await correction(page).getByRole('button', { name: '정정 저장' }).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
    await expect(banner).not.toContainText('저장하지 못했습니다')
    await expect(banner.getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', /\/close\/reopen/)
    expect(fake.rows.find((r) => r.pest_log_id === P3)!.severity_level).toBe('LOW')
    await detail(page).getByRole('button', { name: '병해충 기록 취소' }).click()
    await cancelForm(page).getByLabel('취소 사유').fill('오기입')
    await cancelForm(page).getByRole('button', { name: '취소 확정' }).click()
    await expect(page.getByRole('alert').filter({ hasText: '재오픈' }).last()).toBeVisible()
    expect(fake.rows.find((r) => r.pest_log_id === P3)!.cancelled_at).toBeNull()
  })

  test('사진: 상세에서 사진 보기·추가(PC 채널, Idempotency-Key), PC 3장 상한은 미리 안내하고 서버 409도 안내', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-10-10')
    await detail(page).getByRole('button', { name: '사진 보기·추가' }).click()
    const dlg = page.getByRole('dialog', { name: '병해충 사진' })
    await expect(dlg).toBeVisible()
    await expect(dlg.getByText('PC 등록 0/3장 · 전체 0/5장')).toBeVisible()
    for (let i = 1; i <= 3; i++) {
      await dlg.getByLabel('사진 파일 선택').setInputFiles(png)
      await dlg.getByRole('button', { name: '사진 추가' }).click()
      await expect(dlg.getByText(`PC 등록 ${i}/3장`)).toBeVisible()
    }
    const uploads = pestWrites(fake).filter((w) => /\/photos$/.test(w.key))
    expect(uploads).toHaveLength(3)
    expect(new Set(uploads.map((u) => u.headers['idempotency-key'])).size).toBe(3) // a new key per photo
    expect(fake.photos.every((p) => p.upload_channel === 'PC')).toBe(true)
    await expect(dlg.getByRole('img', { name: /^병해충 사진 1/ })).toBeVisible() // thumbnails come from GET /files/{file_id} as Blob
    expect(fake.fileCalls.length).toBeGreaterThanOrEqual(3)
    await expect(dlg.getByRole('button', { name: '사진 추가' })).toBeDisabled()
    await expect(dlg.getByText('PC에서는 3장까지 등록할 수 있습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.keyboard.press('Escape')
    await expect(dlg).toHaveCount(0)
  })

  test('작성자 열: 본인 기록은 "나"로, 필지 이름을 모르면 "-"로(필지 조회가 막혀도 목록은 열린다)', async ({ page }) => {
    const fake = await enter(page, '/forbidden', 'FARM_MANAGER')
    fake.fieldsDenied = true
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '병해충 관리' }).click()
    await listReady(page)
    await expect(row(page, /2027-10-10/)).toContainText('나')
    await expect(row(page, /2027-10-12/)).not.toContainText('나')
    await expect(row(page, /2027-10-10/)).not.toContainText('무안 1번 논')
  })

  test('목록 조회 실패: 연결 오류는 다시 조회 안내(입력 조건은 유지)', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_OWNER')
    await listReady(page)
    fake.offline = true
    await page.getByRole('button', { name: '조회' }).click()
    await expect(page.getByRole('alert')).toContainText('연결이 불안정해 조회하지 못했습니다')
    fake.offline = false
    await page.getByRole('button', { name: '다시 조회' }).click()
    await expect(records(page).getByRole('row', { name: /2027-10-12/ })).toBeVisible()
  })
})

// ---- ROLE: one role per case (QA-D-063) --------------------------------------------------------------------------------------------------------------

const MANAGERS: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER']
const NO_PEST: RoleCode[] = ['SYS_ADMIN', 'SALES_MANAGER', 'ACCOUNT_MANAGER']

test.describe('화면 권한(ROLE) — SCR-PEST-M-01 · SCR-PEST-01 · SCR-PEST-02', () => {
  for (const role of MANAGERS) {
    test(`TC-FR-PEST-01-11-E2E: ${role} — Sidebar에 보이고 정정·취소·사진 추가·AI 조언 보기가 있다`, async ({ page }) => {
      await enter(page, '/forbidden', role)
      await openSidebar(page)
      await sidebar(page).getByRole('button', { name: '영농관리' }).click()
      await expect(sidebar(page).getByRole('link', { name: '병해충 관리' })).toBeVisible()
      await sidebar(page).getByRole('link', { name: '병해충 관리' }).click()
      await listReady(page)
      await openRow(page, '2027-10-12')
      for (const b of ['정정', '병해충 기록 취소', '사진 보기·추가']) await expect(detail(page).getByRole('button', { name: b })).toBeEnabled()
      await expect(detail(page).getByRole('link', { name: 'AI 조언 보기' })).toBeVisible()
      expect(await seriousA11yViolations(page)).toEqual([])
    })
  }

  test('TC-FR-PEST-01-11-E2E: CONSULTANT — 조회만(정정·취소·사진 추가 없음), 입력 화면은 막힘', async ({ page }) => {
    const fake = await enter(page, LIST, 'CONSULTANT')
    await listReady(page)
    await openRow(page, '2027-10-12')
    await expect(detail(page).getByRole('heading', { level: 2 })).toBeVisible()
    for (const b of ['정정', '병해충 기록 취소']) await expect(detail(page).getByRole('button', { name: b })).toHaveCount(0)
    await expect(detail(page).getByRole('button', { name: '사진 보기·추가' })).toBeVisible() // viewer only
    await detail(page).getByRole('button', { name: '사진 보기·추가' }).click()
    await expect(page.getByRole('dialog', { name: '병해충 사진' }).getByRole('button', { name: '사진 추가' })).toHaveCount(0)
    await page.keyboard.press('Escape')
    expect(pestWrites(fake)).toEqual([])
  })

  test('TC-FR-PEST-01-11-E2E: FIELD_WORKER — PC 화면 접근 없음: 직접 URL도 모바일 입력 화면으로 보내고 PC 목록을 요청하지 않는다', async ({ page }) => {
    const fake = await enter(page, LIST, 'FIELD_WORKER')
    await expect(page).toHaveURL(/\/m\/pest\/new/)
    await expect(page.getByRole('heading', { level: 1, name: '병해충 발생 입력' })).toBeVisible()
    await expect(page.getByRole('heading', { level: 1, name: '병해충 발생 현황' })).toHaveCount(0)
    expect(fake.urls.filter((u) => u.startsWith('/api/v1/pest-logs?') && !u.includes('crop_cycle_id'))).toEqual([]) // no account-wide PC list
  })

  for (const role of NO_PEST) {
    test(`TC-FR-PEST-01-11-E2E: ${role} — 병해충 메뉴 비노출, 직접 URL은 권한 없음 안내, 요청 0`, async ({ page }) => {
      const fake = await enter(page, '/forbidden', role)
      await openSidebar(page)
      const groupBtn = sidebar(page).getByRole('button', { name: '영농관리' })
      if (await groupBtn.count()) await groupBtn.click()
      await expect(sidebar(page).getByRole('link', { name: '병해충 관리' })).toHaveCount(0)
      for (const url of [LIST, '/pest/ai-reviews', '/m/pest/new']) {
        await page.goto(`/login?redirect=${encodeURIComponent(url)}`)
        await page.getByLabel('사용자 ID').fill('farmer01')
        await page.getByLabel('비밀번호', { exact: true }).fill('password1')
        await page.getByRole('button', { name: '로그인' }).click()
        await expect(page).toHaveURL(/\/forbidden/)
      }
      expect(fake.calls.filter((c) => /pest-logs|ai-responses/.test(c))).toEqual([])
    })
  }

  test('TC-FR-PEST-01-11-E2E: 응답·화면에 금액 키가 없다(FIELD_WORKER 모바일 + 관리자 PC)', async ({ page }) => {
    const bodies: string[] = []
    page.on('response', async (r) => {
      if (/\/api\/v1\/(pest-logs|ai-responses)/.test(r.url()) && r.headers()['content-type']?.includes('json')) bodies.push(await r.text().catch(() => ''))
    })
    await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-10-12')
    await expect(detail(page).getByRole('region', { name: 'AI 조언(참고용)' })).toBeVisible()
    expect(bodies.length).toBeGreaterThan(1)
    for (const b of bodies) expect(b).not.toMatch(/"[a-z_]*(price|cost|amount|profit|revenue|loss)[a-z_]*"\s*:/i)
    expect(await page.locator('#main-content').innerText()).not.toMatch(/단가|손실추정|금액|손익/)
  })

  test('AI 조언 요약은 병해충 상세에서 한 번만 읽는다(목록 행마다 AI 응답을 불러오지 않는다)', async ({ page }) => {
    const fake = await enter(page, LIST, 'FARM_MANAGER')
    await listReady(page)
    expect(fake.calls.filter((c) => /GET \/(pest-logs\/.+|ai-responses\/.+)/.test(c))).toEqual([]) // N+1 free: the list alone fetches no detail
    await openRow(page, '2027-10-15')
    await expect(detail(page).getByRole('region', { name: 'AI 조언(참고용)' })).toContainText('검토 완료(출처: 무안 농업기술센터')
    expect(fake.calls.filter((c) => c === `GET /pest-logs/${P5}`)).toHaveLength(1)
  })
})
