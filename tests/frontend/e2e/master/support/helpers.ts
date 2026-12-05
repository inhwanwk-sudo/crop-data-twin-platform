import { expect, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import type { RoleCode } from '../../menu/support/fakeBackend'

export const CODES_URL = '/master/codes'
export const CROPS_URL = '/master/crops'
export const WORK_CODES_URL = '/master/work-codes'
export const SOURCES_URL = '/master/data-sources'

export const ALL_ROLES: RoleCode[] = ['FARM_OWNER', 'SYS_ADMIN', 'FARM_MANAGER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'FIELD_WORKER']
export const MANAGE_ROLES: RoleCode[] = ['FARM_OWNER', 'SYS_ADMIN']

/** Mock-mode login that lands on the screen (the guard decides: a role without the permission ends on /forbidden). */
export async function openScreen(page: Page, url: string) {
  await login(page, url)
}

export async function expectOnScreen(page: Page, url: string, heading: string) {
  await expect(page).toHaveURL(new RegExp(`${url}$`))
  await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
}

/** Table body rows that belong to a data row (the header row has no link/button cell). */
export const dataRows = (page: Page) => page.locator('table.master-table tbody tr')

export async function selectCategory(page: Page, group: string) {
  await page.getByRole('tab', { name: '상세코드 관리' }).click()
  await page.getByLabel('대분류', { exact: true }).selectOption({ label: groupLabel(group) })
}

const LABELS: Record<string, string> = {
  CROP_CATEGORY: '작물 대분류 (CROP_CATEGORY)',
  COST_CATEGORY: '비용항목 대분류·상세 (COST_CATEGORY)',
  WORK_AREA: '작업영역 (WORK_AREA)',
  GROWTH_STAGE: '벼 생육단계 (GROWTH_STAGE)',
  CULTIVATION_TYPE: '재배방식 (CULTIVATION_TYPE)',
  EQUIPMENT_TYPE: '장비 유형 (EQUIPMENT_TYPE)',
}
export const groupLabel = (g: string) => LABELS[g] ?? g
