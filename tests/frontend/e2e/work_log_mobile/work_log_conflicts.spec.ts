// @trace FR-WORK-03 FR-WORK-04 FR-AUTH-04
// SCR-WORK-M-02 오프라인 동기화 충돌 확인 (mobile, route /m/work/conflicts, PD-35). MOCK MODE: faked API (support/fakeWork.ts).
// The screen is read-only: a server conflict is shown as '관리자 검토 대기' with the local/server values side by side and is NEVER
// resolved on the phone (ADR-0065/0148, no last-write-wins); a 4xx failure is shown with its reason and "다시 보내기" (same client id).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, WC1 } from './support/fakeWork'
import { CONFLICTS, NEW, enter, fillMinimum, formReady, outboxRows } from './support/helpers'

const saveButton = (page: Page) => page.getByRole('button', { name: /^(저장|임시저장)$/ })
const status = (page: Page) => page.getByRole('status').filter({ hasText: /저장|전송|검토/ })
const list = (page: Page) => page.getByRole('list', { name: '동기화 목록' })

test.describe('SCR-WORK-M-02 오프라인 동기화 충돌 확인', () => {
  test('TC-FR-WORK-04-04-E2E: 화면 흐름 — 서버와 상충한 항목은 관리자 검토 대기로 표시하고 로컬/서버 값을 읽기 전용으로 비교한다(해결 버튼 없음)', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await page.getByLabel('작업 내용(메모)').fill('내 폰에서 쓴 메모')
    fake.forceConflict = { details: '서버에 이미 있던 메모' }
    await saveButton(page).click()
    await expect(status(page)).toContainText('관리자 검토')
    const rows = await outboxRows(page)
    expect(rows[0]).toMatchObject({ status: 'SYNC_FAILED', failure_kind: 'CONFLICT' })
    // The server keeps its data; the phone does not resend and does not overwrite.
    expect(fake.logs).toHaveLength(1)
    expect(fake.logs[0].content.details).toBe('서버에 이미 있던 메모')
    expect(fake.logs[0].sync_status).toBe('SYNC_FAILED')

    await page.getByRole('link', { name: '동기화 상태' }).click()
    await expect(page.getByRole('heading', { level: 1, name: '동기화 상태·충돌 확인' })).toBeVisible()
    const card = list(page).getByRole('listitem').filter({ hasText: '관리자 검토 대기' })
    await expect(card).toHaveCount(1)
    await card.getByText('비교 보기').click()
    const diff = card.getByRole('table', { name: '로컬 값과 서버 값 비교' })
    await expect(diff).toContainText('작업 내용')
    await expect(diff).toContainText('내 폰에서 쓴 메모')
    await expect(diff).toContainText('서버에 이미 있던 메모')
    // No resolve action, no resend: only the PC review (SCR-WORK-01) can decide.
    await expect(card.getByRole('button', { name: /서버 값 유지|로컬 값 유지|다시 보내기|덮어쓰기/ })).toHaveCount(0)
    await expect(card).toContainText('PC 작업일지 화면에서 관리자가 검토')
    // A manual "send now" does not try the conflicting item again.
    const before = fake.syncCalls
    await page.getByRole('button', { name: '지금 보내기' }).click()
    await expect.poll(() => fake.syncCalls).toBe(before)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-04-04-E2E (4xx): 검증 실패는 자동 재시도 없이 사유를 보여 주고 수정 후 다시 보내기로 같은 임시ID 를 재전송한다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await page.getByLabel('작업량').fill('7')
    await page.getByLabel('단위').fill('kg')
    // The server refuses this item as a closed month (409 CLOSED_PERIOD) until the month is reopened.
    fake.closedMonth = '2027-05'
    await saveButton(page).click()
    await expect(status(page)).toContainText('마감')
    await expect(page.getByRole('link', { name: '마감 재오픈 요청 안내' })).toHaveCount(0) // guidance is text, no invented route
    await expect(status(page)).toContainText('마감 재오픈')
    await page.getByRole('link', { name: '동기화 상태' }).click()
    const card = list(page).getByRole('listitem').filter({ hasText: '전송 실패' })
    await expect(card).toHaveCount(1)
    await expect(card).toContainText('마감된 기간')
    await expect(card).toContainText('마감 재오픈')
    expect(fake.syncCalls).toBe(1)
    // No automatic retry: the 60 s timer and "지금 보내기" leave the failed item alone.
    await page.getByRole('button', { name: '지금 보내기' }).click()
    await page.waitForTimeout(300)
    expect(fake.syncCalls).toBe(1)
    const [row] = await outboxRows(page)
    // The month is reopened: the same payload goes again and the server stores one record.
    fake.closedMonth = null
    await card.getByRole('button', { name: '다시 보내기' }).click()
    await expect(list(page)).toContainText('동기화 완료')
    expect(fake.syncBodies[1][0].client_temp_id).toBe(row.client_temp_id)
    expect(fake.logs).toHaveLength(1)
  })

  test('TC-FR-WORK-04-04-E2E (edit): 전송 실패 항목은 수정 화면으로 열어 입력값을 고치고 같은 항목으로 다시 저장한다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await page.getByLabel('작업 내용(메모)').fill('고칠 메모')
    fake.itemErrors = {}
    await page.route('**/api/v1/work-logs/sync', async (route, request) => {
      const items = request.postDataJSON().items as Array<{ client_temp_id: string }>
      if (fake.syncCalls++ > 0) return route.fallback()
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ results: [{ index: 0, client_temp_id: items[0].client_temp_id, status: 'ERROR', error: { status_code: 400, error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: [{ field: 'details', code: 'invalid', message: '내용이 올바르지 않습니다' }] } }], summary: { total: 1, synced: 0, duplicate: 0, conflict: 0, error: 1 } }),
      })
    })
    await saveButton(page).click()
    await expect(page.getByText('내용이 올바르지 않습니다')).toBeVisible()
    const [row] = await outboxRows(page)
    await page.getByRole('link', { name: '동기화 상태' }).click()
    const card = list(page).getByRole('listitem').filter({ hasText: '전송 실패' })
    await expect(card).toContainText('내용이 올바르지 않습니다')
    await card.getByRole('link', { name: '수정' }).click()
    await formReady(page)
    await expect(page).toHaveURL(new RegExp(`draft=${row.client_temp_id}`))
    await expect(page.getByLabel('작업 내용(메모)')).toHaveValue('고칠 메모')
    await page.getByLabel('작업 내용(메모)').fill('고친 메모')
    await saveButton(page).click()
    await expect(status(page)).toContainText('저장되었습니다')
    const rows = await outboxRows(page)
    expect(rows).toHaveLength(1) // the same entry, not a second one
    expect(rows[0].client_temp_id).toBe(row.client_temp_id)
    expect(fake.logs).toHaveLength(1)
    expect(fake.logs[0].content.details).toBe('고친 메모')
  })

  test('TC-FR-WORK-04-04-E2E (empty): 항목이 없으면 안내 문구를 보여 준다', async ({ page }) => {
    await enter(page, CONFLICTS)
    await expect(page.getByRole('heading', { level: 1, name: '동기화 상태·충돌 확인' })).toBeVisible()
    await expect(page.getByText('충돌 항목이 없습니다')).toBeVisible()
    await expect(page.getByText('동기화 대기 중인 항목이 없습니다')).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-WORK-04-04-E2E (server list): 다른 기기에서 생긴 본인의 충돌 항목도 서버 목록(sync_status=SYNC_FAILED)으로 보여 주고 타인 항목은 숨긴다', async ({ page }) => {
    const fake = await enter(page, CONFLICTS)
    fake.seedServerLog({ client_temp_id: 'other-device', sync_status: 'SYNC_FAILED', sync_conflict_data: { details: { local: '다른 폰 메모', server: '서버 메모' } }, content: { crop_cycle_id: C1, work_code_id: WC1, log_date: '2027-05-09', details: '서버 메모' } })
    fake.seedServerLog({ client_temp_id: 'someone-else', user_id: 'another-user', sync_status: 'SYNC_FAILED', sync_conflict_data: { details: { local: 'x', server: 'y' } }, content: { crop_cycle_id: C1, work_code_id: WC1, log_date: '2027-05-08' } })
    await page.getByRole('button', { name: '상태 새로고침' }).click()
    await expect(list(page).getByRole('listitem').filter({ hasText: '관리자 검토 대기' })).toHaveCount(1)
    await expect(list(page)).toContainText('2027-05-09')
    await expect(list(page)).not.toContainText('2027-05-08')
    expect(fake.urls.some((u) => u.includes('/work-logs?') && u.includes('sync_status=SYNC_FAILED'))).toBe(true)
  })

  test('TC-FR-WORK-03-04-E2E (money): FIELD_WORKER 의 충돌 비교에는 금액 항목이 없다(서버가 제거, 화면도 표시하지 않음)', async ({ page }) => {
    const fake = await enter(page, CONFLICTS)
    fake.seedServerLog({
      client_temp_id: 'mine',
      sync_status: 'SYNC_FAILED',
      sync_conflict_data: { details: { local: 'a', server: 'b' }, 'materials[m1].unit_price_amount': { local: 100, server: 200 } },
      content: { crop_cycle_id: C1, work_code_id: WC1, log_date: '2027-05-09' },
    })
    await page.getByRole('button', { name: '상태 새로고침' }).click()
    const card = list(page).getByRole('listitem').filter({ hasText: '관리자 검토 대기' })
    await card.getByText('비교 보기').click()
    await expect(card.getByRole('table')).toContainText('작업 내용')
    await expect(card).not.toContainText(/단가|금액|unit_price/)
  })
})
