// @trace FR-LABOR-02 FR-LABOR-03 FR-LABOR-04 FR-LABOR-06 FR-LABOR-07
// WO-232 (qa): SCR-LABOR-01 against the REAL backend (WO-206/230) in a throwaway dev schema - the carried-over WO-226 scenario: add a standard daily rate
// (the previous open version ends automatically), end a rate with a reason, and the hours-per-day setting for FARM_OWNER and FARM_MANAGER
// (ADR-0177 item 5 / QA-D-059). Supporting evidence, no TC-ID claimed (cases are proven in mock mode, labor_screen.spec.ts).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const listRegion = (page: Page) => region(page, '표준단가 목록')
const detail = (page: Page) => region(page, '표준단가 상세')
const addForm = (page: Page) => region(page, '단가 추가')
const hours = (page: Page) => region(page, '하루 환산 시간')
const row = (page: Page, name: string) => listRegion(page).getByRole('row').filter({ has: page.getByRole('button', { name, exact: true }) })

test.describe.configure({ mode: 'serial' })

test('real: 표준일당 추가(직전 단가 자동 종료) -> 적용 종료(사유) -> 하루 환산 시간 저장 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/labor')
  await expect(page.getByRole('heading', { level: 1, name: '인력 표준단가 관리' })).toBeVisible()
  await expect(row(page, '자가 2026-01-01')).toContainText('100,000원')

  await page.getByRole('button', { name: '단가 추가' }).first().click()
  await addForm(page).getByRole('radio', { name: '자가' }).check()
  await addForm(page).getByLabel('표준일당(원)').fill('110000')
  await addForm(page).getByLabel('적용시작일').fill('2027-07-01')
  await expect(addForm(page)).toContainText('2027-06-30') // announced before saving
  await addForm(page).getByRole('button', { name: '등록' }).click()
  await expect(page.getByRole('status').filter({ hasText: '표준일당을 등록했습니다' })).toBeVisible()
  await expect(row(page, '자가 2027-07-01')).toContainText('110,000원')
  await expect(row(page, '자가 2026-01-01')).toContainText('2027-06-30') // the previous version ended the day before, its value kept
  await expect(row(page, '자가 2026-01-01')).toContainText('100,000원')
  const rates = await apiAs(request, 'OWNER', 'GET', `/labor/standard-rates?farm_business_id=${ids.farm}`)
  const items: any[] = Array.isArray(rates.body) ? rates.body : rates.body.items // eslint-disable-line @typescript-eslint/no-explicit-any
  expect(items.filter((r) => r.labor_type === 'SELF')).toHaveLength(2)
  expect(items.find((r) => r.effective_start_date === '2026-01-01' && r.labor_type === 'SELF')?.effective_end_date).toBe('2027-06-30')

  // the same start date of the same type is refused and nothing is written
  const posts = seen.filter((s) => s.startsWith('POST /labor/standard-rates')).length
  await page.getByRole('button', { name: '단가 추가' }).first().click()
  await addForm(page).getByRole('radio', { name: '가족' }).check()
  await addForm(page).getByLabel('표준일당(원)').fill('85000')
  await addForm(page).getByLabel('적용시작일').fill('2026-01-01')
  await addForm(page).getByRole('button', { name: '등록' }).click()
  await expect(addForm(page).getByText(/이미|중복/)).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /labor/standard-rates')).length).toBeLessThanOrEqual(posts + 1)
  const again = await apiAs(request, 'OWNER', 'GET', `/labor/standard-rates?farm_business_id=${ids.farm}`)
  const again2: any[] = Array.isArray(again.body) ? again.body : again.body.items // eslint-disable-line @typescript-eslint/no-explicit-any
  expect(again2.filter((r) => r.labor_type === 'FAMILY')).toHaveLength(1)
  await addForm(page).getByRole('button', { name: '돌아가기' }).click()

  // end a rate: reason mandatory, then it carries today's end date and stays listed
  await listRegion(page).getByRole('button', { name: '가족 2026-01-01', exact: true }).click()
  await detail(page).getByRole('button', { name: '적용 종료' }).click()
  await detail(page).getByRole('button', { name: '적용 종료 확정' }).click()
  await expect(detail(page).getByText('사유를 입력해 주세요.')).toBeVisible()
  await detail(page).getByLabel('종료 사유').fill('단가 개정 예정')
  await detail(page).getByRole('button', { name: '적용 종료 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '적용을 종료했습니다' })).toBeVisible()
  await expect(row(page, '가족 2026-01-01')).toContainText(ids.today)

  // hours per day: the owner reads the default and saves 6 with a reason
  await expect(hours(page).getByLabel('하루 환산 시간(시간)')).toBeVisible()
  await hours(page).getByLabel('하루 환산 시간(시간)').fill('6')
  await hours(page).getByLabel('변경 사유', { exact: true }).fill('실연동 작업시간 기준')
  await hours(page).getByRole('button', { name: '하루 환산 시간 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '하루 환산 시간을 저장했습니다' })).toBeVisible()
  const st = await apiAs(request, 'OWNER', 'GET', `/farm-businesses/${ids.farm}/labor-settings`)
  expect(st.status).toBe(200)
  expect(st.body.labor_hours_per_day).toBe(6)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: FARM_MANAGER - 하루 환산 시간을 API 로 읽고 저장할 수 있다(ADR-0177 #5), 다른 역할·다른 필드는 거절', async ({ request }) => {
  const { ids } = payload()
  const read = await apiAs(request, 'MANAGER', 'GET', `/farm-businesses/${ids.farm}/labor-settings`)
  expect(read.status).toBe(200)
  expect(Object.keys(read.body).sort()).toEqual(['farm_business_id', 'labor_hours_per_day', 'updated_at'])
  const save = await apiAs(request, 'MANAGER', 'PATCH', `/farm-businesses/${ids.farm}`, { labor_hours_per_day: 7, reason: '관리자 저장', expected_updated_at: read.body.updated_at })
  expect(save.status).toBe(200)
  expect(save.body.labor_hours_per_day).toBe(7)
  expect((await apiAs(request, 'MANAGER', 'PATCH', `/farm-businesses/${ids.farm}`, { business_name: '바꾸기 시도', reason: 'x' })).status).toBe(403)
  expect((await apiAs(request, 'WORKER', 'GET', `/farm-businesses/${ids.farm}/labor-settings`)).status).toBe(403)
  expect((await apiAs(request, 'ACCOUNT', 'GET', `/farm-businesses/${ids.farm}/labor-settings`)).status).toBe(403)
})

test('real: FARM_MANAGER - 화면에서도 하루 환산 시간을 읽고 저장할 수 있어야 한다(ADR-0177 #5, QA-D-059)', async ({ page, request }) => {
  // QA-D-064 (closed by WO-233): SCR-LABOR-01 reads GET /farm-businesses/{id}/labor-settings for LABOR_MANAGE holders and saves labor_hours_per_day alone.
  const { ids } = payload()
  await loginAs(page, 'MANAGER', '/labor')
  await expect(page.getByRole('heading', { level: 1, name: '인력 표준단가 관리' })).toBeVisible()
  await expect(page.getByRole('button', { name: '단가 추가' }).first()).toBeVisible() // the manager manages rates (LABOR_MANAGE)
  const input = hours(page).getByLabel('하루 환산 시간(시간)')
  await expect(input).toHaveValue('7') // the value the manager saved through the API above
  await input.fill('9')
  await hours(page).getByLabel('변경 사유', { exact: true }).fill('관리자 화면 저장')
  await hours(page).getByRole('button', { name: '하루 환산 시간 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '하루 환산 시간을 저장했습니다' })).toBeVisible()
  const st = await apiAs(request, 'MANAGER', 'GET', `/farm-businesses/${ids.farm}/labor-settings`)
  expect(st.body.labor_hours_per_day).toBe(9)
})
