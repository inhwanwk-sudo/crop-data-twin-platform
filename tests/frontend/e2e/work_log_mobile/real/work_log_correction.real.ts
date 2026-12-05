// @trace FR-WORK-07 FR-AUTH-04
// WO-231 (frontend): SCR-WORK-M-01 정정 모드 against the REAL backend (work_log_edit PATCH, WO-209) in a throwaway dev schema. Supporting evidence,
// no TC-ID claimed (the TC-named cases run in mock mode, work_log_correction.spec.ts). `*.real.ts` is not picked up by the default config; run through
// a driver that creates the dev schema, seeds a farm + OWNER + WORKER (assigned to the cycle) + work code and starts the API (ops/dev/README.md).
// Users/ids come from E2E_USERS_JSON (process environment only): {"users": {"WORKER": {...}, "OWNER": {...}}, "ids": {"farm","cycle","work_code"}}.
import { test, expect, type Page, type APIRequestContext } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'

declare const process: { env: Record<string, string | undefined> }
type Creds = { user_id: string; password: string }
const payload = () => JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{},"ids":{}}') as { users: Record<string, Creds>; ids: Record<string, string> }
const API = 'http://127.0.0.1:8000/api/v1'

async function loginAs(page: Page, who: string, redirect: string) {
  const c = payload().users[who]
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
async function token(request: APIRequestContext, who: string): Promise<string> {
  const c = payload().users[who]
  const r = await request.post(`${API}/auth/login`, { data: { user_id: c.user_id, password: c.password } })
  expect(r.status()).toBe(200)
  return (await r.json()).access_token
}
const uuid = () => (globalThis.crypto as { randomUUID(): string }).randomUUID()
const today = () => new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10)

/** One log written through the sync API by `who` (the same path the phone uses). */
async function seedLog(request: APIRequestContext, who: string, details: string): Promise<string> {
  const ids = payload().ids
  const t = await token(request, who)
  const r = await request.post(`${API}/work-logs/sync`, {
    headers: { Authorization: `Bearer ${t}` },
    data: { items: [{ client_temp_id: uuid(), crop_cycle_id: ids.cycle, work_code_id: ids.work_code, log_date: today(), is_exception_work: true, complete_plan: false, details }] },
  })
  expect(r.status()).toBe(200)
  const body = await r.json()
  expect(body.results[0].status).toBe('SYNCED')
  return body.results[0].work_log_id as string
}
async function serverLog(request: APIRequestContext, id: string): Promise<Record<string, any>> {
  const t = await token(request, 'OWNER')
  const r = await request.get(`${API}/work-logs/${id}?farm_business_id=${payload().ids.farm}`, { headers: { Authorization: `Bearer ${t}` } })
  expect(r.status()).toBe(200)
  return r.json()
}

test.describe.configure({ mode: 'serial' })

test('real 정정 1: FIELD_WORKER 가 본인 일지를 정정하면 서버에 반영되고 이력·사유가 남는다', async ({ page, request }) => {
  const id = await seedLog(request, 'WORKER', '실연동 정정 전')
  await loginAs(page, 'WORKER', '/m/work/mine')
  await expect(page.getByRole('heading', { level: 1, name: '내 작업일지 정정' })).toBeVisible()
  const item = page.getByRole('list', { name: '내 작업일지' }).getByRole('listitem').filter({ hasText: '실연동 정정 전' })
  await expect(item).toHaveCount(1)
  await item.getByRole('link', { name: /정정$/ }).click()
  await expect(page.getByLabel('작업 내용(메모)')).toHaveValue('실연동 정정 전')
  await page.getByLabel('작업 내용(메모)').fill('실연동 정정 후')
  await page.getByLabel('정정 사유').fill('실연동 확인')
  await page.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '정정되었습니다' })).toBeVisible()
  const after = await serverLog(request, id)
  expect(after.details).toBe('실연동 정정 후')
  expect(JSON.stringify(after)).not.toMatch(/unit_price|wage/)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real 정정 2: 남의 일지는 정정 화면에 폼이 없고 직접 호출해도 서버가 403 으로 거절한다', async ({ page, request }) => {
  const id = await seedLog(request, 'OWNER', '대표자가 쓴 일지')
  await loginAs(page, 'WORKER', `/m/work/${id}/edit`)
  await expect(page.getByRole('heading', { level: 1, name: '작업일지 정정' })).toBeVisible()
  await expect(page.getByRole('form', { name: '작업일지 정정' })).toHaveCount(0)
  await expect(page.getByRole('alert')).toBeVisible()
  const wt = await token(request, 'WORKER')
  const r = await request.patch(`${API}/work-logs/${id}?farm_business_id=${payload().ids.farm}`, { headers: { Authorization: `Bearer ${wt}` }, data: { details: '침범', reason: '시도' } })
  expect([403, 404]).toContain(r.status())
  expect((await serverLog(request, id)).details).toBe('대표자가 쓴 일지')
})
