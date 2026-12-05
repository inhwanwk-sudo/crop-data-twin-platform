// @trace FR-PEST-04 FR-PEST-01
// FR-PEST-04 (PEST_TYPE classification: 병/충 + detail codes, candidate codes formalised) is managed with the Core code endpoints in SCR-MASTER-01
// (CODE_MASTER_MANAGE, API Extended spec section 9). The pest screens only USE the classification: SCR-PEST-M-01 and the SCR-PEST-01 filter pick a detail code.
// The qa-held SCREEN case TC-FR-PEST-04-06 (targets SCR-PEST-01/02/M-01) is therefore proven as 'the screens offer exactly the selectable PEST_TYPE details,
// grouped by 병/충, names as they are (ETC_* too), formalised codes appear, retired codes do not'; ROLE 04-07 as 'no role gets a code-management control on
// the pest screens'. MOCK MODE (support/fakePest.ts).
import { test, expect } from '@playwright/test'
import { openSidebar, sidebar } from '../menu/support/helpers'
import { T_BLAST, type RoleCode } from './support/fakePest'
import { LIST, NEW, enter, formReady, listReady } from './support/helpers'

const NAMES = ['도열병', '잎집무늬마름병', '기타 병', '벼멸구', '기타 해충']

test.describe('FR-PEST-04 병해충 분류 코드 사용', () => {
  test('TC-FR-PEST-04-06-E2E: 모바일 입력 선택 목록은 병/충 그룹의 사용 가능한 상세 코드만(ETC_* 이름 그대로, 폐기 코드 제외)', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    const sel = page.getByLabel('병해충', { exact: true })
    expect(await sel.locator('optgroup').evaluateAll((g) => g.map((x) => (x as HTMLOptGroupElement).label))).toEqual(['병', '충'])
    expect((await sel.locator('option[value]:not([value=""])').allTextContents()).map((t) => t.trim())).toEqual(NAMES)
    await expect(sel.locator('option', { hasText: '폐기된 병명' })).toHaveCount(0)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/code-details') && u.includes('selectable=true'))).toBe(true)
  })

  test('TC-FR-PEST-04-06-E2E (PC): SCR-PEST-01 필터도 같은 목록이고, 정식화된 새 코드가 선택 목록에 나타난다. Sidebar → 목록', async ({ page }) => {
    const fake = await enter(page, '/forbidden', 'FARM_MANAGER')
    fake.types.push({ detail_id: '60000000-0000-4000-8000-0000000000aa', parent_detail_id: '60000000-0000-4000-8000-000000000001', detail_code: 'RICE-DISEASE-001', detail_name: '정식화된 후보 병명', review_status: 'APPROVED', is_active: true })
    await openSidebar(page)
    await sidebar(page).getByRole('button', { name: '영농관리' }).click()
    await sidebar(page).getByRole('link', { name: '병해충 관리' }).click()
    await listReady(page)
    const sel = page.getByLabel('병해충', { exact: true })
    expect((await sel.locator('option[value]:not([value=""])').allTextContents()).map((t) => t.trim())).toEqual([...NAMES.slice(0, 3), '정식화된 후보 병명', ...NAMES.slice(3)])
    await expect(sel.locator('option', { hasText: '폐기된 병명' })).toHaveCount(0)
    await sel.selectOption({ value: T_BLAST })
  })

  const ROLES: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'CONSULTANT']
  for (const role of ROLES) {
    test(`TC-FR-PEST-04-07-E2E: ${role} — 병해충 화면에 코드 추가·수정·정식화·사용중지 컨트롤이 없다(코드 관리는 기준정보 화면)`, async ({ page }) => {
      await enter(page, LIST, role)
      await listReady(page)
      for (const name of [/코드 (추가|등록|수정|관리)/, /정식화/, /사용 ?중지/]) await expect(page.getByRole('button', { name })).toHaveCount(0)
      await expect(page.getByRole('link', { name: /코드 (추가|등록|수정|관리)/ })).toHaveCount(0)
    })
  }
  test('TC-FR-PEST-04-07-E2E: FIELD_WORKER — 입력 화면에도 코드 관리 컨트롤이 없다', async ({ page }) => {
    await enter(page, NEW, 'FIELD_WORKER')
    await formReady(page)
    for (const name of [/코드 (추가|등록|수정|관리)/, /정식화/, /사용 ?중지/]) await expect(page.getByRole('button', { name })).toHaveCount(0)
  })
})
