// @trace FR-CYCLE-01 FR-CYCLE-02 FR-CYCLE-03 FR-CYCLE-04 FR-CYCLE-05 FR-CYCLE-06 FR-CYCLE-07 FR-CYCLE-08
// SCR-CYCLE-01/02 and the crop-cycle list of SCR-FIELD-01 against the REAL backend (WO-201 crop-cycle API, WO-107 field,
// WO-101/102 master, WO-003/004 auth) in a throwaway dev schema. Supporting evidence for the mock-mode cases (no TC-ID is
// claimed here; the cases of docs/traceability/test_cases.csv are the mock-mode E2E of cycle_screen.spec.ts).
// Not matched by the default `*.spec.ts` pattern: run with a config whose testMatch is `**/*.real.ts` (RESULT-WO-221 gives the
// command). Users and ids come from the E2E_USERS_JSON env var (throwaway users of the dev schema, never committed):
// {"users": {"OWNER": {"user_id","password"}, "MANAGER": {...}, "WORKER": {...}, "CONSULT": {...}},
//  "ids": {"field_a01", "field_a01_name", "plot_a", "seed_cycle", "other_cycle", "crop_rice", "variety"}}
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const payload = (): { users: Record<string, Creds>; ids: Record<string, string> } => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{},"ids":{}}')

