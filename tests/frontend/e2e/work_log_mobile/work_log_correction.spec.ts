// @trace FR-WORK-07 FR-AUTH-04 FR-WORK-09
// SCR-WORK-M-01 정정 모드 (QA-D-058, ADR-0177 item 4, WO-231): a FIELD_WORKER corrects a work log he wrote himself, online only, before the
// month is closed. Routes (assumption, WO-231): /m/work/mine (own logs) -> /m/work/:workLogId/edit. MOCK MODE: the work-log API is faked at the
// network boundary with the admin fake (../work_log_admin/support/fakeWorkLog.ts), which follows the real backend (reason required, closed
// month 409 CLOSED_PERIOD, CONCURRENT_UPDATE, other author 403). Real-backend run: real/ (if WO-231 delivered it).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { login } from '../menu/support/helpers'
import { L1, L2, L3, L4, installFakeWorkLog, type FakeWorkLog, type RoleCode } from '../work_log_admin/support/fakeWorkLog'

const MINE = '/m/work/mine'
const edit = (id: string) => `/m/work/${id}/edit`
const MONEY_LABEL = /단가|금액|요율|손익|입금|수익/

async function enter(page: Page, url: string, role: RoleCode = 'FIELD_WORKER', permissions?: string[]): Promise<FakeWorkLog> {
  const fake = await installFakeWorkLog(page, { role, permissions })
  await login(page, url)
  return fake
}
const form = (page: Page) => page.getByRole('form', { name: '작업일지 정정' })
const patches = (fake: FakeWorkLog) => fake.writes.filter((w) => w.key.startsWith('PATCH /work-logs/'))

test.describe('SCR-WORK-M-01 정정 모드 (FIELD_WORKER 본인 일지)', () => {
  test('TC-FR-WORK-07-10-E2E (FW 본인 정정): 내 일지 목록 → 선택 → 메모·사유 입력 → 저장하면 서버에 반영되고 금액 항목은 없다', async ({ page }) => {
    const fake = await enter(page, MINE)
    await expect(page.getByRole('heading', { level: 1, name: '내 작업일지 정정' })).toBeVisible()
    const list = page.getByRole('list', { name: '내 작업일지' })
    // only what I wrote: L1, L4 (the other author's L2/L3 are not offered even if the server sent them)
    await expect(list.getByRole('listitem')).toHaveCount(2)
    await expect(list).not.toContainText('시비')
    await expect(list).not.toContainText('방제')
    await page.getByRole('link', { name: '파종 2027-05-09 정정' }).click()
    await expect(page).toHaveURL(new RegExp(`/m/work/${L1}/edit$`))
    await expect(page.getByRole('heading', { level: 1, name: '작업일지 정정' })).toBeVisible()
    await expect(form(page)).toBeVisible()
    await expect(page.getByLabel('작업 내용(메모)')).toHaveValue('못자리 파종')
    // no money field of any kind on the correction form
    const labels = await form(page).locator('label').allTextContents()
    expect(labels.filter((t) => MONEY_LABEL.test(t))).toEqual([])
    await page.getByLabel('작업 내용(메모)').fill('못자리 파종 (정정: 40상자)')
    await page.getByLabel('정정 사유').fill('상자 수를 잘못 적었습니다')
    await page.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정되었습니다' })).toBeVisible()
    const sent = patches(fake)
    expect(sent).toHaveLength(1)
    expect(sent[0].key).toBe(`PATCH /work-logs/${L1}`)
    expect(sent[0].body).toMatchObject({ details: '못자리 파종 (정정: 40상자)', reason: '상자 수를 잘못 적었습니다' })
    expect(Object.keys(sent[0].body).filter((k) => /price|amount|cost|rate|profit|payment|sale/i.test(k))).toEqual([])
    expect(fake.logs.find((l) => l.work_log_id === L1)?.details).toBe('못자리 파종 (정정: 40상자)')
    expect(fake.history.some((h) => h.work_log_id === L1 && h.change_reason === '상자 수를 잘못 적었습니다')).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-07-10-E2E (사유 필수): 사유가 비어 있으면 필드 아래에 오류를 보이고 서버에 보내지 않는다', async ({ page }) => {
    const fake = await enter(page, edit(L1))
    await expect(form(page)).toBeVisible()
    await page.getByLabel('작업 내용(메모)').fill('바꾼 메모')
    await page.getByRole('button', { name: '정정 저장' }).click()
    const reason = page.getByLabel('정정 사유')
    await expect(reason).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByText('정정 사유를 입력해 주세요')).toBeVisible()
    expect(patches(fake)).toHaveLength(0)
    // nothing changed is not a correction either
    await reason.fill('사유')
    await page.getByLabel('작업 내용(메모)').fill('못자리 파종')
    await page.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('바꾼 내용이 없습니다')).toBeVisible()
    expect(patches(fake)).toHaveLength(0)
  })

  test('TC-FR-WORK-07-10-E2E (마감 월): 서버가 409 CLOSED_PERIOD 로 거절하면 재오픈 링크 없이 관리자에게 요청하라고 안내하고 입력은 남는다', async ({ page }) => {
    const fake = await enter(page, edit(L1))
    await expect(form(page)).toBeVisible()
    const mine = fake.logs.find((l) => l.work_log_id === L1)!
    mine.closed = true // the month was closed after the page was opened
    await page.getByLabel('작업 내용(메모)').fill('마감 뒤 정정 시도')
    await page.getByLabel('정정 사유').fill('오기')
    await page.getByRole('button', { name: '정정 저장' }).click()
    const alert = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(alert).toContainText('관리자에게 요청')
    await expect(page.getByRole('link', { name: /재오픈/ })).toHaveCount(0)
    await expect(page.getByLabel('작업 내용(메모)')).toHaveValue('마감 뒤 정정 시도')
    await expect(page.getByLabel('정정 사유')).toHaveValue('오기')
    expect(fake.logs.find((l) => l.work_log_id === L1)?.details).toBe('못자리 파종')
  })

  test('TC-FR-WORK-07-10-E2E (오프라인): 정정은 온라인 전용 — 연결이 없으면 저장 버튼이 사유와 함께 비활성이고 요청이 나가지 않는다', async ({ page, context }) => {
    const fake = await enter(page, edit(L1))
    await expect(form(page)).toBeVisible()
    await page.getByLabel('작업 내용(메모)').fill('오프라인에서 입력')
    await page.getByLabel('정정 사유').fill('사유')
    await context.setOffline(true)
    const save = page.getByRole('button', { name: '정정 저장' })
    await expect(save).toBeDisabled()
    await expect(page.getByText('오프라인에서는 정정할 수 없습니다')).toBeVisible()
    await expect(page.getByLabel('작업 내용(메모)')).toHaveValue('오프라인에서 입력') // what was typed stays
    expect(patches(fake)).toHaveLength(0)
    await context.setOffline(false)
    await expect(save).toBeEnabled()
  })

  test('TC-FR-WORK-07-10-E2E (동시 수정): 409 CONCURRENT_UPDATE 는 새로고침 안내를 보인다', async ({ page }) => {
    const fake = await enter(page, edit(L4))
    await expect(form(page)).toBeVisible()
    fake.failNext = { status: 409, body: { error_code: 'CONCURRENT_UPDATE', message: 'x', field_errors: [], correlation_id: 'fake-concurrent' } }
    await page.getByLabel('작업 내용(메모)').fill('마늘 파종 정정')
    await page.getByLabel('정정 사유').fill('사유')
    await page.getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByRole('alert')).toContainText('다른 곳에서 먼저 수정')
  })
})

