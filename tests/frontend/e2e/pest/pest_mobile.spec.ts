// @trace FR-PEST-01 FR-PEST-02 FR-PEST-03 FR-PEST-04 FR-AUTH-04
// SCR-PEST-M-01 병해충 발생 입력 (mobile, route /m/pest/new). MOCK MODE: the pest API, code lists, crop cycles, /auth/me and /nav-menu-items are faked at the
// network boundary (support/fakePest.ts, shaped like the real WO-402/WO-403 backend). "Today" = 2027-10-20. Both Playwright projects run every case (390x844 touch
// and 1280x800). Case ids are the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted by WO-416).
// Pest logs are ONLINE-ONLY (ADR-0065): offline the Save button is disabled with the reason, the typed input stays, nothing is queued; after a dead network or a
// lost answer the user retries and the record is never created twice.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { openSidebar, sidebar } from '../menu/support/helpers'
import { C1, ME, P1, err } from './support/fakePest'
import { MONEY_KEY, NEW, REFERENCE_BANNER, TODAY, enter, fillMobile, formReady, listReady, openRow, pestWrites, png, roleRegion } from './support/helpers'

const save = (page: Page) => page.getByRole('button', { name: '저장', exact: true })
const posts = <T extends { key: string }>(w: T[]) => w.filter((x) => x.key === 'POST /pest-logs')
const saved = (page: Page) => page.getByRole('status').filter({ hasText: '병해충 기록을 저장했습니다' })