async function loginAs(page: Page, who: string, redirect: string) {
  const c = payload().users[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
const idBox = (page: Page) => page.getByRole('region', { name: '작형 식별자' })
const panel = (page: Page) => page.getByRole('region', { name: '작형 상세' })

test.describe.serial('real API: FARM_OWNER registers, transitions and reads cycles', () => {
  test('등록(5개 항목) → 서버 합성 식별자 → 같은 조합은 0002 → 하이픈 없는 식별자', async ({ page }) => {
    const { ids } = payload()
    await loginAs(page, 'OWNER', '/crop-cycles/new')
    await expect(page.getByRole('heading', { level: 1, name: '작형 등록' })).toBeVisible()
    // The pick lists come from the real master/field APIs (the provisional marks of the seed are shown, PD-15).
    await page.getByLabel('필지', { exact: true }).selectOption(ids.field_a01)
    await page.getByLabel('작물').selectOption(ids.crop_rice)
    await expect(page.getByLabel('품종').locator('option', { hasText: '신동진' })).toHaveCount(1)
    await page.getByLabel('품종').selectOption(ids.variety)
    await expect(page.getByLabel('재배방식').locator('option', { hasText: '일반이앙(잠정)' })).toHaveCount(1)
    await page.getByLabel('재배방식').selectOption('TRANSPLANT_GENERAL')
    await page.getByLabel('재배연도').fill('2027')
    await page.getByRole('button', { name: '작형 만들기', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    await expect(idBox(page)).toContainText('2027-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001')
    await expect(page.getByRole('region', { name: '작형 맥락' })).toContainText('계획')
    expect(await seriousA11yViolations(page)).toEqual([])

    // The same combination again: the server numbers it 0002 (FR-CYCLE-02).
    await loginAs(page, 'OWNER', '/crop-cycles/new')
    await page.getByLabel('필지', { exact: true }).selectOption(ids.field_a01)
    await page.getByLabel('작물').selectOption(ids.crop_rice)
    await page.getByLabel('품종').selectOption(ids.variety)
    await page.getByLabel('재배방식').selectOption('TRANSPLANT_GENERAL')
    await page.getByLabel('재배연도').fill('2027')
    await page.getByRole('button', { name: '작형 만들기', exact: true }).click()
    await expect(idBox(page)).toContainText('2027-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0002')
    // Core attributes are read-only, the targets are editable while PLANNED (PATCH with a reason).
    await expect(page.getByLabel('재배연도')).toHaveAttribute('readonly', '')
    await page.getByRole('button', { name: '더보기' }).click()
    await page.getByRole('button', { name: '정보 수정' }).click()
    await page.getByLabel('목표수확량(kg)').fill('6500')
    await page.getByLabel('목표수익(원)').fill('13000000')
    await page.getByLabel('수정 사유').fill('실연동 확인')
    await page.getByRole('button', { name: '저장', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '수정했습니다' })).toBeVisible()
    await expect(page.getByLabel('목표수확량(kg)')).toHaveValue('6500')
    // 작업 시작: reason required (server 400), then 진행; the targets lock; the history shows the transition.
    await page.getByRole('button', { name: '작업 시작', exact: true }).click()
    await page.getByLabel('사유').fill('모내기 시작')
    await page.getByRole('button', { name: '작업 시작 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '진행' })).toBeVisible()
    await page.getByRole('button', { name: '더보기' }).click()
    await expect(page.getByRole('button', { name: '정보 수정' })).toBeDisabled()
    await page.getByRole('button', { name: '상태 전이 이력' }).click()
    await expect(page.getByRole('region', { name: '상태 전이 이력' }).getByRole('row', { name: /계획.*진행.*모내기 시작/ })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('기간·면적 중복은 서버 409/422로 필드 아래에 표시되고 입력은 유지된다 (FR-CYCLE-05)', async ({ page }) => {
    const { ids } = payload()
    await loginAs(page, 'OWNER', '/crop-cycles/new')
    const fill = async (year: string, start: string, end: string, area: string) => {
      await page.getByLabel('재배연도').fill(year)
      await page.getByLabel('계획 시작일').fill(start)
      await page.getByLabel('종료 예정일').fill(end)
      await page.getByLabel('재배면적(㎡)').fill(area)
    }
    await page.getByLabel('필지', { exact: true }).selectOption(ids.field_a01)
    await page.getByLabel('작물').selectOption(ids.crop_rice)
    await page.getByLabel('품종').selectOption(ids.variety)
    await page.getByLabel('재배방식').selectOption('TRANSPLANT_ECO')
    await fill('2028', '2028-04-01', '2028-10-31', '12000')
    await page.getByRole('button', { name: '작형 만들기', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    // Overlap + area sum above the field: 409.
    await loginAs(page, 'OWNER', '/crop-cycles/new')
    await page.getByLabel('필지', { exact: true }).selectOption(ids.field_a01)
    await page.getByLabel('작물').selectOption(ids.crop_rice)
    await page.getByLabel('품종').selectOption(ids.variety)
    await page.getByLabel('재배방식').selectOption('TRANSPLANT_GENERAL')
    await fill('2028', '2028-09-01', '2029-03-31', '1000')
    await page.getByRole('button', { name: '작형 만들기', exact: true }).click()
    await expect(page.getByRole('alert')).toContainText('겹치')
    await expect(page.getByLabel('계획 시작일')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByLabel('재배면적(㎡)')).toHaveValue('1000')
    // An area above the whole field: 422 under the area field.
    await page.getByLabel('재배면적(㎡)').fill('99999')
    await page.getByLabel('계획 시작일').fill('2030-04-01')
    await page.getByLabel('종료 예정일').fill('2030-10-01')
    await page.getByRole('button', { name: '작형 만들기', exact: true }).click()
    await expect(page.getByLabel('재배면적(㎡)')).toHaveAttribute('aria-invalid', 'true')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('목록(실응답)은 상태 필터·상세 패널·다음 단계가 동작하고, 필지 화면의 작형 목록 어댑터가 실제 GET /crop-cycles를 읽는다', async ({ page }) => {
    const { ids } = payload()
    await loginAs(page, 'OWNER', '/crop-cycles')
    await expect(page.getByRole('heading', { level: 1, name: '작형 관리' })).toBeVisible()
    await page.getByLabel('상태', { exact: true }).selectOption('IN_PROGRESS')
    await page.getByRole('button', { name: '조회' }).click()
    const rows = page.getByRole('region', { name: '작형 목록' }).getByRole('row')
    await expect(rows.nth(1)).toBeVisible()
    await rows.nth(1).getByRole('button').click()
    await expect(panel(page).getByRole('button', { name: '수확 완료' })).toBeEnabled()
    await panel(page).getByRole('button', { name: '수확 완료' }).click()
    await panel(page).getByLabel('사유').fill('수확 끝')
    await panel(page).getByRole('button', { name: '수확 완료 확정' }).click()
    await expect(page.getByRole('status').filter({ hasText: '수확완료' })).toBeVisible()
    // 수확완료 -> 작형 중단 is refused by the table (disabled with the reason); the API would answer 409.
    await expect(panel(page).getByRole('button', { name: '작형 중단' })).toBeDisabled()
    expect(await seriousA11yViolations(page)).toEqual([])

    // SCR-FIELD-01 on the real list answer: the field has running cycles, so 사용 종료 is disabled.
    await loginAs(page, 'OWNER', '/fields')
    await page.getByRole('row', { name: new RegExp(ids.field_a01_name) }).getByRole('button', { name: ids.field_a01_name, exact: true }).click()
    await expect(page.getByRole('region', { name: '필지 상세' }).getByRole('button', { name: '사용 종료' })).toBeDisabled()
  })
})

test.describe('real API: other roles', () => {
  test('FIELD_WORKER: 배정된 작형만, 목표수익 없음, 등록 화면 차단, 배정 안 된 작형 URL은 거부 안내', async ({ page }) => {
    const { ids } = payload()
    const seen: string[] = []
    page.on('response', async (r) => {
      if (r.url().includes('/api/v1/crop-cycles')) seen.push(await r.text())
    })
    await loginAs(page, 'WORKER', '/crop-cycles')
    await expect(page.getByRole('heading', { level: 1, name: '작형 관리' })).toBeVisible()
    await expect(page.getByRole('region', { name: '작형 목록' }).getByRole('row')).toHaveCount(1 + 1)
    await expect(page.getByRole('link', { name: '작형 만들기' })).toHaveCount(0)
    await page.getByRole('region', { name: '작형 목록' }).getByRole('row').nth(1).getByRole('button').click()
    await expect(panel(page)).toContainText(ids.seed_cycle)
    await expect(panel(page)).not.toContainText('목표수익')
    await expect(panel(page).getByRole('button', { name: /수확 완료|작형 중단/ })).toHaveCount(0)
    expect(seen.length).toBeGreaterThan(0)
    expect(seen.join('')).not.toContain('target_revenue_amount')
    expect(await seriousA11yViolations(page)).toEqual([])

    await loginAs(page, 'WORKER', `/crop-cycles/${ids.other_cycle}`)
    await expect(page.getByRole('alert')).toContainText('권한')
    await loginAs(page, 'WORKER', '/crop-cycles/new')
    await expect(page).toHaveURL(/\/forbidden/)
  })

  test('CONSULTANT: 조회만(등록·전이 버튼 비활성+사유)', async ({ page }) => {
    await loginAs(page, 'CONSULT', '/crop-cycles')
    await expect(page.getByRole('button', { name: '작형 만들기' })).toBeDisabled()
    await page.getByRole('region', { name: '작형 목록' }).getByRole('row').nth(1).getByRole('button').click()
    await expect(panel(page).getByRole('button', { name: '작형 중단' })).toBeDisabled()
    await expect(page.getByText('조회 전용 역할은 작형을 등록·수정할 수 없습니다.').first()).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})
