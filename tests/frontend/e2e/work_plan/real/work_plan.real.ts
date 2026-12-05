// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-03 FR-PLAN-04 FR-PLAN-05
// WO-232 (qa): SCR-PLAN-01 / SCR-PLAN-02 against the REAL backend (WO-204/205) in a throwaway dev schema - the carried-over WO-222 scenario:
// register a plan -> reassign (candidates = the cycle's assignees) -> plan-versus-actual KPI. Supporting evidence, no TC-ID claimed (the TC cases are
// proven in mock mode, plan_screen.spec.ts). `*.real.ts` is not picked up by the default config; run through the driver (QA-WO-232 section 2).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const region = (page: Page, name: string) => page.getByRole('region', { name })
const detail = (page: Page) => region(page, '작업계획 상세')
const list = (page: Page) => region(page, '작업계획 목록')
async function pickCycle(page: Page) {
  await page.getByLabel('작형', { exact: true }).selectOption(payload().ids.cycle)
  await page.getByRole('button', { name: '조회' }).click()
}

test.describe.configure({ mode: 'serial' })

test('real: 계획 등록(담당자=작형 배정자) -> 담당 바꾸기 -> KPI 가 서버 값과 일치 (FARM_OWNER)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', '/work-plans')
  await expect(page.getByRole('heading', { level: 1, name: '작업계획' })).toBeVisible()
  await pickCycle(page)
  // seeded plans are listed (today / overdue / done), the overdue one is flagged is-delayed / 기한 경과
  await expect(list(page).getByRole('button', { name: '논갈이', exact: true })).toBeVisible()
  await expect(list(page).getByRole('row', { name: /논갈이/ })).toContainText('기한 경과')
  await expect(list(page).getByRole('row', { name: /논갈이/ })).toHaveClass(/is-delayed/)

  // register
  await page.getByRole('link', { name: '계획 등록' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '작업계획 등록' })).toBeVisible()
  const plannedDate = new Date(Date.now() + 10 * 86400_000).toISOString().slice(0, 10)
  await page.getByLabel('작업코드').selectOption({ label: '이앙' })
  await page.getByLabel('예정일').fill(plannedDate)
  await page.getByLabel('목표작업량').fill('40')
  await page.getByLabel('단위').fill('kg')
  const assignee = page.getByLabel('담당자', { exact: true })
  await expect(assignee.locator('option')).toHaveCount(3) // 선택 + the two assignees of the cycle (loaded asynchronously)
  // candidates are the cycle's assignees only (WORKER, WORKER2): the owner/manager/consultant are not offered
  const values = await assignee.locator('option').evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value).filter(Boolean))
  expect(values.sort()).toEqual([ids.member_ids.WORKER, ids.member_ids.WORKER2].sort())
  await assignee.selectOption(ids.member_ids.WORKER)
  await page.getByRole('button', { name: '계획 등록', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: '계획을 등록했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /work-plans'))).toEqual(['POST /work-plans 201'])

  // reassign: only the new assignee + reason; the previous assignee is not a choice
  await pickCycle(page)
  await list(page).getByRole('button', { name: '이앙', exact: true }).click()
  await detail(page).getByRole('link', { name: '담당 바꾸기' }).click()
  await expect(page.getByRole('heading', { level: 1, name: '담당자 재할당' })).toBeVisible()
  const next = page.getByLabel('새 담당자')
  await expect(next.locator('option')).toHaveCount(2) // 선택 + the one other candidate (loaded asynchronously)
  const opts = await next.locator('option').evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value).filter(Boolean))
  expect(opts).toEqual([ids.member_ids.WORKER2])
  await next.selectOption(ids.member_ids.WORKER2)
  await page.getByLabel('재할당 사유').fill('실연동 재할당')
  await page.getByRole('button', { name: '담당자 변경 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '담당자를 변경했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.includes('/reassign'))).toEqual(['POST /work-plans/:id/reassign 200'])
  await pickCycle(page)
  await list(page).getByRole('button', { name: '이앙', exact: true }).click()
  await expect(detail(page).getByRole('region', { name: '변경 이력' })).toContainText('실연동 재할당')
  // server truth: the registered plan now belongs to WORKER2
  const plans = await apiAs(request, 'OWNER', 'GET', `/work-plans?crop_cycle_id=${ids.cycle}`)
  const rows: any[] = Array.isArray(plans.body) ? plans.body : plans.body.items // eslint-disable-line @typescript-eslint/no-explicit-any
  expect(rows.find((p) => p.planned_date === plannedDate)?.assignee_id).toBe(ids.member_ids.WORKER2)

  // KPI shown = KPI the server answers (4 live plans: done, overdue, today, new)
  const [resp] = await Promise.all([page.waitForResponse((r) => r.url().includes('/work-plans/kpi') && r.ok()), pickCycle(page)])
  const k = await resp.json()
  expect(k.total_plans).toBe(4)
  expect(k.completed_count).toBe(1)
  expect(k.delayed_count).toBeGreaterThanOrEqual(1)
  const box = region(page, '계획 대비 실적')
  await expect(box.locator('[data-kpi="completion"]')).toHaveText(`${Number(k.completion_rate_pct).toFixed(1)}%`)
  await expect(box.locator('[data-kpi="delay"]')).toHaveText(`${Number(k.delay_rate_pct).toFixed(1)}%`)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 이미 실행(완료)된 계획은 재할당 불가 - 화면은 읽기 전용, 서버도 거절하고 일지 작성자는 바뀌지 않는다 (ADR-0051)', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'OWNER', `/work-plans/${ids.plan_done}/reassign?crop_cycle_id=${ids.cycle}`)
  // the screen shows the completed plan read-only (no reassign form, no request that could change it)
  await expect(page.getByText('COMPLETED').first()).toBeVisible()
  await expect(page.getByLabel('새 담당자')).toHaveCount(0)
  await expect(page.getByRole('button', { name: '담당자 변경 확정' })).toHaveCount(0)
  expect(seen.filter((x) => !x.startsWith('POST /auth/'))).toEqual([])
  // the server refuses the same request made directly
  const r = await apiAs(request, 'OWNER', 'POST', `/work-plans/${ids.plan_done}/reassign`, { new_assignee_id: ids.member_ids.WORKER2, reason: '실행된 계획 시도' })
  expect([409, 422]).toContain(r.status)
  const logs = await apiAs(request, 'OWNER', 'GET', `/work-logs?farm_business_id=${ids.farm}`)
  const rows: any[] = Array.isArray(logs.body) ? logs.body : logs.body.items // eslint-disable-line @typescript-eslint/no-explicit-any
  const mine = rows.find((l) => l.work_plan_id === ids.plan_done)
  expect(mine, 'the log of the completed plan').toBeTruthy()
  expect(mine.user_id).toBe(ids.member_ids.OWNER) // authorship untouched
})
