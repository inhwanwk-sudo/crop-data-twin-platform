// @trace FR-AUTH-05 FR-AUTH-25
// WO-502: parameterized audit of the 삭제 금지·사유 입력 규약 over every correction / cancel / end action of the built screens (inventory:
// support/inventory.ts, reports/w5_screen_inventory.json). One test per (driver, rule); the rules:
//   R1 no 삭제 label on any button/link/menu item (list state and the opened form)        ADR-0057/0061 (D = business name)
//   R2 reason required: empty / blank reason sends nothing and shows a validation message; the request carries the reason
//   R3 after a cancel the record is still reachable (stays with a mark, or visible again with the 취소 포함 view)
//   R4 409 CLOSED_PERIOD guides to the reopen request (not a generic failure) / 409 INVALID_STATE_TRANSITION shows an explanation; data unchanged
//   R5 row-level CRUD standard per role: allowed -> visible+enabled, view-only -> absent or disabled with reason, blocked -> screen closed, no write
//   R6 FIELD_WORKER never sees unit price / payment / profit words or amount inputs in the cancel / correction surfaces
//   R7 preparation account (FARM_STARTUP_PREP): cost / sales / settlement / payment actions are disabled with a reason (require_operational_account)
// MOCK MODE: each driver uses the feature's own network-boundary fake. Failures here are screen defects to be reported (RESULT-WO-502), the screens
// are not edited by this work order.
import { test, expect, type Page } from '@playwright/test'
import { ALL_ROLES, deleteLabels, forceError, makePrepAccount, matching, openForm, reasonBox, recordWrites, roleProblems, submitBtn, type Driver, type RoleCode } from './support/engine'
import { DRIVERS } from './support/drivers'

const REASON = '감사 사유 WO-502'
const onScreen = (page: Page, d: Driver) => d.urlRe.test(new URL(page.url()).pathname)

async function disabledWithReason(page: Page, op: ReturnType<Page['locator']>) {
  await expect(op).toBeDisabled()
  const title = (await op.getAttribute('title')) ?? ''
  const describedBy = (await op.getAttribute('aria-describedby')) ?? ''
  const body = await page.locator('body').innerText()
  const shown = title.trim() !== '' || describedBy.trim() !== '' || /(할 수 없|불가|권한|읽기 전용|조회 전용|준비 계정|비활성|이미|취소된|대기 상태)/.test(body)
  expect(shown, 'a disabled action must show its reason (tooltip, description or text)').toBe(true)
}

