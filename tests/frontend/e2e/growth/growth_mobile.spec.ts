// @trace FR-GROW-01 FR-GROW-03 FR-GROW-04 FR-AUTH-04
// SCR-GROW-M-01 생육조사 입력 (mobile, route /m/growth/new). MOCK MODE: the growth API, crop cycles, /auth/me and /nav-menu-items are faked at the network boundary
// (support/fakeGrowth.ts, shaped like the real WO-401 backend). "Today" = 2027-10-20. Both Playwright projects run every case (390x844 touch and 1280x800). Case ids are
// the FE cases of docs/traceability/test_cases.csv (current rows, PD-17 re-targeted by WO-416).
// Growth surveys are ONLINE-ONLY (ADR-0065): offline the Save button is disabled with the reason, the typed input stays, nothing is queued; after a dead network or a lost
// answer the user retries and the record is never created twice. The stage table of required items is PROVISIONAL (ADR-0078): the screen says so, marks the items the
// server list names, and shows the server's 422 (REQUIRED_BY_STAGE / OUT_OF_RANGE) beside the field.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { openSidebar, sidebar } from '../menu/support/helpers'
import { C1, ME, ST, err } from './support/fakeGrowth'
import { MONEY_KEY, NEW, TODAY, enter, fillGrowth, formReady, growthWrites, listReady, png, region } from './support/helpers'

const save = (page: Page) => page.getByRole('button', { name: '저장', exact: true })
const posts = <T extends { key: string }>(w: T[]) => w.filter((x) => x.key === 'POST /growth-observations')
const saved = (page: Page) => page.getByRole('status').filter({ hasText: '생육조사를 저장했습니다' })
const field = (page: Page, label: string) => page.getByLabel(label)

async function goList(page: Page) {
  await openSidebar(page)
  await sidebar(page).getByRole('button', { name: '영농관리' }).click()
  await sidebar(page).getByRole('link', { name: '생육 관리' }).click()
  await expect(page).toHaveURL(/\/growth$/)
  await listReady(page)
}

