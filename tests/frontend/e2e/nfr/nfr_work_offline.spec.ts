// @trace FR-WORK-01 FR-WORK-03 FR-WORK-04
// TC-NFR-WORK-02-01(E2E) (WO-505): NFR-WORK-02 - work-log input works without a network: it is entered and saved locally (IndexedDB), nothing is lost, and after the connection
// returns it is synchronised exactly once with no duplicates; a server conflict is NOT resolved by last-write-wins but goes to manager review (ADR-0018/0085/0148, FR-WORK-04).
// Case Expected: 'input is kept, no data is lost after sync'. MOCK MODE: faked API at the network boundary (work_log_mobile/support/fakeWork.ts); the network is cut with
// context.setOffline(true). Both viewports. Limits recorded in RESULT-WO-505: (1) Chromium cannot show iOS Safari 'Add to Home Screen' or web push (manual checklist
// ops_checks/push_manual_checklist.md), (2) a hard reload while offline needs the app shell from a service worker, which the Vite dev server does not provide - persistence over a reload is therefore proven
// with a dead SERVER (503) instead of a dead network: save -> reload -> sign in again -> the IndexedDB row is still there -> it is sent once.
import { test, expect, type Page } from '@playwright/test'
import { C1, WC1, WC2 } from '../work_log_mobile/support/fakeWork'
import { NEW, enter, fillMinimum, formReady, openSection, outboxRows, photoRows, JPEG } from '../work_log_mobile/support/helpers'
import { login } from '../menu/support/helpers'

const status = (page: Page) => page.getByRole('status').filter({ hasText: /저장|전송|검토/ })
const saveOffline = (page: Page) => page.getByRole('button', { name: '임시저장' })