for (const d of DRIVERS) {
  const lead = d.allow[0]
  test.describe(`${d.id} — ${d.scr.join('·')} ${d.action}`, () => {
    test(`R1·R2·R3 [${d.id}] 삭제 라벨 없음 · 사유 필수(전송 0) · 사유가 요청에 실림 · 취소 후 기록 유지`, async ({ page }) => {
      const writes = recordWrites(page)
      await d.goto(page, lead)
      await d.select(page)
      expect(await deleteLabels(page), 'R1 list state').toEqual([])
      await openForm(d, page)
      expect(await deleteLabels(page), 'R1 opened form').toEqual([])
      if (d.prepare) await d.prepare(page)
      // R2: nothing is sent without a reason (empty and blank)
      const before = writes.length
      for (const blank of ['', '   ']) {
        await reasonBox(d, page).fill(blank)
        await submitBtn(d, page).click()
        await page.waitForTimeout(150)
        expect(writes.length, `R2 no request for reason "${blank}"`).toBe(before)
        const invalid = (await reasonBox(d, page).getAttribute('aria-invalid')) === 'true'
        const message = await page.getByText(/사유를 입력해 주세요|사유는 필수|사유를 입력/).first().isVisible().catch(() => false)
        expect(invalid || message, 'R2 validation message shown').toBe(true)
      }
      // R2: with a reason the request goes out once and carries it
      await reasonBox(d, page).fill(REASON)
      await submitBtn(d, page).click()
      await expect.poll(() => matching(writes, d).length, { message: 'the action request is sent' }).toBe(1)
      const sent = matching(writes, d)[0]
      expect(sent.body, 'request body').not.toBeNull()
      expect(String(sent.body?.[d.reasonKey ?? 'reason'] ?? ''), `R2 body.${d.reasonKey ?? 'reason'}`).toBe(REASON)
      expect(writes.slice(before).filter((w) => !(w.method === d.request.method && d.request.path.test(w.path))), 'R2 no other write').toEqual([])
      // R3
      await expect(page.getByRole('status').filter({ hasText: /했습니다|취소|정정|종료|회수/ }).first()).toBeVisible()
      if (d.after) await d.after(page)
    })

    test(`R4 [${d.id}] 마감 기간 409 → 재오픈 요청 안내, 상태 거부 409 → 사유 안내, 입력과 화면 데이터는 그대로`, async ({ page }) => {
      test.skip(d.closable === false, 'no closed-period path')
      const writes = recordWrites(page)
      await d.goto(page, lead)
      await d.select(page)
      await openForm(d, page)
      if (d.prepare) await d.prepare(page)
      await forceError(page, d, 409, 'CLOSED_PERIOD', '마감된 기간입니다')
      await reasonBox(d, page).fill(REASON)
      await submitBtn(d, page).click()
      const alert = page.getByRole('alert').filter({ hasText: /마감|재오픈/ }).first()
      await expect(alert, 'R4 closed-period guidance').toContainText('재오픈')
      await expect(alert).not.toContainText('저장하지 못했습니다')
      expect(matching(writes, d), 'one request').toHaveLength(1)
      // WO-439: the form stays open and the typed reason survives a closed-period answer (all screens, incl. SCR-COST-01 and SCR-RISK-01)
      await expect(reasonBox(d, page), 'R5 reason box still on the screen after CLOSED_PERIOD').toBeVisible()
      await expect(reasonBox(d, page), 'R5 typed reason kept after CLOSED_PERIOD').toHaveValue(REASON)
      await expect(page.getByRole('status').filter({ hasText: /취소했습니다|정정했습니다|종료했습니다|회수했습니다/ })).toHaveCount(0)
      // INVALID_STATE_TRANSITION: an explanation, no success (the form is still open)
      await page.unroute((url) => d.request.path.test(url.pathname.replace('/api/v1', '')))
      await forceError(page, d, 409, 'INVALID_STATE_TRANSITION', '이미 처리되어 지금은 할 수 없는 상태입니다(WO-502)')
      await submitBtn(d, page).click()
      await expect(page.getByRole('alert').filter({ hasText: /할 수 없|상태|처리/ }).first(), 'R4 state-rejection explanation').toBeVisible()
      await expect(page.getByRole('status').filter({ hasText: /취소했습니다|정정했습니다|종료했습니다|회수했습니다/ })).toHaveCount(0)
    })

    for (const role of ALL_ROLES) {
      const kind = d.allow.includes(role) ? 'allow' : d.viewOnly.includes(role) ? 'viewOnly' : d.blocked.includes(role) ? 'blocked' : d.mayAct?.includes(role) ? 'mayAct' : null
      if (kind === null) continue
      test(`R5·R6 [${d.id}] ${role} (${kind})`, async ({ page }) => {
        test.slow() // login + screen per role, QA-D-063 pattern
        expect(await roleProblems(page, d, role)).toEqual([])
      })
    }

    if (d.prep) {
      test(`R7 [${d.id}] 준비 계정(FARM_STARTUP_PREP)은 동작이 사유와 함께 비활성, 전송 없음`, async ({ page }) => {
        const writes = recordWrites(page)
        makePrepAccount(page)
        await d.goto(page, lead)
        await d.select(page)
        const op = await d.probe(page)
        await expect(op, 'R7 the action stays visible').toBeVisible()
        await disabledWithReason(page, op)
        expect(writes, 'R7 no write').toEqual([])
      })
    }
  })
}

export type { Driver, RoleCode }