test.describe('SCR-GROW-M-01 생육조사 입력', () => {
  test('TC-FR-GROW-01-11-E2E: 화면 흐름 — SCR-GROW-M-01 입력·저장·사진 → Sidebar → SCR-GROW-01 목록에 표시', async ({ page }) => {
    const fake = await enter(page, NEW, 'FARM_MANAGER')
    await formReady(page)
    await expect(page.locator('#main-content').getByText('무안 영농조합 1농장')).toBeVisible() // 작형 맥락 헤더
    await expect(page.getByLabel('조사일')).toHaveValue(TODAY) // default = today
    await expect(page.getByRole('button', { name: /사진 추가/ })).toHaveCount(0) // photos only after the save
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '분얼기', tillers: '20', height: '50', method: '10포기 평균' })
    await save(page).dblclick() // a double tap sends one request
    await expect(saved(page)).toBeVisible()
    expect(posts(growthWrites(fake))).toHaveLength(1)
    // photos after the save: camera first, MOBILE channel, an Idempotency-Key per photo, a default description (the server requires one)
    await page.getByLabel('사진 추가(카메라)').setInputFiles(png)
    await expect(page.getByRole('status').filter({ hasText: '사진을 올렸습니다' })).toBeVisible()
    const photo = growthWrites(fake).find((w) => /\/photos$/.test(w.key))!
    expect(photo.headers['idempotency-key']).toMatch(/^[0-9a-f-]{36}$/)
    expect(fake.photos).toHaveLength(1)
    expect(fake.photos[0].upload_channel).toBe('MOBILE')
    expect(fake.photos[0].description).toBe('생육조사 현장 사진')
    await goList(page)
    await expect(region(page, '생육조사 기록').getByRole('row', { name: /2027-10-20.*분얼기/ })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-GROW-01-15-E2E: 모바일 생육조사 — 입력한 값이 그대로 저장되고 목록(SCR-GROW-01)의 열에 나타난다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FARM_MANAGER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '출수기', height: '88.5', leaf: '  연녹색 ', headingDate: '2027-10-10', headingRate: '55.5', method: ' 육안 ' })
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    const body = posts(growthWrites(fake))[0].body
    // Exactly the approved fields: no extra key (no field/user/money), numbers as numbers, text trimmed, blank fields left out.
    expect(body).toEqual({
      crop_cycle_id: C1,
      growth_stage_detail_id: ST.HEADING,
      observed_date: TODAY,
      plant_height_cm: 88.5,
      leaf_color: '연녹색',
      heading_date: '2027-10-10',
      heading_rate_pct: 55.5,
      extra_data: { measure_method: '육안' },
    })
    expect(JSON.stringify(body)).not.toMatch(MONEY_KEY)
    await goList(page)
    const row = region(page, '생육조사 기록').getByRole('row', { name: /2027-10-20/ })
    await expect(row).toContainText('출수기')
    await expect(row).toContainText('88.5')
    await expect(row).toContainText('연녹색')
    await expect(row).toContainText('2027-10-10')
    await expect(row).toContainText('55.5')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-GROW-03-04-E2E: 화면 흐름 — 작형·조사일·생육단계 필수, 측정값 1개 이상(없으면 저장 비활성+안내), 누락 안내는 필드 아래', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    // no measured value: Save is disabled and the reason is on the screen; nothing is sent
    await expect(save(page)).toBeDisabled()
    await expect(page.getByText('측정값을 1개 이상 입력하세요')).toBeVisible()
    await fillGrowth(page, { height: '30' })
    await expect(save(page)).toBeEnabled()
    // a measured value but no stage: the key-field message sits under the stage field and nothing is sent
    await save(page).click()
    await expect(page.getByText('생육단계를 선택해 주세요.')).toBeVisible()
    expect(posts(growthWrites(fake))).toEqual([])
    await page.getByLabel('조사일').fill('')
    await save(page).click()
    await expect(page.getByText('조사일을 입력해 주세요.')).toBeVisible()
    await page.getByLabel('조사일').fill('2027-10-21')
    await save(page).click()
    await expect(page.getByText('조사일은 오늘 이후일 수 없습니다.')).toBeVisible()
    await page.getByLabel('조사일').fill(TODAY)
    await fillGrowth(page, { stage: '활착기' })
    await field(page, '분얼수').fill('12.5')
    await expect(page.getByText('분얼수는 0 이상의 정수여야 합니다.')).toBeVisible()
    await field(page, '분얼수').fill('')
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    expect(posts(growthWrites(fake))).toHaveLength(1)
    // a server 400 of a field is shown under that field
    await page.getByRole('button', { name: '새 기록 입력' }).click()
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '활착기', height: '31' })
    fake.failNext = err(400, 'VALIDATION_FAILED', '입력값을 확인해 주세요', [{ field: 'plant_height_cm', code: 'invalid_number', message: '초장 값을 확인해 주세요' }])
    await save(page).click()
    await expect(page.getByText('초장 값을 확인해 주세요')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-GROW-04-04-E2E: 화면 흐름 — 단계별 필수 항목(잠정)을 표시하고 서버 422(필수 누락·출수율 범위)를 필드 옆에 보인다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await expect(page.getByText('단계별 필수 항목은 잠정 기준입니다')).toBeVisible() // PROVISIONAL (ADR-0078 section 4), shown on the screen
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '출수기' })
    // the items of the stage that the server list names are marked (text, not colour alone); the others are not
    for (const l of ['출수일', '출수율(%)']) await expect(page.locator('.gr-field', { has: page.getByLabel(l) }).getByText('필수(잠정)')).toBeVisible()
    for (const l of ['초장(cm)', '분얼수', '엽색']) await expect(page.locator('.gr-field', { has: page.getByLabel(l) }).getByText('필수(잠정)')).toHaveCount(0)
    await fillGrowth(page, { stage: '등숙기' })
    for (const l of ['등숙상태']) await expect(page.locator('.gr-field', { has: page.getByLabel(l) }).getByText('필수(잠정)')).toBeVisible()
    await expect(page.locator('fieldset', { hasText: '도복여부' }).getByText('필수(잠정)')).toBeVisible()
    await expect(page.locator('.gr-field', { has: page.getByLabel('출수일') }).getByText('필수(잠정)')).toHaveCount(0)
    await fillGrowth(page, { stage: '활착기' })
    await expect(page.getByText('필수(잠정)')).toHaveCount(0) // a free stage: only the one measured value is needed
    // 출수기 with a height only: the server's REQUIRED_BY_STAGE sits beside both items, the input stays
    await fillGrowth(page, { stage: '출수기', height: '88' })
    await save(page).click()
    await expect(page.getByText("이 생육단계에서는 '출수일' 항목이 필수입니다")).toBeVisible()
    await expect(page.getByText("이 생육단계에서는 '출수율(%)' 항목이 필수입니다")).toBeVisible()
    await expect(field(page, '초장(cm)')).toHaveValue('88')
    expect(posts(growthWrites(fake))).toHaveLength(1)
    // an out-of-range heading rate: OUT_OF_RANGE beside the rate; the field error clears when the value is typed again
    await fillGrowth(page, { headingDate: '2027-10-10', headingRate: '120' })
    await expect(page.getByText("이 생육단계에서는 '출수율(%)' 항목이 필수입니다")).toHaveCount(0)
    await save(page).click()
    await expect(page.getByText('출수율은 0~100 범위여야 합니다')).toBeVisible()
    await expect(field(page, '출수율(%)')).toHaveAttribute('aria-invalid', 'true')
    await fillGrowth(page, { headingRate: '100' })
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    expect(posts(growthWrites(fake))).toHaveLength(3)
    expect(fake.rows.filter((r) => r.created_by === ME && r.heading_rate_pct === 100)).toHaveLength(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-GROW-01-13-E2E: OFFLINE — 네트워크가 끊기면 저장을 막고 입력은 그대로, 복구하면 1건만 저장된다(오프라인 큐 없음)', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '분얼기', tillers: '21', height: '47', method: '10포기' })
    await page.context().setOffline(true)
    await expect(save(page)).toBeDisabled()
    await expect(page.getByText('연결이 없어 저장할 수 없습니다')).toBeVisible()
    await expect(field(page, '분얼수')).toHaveValue('21') // input kept, nothing queued or sent
    await expect(field(page, '초장(cm)')).toHaveValue('47')
    await expect(field(page, '측정 방법')).toHaveValue('10포기')
    expect(posts(growthWrites(fake))).toEqual([])
    await page.context().setOffline(false)
    await expect(save(page)).toBeEnabled()
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    expect(posts(growthWrites(fake))).toHaveLength(1)
    expect(fake.rows.filter((r) => r.created_by === ME && r.tiller_count === 21)).toHaveLength(1)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-GROW-01-13-E2E (lost answer): 서버는 저장했지만 응답이 유실되면 다시 시도해도 중복 등록되지 않는다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '분얼기', tillers: '33' })
    const before = fake.rows.length
    fake.loseNextPostResponse = true
    await save(page).click()
    await expect(page.getByRole('alert')).toContainText('다시 시도')
    expect(fake.rows.length).toBe(before + 1) // the server did store it
    await page.getByRole('button', { name: '다시 시도' }).click()
    await expect(saved(page)).toBeVisible()
    expect(fake.rows.length).toBe(before + 1) // no second record
    expect(posts(growthWrites(fake))).toHaveLength(1) // the retry first looked for the record and did not post again
  })

  test('TC-FR-GROW-03-06-E2E: OFFLINE — 오류가 난 입력도 끊긴 동안 그대로이고, 복구 후 1건만 저장된다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { height: '61', leaf: '진녹색' }) // no stage yet -> the check stops the save
    await save(page).click()
    await expect(page.getByText('생육단계를 선택해 주세요.')).toBeVisible()
    await page.context().setOffline(true)
    await expect(save(page)).toBeDisabled()
    await expect(page.getByText('연결이 없어 저장할 수 없습니다')).toBeVisible()
    await expect(field(page, '초장(cm)')).toHaveValue('61')
    await expect(field(page, '엽색')).toHaveValue('진녹색')
    await page.context().setOffline(false)
    await fillGrowth(page, { stage: '유수형성기' })
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    expect(posts(growthWrites(fake))).toHaveLength(1)
    expect(fake.rows.filter((r) => r.created_by === ME && r.leaf_color === '진녹색' && r.plant_height_cm === 61)).toHaveLength(1)
  })

  test('TC-FR-GROW-03-06-E2E (draft): 입력 중 다른 화면을 다녀와도(화면 이동 후 뒤로) 쓰던 값이 남아 있다', async ({ page }) => {
    await enter(page, NEW, 'FARM_MANAGER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '분얼기', tillers: '17', method: '눈대중' })
    await goList(page) // the session token is kept in memory only, so the way out and back is a client-side navigation
    await page.goBack()
    await formReady(page)
    await expect(field(page, '분얼수')).toHaveValue('17')
    await expect(field(page, '측정 방법')).toHaveValue('눈대중')
    await expect(page.getByLabel('생육단계', { exact: true })).toHaveValue(ST.TILLERING)
    await expect(page.getByLabel('작형', { exact: true })).toHaveValue(C1)
  })

  test('TC-FR-GROW-04-06-E2E: OFFLINE — 단계별 입력(출수기)이 끊긴 동안 그대로이고 복구 후 한 번만 전송된다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '출수기', headingDate: '2027-10-12', headingRate: '45' })
    await page.context().setOffline(true)
    await expect(save(page)).toBeDisabled()
    await expect(page.getByLabel('생육단계', { exact: true })).toHaveValue(ST.HEADING)
    await expect(field(page, '출수일')).toHaveValue('2027-10-12')
    await expect(field(page, '출수율(%)')).toHaveValue('45')
    await expect(page.locator('.gr-field', { has: page.getByLabel('출수율(%)') }).getByText('필수(잠정)')).toBeVisible() // the stage list was loaded before the cut
    expect(posts(growthWrites(fake))).toEqual([])
    await page.context().setOffline(false)
    await save(page).dblclick()
    await expect(saved(page)).toBeVisible()
    expect(posts(growthWrites(fake))).toHaveLength(1)
    expect(fake.rows.filter((r) => r.created_by === ME && r.heading_rate_pct === 45)).toHaveLength(1)
  })

  test('사진: 올리기 실패(연결 끊김)는 같은 Idempotency-Key로 다시 보내고, 5장을 채우면 입력이 막히며 안내한다', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '분얼기', tillers: '9' })
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    fake.offline = true // the API fails like a dead network while the browser stays online
    await page.getByLabel('사진 추가(카메라)').setInputFiles(png)
    await expect(page.getByRole('alert').filter({ hasText: '사진' })).toContainText('다시 보내')
    fake.offline = false
    await page.getByRole('button', { name: '사진 다시 보내기' }).click()
    await expect(page.getByRole('status').filter({ hasText: '사진을 올렸습니다' })).toBeVisible()
    const uploads = growthWrites(fake).filter((w) => /\/photos$/.test(w.key))
    expect(uploads).toHaveLength(2)
    expect(uploads[1].headers['idempotency-key']).toBe(uploads[0].headers['idempotency-key']) // the retry of the same photo reuses the key
    expect(fake.photos).toHaveLength(1)
    for (let i = 2; i <= 5; i++) {
      await page.getByLabel('사진 추가(카메라)').setInputFiles(png)
      await expect(page.getByText(`${i}/5장`)).toBeVisible()
    }
    await expect(page.getByLabel('사진 추가(카메라)')).toBeDisabled()
    await expect(page.getByText('사진은 기록당 5장까지 등록할 수 있습니다')).toBeVisible()
    const keys = growthWrites(fake).filter((w) => /\/photos$/.test(w.key)).map((w) => w.headers['idempotency-key'])
    expect(new Set(keys).size).toBe(5) // a new key per photo
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('터치 목표 44px 이상, 본문 16px 이상, 저장 버튼은 하단 고정, 도복여부는 큰 선택 버튼', async ({ page }) => {
    await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    for (const name of ['예', '아니오']) {
      const box = await page.getByText(name, { exact: true }).first().boundingBox()
      expect(box!.height).toBeGreaterThanOrEqual(44)
    }
    const s = await save(page).boundingBox()
    expect(s!.height).toBeGreaterThanOrEqual(44)
    for (const l of ['생육단계', '초장(cm)', '출수율(%)']) {
      const fs = await page.getByLabel(l, { exact: l === '생육단계' }).evaluate((e) => parseFloat(getComputedStyle(e).fontSize))
      expect(fs).toBeGreaterThanOrEqual(16)
    }
    const vh = page.viewportSize()!.height
    expect(s!.y + s!.height).toBeGreaterThan(vh - 120) // pinned to the bottom of the viewport
  })

  test('FIELD_WORKER: 금액 필드·요청이 없고 응답에도 금액 키가 없다, 삭제 버튼이 없다', async ({ page }) => {
    const seen: string[] = []
    page.on('response', async (r) => {
      if (r.url().includes('/api/v1/growth-')) seen.push(await r.text().catch(() => ''))
    })
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '분얼기', tillers: '5' })
    await save(page).click()
    await expect(saved(page)).toBeVisible()
    await expect(page.getByLabel(/단가|금액|비용|손실/)).toHaveCount(0)
    await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
    expect(JSON.stringify(posts(growthWrites(fake))[0].body)).not.toMatch(MONEY_KEY)
    expect(seen.length).toBeGreaterThan(0)
    for (const t of seen) expect(t).not.toMatch(/"[a-z_]*(price|cost|amount|profit|revenue|loss)[a-z_]*"\s*:/i)
  })

  test('마감 월 409: 일반 오류가 아니라 재오픈 요청 절차를 안내하고 입력은 유지한다', async ({ page }) => {
    await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(C1)
    await fillGrowth(page, { stage: '분얼기', tillers: '8' })
    await page.getByLabel('조사일').fill('2027-09-05')
    await save(page).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
    await expect(banner).not.toContainText('저장하지 못했습니다')
    await expect(page.getByLabel('조사일')).toHaveValue('2027-09-05')
    await expect(field(page, '분얼수')).toHaveValue('8')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('CONSULTANT: 입력 화면은 권한 없음 안내로 막힌다', async ({ page }) => {
    await enter(page, NEW, 'CONSULTANT')
    await expect(page).toHaveURL(/\/forbidden/)
  })
})
