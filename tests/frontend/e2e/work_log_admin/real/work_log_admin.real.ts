// @trace FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-10 FR-LABOR-05
// WO-224: SCR-WORK-01 / SCR-WORK-02 against the REAL backend (WO-203/209/210, qa WO-216) in a throwaway dev schema. Supporting evidence,
// no TC-ID claimed (the cases are proven in mock mode, work_log_admin.spec.ts). Not picked up by the default config (*.real.ts):
// run it through a driver that creates the dev schema, seeds users/rows and starts the API (see RESULT-WO-224 section 3).
// Users come from E2E_USERS_JSON (process environment only): {"users": {"OWNER": {"user_id","password"}}}.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
declare const Buffer: { from(data: string, encoding: string): any } // eslint-disable-line @typescript-eslint/no-explicit-any
type Creds = { user_id: string; password: string }
const users = (): Record<string, Creds> => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{}}').users
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64')

async function loginAs(page: Page, who: string, redirect: string) {
  const c = users()[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
const panel = (page: Page) => page.getByRole('region', { name: '작업일지 상세' })
const list = (page: Page) => page.getByRole('region', { name: '작업일지 목록' })
const statuses = (page: Page, seen: string[]) =>
  page.on('response', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/v1/') && r.request().method() !== 'GET') seen.push(`${r.request().method()} ${u.pathname.replace('/api/v1', '').replace(/[0-9a-f-]{36}/g, ':id')} ${r.status()}`)
  })

test.describe.configure({ mode: 'serial' })

test('real: 조회 → 정정(사유·이력 전후 값) → 사진 PC 추가·보기·취소 (FARM_OWNER)', async ({ page }) => {
  const seen: string[] = []
  statuses(page, seen)
  await loginAs(page, 'OWNER', '/work-logs')
  await expect(page.getByRole('heading', { level: 1, name: '작업일지' })).toBeVisible()
  await list(page).getByRole('button', { name: '파종', exact: true }).click()
  await expect(panel(page).getByRole('heading', { level: 2, name: /파종 · 2027-05-09/ })).toBeVisible()
  await expect(panel(page)).toContainText('못자리 파종')
  await expect(panel(page)).toContainText('계획 외 작업')

  await panel(page).getByRole('button', { name: '정정', exact: true }).click()
  const f = page.getByRole('form', { name: '작업일지 정정' })
  await f.getByLabel('작업내용').fill('못자리 파종 (정정)')
  await f.getByLabel('정정 사유').fill('실연동 정정')
  await f.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByText('작업일지를 정정했습니다.')).toBeVisible()
  await expect(panel(page)).toContainText('못자리 파종 (정정)')
  expect(seen.filter((s) => s.startsWith('PATCH /work-logs/:id'))).toEqual(['PATCH /work-logs/:id 200'])
  expect(await seriousA11yViolations(page)).toEqual([])

  // photo: PC upload, the real file route serves it, cancel with a reason
  await panel(page).getByRole('button', { name: /사진 보기/ }).click()
  const d = page.getByRole('dialog', { name: '작업일지 사진 검토' })
  await expect(d.getByText('첨부된 사진이 없습니다.')).toBeVisible()
  await d.getByLabel('사진 파일 선택').setInputFiles({ name: 'field.png', mimeType: 'image/png', buffer: PNG })
  await d.getByLabel('사진 설명(선택)').fill('실연동 사진')
  await d.getByRole('button', { name: '사진 추가' }).click()
  await expect(d.getByRole('img')).toHaveCount(1)
  await expect.poll(async () => d.getByRole('img').evaluate((e) => (e as HTMLImageElement).complete && (e as HTMLImageElement).naturalWidth > 0)).toBe(true)
  await expect(d.getByText('PC 등록 1/3장 · 전체 1/5장')).toBeVisible()
  await expect(d.getByText('PC', { exact: true })).toHaveCount(1)
  expect(seen.some((s) => /^POST \/work-logs\/:id\/photos 201$/.test(s))).toBe(true)
  expect(await seriousA11yViolations(page)).toEqual([])
  await d.getByRole('button', { name: '사진 1 취소' }).click()
  await d.getByLabel('사진 취소 사유').fill('실연동 취소')
  await d.getByRole('button', { name: '사진 취소 확정' }).click()
  await expect(d.getByText('첨부된 사진이 없습니다.')).toBeVisible()
  expect(seen.some((s) => /^POST \/work-logs\/:id\/photos\/:id\/cancel 200$/.test(s))).toBe(true)
  await page.keyboard.press('Escape')

  // SCR-WORK-02: the correction with before/after
  await panel(page).getByRole('link', { name: '이력 보기' }).click()
  const row = page.getByRole('list', { name: '정정 이력' }).getByRole('listitem')
  await expect(row).toHaveCount(1)
  await row.getByRole('button').click()
  await expect(row).toContainText('못자리 파종 (정정)')
  await expect(row).toContainText('실연동 정정')
  await expect(row).toContainText('변경 전')
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 마감 월 정정은 재오픈 안내(CLOSED_PERIOD), 기록 취소 연쇄(인력 투입)와 충돌 해결 (FARM_OWNER)', async ({ page }) => {
  const seen: string[] = []
  statuses(page, seen)
  await loginAs(page, 'OWNER', '/work-logs')
  // closed month (2027-04): the server answers 409 CLOSED_PERIOD, the screen guides to the reopen request and locks the actions
  await list(page).getByRole('button', { name: '시비', exact: true }).click()
  await panel(page).getByRole('button', { name: '정정', exact: true }).click()
  const f = page.getByRole('form', { name: '작업일지 정정' })
  await f.getByLabel('작업내용').fill('밑거름 (정정)')
  await f.getByLabel('정정 사유').fill('마감 후 정정 시도')
  await f.getByRole('button', { name: '정정 저장' }).click()
  const guide = page.getByRole('alert').filter({ hasText: '재오픈' })
  await expect(guide).toBeVisible()
  expect(seen).toContain('PATCH /work-logs/:id 409')
  await f.getByRole('button', { name: '돌아가기' }).click()
  await expect(panel(page).getByRole('button', { name: '정정', exact: true })).toBeDisabled()
  await expect(panel(page).getByRole('button', { name: '기록 취소' })).toBeDisabled()

  // cancel cascade: the log has one labor usage (seeded through the API), both are cancelled in one transaction
  await list(page).getByRole('button', { name: '제초', exact: true }).click()
  await expect(panel(page).getByRole('region', { name: '인력 투입', exact: true })).toContainText('가족')
  await panel(page).getByRole('button', { name: '기록 취소' }).click()
  await page.getByRole('form', { name: '작업일지 기록 취소' }).getByLabel('취소 사유').fill('실연동 취소')
  await page.getByRole('form', { name: '작업일지 기록 취소' }).getByRole('button', { name: '기록 취소 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '작업일지를 취소했습니다.' })).toContainText('인력 투입 1건')
  await expect(list(page).getByRole('button', { name: '제초', exact: true })).toHaveCount(0)
  await expect(panel(page)).toContainText('취소됨')
  expect(seen.some((s) => /^POST \/work-logs\/:id\/cancel 200$/.test(s))).toBe(true)

  // sync conflict: compare, keep the local value
  await list(page).getByRole('button', { name: '방제', exact: true }).click()
  const c = panel(page).getByRole('region', { name: '동기화 충돌 해결' })
  await expect(c.getByRole('row', { name: /작업내용/ })).toContainText('로컬 쪽 내용')
  await expect(c.getByRole('row', { name: /작업내용/ })).toContainText('서버 쪽 내용')
  expect(await seriousA11yViolations(page)).toEqual([])
  await c.getByLabel('해결 사유(선택)').fill('현장 확인')
  await c.getByRole('button', { name: '로컬 값 유지' }).click()
  await expect(page.getByText('동기화 충돌을 해결했습니다.')).toBeVisible()
  await expect(panel(page)).toContainText('로컬 쪽 내용')
  expect(seen.some((s) => /^POST \/work-logs\/:id\/resolve-conflict 200$/.test(s))).toBe(true)
  await panel(page).getByRole('link', { name: '이력 보기' }).click()
  const row = page.getByRole('list', { name: '정정 이력' }).getByRole('listitem')
  await expect(row).toHaveCount(1)
  await row.getByRole('button').click()
  await expect(row).toContainText('동기화 충돌 해결')
})

test('real: FIELD_WORKER는 메뉴 비노출·직접 URL 차단, 요청 0건', async ({ page }) => {
  const calls: string[] = []
  page.on('request', (r) => {
    if (r.url().includes('/api/v1/work-logs')) calls.push(r.url())
  })
  await loginAs(page, 'WORKER', '/work-logs')
  await expect(page).toHaveURL(/\/forbidden/)
  expect(calls).toEqual([])
})
