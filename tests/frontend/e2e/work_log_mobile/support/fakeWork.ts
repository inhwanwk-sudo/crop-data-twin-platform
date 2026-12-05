// Network-boundary fake of the work-log sync API for the MOCK-mode E2E of WO-223 (SCR-WORK-M-01 / SCR-WORK-M-02).
// Built on the WO-222 plan fake (/auth/me, /nav-menu-items, /crop-cycles, /work-codes, /work-plans) and adds what the mobile screens call:
//   POST /work-logs/sync          (API Core v1.26 section 5, RESULT-WO-204/204c: items, per-item SYNCED|DUPLICATE|CONFLICT|ERROR, idempotency
//                                  key = cycle + work date + work code + client_temp_id, same content -> DUPLICATE, other content -> CONFLICT)
//   POST /work-logs/{id}/photos   (multipart: file + channel, max 5 live photos)
//   GET  /work-logs, GET /work-logs/{id}   (own conflict list / state refresh)
//   GET  /code-categories, /code-details    (EQUIPMENT_TYPE pick list)
// FIELD_WORKER sending a money key (ADR-0176 item 2), like the real backend (QA-D-061, tests/qa/test_w2_gate.py): POST /work-logs/sync answers
// HTTP 200 with that item as ERROR (status_code 403, PERMISSION_DENIED, field error money_not_allowed; nothing stored); a direct call to a usage
// endpoint (POST /work-logs/{id}/materials|labor|equipment) answers 403 PERMISSION_DENIED.
// MOCK: nothing here is the real backend; the real-backend run is in e2e-real (see RESULT-WO-223).
import type { Page, Route } from '@playwright/test'
import { installFakePlan, ME, type FakePlan, type FakePlanOptions } from '../../work_plan/support/fakePlan'

export * from '../../work_plan/support/fakePlan'

export interface ServerLog {
  work_log_id: string
  user_id: string
  crop_cycle_id: string
  work_code_id: string
  log_date: string
  client_temp_id: string
  sync_status: 'SYNCED' | 'SYNC_FAILED'
  sync_conflict_data: Record<string, { local: unknown; server: unknown }> | null
  content: Record<string, unknown>
  subs: Record<string, Record<string, unknown>[]>
  photos: Array<{ name: string; size: number; channel: string }>
}

export interface FakeWork extends FakePlan {
  logs: ServerLog[]
  /** The `items` array of every POST /work-logs/sync (parsed). */
  syncBodies: Array<Array<Record<string, unknown>>>
  /** Number of POST /work-logs/sync requests that reached the server (also the refused ones). */
  syncCalls: number
  photoCalls: number
  /** Next N sync requests are answered with this status (e.g. 503 = server trouble, 0 = connection dropped). */
  failSync: { status: number; times: number } | null
  /** Per client_temp_id: the item is answered with this error instead of being stored. */
  itemErrors: Record<string, { status_code: number; error_code: string; message: string; field_errors?: Array<{ field: string; code: string; message: string }> }>
  /** Work dates in this YYYY-MM are closed (409 CLOSED_PERIOD per item). */
  closedMonth: string | null
  /** Next N photo uploads are answered with this status. */
  failPhoto: { status: number; times: number } | null
  /** Next N sync requests are stored by the server but the answer is lost (connection reset): the phone must resend and get DUPLICATE. */
  loseResponse: number
  /** The next new item is answered CONFLICT: the server already holds the same key with this other content. */
  forceConflict: Record<string, unknown> | null
  /** Next sync request answers 401 AUTH_REQUIRED (refresh token gone) / 401 TOKEN_EXPIRED (silent refresh then works). */
  authLostNext: boolean
  tokenExpiredNext: boolean
  /** Any money-like key seen in a sync body (must stay empty for every role of the mobile screen). */
  moneyKeysSeen: string[]
  /** Server-side changes that happen "meanwhile": the stored log differs from what the phone will send. */
  seedServerLog(l: Partial<ServerLog> & { client_temp_id: string; content: Record<string, unknown> }): ServerLog
  /** The last Authorization header of a photo upload. */
  lastPhotoAuth: string | null
  /** The Idempotency-Key header of every photo upload request that reached the server (null = header missing), in order. */
  photoKeys: Array<string | null>
}

export const EQ_CAT = 'c0000000-0000-4000-8000-000000000001'
export const EQ_TRACTOR = 'e0000000-0000-4000-8000-000000000001'
export const EQ_COMBINE = 'e0000000-0000-4000-8000-000000000002'

