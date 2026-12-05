// WO-502 audit engine: request recorder, role sets from the DDL 18 seed, the preparation-account (FARM_STARTUP_PREP) switch and the
// shared assertions of the rules R1..R7 (삭제 금지·사유 입력 규약, ADR-0019/0057/0061). MOCK MODE: every driver reuses the feature's own
// network-boundary fake; nothing here talks to the real backend (the real-backend part is xcut_audit/*.real.ts).
import { expect, type Locator, type Page, type Route } from '@playwright/test'
import type { RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

export type { RoleCode }
export const ALL_ROLES: RoleCode[] = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN']

/** Roles that hold the permission code in the DDL 18 seed (menu/support/seedPermissions.ts). */
export const rolesWith = (...codes: string[]): RoleCode[] => ALL_ROLES.filter((r) => codes.every((c) => (SEED_PERMISSIONS[r] ?? []).includes(c)))

export interface Write {
  method: string
  path: string
  body: Record<string, unknown> | null
}

/** Records every non-GET request to /api/v1 (auth endpoints excluded). Start it before the first navigation. */
export function recordWrites(page: Page): Write[] {
  const out: Write[] = []
  page.on('request', (req) => {
    const m = req.method()
    if (m === 'GET' || m === 'HEAD' || m === 'OPTIONS') return
    const u = new URL(req.url())
    if (!u.pathname.startsWith('/api/v1/') || u.pathname.startsWith('/api/v1/auth/')) return
    let body: Record<string, unknown> | null = null
    try {
      body = req.postDataJSON() as Record<string, unknown>
    } catch {
      body = null
    }
    out.push({ method: m, path: u.pathname.replace('/api/v1', ''), body })
  })
  return out
}

/**
 * Makes the NEXT fake that registers `**\/api/v1/auth/me` answer with business_type FARM_STARTUP_PREP (ADR-0179). Several feature fakes do not
 * forward `businessType`, so the registration is wrapped instead (the answer body is patched on its way out). Call before the driver's goto.
 */
export function makePrepAccount(page: Page) {
  const orig = page.route.bind(page) as unknown as (url: unknown, handler: unknown, options?: unknown) => Promise<void>
  ;(page as unknown as { route: typeof orig }).route = (url: unknown, handler: unknown, options?: unknown) => {
    if (typeof url === 'string' && url.endsWith('/api/v1/auth/me')) {
      const h = handler as (route: Route, request: unknown) => unknown
      return orig(
        url,
        (route: Route, request: unknown) => {
          const proxy = new Proxy(route, {
            get(target, key) {
              if (key === 'fulfill') {
                return (o: { body?: string }) => {
                  if (typeof o.body !== 'string') return target.fulfill(o as never)
                  try {
                    const me = JSON.parse(o.body) as { memberships?: Array<Record<string, unknown>> }
                    me.memberships?.forEach((m) => (m.business_type = 'FARM_STARTUP_PREP'))
                    return target.fulfill({ ...(o as object), body: JSON.stringify(me) } as never)
                  } catch {
                    return target.fulfill(o as never)
                  }
                }
              }
              const v = (target as unknown as Record<string | symbol, unknown>)[key]
              return typeof v === 'function' ? (v as (...a: unknown[]) => unknown).bind(target) : v
            },
          })
          return h(proxy, request)
        },
        options,
      )
    }
    return orig(url, handler, options)
  }
}

export const DELETE_WORD = /삭제/

/** Labels of every interactive element (button, link, menu item, role=button) that carries the word 삭제 in its text, aria-label or title. */
export async function deleteLabels(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const out: string[] = []
    const sel = 'button, a, [role="button"], [role="menuitem"], [role="link"], input[type="button"], input[type="submit"]'
    document.querySelectorAll(sel).forEach((el) => {
      const txt = [(el.textContent ?? '').trim(), el.getAttribute('aria-label') ?? '', el.getAttribute('title') ?? '', (el as HTMLInputElement).value ?? ''].join(' | ')
      if (/삭제/.test(txt)) out.push(txt.replace(/\s+/g, ' ').slice(0, 80))
    })
    return out
  })
}

export const MONEY_WORDS = /판매\s?단가|입금액|입금 합계|손익|손실추정액|손실액|금액\(원\)|단가\(원\)|\d[\d,]*\s?원/

