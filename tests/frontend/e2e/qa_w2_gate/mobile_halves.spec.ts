// @trace FR-MATERIAL-01 FR-LABOR-01 FR-EQUIP-01 FR-EQUIP-06 FR-WORK-10 FR-PLAN-06
// WO-229 (qa): the SCR-WORK-M-01 (mobile) HALVES of cases that WO-221~228 could only prove on their own PC screens (QA-WO-229 section 4).
// Each test carries the TC-ID of the case it completes; the PC half stays in the owning WO's spec (same TC-ID, "worst result wins" in
// trace_check). MOCK MODE: the work-log sync API is faked at the network boundary (work_log_mobile/support/fakeWork.ts, WO-223).
// FIELD_WORKER session on both Playwright projects (390x844 touch, 1280x800). Nothing is weakened: every assertion is on what the
// worker enters and what is sent (no price / rate / amount key, FR-AUTH-04) and on "one record, nothing lost" after a dead network.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, EQ_TRACTOR, WC1 } from '../work_log_mobile/support/fakeWork'
import { login } from '../menu/support/helpers'
import { CODES_URL, dataRows, openScreen, selectCategory } from '../master/support/helpers'
import { installMasterFake } from '../master/support/masterFake'
import { installFakeNotif } from '../notification/support/fakeNotif'
import { JPEG, NEW, enter, fillMinimum, formReady, openSection, outboxRows, photoRows } from '../work_log_mobile/support/helpers'

const saveButton = (page: Page) => page.getByRole('button', { name: /^(저장|임시저장)$/ })
const status = (page: Page) => page.getByRole('status').filter({ hasText: /저장|전송|검토/ })

async function addMaterial(page: Page) {
  await openSection(page, /자재/)
  await page.getByRole('button', { name: '자재 추가' }).click()
  const m = page.getByRole('group', { name: '자재 1' })
  await m.getByLabel('자재 유형').selectOption('PESTICIDE')
  await m.getByLabel('자재명').fill('살충제A')
  await m.getByLabel('수량').fill('3')
  await m.getByLabel('단위').fill('L')
}
async function addLabor(page: Page) {
  await openSection(page, /인력/)
  await page.getByRole('button', { name: '인력 추가' }).click()
  const l = page.getByRole('group', { name: '인력 1' })
  await l.getByLabel('인력 구분').selectOption('FAMILY')
  await l.getByLabel('투입 단위').selectOption('DAYS')
  await l.getByLabel('투입량').fill('1.5')
}
async function addEquipment(page: Page) {
  await openSection(page, /장비/)
  await page.getByRole('button', { name: '장비 추가' }).click()
  const e = page.getByRole('group', { name: '장비 1' })
  await e.getByLabel('장비 코드').selectOption(EQ_TRACTOR)
  await e.getByLabel('사용 시간(시간)').fill('2')
}

