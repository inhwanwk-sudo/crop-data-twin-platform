// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-03 FR-MASTER-04 FR-MASTER-05 FR-MASTER-06 FR-MASTER-10
// SCR-MASTER-01..04 against the REAL backend (WO-101/102, WO-003 auth, WO-004 authz) in a throwaway dev schema. Supporting
// evidence, no TC-ID claimed. Not matched by the default `*.spec.ts` pattern: run with a config whose testMatch is `**/*.real.ts`
// (RESULT-WO-113 gives the command). Users come from E2E_USERS_JSON (throwaway users of the dev schema, process environment only):
// {"users": {"FARM_OWNER": {"user_id","password"}, "SYS_ADMIN": {...}, "FARM_MANAGER": {...}, "FIELD_WORKER": {...}}}
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const users = (): Record<string, Creds> => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}').users

async function loginAs(page: Page, role: string, redirect: string) {
  const c = users()[role]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${role}`)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
const rows = (page: Page) => page.locator('table.master-table tbody tr')
const status = (page: Page) => page.locator('.master-status')
const stamp = () => String(Date.now()).slice(-6)

for (const role of ['FARM_OWNER', 'SYS_ADMIN']) {
  test(`real API: ${role} 코드 등록 → 수정 → 사용 중지 → 이력 (SCR-MASTER-01), 잠정 표시와 하이픈 안내`, async ({ page }) => {
    await loginAs(page, role, '/master/codes')
    await expect(page.getByRole('heading', { level: 1, name: '기준정보 코드 관리' })).toBeVisible()
    await expect(rows(page).first()).toBeVisible()
    expect(await rows(page).count()).toBeGreaterThanOrEqual(12) // 12 seeded (earlier tests of this run may add more)

    // seeded cultivation types are provisional (DRAFT) and say so
    await page.getByRole('tab', { name: '상세코드 관리' }).click()
    await page.getByLabel('대분류', { exact: true }).selectOption({ label: '재배방식 (CULTIVATION_TYPE)' })
    await expect(rows(page)).toHaveCount(4)
    await expect(page.getByRole('row', { name: /TRANSPLANT_GENERAL/ })).toContainText('잠정')

    // hyphen is refused with the guidance (client) ...
    await page.getByRole('button', { name: '상세코드 추가' }).click()
    await page.getByLabel('상세코드', { exact: true }).fill('DIRECT-X')
    await page.getByLabel('상세코드명').fill('하이픈')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.locator('#f-detail-code-error')).toContainText('하이픈')
    // ... and a valid new code is created as DRAFT
    const code = `REAL_${role.slice(0, 2)}_${stamp()}`
    await page.getByLabel('상세코드', { exact: true }).fill(code)
    await page.getByLabel('상세코드명').fill('실연동 재배방식')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(page.getByRole('row', { name: new RegExp(code) })).toContainText('잠정')

    // duplicate -> server field error under the field
    await page.getByRole('button', { name: '상세코드 추가' }).click()
    await page.getByLabel('상세코드', { exact: true }).fill(code)
    await page.getByLabel('상세코드명').fill('중복')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByLabel('상세코드', { exact: true })).toHaveAttribute('aria-invalid', 'true')
    await page.getByRole('button', { name: '취소', exact: true }).click()

    // edit display name; the code is locked; history shows old -> new
    await page.getByRole('row', { name: new RegExp(code) }).getByRole('button').click()
    await page.getByRole('button', { name: '수정', exact: true }).click()
    await expect(page.getByLabel('상세코드', { exact: true })).toHaveAttribute('readonly', '')
    await page.getByLabel('상세코드명').fill('실연동 재배방식(수정)')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('수정했습니다')
    await expect(page.getByRole('region', { name: '변경 이력' })).toContainText('상세코드명: 실연동 재배방식 → 실연동 재배방식(수정)')

    // stop with a reason: leaves the usable list, stays in history
    await page.getByRole('button', { name: '사용 중지', exact: true }).click()
    const dialog = page.getByRole('dialog', { name: /사용 중지/ })
    await dialog.getByRole('button', { name: '사용 중지' }).click()
    await expect(dialog.getByLabel('사유')).toHaveAttribute('aria-invalid', 'true')
    await dialog.getByLabel('사유').fill('실연동 검증 종료')
    await dialog.getByRole('button', { name: '사용 중지' }).click()
    await expect(status(page)).toContainText('사용 중지했습니다')
    await expect(page.getByRole('row', { name: new RegExp(code) })).toHaveCount(0)
    await page.getByLabel('사용 중지 항목 포함').check()
    await page.getByRole('row', { name: new RegExp(code) }).getByRole('button').click()
    await expect(page.getByRole('region', { name: '변경 이력' })).toContainText('실연동 검증 종료')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test(`real API: ${role} 대분류·작업코드·품종·데이터 소스 등록 (SCR-MASTER-01/02/03/04)`, async ({ page }) => {
    const s = `${role.slice(0, 2)}${stamp()}`
    await loginAs(page, role, '/master/codes')
    // 대분류 (code = category_group = category_code)
    await expect(rows(page).first()).toBeVisible()
    const before = await rows(page).count()
    await page.getByRole('button', { name: '대분류 추가' }).click()
    await page.getByLabel('대분류 코드').fill(`RT_${s}`)
    await page.getByLabel('대분류 명칭').fill('실연동 대분류')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(rows(page)).toHaveCount(before + 1)

    // work code
    await page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '작업코드' }).click()
    await expect(rows(page).first()).toBeVisible()
    await page.getByRole('button', { name: '작업코드 추가' }).click()
    await page.getByLabel('작업코드', { exact: true }).fill(`WC_${s}`)
    await page.getByLabel('작업명').fill('실연동 작업')
    await page.getByLabel('작업영역').selectOption({ index: 1 })
    await page.getByLabel('생육단계').selectOption({ index: 1 })
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(page.getByRole('row', { name: new RegExp(`WC_${s}`) })).toBeVisible()

    // variety of RICE with grade and status
    await page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '작물·품종' }).click()
    await expect(page.getByRole('heading', { level: 1, name: '작물·품종 관리' })).toBeVisible()
    await expect(page.getByRole('row', { name: /RICE/ })).toBeVisible()
    await page.getByRole('row', { name: /RICE/ }).getByRole('button').click()
    await page.getByRole('button', { name: '품종 추가' }).click()
    await page.getByLabel('품종코드').fill(`VAR${s}`)
    await page.getByLabel('품종명').fill('실연동 품종')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('등록했습니다')
    const v = page.getByRole('region', { name: '품종 목록' }).getByRole('row', { name: new RegExp(`VAR${s}`) })
    await expect(v).toContainText('C등급(낮음)')
    await expect(v).toContainText('잠정')

    // data source
    await page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '외부데이터 소스' }).click()
    await page.getByRole('button', { name: '소스 추가' }).click()
    await page.getByLabel('제공기관', { exact: true }).fill('실연동기관')
    await page.getByLabel('데이터명', { exact: true }).fill(`실연동데이터${s}`)
    await page.getByLabel('출처 URL').fill('https://example.invalid/real')
    await page.getByLabel('라이선스 유형').fill('시험용')
    await page.getByLabel('이용범위', { exact: true }).fill('시험 참고용')
    await page.getByLabel('확인일', { exact: true }).fill('2026-11-01')
    await page.getByLabel('제한사항', { exact: true }).fill('출처 표시')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(page.getByRole('row', { name: new RegExp(`실연동데이터${s}`) })).toContainText('검토 대기')
    expect(await seriousA11yViolations(page)).toEqual([])
  })
}

test('real API: FARM_MANAGER sees the master screens read-only', async ({ page }) => {
  await loginAs(page, 'FARM_MANAGER', '/master/codes')
  await expect(rows(page)).not.toHaveCount(0)
  await expect(page.getByText('조회 전용').first()).toBeVisible()
  await expect(page.getByRole('button', { name: /추가/ })).toHaveCount(0)
  await page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '외부데이터 소스' }).click()
  await expect(rows(page).first()).toBeVisible()
  await expect(page.getByRole('button', { name: /소스 추가/ })).toHaveCount(0)
})

test('real API: FIELD_WORKER reads codes (CODE_MASTER_VIEW, ADR-0167) but not data sources (direct URL -> forbidden)', async ({ page }) => {
  await loginAs(page, 'FIELD_WORKER', '/master/codes')
  await expect(page.getByRole('heading', { level: 1, name: '기준정보 코드 관리' })).toBeVisible()
  await expect(rows(page).first()).toBeVisible()
  await expect(page.getByRole('navigation', { name: '기준정보 화면' }).getByRole('link', { name: '외부데이터 소스' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: /추가/ })).toHaveCount(0)
  expect(await seriousA11yViolations(page)).toEqual([])
  await page.goto('/master/data-sources') // full reload: tokens are in memory only -> login again
  await page.getByLabel('사용자 ID').fill(users().FIELD_WORKER.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(users().FIELD_WORKER.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).toHaveURL(/\/forbidden/)
})