export interface Driver {
  id: string
  scr: string[]
  /** Business label of the action (never 삭제). */
  action: string
  kind: 'cancel' | 'correct' | 'end' | 'reject' | 'revoke'
  /** Roles that must be able to run it (opener visible and enabled). */
  allow: RoleCode[]
  /** Roles that see the screen but must not act: the opener is absent or disabled with a reason. */
  viewOnly: RoleCode[]
  /** Roles with the screen blocked: the direct URL ends elsewhere (forbidden / their own screen) and no write is sent. */
  blocked: RoleCode[]
  /** Roles whose rights depend on row ownership (no opener assertion, money check only). */
  mayAct?: RoleCode[]
  /** The screen URL of the list/detail (the page must NOT stay on it for a blocked role). */
  urlRe: RegExp
  goto: (page: Page, role: RoleCode) => Promise<void>
  /** Picks the row/record the action works on. */
  select: (page: Page) => Promise<void>
  /** Role checks only look (send nothing): a read-only selection / probe when select() itself writes (e.g. registers a record first). */
  roleSelect?: (page: Page) => Promise<void>
  roleProbe?: (page: Page) => Promise<Locator>
  /** Returns the locator of the button that opens the reason form (performs pre-steps such as a "더보기" menu, never the final click). */
  probe: (page: Page) => Promise<Locator>
  reasonLabel: string | RegExp
  submit: string | RegExp
  /** Narrows the reason box / submit button to the opened form or dialog (needed when the opener and the submit button share a name). */
  scope?: (page: Page) => Locator
  /** Correction forms: change a value first so that the form has something to send. */
  prepare?: (page: Page) => Promise<void>
  request: { method: string; path: RegExp }
  reasonKey?: string
  /** R3: what the list shows after the action. 'stays' = row remains with a cancelled mark; 'toggle' = visible again with 취소 포함; 'hidden' = leaves the default list. */
  afterMode: 'stays' | 'toggle' | 'hidden'
  after?: (page: Page) => Promise<void>
  /** R7 applies (the server guards the route with require_operational_account). */
  prep?: boolean
  /** The closed-period 409 can be provoked at this action (default true). */
  closable?: boolean
  /** The reason form is already open after select() (an edit page): nothing to click, probe() returns the submit button. */
  noOpen?: boolean
  /** Screen shows money (so FIELD_WORKER is in `blocked` or never reaches it). */
  money?: boolean
}

export async function openForm(d: Driver, page: Page) {
  if (d.noOpen) return
  const op = await d.probe(page)
  await expect(op).toBeVisible()
  await expect(op).toBeEnabled()
  await op.click()
}
export const reasonBox = (d: Driver, page: Page): Locator => (d.scope?.(page) ?? page).getByLabel(d.reasonLabel, { exact: typeof d.reasonLabel === 'string' }).first()
export const submitBtn = (d: Driver, page: Page): Locator => (d.scope?.(page) ?? page).getByRole('button', { name: d.submit, exact: typeof d.submit === 'string' }).first()

/** Overrides the action's endpoint with a standard 409 error (registered after the fake, so it wins). */
export async function forceError(page: Page, d: Driver, status: number, code: string, message: string) {
  await page.route(
    (url) => d.request.path.test(url.pathname.replace('/api/v1', '')),
    (route) => {
      if (route.request().method() !== d.request.method) return route.fallback()
      return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify({ error_code: code, message, field_errors: [], correlation_id: 'wo-502-' + code.toLowerCase() }) })
    },
  )
}

export function matching(writes: Write[], d: Driver): Write[] {
  return writes.filter((w) => w.method === d.request.method && d.request.path.test(w.path))
}

const REASON_TEXT = '감사 사유 WO-502'
const onScreen = (page: Page, d: Driver) => d.urlRe.test(new URL(page.url()).pathname)
const text = (e: unknown) => String((e as Error)?.message ?? e).split(/[\r\n]/)[0].slice(0, 200)

