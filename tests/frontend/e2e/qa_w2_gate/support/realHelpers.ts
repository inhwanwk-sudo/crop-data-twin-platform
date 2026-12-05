// Shared helpers of the WO-232 real-backend specs (`*.real.ts`, not picked up by the default mock config). The driver (outside the repo) creates the
// throwaway dev schema, seeds users/rows and starts the API; users and ids arrive through the process-env variable E2E_USERS_JSON only:
// {"users": {"OWNER": {"user_id","password"}, "MANAGER", "WORKER", "WORKER2", "ACCOUNT", "CONSULT"}, "ids": {farm, cycle, field, tractor, plan_today,
//  plan_overdue, plan_done, usage_log, today, member_ids{...}, wc_sow, wc_till, wc_base}}. No secret is ever written to a file.
import { expect, type APIRequestContext, type Page } from '@playwright/test'

declare const process: { env: Record<string, string | undefined> }
export type Creds = { user_id: string; password: string }
export const payload = () =>
  JSON.parse(process.env.E2E_USERS_JSON ?? '{"users":{},"ids":{}}') as { users: Record<string, Creds>; ids: Record<string, any> } // eslint-disable-line @typescript-eslint/no-explicit-any
export const API = 'http://127.0.0.1:8000/api/v1'

export async function loginAs(page: Page, who: string, redirect: string) {
  const c = payload().users[who]
  if (!c) throw new Error(`E2E_USERS_JSON has no user ${who}`)
  await page.goto(`/login?redirect=${encodeURIComponent(redirect)}`)
  await page.getByLabel('사용자 ID').fill(c.user_id)
  await page.getByLabel('비밀번호', { exact: true }).fill(c.password)
  await page.getByRole('button', { name: '로그인' }).click()
  await expect(page).not.toHaveURL(/\/login/)
}
// The API throttles logins per IP (429): API-side calls reuse one access token per user for its 15-minute life (a session of these specs is shorter).
const cache = new Map<string, { value: string; at: number }>()
export async function token(request: APIRequestContext, who: string): Promise<string> {
  const hit = cache.get(who)
  if (hit && Date.now() - hit.at < 10 * 60_000) return hit.value
  const c = payload().users[who]
  const r = await request.post(`${API}/auth/login`, { data: { user_id: c.user_id, password: c.password } })
  expect(r.status()).toBe(200)
  const value = (await r.json()).access_token as string
  cache.set(who, { value, at: Date.now() })
  return value
}
/** Server-side truth for assertions: an authenticated call as the given seeded user. */
export async function apiAs(request: APIRequestContext, who: string, method: 'GET' | 'POST' | 'PATCH', path: string, data?: unknown, headers: Record<string, string> = {}) {
  const t = await token(request, who)
  const r = await request.fetch(`${API}${path}`, { method, headers: { Authorization: `Bearer ${t}`, ...headers }, data: data as never })
  let body: any = null // eslint-disable-line @typescript-eslint/no-explicit-any
  try {
    body = await r.json()
  } catch {
    body = null
  }
  return { status: r.status(), body }
}
/** Non-GET calls the page makes, as "METHOD /path STATUS" with ids replaced (to assert exactly what was sent and answered). */
export const writes = (page: Page, seen: string[]) =>
  page.on('response', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/v1/') && r.request().method() !== 'GET') seen.push(`${r.request().method()} ${u.pathname.replace('/api/v1', '').replace(/[0-9a-f-]{36}/g, ':id')} ${r.status()}`)
  })
/** Money-looking keys (any depth) of a JSON body, for FIELD_WORKER exposure checks on real responses. */
export function moneyKeys(node: unknown, path = ''): string[] {
  const out: string[] = []
  const re = /(price|cost|revenue|paid|profit|amount|daily_rate|unit_rate|rate_pct)/i
  const safe = new Set(['unit_price_type', 'paid_yn', 'completion_rate_pct', 'delay_rate_pct', 'on_time_rate_pct', 'pay_basis', 'rate_basis', 'unit_rate_basis'])
  if (Array.isArray(node)) node.forEach((v, i) => out.push(...moneyKeys(v, `${path}[${i}]`)))
  else if (node && typeof node === 'object')
    for (const [k, v] of Object.entries(node as Record<string, unknown>)) {
      if (re.test(k) && !safe.has(k) && !/_ids?$/.test(k)) out.push(path ? `${path}.${k}` : k)
      out.push(...moneyKeys(v, path ? `${path}.${k}` : k))
    }
  return out
}
