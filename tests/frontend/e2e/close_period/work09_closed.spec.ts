// @trace FR-WORK-09 FR-AUTH-22 FR-AUTH-04
// FR-WORK-09 on the work-log screens: a closed month refuses a correction with the reopen guidance (never a generic "save failed") and the way on is the
// reopen request of SCR-CLOSE-02. The work-log screens (SCR-WORK-01, SCR-WORK-02, SCR-WORK-M-01) belong to WO-224/WO-223/WO-231 and are NOT changed here: they
// show the guidance as text (RESULT-WO-326 explains how a later WO links it). What this file proves is the screen flow around them: closed refusal ->
// Sidebar '마감 관리' -> SCR-CLOSE-01 -> SCR-CLOSE-02 -> request/approval. MOCK MODE: work-log fakes of WO-223/224 + the close fake (routesOnly).
// Cases: SCREEN TC-FR-WORK-09-02, ROLE TC-FR-WORK-09-03, OFFLINE TC-FR-WORK-09-04 (one role per test, QA-D-063).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { expandAllGroups, login, sidebar } from '../menu/support/helpers'
import { C1, L2, installFakeWorkLog, type FakeWorkLog, type RoleCode } from '../work_log_admin/support/fakeWorkLog'
import { C1 as MC1, WC1 } from '../work_log_mobile/support/fakeWork'
import { CONFLICTS, NEW, enter as enterMobile, fillMinimum, formReady, outboxRows } from '../work_log_mobile/support/helpers'
import { OTHER_USER, installFakeClose, monthlyPeriod, type FakeClose } from './support/fakeClose'

const MP_APR = 'c0000000-0000-4000-8000-0000000000c1'
const list = (page: Page) => page.getByRole('region', { name: '작업일지 목록' })
const panel = (page: Page) => page.getByRole('region', { name: '작업일지 상세' })
const editForm = (page: Page) => page.getByRole('form', { name: '작업일지 정정' })
const flash = (page: Page, text: string | RegExp) => page.getByRole('status').filter({ hasText: text })
const closeWrites = (fake: FakeClose) => fake.calls.filter((c) => /^POST /.test(c))

/** Work-log fake (log L2 is in the closed month 2027-04) + the close routes of the same month closed. */
async function enter(page: Page, role: RoleCode, opts: { request?: boolean } = {}) {
  const logs = await installFakeWorkLog(page, { role })
  const close = await installFakeClose(page, { role, routesOnly: true })
  close.periods.push(monthlyPeriod('2027-04', MP_APR, opts.request ? { reopen_requested_at: '2027-05-03T01:00:00+00:00', reopen_requested_by: OTHER_USER, reopen_request_reason: '4월 시비 기록 정정' } : {}))
  await login(page, '/work-logs')
  return { logs, close }
}
async function refuseClosedCorrection(page: Page, logs: FakeWorkLog) {
  await list(page).getByRole('button', { name: '시비', exact: true }).click()
  await panel(page).getByRole('button', { name: '정정', exact: true }).click()
  await editForm(page).getByLabel('작업내용').fill('밑거름 (정정)')
  await editForm(page).getByLabel('정정 사유').fill('오기')
  await editForm(page).getByRole('button', { name: '정정 저장' }).click()
  const guide = page.getByRole('alert').filter({ hasText: '재오픈' })
  await expect(guide).toBeVisible()
  await expect(guide).toContainText('마감')
  await expect(page.getByText('저장에 실패했습니다')).toHaveCount(0)
  expect(logs.applied).toEqual([])
  return guide
}
async function toCloseScreen(page: Page, month: string) {
  await expandAllGroups(page)
  await sidebar(page).getByRole('link', { name: '마감 관리' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '월마감·시즌마감' })).toBeVisible()
  await page.getByLabel('마감연월', { exact: true }).fill(month)
  await page.getByRole('region', { name: '월 마감' }).getByRole('button', { name: '조회' }).click()
  await expect(page.getByRole('region', { name: '월 마감' }).getByText(`${month} 월 마감 상태`)).toBeVisible()
}

