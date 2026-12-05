// @trace FR-AUTH-05 FR-AUTH-25
// WO-502 step 7: accessibility of the correction / cancel surfaces only (the global axe sweep belongs to WO-505): the opened reason form or dialog has no serious / critical
// axe violation, the reason input is reachable by its label and marked required, and a modal dialog moves focus into itself and closes with Esc. MOCK MODE (feature fakes).
import AxeBuilder from '@axe-core/playwright'
import { test, expect } from '@playwright/test'
import { DRIVERS } from './support/drivers'
import { openForm, reasonBox } from './support/engine'

for (const d of DRIVERS) {
  test(`A11Y [${d.id}] ${d.scr.join('·')} ${d.action}: axe serious/critical 0 · 사유 입력은 라벨로 찾을 수 있고 필수 표시 · 모달은 포커스 이동과 Esc 닫기`, async ({ page }) => {
    await d.goto(page, d.allow[0])
    await d.select(page)
    await openForm(d, page)
    if (d.prepare) await d.prepare(page)
    const box = reasonBox(d, page)
    await expect(box, 'reason input is found by its visible label').toBeVisible()
    const required = (await box.getAttribute('aria-required')) === 'true' || (await box.getAttribute('required')) !== null
    expect(required, 'reason input is marked required').toBe(true)
    await box.evaluate((el) => {
      const f = el.closest('form, [role="dialog"], section') ?? el.parentElement
      f?.setAttribute('data-wo502-audit', '1')
    })
    const result = await new AxeBuilder({ page }).include('[data-wo502-audit="1"]').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
    const bad = result.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical').map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(', ')}`)
    expect(bad, 'axe serious/critical in the reason surface').toEqual([])
    const modal = page.getByRole('dialog')
    if ((await modal.count()) > 0) {
      await expect
        .poll(() => page.evaluate(() => !!document.activeElement?.closest('dialog, [role="dialog"]')), { timeout: 3000, message: 'focus moves into the dialog' })
        .toBe(true)
      await page.keyboard.press('Escape')
      await expect(modal, 'Esc closes the dialog').toHaveCount(0)
    }
  })
}