const MONEY = /price|amount|cost|rate|profit|payment|sale/i
const MONEY_OK = new Set(['unit_price_type'])

const err = (status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) => ({
  status,
  body: { error_code: code, message, field_errors: fields, correlation_id: 'fake-' + code.toLowerCase() },
})

function moneyKeys(v: unknown, out: string[] = []): string[] {
  if (Array.isArray(v)) v.forEach((x) => moneyKeys(x, out))
  else if (v && typeof v === 'object') {
    for (const [k, x] of Object.entries(v)) {
      if (MONEY.test(k) && !MONEY_OK.has(k)) out.push(k)
      moneyKeys(x, out)
    }
  }
  return out
}

const SUB_FIELDS = ['materials', 'labor', 'equipment'] as const

export async function installFakeWork(page: Page, opts: FakePlanOptions): Promise<FakeWork> {
  const base = await installFakePlan(page, opts)
  const fake = base as FakeWork
  fake.logs = []
  fake.syncBodies = []
  fake.syncCalls = 0
  fake.photoCalls = 0
  fake.failSync = null
  fake.itemErrors = {}
  fake.closedMonth = null
  fake.failPhoto = null
  fake.moneyKeysSeen = []
  fake.lastPhotoAuth = null
  fake.photoKeys = []
  fake.loseResponse = 0
  fake.forceConflict = null
  fake.authLostNext = false
  fake.tokenExpiredNext = false
  const fw = opts.role === 'FIELD_WORKER'
  let seq = 0
  const json = (route: Route, status: number, body: unknown) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  const fail = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)

  fake.seedServerLog = (l) => {
    const row: ServerLog = {
      work_log_id: `wl-${++seq}`,
      user_id: ME,
      crop_cycle_id: String(l.content.crop_cycle_id ?? ''),
      work_code_id: String(l.content.work_code_id ?? ''),
      log_date: String(l.content.log_date ?? ''),
      sync_status: 'SYNCED',
      sync_conflict_data: null,
      subs: {},
      photos: [],
      ...l,
    }
    fake.logs.push(row)
    return row
  }

  function contentOf(item: Record<string, unknown>): Record<string, unknown> {
    const c: Record<string, unknown> = {}
    for (const k of ['work_plan_id', 'is_exception_work', 'details', 'actual_qty', 'actual_unit', 'category']) if (k in item) c[k] = item[k]
    return c
  }

  function processItem(item: Record<string, unknown>, index: number) {
    const tid = String(item.client_temp_id ?? '')
    const fieldErrors: Array<{ field: string; code: string; message: string }> = []
    for (const f of ['crop_cycle_id', 'work_code_id', 'log_date'] as const) {
      if (typeof item[f] !== 'string' || item[f] === '') fieldErrors.push({ field: f, code: 'required', message: '필수 항목입니다' })
    }
    if (!tid) fieldErrors.push({ field: 'client_temp_id', code: 'required', message: '필수 항목입니다' })
    if (typeof item.actual_qty === 'number' && item.actual_qty < 0) fieldErrors.push({ field: 'actual_qty', code: 'ge', message: '작업량은 0 이상이어야 합니다' })
    const money = moneyKeys(item)
    if (fw && money.length) {
      return {
        index,
        client_temp_id: tid,
        status: 'ERROR',
        error: { status_code: 403, error_code: 'PERMISSION_DENIED', message: '현장 작업자는 금액·단가를 입력할 수 없습니다', field_errors: money.map((k) => ({ field: k, code: 'money_not_allowed', message: '입력 금지' })) },
      }
    }
    if (fieldErrors.length) return { index, client_temp_id: tid, status: 'ERROR', error: { status_code: 400, error_code: 'VALIDATION_FAILED', message: '입력값을 확인해 주세요', field_errors: fieldErrors } }
    const forced = fake.itemErrors[tid]
    if (forced) return { index, client_temp_id: tid, status: 'ERROR', error: { field_errors: [], ...forced } }
    const day = String(item.log_date)
    if (fake.closedMonth && day.startsWith(fake.closedMonth)) {
      return { index, client_temp_id: tid, status: 'ERROR', error: { status_code: 409, error_code: 'CLOSED_PERIOD', message: '마감된 기간입니다. 마감 재오픈을 요청한 뒤 다시 시도해 주세요.', field_errors: [] } }
    }
    if (fake.forceConflict) {
      const server = fake.forceConflict
      fake.forceConflict = null
      fake.seedServerLog({ client_temp_id: tid, content: { ...server, crop_cycle_id: item.crop_cycle_id, work_code_id: item.work_code_id, log_date: day } })
    }
    const existing = fake.logs.find((l) => l.client_temp_id === tid && l.crop_cycle_id === item.crop_cycle_id && l.log_date === day && l.work_code_id === item.work_code_id)
    const content = contentOf(item)
    if (existing) {
      const diff: Record<string, { local: unknown; server: unknown }> = {}
      for (const k of new Set([...Object.keys(content), ...Object.keys(existing.content)])) {
        if (JSON.stringify(content[k] ?? null) !== JSON.stringify(existing.content[k] ?? null)) diff[k] = { local: content[k] ?? null, server: existing.content[k] ?? null }
      }
      if (Object.keys(diff).length === 0) return { index, client_temp_id: tid, status: 'DUPLICATE', work_log_id: existing.work_log_id, sync_status: existing.sync_status }
      existing.sync_status = 'SYNC_FAILED'
      existing.sync_conflict_data = diff
      return { index, client_temp_id: tid, status: 'CONFLICT', work_log_id: existing.work_log_id, sync_status: 'SYNC_FAILED', conflict_fields: Object.keys(diff), sync_conflict_data: diff }
    }
    const row: ServerLog = {
      work_log_id: `wl-${++seq}`, user_id: ME, crop_cycle_id: String(item.crop_cycle_id), work_code_id: String(item.work_code_id), log_date: day,
      client_temp_id: tid, sync_status: 'SYNCED', sync_conflict_data: null, content, subs: {}, photos: [],
    }
    const subResults: Record<string, unknown[]> = {}
    for (const k of SUB_FIELDS) {
      const rows = Array.isArray(item[k]) ? (item[k] as Record<string, unknown>[]) : []
      row.subs[k] = rows
      if (rows.length) subResults[k] = rows.map((r) => ({ client_temp_id: r.client_temp_id, status: 'SYNCED', usage_id: `u-${++seq}` }))
    }
    fake.logs.push(row)
    // The plan is completed together with the log (ADR-0064).
    if (item.complete_plan === true && typeof item.work_plan_id === 'string') {
      const p = fake.plans.find((x) => x.work_plan_id === item.work_plan_id)
      if (p) {
        p.status = 'COMPLETED'
        p.completedOn = day
      }
    }
    return { index, client_temp_id: tid, status: 'SYNCED', work_log_id: row.work_log_id, sync_status: 'SYNCED', sub_records: subResults }
  }

  await page.route(/\/api\/v1\/work-logs/, async (route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    fake.urls.push(url.pathname + url.search)
    fake.calls.push(`${req.method()} ${path}`)
    let m: RegExpExecArray | null

    if (path === '/work-logs/sync' && req.method() === 'POST') {
      fake.syncCalls += 1
      if (fake.authLostNext) {
        fake.authLostNext = false
        return fail(route, err(401, 'AUTH_REQUIRED', '로그인이 필요합니다'))
      }
      if (fake.tokenExpiredNext) {
        fake.tokenExpiredNext = false
        return fail(route, err(401, 'TOKEN_EXPIRED', '토큰이 만료되었습니다'))
      }
      const f = fake.failSync
      if (f && f.times > 0) {
        f.times -= 1
        if (f.status === 0) return route.abort('connectionreset')
        return fail(route, err(f.status, 'SERVICE_UNAVAILABLE', '일시적인 오류입니다'))
      }
      const body = (req.postDataJSON() ?? {}) as { items?: Array<Record<string, unknown>> }
      const items = body.items
      if (!Array.isArray(items) || items.length === 0 || items.length > 100) return fail(route, err(400, 'VALIDATION_FAILED', 'items는 1~100건이어야 합니다'))
      const bad = moneyKeys(items)
      fake.moneyKeysSeen.push(...bad)
      fake.syncBodies.push(items)
      const results = items.map(processItem)
      if (fake.loseResponse > 0) {
        fake.loseResponse -= 1
        return route.abort('connectionreset')
      }
      const count = (s: string) => results.filter((r) => r.status === s).length
      return json(route, 200, { results, summary: { total: results.length, synced: count('SYNCED'), duplicate: count('DUPLICATE'), conflict: count('CONFLICT'), error: count('ERROR') } })
    }
    if ((m = /^\/work-logs\/([^/]+)\/photos$/.exec(path)) && req.method() === 'POST') {
      fake.photoCalls += 1
      fake.lastPhotoAuth = req.headers()['authorization'] ?? null
      fake.photoKeys.push(req.headers()['idempotency-key'] ?? null)
      const f = fake.failPhoto
      if (f && f.times > 0) {
        f.times -= 1
        if (f.status === 0) return route.abort('connectionreset')
        return fail(route, err(f.status, f.status === 415 ? 'UNSUPPORTED_MEDIA_TYPE' : 'SERVICE_UNAVAILABLE', '사진을 올릴 수 없습니다'))
      }
      const log = fake.logs.find((l) => l.work_log_id === m![1])
      if (!log) return fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
      const raw = req.postDataBuffer()
      const text = raw ? raw.toString('latin1') : ''
      const channel = /name="channel"\r\n\r\n([^\r]*)/.exec(text)?.[1] ?? ''
      const fileName = /name="file"; filename="([^"]*)"/.exec(text)?.[1] ?? ''
      if (channel !== 'MOBILE') return fail(route, err(400, 'VALIDATION_FAILED', '채널(channel)은 필수입니다', [{ field: 'channel', code: 'required', message: '채널 필수' }]))
      if (log.photos.length >= 5) return fail(route, err(409, 'CONFLICT', '사진은 작업일지당 최대 5장입니다', [{ field: 'file', code: 'PHOTO_LIMIT', message: '5장 초과' }]))
      log.photos.push({ name: fileName, size: raw?.length ?? 0, channel })
      return json(route, 201, { file_id: `f-${++seq}`, work_log_id: log.work_log_id, upload_channel: channel, created_at: '2027-05-10T01:00:00+00:00' })
    }
    if ((m = /^\/work-logs\/([^/]+)\/(materials|labor|equipment)$/.exec(path)) && req.method() === 'POST') {
      const direct = (req.postDataJSON() ?? {}) as Record<string, unknown>
      const bad = moneyKeys(direct)
      fake.moneyKeysSeen.push(...bad)
      if (fw && bad.length) return fail(route, err(403, 'PERMISSION_DENIED', '현장 작업자는 금액·단가를 입력할 수 없습니다', bad.map((b) => ({ field: b, code: 'money_not_allowed', message: '입력 금지' }))))
      return fail(route, err(404, 'NOT_FOUND', 'fake: usage endpoints are not simulated beyond the money rule'))
    }
    if ((m = /^\/work-logs\/([^/]+)$/.exec(path)) && req.method() === 'GET') {
      const log = fake.logs.find((l) => l.work_log_id === m![1])
      if (!log) return fail(route, err(403, 'PERMISSION_DENIED', '접근 권한이 없습니다'))
      return json(route, 200, view(log))
    }
    if (path === '/work-logs' && req.method() === 'GET') {
      const st = url.searchParams.get('sync_status')
      const rows = fake.logs.filter((l) => !st || l.sync_status === st)
      return json(route, 200, { items: rows.map(view) })
    }
    return fail(route, err(404, 'NOT_FOUND', 'fake: no such endpoint ' + req.method() + ' ' + path))
  })

  function view(l: ServerLog) {
    return {
      work_log_id: l.work_log_id, user_id: l.user_id, crop_cycle_id: l.crop_cycle_id, work_code_id: l.work_code_id, log_date: l.log_date,
      client_temp_id: l.client_temp_id, sync_status: l.sync_status, sync_conflict_data: l.sync_conflict_data, work_code: 'W-SEED', work_name: '파종',
      ...l.content, out_of_plan: l.content.work_plan_id == null, plan_comparison: null,
    }
  }

  await page.route(/\/api\/v1\/(code-categories|code-details)/, async (route) => {
    const url = new URL(route.request().url())
    if (url.pathname.endsWith('/code-categories')) {
      return json(route, 200, { items: [{ category_id: EQ_CAT, category_group: 'EQUIPMENT_TYPE', category_code: 'EQUIPMENT_TYPE', category_name: '장비 유형', description: null, is_active: true }] })
    }
    const d = (id: string, parent: string | null, code: string, name: string) => ({ category_id: EQ_CAT, detail_id: id, parent_detail_id: parent, detail_code: code, detail_name: name, confidence_level: null, review_status: 'APPROVED', is_active: true })
    return json(route, 200, { items: [d('e0', null, 'FARM_MACHINE', '농기계'), d(EQ_TRACTOR, 'e0', 'TRACTOR', '트랙터'), d(EQ_COMBINE, 'e0', 'COMBINE', '콤바인')] })
  })
  return fake
}