/** R2 (+R1 on the opened form): the action sends nothing without a reason and carries it with one. Returns problems instead of throwing. */
export async function reasonProblems(page: Page, d: Driver, role: RoleCode): Promise<string[]> {
  const out: string[] = []
  try {
    const writes = recordWrites(page)
    await d.goto(page, role)
    await d.select(page)
    const labels = await deleteLabels(page)
    if (labels.length) out.push(`R1 ${d.id}: 삭제 라벨 ${JSON.stringify(labels)}`)
    await openForm(d, page)
    if (d.prepare) await d.prepare(page)
    const before = writes.length
    for (const blank of ['', '   ']) {
      await reasonBox(d, page).fill(blank)
      await submitBtn(d, page).click()
      await page.waitForTimeout(150)
      if (writes.length !== before) out.push(`R2 ${d.id}: 빈 사유("${blank}")로 요청이 전송됨`)
    }
    await reasonBox(d, page).fill(REASON_TEXT)
    await submitBtn(d, page).click()
    await expect.poll(() => matching(writes, d).length, { timeout: 8000 }).toBe(1)
    const body = matching(writes, d)[0].body
    if (String(body?.[d.reasonKey ?? 'reason'] ?? '') !== REASON_TEXT) out.push(`R2 ${d.id}: 요청 본문에 사유(${d.reasonKey ?? 'reason'})가 없음`)
  } catch (e) {
    out.push(`${d.id}: ${text(e)}`)
  }
  return out
}

/** R4: closed period 409 guides to the reopen request. */
export async function closedProblems(page: Page, d: Driver, role: RoleCode): Promise<string[]> {
  const out: string[] = []
  if (d.closable === false) return out // the monthly close never locks this resource (ADR-0069/0070/0073)
  try {
    await d.goto(page, role)
    await d.select(page)
    await openForm(d, page)
    if (d.prepare) await d.prepare(page)
    await forceError(page, d, 409, 'CLOSED_PERIOD', '마감된 기간입니다')
    await reasonBox(d, page).fill(REASON_TEXT)
    await submitBtn(d, page).click()
    const alert = page.getByRole('alert').filter({ hasText: /마감|재오픈/ }).first()
    await expect(alert).toContainText('재오픈', { timeout: 8000 })
  } catch (e) {
    out.push(`R4 ${d.id}: ${text(e)}`)
    return out
  }
  // R5 (WO-439): the form and the typed reason survive the closed-period answer (only the reopen guidance is added)
  try {
    await expect(reasonBox(d, page)).toBeVisible({ timeout: 3000 })
    await expect(reasonBox(d, page)).toHaveValue(REASON_TEXT, { timeout: 3000 })
  } catch (e) {
    out.push(`R5 ${d.id}: 마감 409 뒤 사유 입력/폼이 유지되지 않음 — ${text(e)}`)
  }
  return out
}

/** R5/R6 for one role: allowed -> visible+enabled; view-only -> absent or disabled; blocked -> off the screen; FIELD_WORKER -> no money. */
export async function roleProblems(page: Page, d: Driver, role: RoleCode): Promise<string[]> {
  const out: string[] = []
  const kind = d.allow.includes(role) ? 'allow' : d.viewOnly.includes(role) ? 'viewOnly' : d.blocked.includes(role) ? 'blocked' : d.mayAct?.includes(role) ? 'mayAct' : null
  if (kind === null) return out
  try {
    const writes = recordWrites(page)
    await d.goto(page, role)
    if (kind === 'blocked') {
      await expect.poll(() => onScreen(page, d), { timeout: 5000 }).toBe(false)
    } else if (onScreen(page, d)) {
      page.setDefaultTimeout(10_000)
      let selected = true
      try {
        await (d.roleSelect ?? d.select)(page)
      } catch (e) {
        if (kind === 'allow') throw e
        selected = false // a role that only sees (or whose rows depend on its data scope) may not reach the row: there is no action to show
      }
      if (selected) {
        const op = await (d.roleProbe ?? d.probe)(page)
        if (kind === 'allow') {
          await expect(op).toBeVisible({ timeout: 5000 })
          await expect(op).toBeEnabled()
        } else if (kind === 'viewOnly' && (await op.count()) > 0) {
          await expect(op).toBeDisabled()
          const title = (await op.getAttribute('title')) ?? ''
          const hint = title + ((await op.getAttribute('aria-describedby')) ?? '') + (await page.locator('body').innerText())
          if (title === '' && !/(할 수 없|불가|권한|읽기 전용|조회 전용|준비 계정|비활성|이미|취소된|대기 상태)/.test(hint)) out.push(`R5 ${d.id} ${role}: 비활성 사유 없음`)
        }
      }
    }
    if (role === 'FIELD_WORKER') {
      const body = await page.locator('body').innerText()
      if (MONEY_WORDS.test(body)) out.push(`R6 ${d.id} ${role}: 금액 관련 문구 노출`)
    }
    if (writes.length) out.push(`R5 ${d.id} ${role}: 조회만 했는데 쓰기 요청 ${writes.length}건`)
  } catch (e) {
    out.push(`R5 ${d.id} ${role}(${kind}): ${text(e)}`)
  }
  return out
}