test.describe('FR-WORK-09 마감된 작업일지 정정 거부 → 재오픈 절차', () => {
  test('TC-FR-WORK-09-02-E2E: 화면 흐름 — SCR-WORK-01 마감 월 정정 거부 안내 → 마감 관리 → 재오픈 요청 작성(FARM_MANAGER)', async ({ page }) => {
    const { logs, close } = await enter(page, 'FARM_MANAGER')
    await refuseClosedCorrection(page, logs)
    await editForm(page).getByRole('button', { name: '돌아가기' }).click()
    // the screen now knows the month is closed: actions stay visible but disabled with the reason
    await expect(panel(page).getByRole('button', { name: '정정', exact: true })).toBeDisabled()
    await expect(panel(page).getByText(/마감된 기간.*재오픈/).first()).toBeVisible()

    // the way on: SCR-CLOSE-01 shows the month closed and offers the request
    await toCloseScreen(page, '2027-04')
    await expect(page.getByRole('region', { name: '월 마감' }).getByText('마감됨', { exact: true })).toBeVisible()
    await page.getByRole('region', { name: '월 마감' }).getByRole('link', { name: '재오픈 요청' }).click()
    const form = page.getByRole('form', { name: '재오픈 요청 작성' })
    await expect(form.getByText('2027-04 월 마감')).toBeVisible()
    await form.getByLabel('재오픈 사유').fill('4월 시비 기록 정정 필요')
    await form.getByRole('button', { name: '요청 등록' }).click()
    await expect(flash(page, '재오픈 요청을 등록했습니다')).toBeVisible()
    expect(close.bodies[`POST /close-periods/${MP_APR}/reopen-requests`]).toEqual({ reason: '4월 시비 기록 정정 필요' })
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-09-02-E2E: 화면 흐름 — SCR-WORK-02 정정이력은 마감 월 일지도 읽을 수 있고 쓰기 버튼이 없다', async ({ page }) => {
    const { logs } = await enter(page, 'FARM_MANAGER')
    await list(page).getByRole('button', { name: '시비', exact: true }).click()
    await panel(page).getByRole('link', { name: '이력 보기' }).click()
    await expect(page).toHaveURL(new RegExp(`/work-logs/${L2}/history$`))
    await expect(page.getByRole('heading', { level: 1, name: '작업일지 정정이력' })).toBeVisible()
    await expect(page.getByText(`작형: ${C1}`).first()).toBeVisible()
    await expect(page.getByRole('button', { name: /정정|기록 취소|삭제|수정/ })).toHaveCount(0)
    expect(logs.applied).toEqual([])
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-09-02-E2E: 화면 흐름 — SCR-WORK-M-01 마감 월 입력은 전송 실패 항목으로 남고 재오픈 안내를 보여 준다(FIELD_WORKER)', async ({ page }) => {
    const fake = await enterMobile(page, NEW)
    await formReady(page)
    await fillMinimum(page, MC1, WC1)
    fake.closedMonth = '2027-05'
    await page.getByRole('button', { name: /^(저장|임시저장)$/ }).click()
    const status = page.getByRole('status').filter({ hasText: /저장|전송|검토/ })
    await expect(status).toContainText('마감')
    await expect(status).toContainText('마감 재오픈')
    await expect(page.getByText('저장에 실패했습니다')).toHaveCount(0)
    const [row] = await outboxRows(page)
    expect(row).toMatchObject({ status: 'SYNC_FAILED', failure_kind: 'CLOSED_PERIOD' })
    expect(fake.logs).toHaveLength(0)
    // the mobile screen offers no close screen to a field worker: the Sidebar/URL of SCR-CLOSE stay closed
    await page.getByRole('link', { name: '동기화 상태' }).click()
    await expect(page.getByRole('list', { name: '동기화 목록' }).getByRole('listitem').filter({ hasText: '전송 실패' })).toContainText('마감된 기간')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-09-03-E2E: FIELD_WORKER — 작업일지 관리자 화면과 마감 화면 모두 직접 URL 차단, 작업일지·마감 API 요청 0', async ({ page }) => {
    const logs = await installFakeWorkLog(page, { role: 'FIELD_WORKER' })
    const close = await installFakeClose(page, { role: 'FIELD_WORKER', routesOnly: true })
    await login(page, '/forbidden')
    for (const to of ['/work-logs', '/close', '/close/reopen?month=2027-04']) {
      await page.evaluate((u) => {
        history.pushState({}, '', u)
        window.dispatchEvent(new PopStateEvent('popstate', { state: history.state }))
      }, to)
      await expect(page).toHaveURL(/\/forbidden/)
    }
    expect(logs.calls.filter((c) => /work-logs/.test(c))).toEqual([])
    expect(close.calls).toEqual([])
    expect(closeWrites(close)).toEqual([])
  })

  test('TC-FR-WORK-09-03-E2E: FARM_OWNER — 마감 월 정정 거부 → 다른 사람이 올린 재오픈 요청 승인 → 승인 뒤에는 같은 정정이 저장된다', async ({ page }) => {
    const { logs, close } = await enter(page, 'FARM_OWNER', { request: true })
    await refuseClosedCorrection(page, logs)
    await toCloseScreen(page, '2027-04')
    await page.getByRole('region', { name: '월 마감' }).getByRole('link', { name: '재오픈 요청' }).click()
    // the waiting request of the manager is in the list; the owner approves it (not his own request)
    await page.getByRole('region', { name: '재오픈 요청 목록' }).getByRole('button', { name: '2027-04', exact: true }).click()
    const detail = page.getByRole('region', { name: '재오픈 요청 상세' })
    await expect(detail).toContainText('4월 시비 기록 정정')
    await detail.getByLabel('승인 사유').fill('정정 필요 확인')
    await detail.getByRole('button', { name: '재오픈 승인' }).click()
    await expect(flash(page, '재오픈을 승인했습니다')).toBeVisible()
    expect(close.bodies[`POST /close-periods/${MP_APR}/reopen`]).toEqual({ reason: '정정 필요 확인' })
    // The work-log fake and the close fake are separate mocks: the server-side effect of the reopen (month open again) is simulated here.
    logs.logs.find((l) => l.work_log_id === L2)!.closed = false
    await flash(page, '재오픈을 승인했습니다').getByRole('link', { name: '작업일지 정정 화면으로 이동' }).click()
    await expect(page).toHaveURL(/\/work-logs$/)
    await list(page).getByRole('button', { name: '시비', exact: true }).click()
    await panel(page).getByRole('button', { name: '정정', exact: true }).click()
    await editForm(page).getByLabel('작업내용').fill('밑거름 (정정)')
    await editForm(page).getByLabel('정정 사유').fill('4월 정정')
    await editForm(page).getByRole('button', { name: '정정 저장' }).click()
    await expect(page.getByText('작업일지를 정정했습니다.')).toBeVisible()
    expect(logs.applied.length).toBeGreaterThan(0)
  })

  test('TC-FR-WORK-09-03-E2E: FARM_OWNER — 마감 월의 재오픈 요청을 본인이 올렸다면 본인은 승인할 수 없다(사유와 함께 비활성)', async ({ page }) => {
    const { close } = await enter(page, 'FARM_OWNER')
    await toCloseScreen(page, '2027-04')
    await page.getByRole('region', { name: '월 마감' }).getByRole('link', { name: '재오픈 요청' }).click()
    const form = page.getByRole('form', { name: '재오픈 요청 작성' })
    await form.getByLabel('재오픈 사유').fill('직접 요청')
    await form.getByRole('button', { name: '요청 등록' }).click()
    await expect(flash(page, '재오픈 요청을 등록했습니다')).toBeVisible()
    await page.getByRole('region', { name: '재오픈 요청 목록' }).getByRole('button', { name: '2027-04', exact: true }).click()
    await expect(page.getByRole('region', { name: '재오픈 요청 상세' }).getByRole('button', { name: '재오픈 승인' })).toBeDisabled()
    await expect(page.getByText('요청자 본인은 같은 요청을 승인할 수 없습니다')).toBeVisible()
    expect(close.calls.filter((c) => /\/reopen$/.test(c) && c.startsWith('POST'))).toEqual([])
  })

  test('TC-FR-WORK-09-04-E2E: 모바일 — 오프라인에서 저장한 입력이 마감 월이라 거부되어도 유실·중복 없이 보존되고, 재오픈 뒤 같은 항목으로 한 번만 전송된다', async ({ page, context }) => {
    const fake = await enterMobile(page, NEW)
    await formReady(page)
    await fillMinimum(page, MC1, WC1)
    await page.getByLabel('작업 내용(메모)').fill('오프라인에서 쓴 메모')
    await context.setOffline(true)
    await page.getByRole('button', { name: '임시저장' }).click()
    await expect(page.getByRole('status').filter({ hasText: '임시 저장되었습니다' })).toBeVisible()
    const queued = await outboxRows(page)
    expect(queued).toHaveLength(1)
    expect(queued[0]).toMatchObject({ status: 'LOCAL_SAVED', payload: { details: '오프라인에서 쓴 메모' } })
    expect(fake.logs).toHaveLength(0)
    // back online while the month is closed on the server: refused (409 CLOSED_PERIOD) per item, not retried automatically
    fake.closedMonth = '2027-05'
    await context.setOffline(false)
    await expect.poll(async () => (await outboxRows(page))[0]?.status).toBe('SYNC_FAILED')
    const [failed] = await outboxRows(page)
    expect(failed).toMatchObject({ failure_kind: 'CLOSED_PERIOD', client_temp_id: queued[0].client_temp_id, payload: { details: '오프라인에서 쓴 메모' } })
    expect(fake.logs).toHaveLength(0)
    await page.getByRole('link', { name: /동기화 상태/ }).click()
    await expect(page).toHaveURL(new RegExp(`${CONFLICTS}$`))
    const card = page.getByRole('list', { name: '동기화 목록' }).getByRole('listitem').filter({ hasText: '전송 실패' })
    await expect(card).toContainText('마감된 기간')
    await expect(card).toContainText('마감 재오픈')
    const calls = fake.syncCalls
    await page.getByRole('button', { name: '지금 보내기' }).click()
    await page.waitForTimeout(300)
    expect(fake.syncCalls).toBe(calls) // a closed-period failure is not retried by itself
    // the month is reopened: the same item (same client id) goes again and the server holds exactly one record
    fake.closedMonth = null
    await card.getByRole('button', { name: '다시 보내기' }).click()
    await expect(page.getByRole('list', { name: '동기화 목록' })).toContainText('동기화 완료')
    expect(fake.logs).toHaveLength(1)
    expect(fake.syncBodies.flat().filter((i) => i.client_temp_id === queued[0].client_temp_id).length).toBeGreaterThanOrEqual(2)
    expect(fake.logs.filter((l) => l.client_temp_id === queued[0].client_temp_id)).toHaveLength(1)
  })
})