test.describe('SCR-WORK-M-01 정정 모드 권한', () => {
  test('TC-FR-WORK-07-11-E2E (타인 일지): FIELD_WORKER 가 남의 일지 주소로 들어오면 정정 폼 없이 안내만 보이고 수정 요청은 0건이다', async ({ page }) => {
    const fake = await enter(page, edit(L3))
    await expect(page.getByRole('heading', { level: 1, name: '작업일지 정정' })).toBeVisible()
    await expect(page.getByText('본인이 작성한 작업일지만 정정할 수 있습니다')).toBeVisible()
    await expect(form(page)).toHaveCount(0)
    expect(patches(fake)).toHaveLength(0)
  })

  test('TC-FR-WORK-07-11-E2E (마감 월 일지·타인 작성): 마감된 달의 남의 일지도 같은 안내로 막힌다', async ({ page }) => {
    const fake = await enter(page, edit(L2))
    await expect(page.getByText('본인이 작성한 작업일지만 정정할 수 있습니다')).toBeVisible()
    await expect(form(page)).toHaveCount(0)
    expect(patches(fake)).toHaveLength(0)
  })

  test('TC-FR-WORK-07-11-E2E (권한 없음): WORK_LOG_UPDATE 가 없으면 직접 주소 진입이 차단된다', async ({ page }) => {
    const fake = await enter(page, edit(L1), 'FIELD_WORKER', ['WORK_LOG_VIEW', 'WORK_LOG_CREATE'])
    await expect(page).toHaveURL(/\/forbidden/)
    expect(patches(fake)).toHaveLength(0)
  })

  test('TC-FR-WORK-07-11-E2E (금액 비노출): FIELD_WORKER 정정 화면에서 금액 관련 요청·표시가 없다', async ({ page }) => {
    const fake = await enter(page, edit(L1))
    await expect(form(page)).toBeVisible()
    expect(fake.urls.filter((u) => /material-usages|labor-usages|equipment-usages|\/materials|\/labor|\/equipment|profit|sales|payment/.test(u))).toEqual([])
    await expect(page.locator('#main-content')).not.toContainText(MONEY_LABEL)
  })
})