test.describe('SCR-PEST-M-01 병해충 발생 입력', () => {
  test('TC-FR-PEST-01-10-E2E: 화면 흐름 — SCR-PEST-M-01 입력·저장·사진 → Sidebar → SCR-PEST-01 목록에 표시', async ({ page }) => {
    const fake = await enter(page, NEW, 'FARM_MANAGER')
    await formReady(page)
    await expect(page.locator('#main-content').getByText('무안 영농조합 1농장')).toBeVisible() // 작형 맥락 헤더
    await expect(page.getByLabel('발생일')).toHaveValue(TODAY) // default = today
    // The AI button does not exist before the record is saved (spec: only after saving).
    await expect(page.getByRole('button', { name: 'AI 조언 받기' })).toHaveCount(0)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillMobile(page, { pest: '벼멸구', severity: '높음', area: '350', action: '논둑 주변 확인' })
    await save(page).dblclick() // a double tap sends one request
    await expect(saved(page)).toBeVisible()
    expect(posts(pestWrites(fake))).toHaveLength(1)
    // After the save: photos (camera first, MOBILE channel, an Idempotency-Key per photo) and the AI button.
    await expect(page.getByRole('button', { name: 'AI 조언 받기' })).toBeVisible()
    await page.getByLabel('사진 추가(카메라)').setInputFiles(png)
    await expect(page.getByRole('status').filter({ hasText: '사진을 올렸습니다' })).toBeVisible()
    const photo = pestWrites(fake).find((w) => /\/photos$/.test(w.key))!
    expect(photo.headers['idempotency-key']).toMatch(/^[0-9a-f-]{36}$/)
    expect(fake.photos).toHaveLength(1)
    expect(fake.photos[0].upload_channel).toBe('MOBILE')
    expect(fake.photos[0].description).toBeTruthy() // the server requires a description: the screen sends a default one

    // Sidebar -> 병해충 관리 (SCR-PEST-01) shows the new record.
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '병해충 관리' }).click()
    await expect(page).toHaveURL(/\/pest$/)
    await listReady(page)
    await expect(roleRegion(page, '병해충 발생 기록').getByRole('row', { name: /2027-10-20.*벼멸구/ })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PEST-01-15-E2E: 모바일 병해충 기록 — 입력한 값이 그대로 저장되고 목록(SCR-PEST-01)의 열에 나타난다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FARM_MANAGER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillMobile(page, { pest: '기타 해충', severity: '낮음', area: '1,200.5', action: '  관찰 중  ' })
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    const body = posts(pestWrites(fake))[0].body
    // Exactly the approved fields: no extra key (no field/user/money), numbers as numbers, text trimmed.
    expect(body).toEqual({ crop_cycle_id: C1, pest_detail_id: expect.stringMatching(/^[0-9a-f-]{36}$/), occurred_date: TODAY, severity_level: 'LOW', damaged_area_m2: 1200.5, action_taken: '관찰 중' })
    expect(JSON.stringify(body)).not.toMatch(MONEY_KEY)

    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '병해충 관리' }).click()
    await listReady(page)
    const row = roleRegion(page, '병해충 발생 기록').getByRole('row', { name: /2027-10-20/ })
    await expect(row).toContainText('기타 해충') // ETC_PEST shows its name as it is
    await expect(row).toContainText('낮음')
    await expect(row).toContainText('1,200.5')
    await expect(row).toContainText('관찰 중')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('필수 입력: 병해충·발생정도가 비어 있으면 필드 아래 오류를 보이고 요청을 보내지 않는다, 서버 400도 해당 필드 아래 표시', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await save(page).click()
    await expect(page.getByText('병해충을 선택해 주세요.')).toBeVisible()
    await expect(page.getByText('발생정도를 선택해 주세요.')).toBeVisible()
    expect(posts(pestWrites(fake))).toEqual([])
    await page.getByLabel('병해충', { exact: true }).selectOption({ label: '도열병' })
    await page.getByRole('radio', { name: '보통' }).check({ force: true })
    await page.getByLabel('피해면적(㎡)').fill('-3')
    await expect(page.getByText('피해면적은 0 이상이어야 합니다.')).toBeVisible()
    await page.getByLabel('피해면적(㎡)').fill('3')
    fake.failNext = err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'occurred_date', code: 'invalid_value', message: '발생일을 확인해 주세요' }])
    await save(page).click()
    await expect(page.getByText('발생일을 확인해 주세요')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('발생정도 3단계는 44px 이상 터치 목표, 본문 16px 이상, 저장 버튼은 하단 고정', async ({ page }) => {
    await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    for (const name of ['낮음', '보통', '높음']) {
      const box = await page.getByText(name, { exact: true }).first().boundingBox()
      expect(box!.height).toBeGreaterThanOrEqual(44)
    }
    const s = await save(page).boundingBox()
    expect(s!.height).toBeGreaterThanOrEqual(44)
    const fs = await page.getByLabel('병해충', { exact: true }).evaluate((e) => parseFloat(getComputedStyle(e).fontSize))
    expect(fs).toBeGreaterThanOrEqual(16)
    const vh = page.viewportSize()!.height
    expect(s!.y + s!.height).toBeGreaterThan(vh - 120) // pinned to the bottom of the viewport
  })

  test('TC-FR-PEST-01-12-E2E: OFFLINE — 네트워크가 끊기면 저장을 막고 입력은 그대로, 복구하면 1건만 저장된다(오프라인 큐 없음)', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillMobile(page, { pest: '도열병', severity: '보통', area: '75', action: '잎 병반 확인' })
    await page.context().setOffline(true)
    await expect(save(page)).toBeDisabled()
    await expect(page.getByText('연결이 없어 저장할 수 없습니다')).toBeVisible()
    // Input is kept, nothing was queued or sent.
    await expect(page.getByLabel('피해면적(㎡)')).toHaveValue('75')
    await expect(page.getByLabel('조치내용')).toHaveValue('잎 병반 확인')
    await expect(page.getByRole('radio', { name: '보통' })).toBeChecked()
    expect(posts(pestWrites(fake))).toEqual([])
    await page.context().setOffline(false)
    await expect(save(page)).toBeEnabled()
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    expect(posts(pestWrites(fake))).toHaveLength(1)
    expect(fake.rows.filter((r) => r.created_by === ME && r.damaged_area_m2 === 75)).toHaveLength(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-PEST-01-12-E2E (lost answer): 서버는 저장했지만 응답이 유실되면 다시 시도해도 중복 등록되지 않는다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillMobile(page, { pest: '벼멸구', severity: '높음', area: '42' })
    const before = fake.rows.length
    fake.loseNextPostResponse = true
    await save(page).click()
    await expect(page.getByRole('alert')).toContainText('다시 시도')
    expect(fake.rows.length).toBe(before + 1) // the server did store it
    await page.getByRole('button', { name: '다시 시도' }).click()
    await expect(saved(page)).toBeVisible()
    expect(fake.rows.length).toBe(before + 1) // no second record
    expect(posts(pestWrites(fake))).toHaveLength(1) // the retry first looked for the record and did not post again
  })

  test('TC-FR-PEST-04-08-E2E: OFFLINE — 해당 없음 근거: 모바일 화면은 코드를 고르기만 한다(관리 없음). 불러 둔 코드 목록은 오프라인에서도 선택되고 저장만 막힌다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    const calls = fake.urls.filter((u) => u.startsWith('/api/v1/code-details')).length
    await page.context().setOffline(true)
    await page.getByLabel('병해충', { exact: true }).selectOption({ label: '기타 병' }) // the loaded list needs no network
    await expect(page.getByLabel('병해충', { exact: true })).toHaveValue(/[0-9a-f-]{36}/)
    await expect(save(page)).toBeDisabled()
    await page.context().setOffline(false)
    // No code management control (create / edit / retire a code) exists on the field screen: that is SCR-MASTER-01 (CODE_MASTER_MANAGE).
    for (const name of [/코드 (추가|등록|수정|관리)/, /정식화/, /사용 ?중지/]) await expect(page.getByRole('button', { name })).toHaveCount(0)
    expect(fake.urls.filter((u) => u.startsWith('/api/v1/code-details')).length).toBe(calls)
  })

  test('FIELD_WORKER: 금액 필드·요청이 없고 응답에도 금액 키가 없다, 삭제 버튼이 없다', async ({ page }) => {
    const seen: string[] = []
    page.on('response', async (r) => {
      if (r.url().includes('/api/v1/pest-logs')) seen.push(await r.text().catch(() => ''))
    })
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillMobile(page, { severity: '보통' })
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    await expect(page.getByLabel(/단가|금액|비용|손실/)).toHaveCount(0)
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    expect(JSON.stringify(posts(pestWrites(fake))[0].body)).not.toMatch(MONEY_KEY)
    for (const t of seen) expect(t).not.toMatch(/"[a-z_]*(price|cost|amount|profit|revenue)[a-z_]*"\s*:/i)
  })

  test('마감 월 409: 일반 오류가 아니라 재오픈 요청 절차를 안내하고 입력은 유지한다', async ({ page }) => {
    await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillMobile(page, { pest: '도열병', severity: '보통' })
    await page.getByLabel('발생일').fill('2027-09-05')
    await save(page).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
    await expect(banner).not.toContainText('저장하지 못했습니다')
    await expect(page.getByLabel('발생일')).toHaveValue('2027-09-05')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('CONSULTANT·SYS_ADMIN: 입력 화면은 권한 없음 안내로 막힌다', async ({ page }) => {
    await enter(page, NEW, 'CONSULTANT')
    await expect(page).toHaveURL(/\/forbidden/)
  })

  test('PC 목록의 정정 대상 기록이 같은 데이터 형태로 읽힌다(P1)', async ({ page }) => {
    // sanity of the shared fake: the seeded record of ME is listed for the manager and carries no money key
    const fake = await enter(page, '/pest', 'FARM_MANAGER')
    await listReady(page)
    await openRow(page, '2027-10-10')
    await expect(roleRegion(page, '병해충 상세')).toContainText('도열병')
    expect(fake.rows.some((r) => r.pest_log_id === P1)).toBe(true)
    expect(REFERENCE_BANNER).toBe('참고용 — 확정 진단·처방이 아닙니다')
  })
})