test.describe('NFR-WORK-02 오프라인 입력·임시저장·동기화', () => {
  test('TC-NFR-WORK-02-01-E2E: 네트워크 차단 상태로 작업일지(작업량·자재·인력·장비·사진)를 입력·저장 → 복구 후 1회 동기화, 유실·중복 없음', async ({ page, context }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC2)
    await page.getByLabel('작업량').fill('30')
    await page.getByLabel('단위').fill('kg')
    await openSection(page, /자재/)
    await page.getByRole('button', { name: '자재 추가' }).click()
    const mat = page.getByRole('group', { name: '자재 1' })
    await mat.getByLabel('자재 유형').selectOption('FERTILIZER')
    await mat.getByLabel('자재명').fill('복합비료')
    await mat.getByLabel('수량').fill('4')
    await mat.getByLabel('단위').fill('포')
    await openSection(page, /인력/)
    await page.getByRole('button', { name: '인력 추가' }).click()
    const lab = page.getByRole('group', { name: '인력 1' })
    await lab.getByLabel('인력 구분').selectOption('SELF')
    await lab.getByLabel('투입 단위').selectOption('HOURS')
    await lab.getByLabel('투입량').fill('3')
    await openSection(page, /사진/)
    await context.setOffline(true)
    await expect(page.getByText('오프라인입니다')).toBeVisible()
    await page.getByLabel('사진 촬영·선택').setInputFiles([JPEG('nfr-offline.jpg')])
    await saveOffline(page).click()
    await expect(status(page)).toContainText('임시 저장되었습니다')
    const rows = await outboxRows(page)
    expect(rows).toHaveLength(1)
    expect(rows[0]).toMatchObject({ status: 'LOCAL_SAVED' })
    expect(rows[0].payload.materials).toHaveLength(1)
    expect(rows[0].payload.labor).toHaveLength(1)
    expect(await photoRows(page)).toMatchObject([{ status: 'QUEUED', name: 'nfr-offline.jpg' }])
    expect(fake.logs).toHaveLength(0) // nothing reached the server while offline
    await context.setOffline(false)
    await expect.poll(() => fake.logs.length).toBe(1)
    await expect.poll(() => fake.logs[0].photos.length).toBe(1)
    expect(fake.logs[0].subs.materials).toHaveLength(1)
    expect(fake.logs[0].subs.labor).toHaveLength(1)
    expect(fake.logs[0].content).toMatchObject({ actual_qty: 30, actual_unit: 'kg' })
    expect(fake.syncBodies.flat().filter((i) => i.client_temp_id === rows[0].client_temp_id)).toHaveLength(1)
    expect(fake.logs).toHaveLength(1)
    expect(fake.photoCalls).toBe(1)
    expect((await outboxRows(page))[0].status).toBe('SYNCED')
  })

  test('TC-NFR-WORK-02-01-E2E: 오프라인에서 3건을 연달아 저장 → 복구 후 3건 모두 서버에 한 번씩(임시 ID 3개 고유, 순서·내용 유실 없음)', async ({ page, context }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await context.setOffline(true)
    const memos = ['논두렁 점검 1', '물꼬 관리 2', '비료 살포 3']
    for (const [i, memo] of memos.entries()) {
      await fillMinimum(page, C1, i === 1 ? WC2 : WC1)
      await page.getByLabel('작업 내용(메모)').fill(memo)
      await saveOffline(page).click()
      await expect(status(page)).toContainText('임시 저장되었습니다')
      await expect.poll(async () => (await outboxRows(page)).length).toBe(i + 1)
      await page.getByRole('button', { name: '계속 기록하기' }).click() // the result card offers the next entry
      await formReady(page)
    }
    const rows = await outboxRows(page)
    expect(new Set(rows.map((r) => r.client_temp_id)).size).toBe(3)
    expect(fake.logs).toHaveLength(0)
    await context.setOffline(false)
    await expect.poll(() => fake.logs.length).toBe(3)
    expect(fake.logs.map((l) => l.content.details).sort()).toEqual([...memos].sort())
    expect(new Set(fake.logs.map((l) => l.client_temp_id)).size).toBe(3)
    expect(fake.syncBodies.flat()).toHaveLength(3) // each item sent once, none twice
    expect((await outboxRows(page)).every((r) => r.status === 'SYNCED')).toBe(true)
  })

  test('TC-NFR-WORK-02-01-E2E: 서버가 죽어 있는 동안 저장 → 새로고침·재로그인 후에도 큐(IndexedDB)가 남아 있고 서버가 살아나면 한 번만 전송', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await page.getByLabel('작업 내용(메모)').fill('새로고침 뒤에도 남아야 하는 메모')
    fake.failSync = { status: 503, times: 100 } // the server is down; the network itself is up (a reload needs the dev server)
    await saveOffline(page).or(page.getByRole('button', { name: '저장', exact: true })).first().click()
    await expect.poll(async () => (await outboxRows(page)).length).toBe(1)
    const before = (await outboxRows(page))[0]
    expect(before.status).not.toBe('SYNCED')
    await page.reload()
    await login(page, NEW) // tokens live in memory only: signing in again is the real behaviour after a reload
    await formReady(page)
    const after = await outboxRows(page)
    expect(after).toHaveLength(1)
    expect(after[0].client_temp_id).toBe(before.client_temp_id) // same item, same id: survived the reload
    expect(after[0].payload.details).toBe('새로고침 뒤에도 남아야 하는 메모')
    expect(fake.logs).toHaveLength(0)
    fake.failSync = null // the server is back; the backoff (30 s, 2 min ...) is skipped with the forced 'send now' of SCR-WORK-M-02
    await page.getByRole('link', { name: '동기화 상태' }).click()
    await page.getByRole('button', { name: '지금 보내기' }).click()
    await expect.poll(() => fake.logs.length, { timeout: 40_000 }).toBe(1)
    expect(fake.syncBodies.flat().filter((i) => i.client_temp_id === before.client_temp_id).length).toBeGreaterThanOrEqual(1)
    expect(fake.logs).toHaveLength(1)
  })

  test('TC-NFR-WORK-02-01-E2E: 응답이 유실돼도(서버는 저장) 다시 보내면 DUPLICATE 로 한 건만 남는다 — 중복 0', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await page.getByLabel('작업 내용(메모)').fill('응답 유실 시험')
    fake.loseResponse = 1
    await page.getByRole('button', { name: /^(저장|임시저장)$/ }).click()
    await expect.poll(() => fake.syncCalls, { timeout: 40_000 }).toBeGreaterThanOrEqual(1)
    await page.getByRole('link', { name: '동기화 상태' }).click()
    await page.getByRole('button', { name: '지금 보내기' }).click().catch(() => undefined)
    await expect.poll(() => fake.syncCalls, { timeout: 60_000 }).toBeGreaterThanOrEqual(2)
    expect(fake.logs).toHaveLength(1)
    await expect.poll(async () => (await outboxRows(page))[0]?.status, { timeout: 40_000 }).toBe('SYNCED')
  })

  test('TC-NFR-WORK-02-01-E2E: 서버와 상충하면 덮어쓰지 않고(마지막 쓰기 우선 아님) 충돌 데이터가 서버에 남고 관리자 검토 대기로 표시된다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await page.getByLabel('작업 내용(메모)').fill('내 폰 메모')
    fake.forceConflict = { details: '서버에 이미 있던 메모' }
    await page.getByRole('button', { name: /^(저장|임시저장)$/ }).click()
    await expect(status(page)).toContainText('관리자 검토')
    expect(fake.logs).toHaveLength(1)
    expect(fake.logs[0].content.details).toBe('서버에 이미 있던 메모') // the server value was NOT overwritten
    expect(fake.logs[0].sync_status).toBe('SYNC_FAILED')
    expect(fake.logs[0].sync_conflict_data).toMatchObject({ details: { local: '내 폰 메모', server: '서버에 이미 있던 메모' } })
    expect(fake.syncCalls).toBe(1) // the phone does not send it again
    await expect(page.getByText('관리자 검토 대기').first()).toBeVisible()
  })
})
