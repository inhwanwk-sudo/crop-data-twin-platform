// @trace FR-CYCLE-01 FR-CYCLE-04
// WO-221b: SCR-FIELD-01 detail panel '작형 만들기' (screen spec: only while this year has no live cycle on the field, needs
// CROP_CYCLE_CREATE) -> /crop-cycles/new?field_id=<id> (SCR-CYCLE-02 with the field preselected). MOCK MODE (fakeField.ts).
// No TC-ID claimed: supporting evidence for TC-FR-CYCLE-04-04.
import { test, expect } from '@playwright/test'
import { login } from '../menu/support/helpers'
import { F_A01, F_A02, installFakeField, type FCycle, type RoleCode } from './support/fakeField'

const year = new Date().getFullYear()
const open = async (page: import('@playwright/test').Page, name: string) => {
  await page.getByRole('row', { name: new RegExp(name) }).getByRole('button', { name, exact: true }).click()
  await expect(page.getByRole('region', { name: '필지 상세' }).getByRole('heading', { level: 2, name })).toBeVisible()
}
const link = (page: import('@playwright/test').Page) => page.getByRole('region', { name: '필지 상세' }).getByRole('link', { name: '작형 만들기' })

test('작형 만들기는 올해 작형이 없는 필지에서만 보이고 필지를 미리 선택해 SCR-CYCLE-02로 간다', async ({ page }) => {
  const fake = await installFakeField(page, { role: 'FARM_MANAGER' })
  fake.cycles.push({ crop_cycle_id: `${year}-A01-RICE-X-Y-0001`, field_id: F_A01, field_plot_id: null, status: 'PLANNED', season_year: year } as FCycle)
  await login(page, '/fields')
  await open(page, '앞논')
  await expect(link(page)).toHaveCount(0) // a live cycle of this year exists
  await open(page, '뒷밭')
  await expect(link(page)).toBeVisible()
  await link(page).click()
  await expect(page).toHaveURL(new RegExp(`/crop-cycles/new\\?field_id=${F_A02}`))
})

test('취소·실패한 올해 작형만 있으면 다시 보이고, 권한 없는 역할에는 보이지 않는다', async ({ page, browser }) => {
  test.slow() // QA-D-033 / QA-D-063 (WO-229): per-role loop inside one case; triple the budget (no assertion changed)
  const fake = await installFakeField(page, { role: 'FARM_OWNER' })
  fake.cycles.push({ crop_cycle_id: `${year}-A02-RICE-X-Y-0001`, field_id: F_A02, field_plot_id: null, status: 'FAILED', season_year: year } as FCycle)
  await login(page, '/fields')
  await open(page, '뒷밭')
  await expect(link(page)).toBeVisible()

  for (const role of ['CONSULTANT', 'FIELD_WORKER'] as RoleCode[]) {
    const ctx = await browser.newContext({ viewport: page.viewportSize() ?? undefined })
    const p = await ctx.newPage()
    await installFakeField(p, { role, assignedFieldIds: [F_A02] })
    await login(p, '/fields')
    await open(p, '뒷밭')
    await expect(link(p)).toHaveCount(0)
    await ctx.close()
  }
})