test.describe('QA WO-229: SCR-WORK-M-01 halves of the W2 material / labor / equipment / photo cases', () => {
  test('TC-FR-MATERIAL-01-04-E2E (SCR-WORK-M-01 half): 자재 행을 입력해 저장하면 일지와 함께 한 번에 전송되고 단가 키는 없다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await addMaterial(page)
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    expect(fake.syncBodies).toHaveLength(1)
    const item = fake.syncBodies[0][0] as any
    expect(item.materials).toEqual([{ client_temp_id: expect.any(String), material_type: 'PESTICIDE', material_name: '살충제A', quantity: 3, unit: 'L', unit_price_type: 'STANDARD' }])
    expect(fake.logs[0].subs.materials).toHaveLength(1)
    expect(fake.moneyKeysSeen).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-LABOR-01-04-E2E (SCR-WORK-M-01 half): 인력 유형·투입량을 입력해 저장하면 work_days 로 전송되고 일당 키는 없다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await addLabor(page)
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    const item = fake.syncBodies[0][0] as any
    expect(item.labor).toHaveLength(1)
    expect(item.labor[0]).toMatchObject({ labor_type: 'FAMILY', work_days: 1.5 })
    expect(Object.keys(item.labor[0]).filter((k) => /rate|wage|amount|price/i.test(k))).toEqual([])
    expect(fake.logs[0].subs.labor).toHaveLength(1)
    expect(fake.moneyKeysSeen).toEqual([])
  })

  test('TC-FR-EQUIP-01-04-E2E (SCR-WORK-M-01 half): 장비 코드·사용 시간을 입력해 저장하면 장비 행이 전송되고 단가 키는 없다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await addEquipment(page)
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    const item = fake.syncBodies[0][0] as any
    expect(item.equipment).toEqual([{ client_temp_id: expect.any(String), equipment_code_id: EQ_TRACTOR, ownership_type: 'OWNED', usage_hours: 2 }])
    expect(fake.logs[0].subs.equipment).toHaveLength(1)
    expect(fake.moneyKeysSeen).toEqual([])
  })

  test('TC-FR-EQUIP-06-04-E2E (SCR-WORK-M-01 half): 장비 코드 선택지는 마스터 장비유형 코드에서 오고 모바일에서 고를 수 있다', async ({ page }) => {
    const seen: string[] = []
    page.on('request', (r) => seen.push(new URL(r.url()).pathname))
    await enter(page, NEW)
    await formReady(page)
    await openSection(page, /장비/)
    await page.getByRole('button', { name: '장비 추가' }).click()
    const sel = page.getByRole('group', { name: '장비 1' }).getByLabel('장비 코드')
    await expect(sel.locator('option')).toContainText(['트랙터', '콤바인'])
    expect(seen.some((u) => u.endsWith('/code-details') || u.endsWith('/code-categories'))).toBe(true) // read from the master, not hard-coded
  })

  for (const [tc, add, sub] of [
    ['TC-FR-MATERIAL-01-06-E2E', addMaterial, 'materials'],
    ['TC-FR-LABOR-01-06-E2E', addLabor, 'labor'],
    ['TC-FR-EQUIP-01-06-E2E', addEquipment, 'equipment'],
  ] as const) {
    test(`${tc} (SCR-WORK-M-01 half): 입력 중 네트워크 차단 → 임시저장 → 복구 후 ${sub} 행이 한 번만 전송되고 입력은 유실되지 않는다`, async ({ page, context }) => {
      const fake = await enter(page, NEW)
      await formReady(page)
      await fillMinimum(page, C1, WC1)
      await add(page)
      await context.setOffline(true)
      await expect(page.getByText('오프라인입니다')).toBeVisible()
      await page.getByRole('button', { name: '임시저장' }).click()
      await expect(status(page)).toContainText('임시 저장되었습니다')
      const rows = await outboxRows(page)
      expect(rows).toHaveLength(1)
      expect(rows[0].status).toBe('LOCAL_SAVED')
      expect(rows[0].payload[sub]).toHaveLength(1) // the sub-record is in the local queue with the log
      expect(fake.logs).toHaveLength(0)
      await context.setOffline(false)
      await expect.poll(() => fake.logs.length).toBe(1)
      expect(fake.logs[0].subs[sub]).toHaveLength(1)
      expect(fake.syncBodies.flat().filter((i) => i.client_temp_id === rows[0].client_temp_id)).toHaveLength(1) // sent once, no duplicate
      await expect.poll(async () => (await outboxRows(page))[0].status).toBe('SYNCED')
      expect(fake.moneyKeysSeen).toEqual([])
    })
  }

  test('TC-FR-WORK-10-12-E2E (SCR-WORK-M-01 half): 사진 구역은 n/5장·형식·10MB 안내를 보이고 저장 전 삭제할 수 있다', async ({ page }) => {
    await enter(page, NEW)
    await formReady(page)
    await openSection(page, /사진/)
    await expect(page.getByText('0/5장')).toBeVisible()
    await expect(page.getByText(/장당 10MB 이하 · jpeg·png·heic/)).toBeVisible()
    await page.getByLabel('사진 촬영·선택').setInputFiles([JPEG('a.jpg'), JPEG('b.jpg')])
    await expect(page.getByText('2/5장')).toBeVisible()
    await expect(page.getByRole('list', { name: '첨부 사진' }).getByRole('listitem')).toHaveCount(2)
    await page.getByRole('button', { name: '사진 2 행 제거' }).click()
    await expect(page.getByText('1/5장')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-10-14-E2E (SCR-WORK-M-01 half): 오프라인에서 고른 사진은 로컬 큐에 남고 복구 후 한 장만 올라간다', async ({ page, context }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await openSection(page, /사진/)
    await context.setOffline(true)
    await page.getByLabel('사진 촬영·선택').setInputFiles([JPEG('offline-1.jpg')])
    await page.getByRole('button', { name: '임시저장' }).click()
    await expect(status(page)).toContainText('임시 저장되었습니다')
    expect(await photoRows(page)).toMatchObject([{ status: 'QUEUED', name: 'offline-1.jpg' }])
    await context.setOffline(false)
    await expect.poll(() => fake.logs.length).toBe(1)
    await expect.poll(() => fake.logs[0].photos.length).toBe(1)
    expect(fake.photoCalls).toBe(1)
  })

  test('TC-FR-WORK-10-18-E2E (SCR-WORK-M-01 half): 모바일에서 올린 사진은 MOBILE 채널로 기록되고 PC 3장 한도의 영향을 받지 않는다(5장까지)', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await openSection(page, /사진/)
    await page.getByLabel('사진 촬영·선택').setInputFiles([JPEG('1.jpg'), JPEG('2.jpg'), JPEG('3.jpg'), JPEG('4.jpg'), JPEG('5.jpg')])
    await expect(page.getByText('5/5장')).toBeVisible()
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    await expect.poll(() => fake.photoCalls).toBe(5)
    expect(fake.logs[0].photos.map((p) => p.channel)).toEqual(['MOBILE', 'MOBILE', 'MOBILE', 'MOBILE', 'MOBILE'])
  })

  test('TC-FR-PLAN-06-06-E2E (SCR-NOTIF-M-02 half): 알림함의 "알림 설정" 링크로 푸시 설정 화면(SCR-NOTIF-M-02)이 열리고 알림함으로 돌아올 수 있다', async ({ page }) => {
    await installFakeNotif(page, { role: 'FIELD_WORKER' })
    await login(page, '/notifications')
    await expect(page.getByRole('heading', { level: 1, name: '알림' })).toBeVisible()
    await page.locator('#main-content').getByRole('link', { name: '알림 설정' }).click()
    await expect(page).toHaveURL(/\/m\/notifications\/settings$/)
    await expect(page.getByRole('heading', { level: 1, name: '푸시 알림 설정' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
    await page.goBack()
    await expect(page).toHaveURL(/\/notifications$/)
  })

  test('TC-FR-EQUIP-06-04-E2E (SCR-MASTER-01 half): 기준정보 코드 관리의 장비 유형은 대분류 2개 아래 상세코드 7종(TRACTOR·DRONE·CULTIVATOR·TRUCK·TRANSPLANTER·COMBINE·DRYER)을 계층으로 보여 준다', async ({ page }) => {
    await installMasterFake(page, { role: 'FARM_OWNER' })
    await openScreen(page, CODES_URL)
    await selectCategory(page, 'EQUIPMENT_TYPE')
    await expect(dataRows(page)).toHaveCount(9) // 2 parents + 7 children
    await expect(dataRows(page).locator(':scope[data-depth="1"]')).toHaveCount(7)
    for (const code of ['TRACTOR', 'DRONE', 'CULTIVATOR', 'TRUCK', 'TRANSPLANTER', 'COMBINE', 'DRYER']) {
      await expect(page.getByRole('row', { name: new RegExp(code) })).toHaveCount(1)
    }
    for (const parent of ['COMMON', 'RICE_SPECIFIC']) await expect(page.getByRole('row', { name: new RegExp(parent) }).first()).toHaveAttribute('data-depth', '0')
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})
