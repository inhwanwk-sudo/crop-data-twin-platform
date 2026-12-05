// Network-boundary fake of the master-data API for the MOCK-mode E2E (WO-113). It follows the WO-101/102 routers
// (API spec Core v1.26 section 1): GET needs CODE_MASTER_VIEW (data sources: DATA_SOURCE_VIEW), writes need
// CODE_MASTER_MANAGE / DATA_SOURCE_MANAGE; the permission sets are the DDL 18 seed plus ADR-0167 (FIELD_WORKER has
// CODE_MASTER_VIEW, DDL 23). /auth/me and /nav-menu-items come from the menu fake (menu/support/fakeBackend.ts).
// Login uses the in-repo mock auth adapter (VITE_API_MOCK=1). The real-backend run is a separate spec set (master/real).
import { meContract } from '../../menu/support/meContract'
import type { Page, Route } from '@playwright/test'
import { installFakeBackend, type Fake as MenuFake, type FakeOptions, type RoleCode } from '../../menu/support/fakeBackend'
import { SEED_PERMISSIONS } from '../../menu/support/seedPermissions'

type Obj = Record<string, unknown>

export interface MasterFake {
  menu: MenuFake
  cats: Obj[]
  details: Obj[]
  crops: Obj[]
  varieties: Obj[]
  workCodes: Obj[]
  sources: Obj[]
  history: Map<string, Obj[]>
  /** Every request the master fake saw: `METHOD path` (query string omitted). */
  calls: string[]
  /** Bodies of every write the fake accepted for processing: `METHOD path`, body. */
  writes: Array<{ call: string; body: Obj }>
  /** Next write fails with this response (one shot). */
  failNext: { status: number; body: unknown } | null
}

/** DDL 18 + DDL 23 (ADR-0167). The shared fixture file stays untouched (outside this WO's paths); the override is local. */
export function permissionsOf(role: RoleCode): string[] {
  const base = SEED_PERMISSIONS[role] ?? []
  return role === 'FIELD_WORKER' && !base.includes('CODE_MASTER_VIEW') ? [...base, 'CODE_MASTER_VIEW'] : base
}

let n = 0
const id = (p: string) => `${p}-0000-4000-8000-${String(++n).padStart(12, '0')}`
const NOW = '2026-11-19T09:00:00+09:00'

function err(status: number, code: string, message: string, fields: Array<{ field: string; code: string; message: string }> = []) {
  return { status, body: { error_code: code, message, field_errors: fields, correlation_id: `fake-${code.toLowerCase()}` } }
}
const fieldErr = (field: string, code: string, message: string) => err(400, 'VALIDATION_FAILED', message, [{ field, code, message }])

const GROUPS: Array<[string, string]> = [
  ['CROP_CATEGORY', '작물 대분류'], ['COST_CATEGORY', '비용항목 대분류·상세'], ['UNIT_TYPE', '단위 대분류'], ['WORK_AREA', '작업영역'],
  ['GROWTH_STAGE', '벼 생육단계'], ['CULTIVATION_TYPE', '재배방식'], ['MATERIAL_TYPE', '자재 대분류'], ['SALES_CHANNEL', '판매채널'],
  ['EQUIPMENT_TYPE', '장비 유형'], ['PEST_TYPE', '병해충 유형'], ['DISASTER_TYPE', '재해 유형'], ['QUALITY_GRADE_SYSTEM', '품질등급 체계'],
]

type D = [string, string, string | null, string] // code, name, parent code, review_status
const DETAILS: Record<string, D[]> = {
  CROP_CATEGORY: [['GRAIN', '식량작물', null, 'APPROVED'], ['VEGETABLE', '채소류', null, 'APPROVED'], ['TUBER', '서류', null, 'APPROVED']],
  WORK_AREA: ['SEEDLING:육묘', 'LAND_PREP:논 준비', 'TRANSPLANT:이앙', 'DIRECT_SEED:직파', 'FERTILIZE:시비', 'WEED:제초', 'PEST_CTRL:병해충 방제', 'WATER:물관리', 'GROWTH_SURVEY:생육조사', 'HARVEST:수확', 'DRY:건조', 'STORE:저장', 'SHIP:출하', 'REPAIR:시설 보수', 'ETC:기타'].map((s) => [s.split(':')[0], s.split(':')[1], null, 'APPROVED'] as D),
  GROWTH_STAGE: ['PREP:준비기', 'SEEDLING:육묘기', 'TRANSPLANT:이앙기', 'TILLERING:분얼기', 'PANICLE_INIT:유수형성기', 'HEADING:출수기', 'RIPENING:등숙기', 'HARVEST:수확기', 'POST_HARVEST:수확후', 'FALLOW:휴경기'].map((s) => [s.split(':')[0], s.split(':')[1], null, 'APPROVED'] as D),
  COST_CATEGORY: [
    ['MATERIAL', '자재비', null, 'APPROVED'], ['LABOR', '인건비', null, 'APPROVED'], ['EQUIPMENT', '장비비', null, 'APPROVED'],
    ['POST_HARVEST', '수확후관리비', null, 'APPROVED'], ['LOGISTICS', '유통비', null, 'APPROVED'], ['ETC', '기타비용', null, 'APPROVED'],
    ['SEED', '종자·묘', 'MATERIAL', 'APPROVED'], ['FERTILIZER', '비료', 'MATERIAL', 'APPROVED'], ['PESTICIDE', '농약', 'MATERIAL', 'APPROVED'],
    ['QUALITY_INSPECTION', '품질검사비', 'POST_HARVEST', 'APPROVED'], ['PACKAGING', '포장비', 'POST_HARVEST', 'APPROVED'],
    ['TRANSPORT', '운송비', 'LOGISTICS', 'APPROVED'], ['OTHER_COST', '기타 일반비용', 'ETC', 'APPROVED'], ['DEPRECIATION', '감가상각', 'EQUIPMENT', 'APPROVED'],
  ],
  CULTIVATION_TYPE: [['TRANSPLANT_GENERAL', '일반이앙', null, 'DRAFT'], ['TRANSPLANT_ECO', '친환경이앙', null, 'DRAFT'], ['DIRECT_DRY', '건답직파', null, 'DRAFT'], ['DIRECT_WET', '담수직파', null, 'DRAFT']],
  EQUIPMENT_TYPE: [
    ['COMMON', '공통 장비', null, 'APPROVED'], ['RICE_SPECIFIC', '벼 전용 장비', null, 'APPROVED'],
    ['TRACTOR', '트랙터', 'COMMON', 'APPROVED'], ['DRONE', '드론', 'COMMON', 'APPROVED'], ['CULTIVATOR', '관리기', 'COMMON', 'APPROVED'], ['TRUCK', '화물차', 'COMMON', 'APPROVED'],
    ['TRANSPLANTER', '이앙기', 'RICE_SPECIFIC', 'APPROVED'], ['COMBINE', '콤바인', 'RICE_SPECIFIC', 'APPROVED'], ['DRYER', '건조기', 'RICE_SPECIFIC', 'APPROVED'],
  ],
}

export interface MasterFakeOptions extends FakeOptions {
  /** Crop codes to seed (default: the five seeded species). */
  crops?: string[]
}

export async function installMasterFake(page: Page, opts: MasterFakeOptions): Promise<MasterFake> {
  const menu = await installFakeBackend(page, opts)
  const fake: MasterFake = { menu, cats: [], details: [], crops: [], varieties: [], workCodes: [], sources: [], history: new Map(), calls: [], writes: [], failNext: null }

  for (const [g, name] of GROUPS) {
    const cat = { category_id: id('c'), category_group: g, category_code: g, category_name: name, description: null, is_active: true, created_at: NOW, updated_at: NOW }
    fake.cats.push(cat)
    const list = DETAILS[g] ?? []
    for (const [code, dn, parent, rs] of list) {
      const p = parent ? fake.details.find((d) => d.category_id === cat.category_id && d.detail_code === parent) : null
      fake.details.push({ detail_id: id('d'), category_id: cat.category_id, parent_detail_id: p ? p.detail_id : null, detail_code: code, detail_name: dn, confidence_level: null, review_status: rs, extra_data: null, is_active: true, created_at: NOW, updated_at: NOW })
    }
  }
  const grain = fake.details.find((d) => d.detail_code === 'GRAIN')!
  const veg = fake.details.find((d) => d.detail_code === 'VEGETABLE')!
  const tuber = fake.details.find((d) => d.detail_code === 'TUBER')!
  const crops: Array<[string, string, Obj]> = [['RICE', '벼', grain], ['ONION', '양파', veg], ['GARLIC', '마늘', veg], ['SWEETPOTATO', '고구마', tuber], ['PEPPER', '고추', veg]]
  for (const [code, name, cat] of crops) {
    if (opts.crops && !opts.crops.includes(code)) continue
    fake.crops.push({ crop_id: id('k'), crop_code: code, category_detail_id: cat.detail_id, name, description: null, cancelled_at: null, cancel_reason: null })
  }
  const rice = fake.crops.find((c) => c.crop_code === 'RICE')
  if (rice) {
    fake.varieties.push(
      { variety_id: id('v'), crop_id: rice.crop_id, variety_code: 'SINDONGJIN', variety_name: '신동진', confidence_level: 'B', review_status: 'REVIEWED', attributes: {}, source_note: null },
      { variety_id: id('v'), crop_id: rice.crop_id, variety_code: 'HWANGGEUM', variety_name: '황금누리', confidence_level: 'C', review_status: 'DRAFT', attributes: {}, source_note: null },
    )
  }
  const area = (c: string) => fake.details.find((d) => d.detail_code === c && fake.cats.find((k) => k.category_id === d.category_id)?.category_group === 'WORK_AREA')!.detail_id
  const stage = (c: string) => fake.details.find((d) => d.detail_code === c && fake.cats.find((k) => k.category_id === d.category_id)?.category_group === 'GROWTH_STAGE')!.detail_id
  fake.workCodes.push(
    { work_code_id: id('w'), work_code: 'WC_TRANSPLANT', work_area_detail_id: area('TRANSPLANT'), growth_stage_detail_id: stage('TRANSPLANT'), work_name: '이앙', is_active: true },
    { work_code_id: id('w'), work_code: 'WC_FERT_BASE', work_area_detail_id: area('FERTILIZE'), growth_stage_detail_id: stage('PREP'), work_name: '밑거름 시비', is_active: true },
  )
  fake.sources.push(
    { source_id: id('s'), source_org: '기상청', source_name: '동네예보', source_url: 'https://example.invalid/kma', license_type: '공공누리 1유형', usage_scope: null, checked_at: '2026-10-01', restriction_note: null, review_status: 'APPROVED' },
    { source_id: id('s'), source_org: '농촌진흥청', source_name: '병해충 예찰 DB', source_url: 'https://example.invalid/rda', license_type: '조건부', usage_scope: null, checked_at: null, restriction_note: null, review_status: 'PENDING_REVIEW' },
    { source_id: id('s'), source_org: '민간 포털', source_name: '시세 크롤링', source_url: 'https://example.invalid/x', license_type: '이용 불가', usage_scope: null, checked_at: null, restriction_note: null, review_status: 'PROHIBITED' },
  )

  const role = opts.role
  const perms = new Set(permissionsOf(role))
  // GET /auth/me: same answer as the menu fake, but with this file's permission sets (ADR-0167).
  const memberships = opts.memberships ?? [{ farm_business_id: 'farm-1', farm_name: '무안 영농조합 1농장', role_code: role }]
  await page.route('**/api/v1/auth/me', async (route) => {
    fake.menu.calls.push('GET /auth/me')
    return json(route, 200, {
      user: { app_user_id: '00000000-0000-4000-8000-0000000000f1', user_id: 'farmer01', display_name: opts.displayName ?? '김농부', status: 'ACTIVE', primary_role_code: meContract(memberships.map((m) => m.role_code)).primary_role_code },
      global_permissions: meContract(memberships.map((m) => m.role_code)).global_permissions,
      memberships: memberships.map((m) => ({ farm_business_id: m.farm_business_id, farm_name: m.farm_name, role_code: m.role_code, data_scope: 'ALL_FARM', permissions: permissionsOf(m.role_code) })),
    })
  })

  function json(route: Route, status: number, body: unknown) {
    return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
  }
  const send = (route: Route, e: { status: number; body: unknown }) => json(route, e.status, e.body)
  const audit = (entity: string, action: string, before: Obj | null, after: Obj | null, reason: string | null) => {
    const list = fake.history.get(entity) ?? []
    list.push({ audit_log_id: id('a'), entity_type: 'code_detail', entity_id: entity, action_type: action, before_value: before, after_value: after, reason, performed_by: 'u', performed_at: new Date(Date.UTC(2026, 10, 19, 0, list.length)).toISOString(), actor_role: role })
    fake.history.set(entity, list)
  }
  const catOf = (categoryId: unknown) => fake.cats.find((c) => c.category_id === categoryId)
  const needReason = (body: Obj) => (typeof body.reason === 'string' && body.reason.trim() !== '' ? null : fieldErr('reason', 'required', '사유를 입력해 주세요.'))

  const handler = async (route: Route) => {
    const req = route.request()
    const url = new URL(req.url())
    const path = url.pathname.replace('/api/v1', '')
    const method = req.method()
    fake.calls.push(`${method} ${path}`)
    const isSource = path.startsWith('/data-sources')
    const view = isSource ? 'DATA_SOURCE_VIEW' : 'CODE_MASTER_VIEW'
    const manage = isSource ? 'DATA_SOURCE_MANAGE' : 'CODE_MASTER_MANAGE'
    if (!perms.has(method === 'GET' ? view : manage)) return send(route, err(403, 'PERMISSION_DENIED', '권한이 없습니다'))
    if (method !== 'GET' && fake.failNext) {
      const f = fake.failNext
      fake.failNext = null
      return send(route, f)
    }
    const body = (method === 'GET' ? {} : (req.postDataJSON() ?? {})) as Obj
    if (method !== 'GET') fake.writes.push({ call: `${method} ${path}`, body })
    const q = url.searchParams
    let m: RegExpExecArray | null

    // ---- code categories
    if (path === '/code-categories' && method === 'GET') {
      const g = q.get('group')
      return json(route, 200, { items: fake.cats.filter((c) => !g || c.category_group === g) })
    }
    if (path === '/code-categories' && method === 'POST') {
      if (fake.cats.some((c) => c.category_group === body.category_group && c.category_code === body.category_code)) return send(route, fieldErr('category_code', 'duplicate', '이미 등록된 값입니다'))
      const c = { category_id: id('c'), category_group: body.category_group, category_code: body.category_code, category_name: body.category_name, description: body.description ?? null, is_active: true, created_at: NOW, updated_at: NOW }
      fake.cats.push(c)
      return json(route, 201, c)
    }
    if ((m = /^\/code-categories\/([^/]+)$/.exec(path)) && method === 'PATCH') {
      const c = fake.cats.find((x) => x.category_id === m![1])
      if (!c) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      for (const k of Object.keys(body)) if (!['category_name', 'description', 'is_active', 'reason'].includes(k)) return send(route, fieldErr(k, 'extra_forbidden', `${k}은(는) 수정할 수 없습니다`))
      if (body.is_active === false) {
        const e = needReason(body)
        if (e) return send(route, e)
      }
      const { reason: _r, ...rest } = body
      Object.assign(c, rest)
      return json(route, 200, c)
    }

    // ---- code details
    if (path === '/code-details' && method === 'GET') {
      const cid = q.get('category_id')
      const sel = q.get('selectable') === 'true'
      return json(route, 200, { items: fake.details.filter((d) => (!cid || d.category_id === cid) && (!sel || (d.is_active && d.review_status !== 'DEPRECATED'))) })
    }
    if (path === '/code-details' && method === 'POST') {
      const cat = catOf(body.category_id)
      if (!cat) return send(route, fieldErr('category_id', 'invalid_reference', '존재하지 않는 대분류입니다'))
      if (cat.category_group === 'CULTIVATION_TYPE' && String(body.detail_code).includes('-')) return send(route, fieldErr('detail_code', 'hyphen_not_allowed', '하이픈(-)은 사용할 수 없습니다(crop_cycle_id 구성요소, ADR-0159)'))
      if (fake.details.some((d) => d.category_id === body.category_id && d.detail_code === body.detail_code)) return send(route, fieldErr('detail_code', 'duplicate', '이미 등록된 값입니다'))
      const d = { detail_id: id('d'), category_id: body.category_id, parent_detail_id: body.parent_detail_id ?? null, detail_code: body.detail_code, detail_name: body.detail_name, confidence_level: null, review_status: 'DRAFT', extra_data: null, is_active: true, created_at: NOW, updated_at: NOW }
      fake.details.push(d)
      audit(d.detail_id, 'CREATE', null, { ...d }, null)
      return json(route, 201, d)
    }
    if ((m = /^\/code-details\/([^/]+)\/history$/.exec(path)) && method === 'GET') {
      return json(route, 200, { items: fake.history.get(m[1]) ?? [] })
    }
    if ((m = /^\/code-details\/([^/]+)$/.exec(path)) && method === 'PATCH') {
      const d = fake.details.find((x) => x.detail_id === m![1])
      if (!d) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      for (const k of Object.keys(body)) if (!['detail_name', 'review_status', 'is_active', 'reason'].includes(k)) return send(route, fieldErr(k, 'extra_forbidden', `${k}은(는) 수정할 수 없습니다(불변 식별자)`))
      const before = { ...d }
      if (body.is_active === false) {
        const e = needReason(body)
        if (e) return send(route, e)
        Object.assign(d, { ...body, reason: undefined })
        audit(d.detail_id as string, 'CANCEL', before, { ...d }, body.reason as string)
      } else {
        Object.assign(d, body)
        audit(d.detail_id as string, 'UPDATE', before, { ...d }, null)
      }
      delete d.reason
      return json(route, 200, d)
    }

    // ---- crops / varieties
    if (path === '/crops' && method === 'GET') return json(route, 200, { items: fake.crops.filter((c) => q.get('selectable') !== 'true' || !c.cancelled_at) })
    if (path === '/crops' && method === 'POST') {
      if (fake.crops.some((c) => c.crop_code === body.crop_code)) return send(route, fieldErr('crop_code', 'duplicate', '이미 등록된 값입니다'))
      const c = { crop_id: id('k'), crop_code: body.crop_code, category_detail_id: body.category_detail_id, name: body.name, description: null, cancelled_at: null, cancel_reason: null }
      fake.crops.push(c)
      return json(route, 201, c)
    }
    if ((m = /^\/crops\/([^/]+)\/cancel$/.exec(path)) && method === 'POST') {
      const c = fake.crops.find((x) => x.crop_id === m![1])
      if (!c) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      const e = needReason(body)
      if (e) return send(route, e)
      if (c.cancelled_at) return send(route, err(409, 'INVALID_STATE_TRANSITION', '이미 취소된 작물입니다. 취소는 되돌릴 수 없습니다.'))
      Object.assign(c, { cancelled_at: NOW, cancel_reason: body.reason })
      return json(route, 200, c)
    }
    if ((m = /^\/crops\/([^/]+)\/varieties$/.exec(path))) {
      const crop = fake.crops.find((x) => x.crop_id === m![1])
      if (!crop) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (method === 'GET') return json(route, 200, { items: fake.varieties.filter((v) => v.crop_id === crop.crop_id && (q.get('include_cancelled') === 'true' || v.review_status !== 'DEPRECATED')) })
      if (method === 'POST') {
        if (String(body.variety_code).includes('-')) return send(route, fieldErr('variety_code', 'hyphen_not_allowed', '하이픈(-)은 사용할 수 없습니다(crop_cycle_id 구성요소, ADR-0159)'))
        if (fake.varieties.some((v) => v.crop_id === crop.crop_id && v.variety_code === body.variety_code)) return send(route, fieldErr('variety_code', 'duplicate', '이 작물에 이미 등록된 품종코드입니다'))
        const v = { variety_id: id('v'), crop_id: crop.crop_id, variety_code: body.variety_code, variety_name: body.variety_name, confidence_level: body.confidence_level, review_status: body.review_status, attributes: body.attributes, source_note: null }
        fake.varieties.push(v)
        return json(route, 201, v)
      }
    }
    if ((m = /^\/crops\/([^/]+)$/.exec(path))) {
      const c = fake.crops.find((x) => x.crop_id === m![1])
      if (!c) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (method === 'GET') return json(route, 200, c)
      if (method === 'PATCH') {
        Object.assign(c, body)
        return json(route, 200, c)
      }
    }
    if ((m = /^\/varieties\/([^/]+)\/cancel$/.exec(path)) && method === 'POST') {
      const v = fake.varieties.find((x) => x.variety_id === m![1])
      if (!v) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      const e = needReason(body)
      if (e) return send(route, e)
      v.review_status = 'DEPRECATED'
      return json(route, 200, v)
    }
    if ((m = /^\/varieties\/([^/]+)$/.exec(path)) && method === 'PATCH') {
      const v = fake.varieties.find((x) => x.variety_id === m![1])
      if (!v) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (v.review_status === 'DEPRECATED') return send(route, err(409, 'INVALID_STATE_TRANSITION', '사용 종료된 품종은 수정할 수 없습니다.'))
      Object.assign(v, body)
      return json(route, 200, v)
    }

    // ---- work codes
    if (path === '/work-codes' && method === 'GET') return json(route, 200, { items: fake.workCodes.filter((w) => q.get('selectable') !== 'true' || w.is_active) })
    if (path === '/work-codes' && method === 'POST') {
      if (fake.workCodes.some((w) => w.work_code === body.work_code)) return send(route, fieldErr('work_code', 'duplicate', '이미 등록된 값입니다'))
      const w = { work_code_id: id('w'), work_code: body.work_code, work_area_detail_id: body.work_area_detail_id, growth_stage_detail_id: body.growth_stage_detail_id, work_name: body.work_name, is_active: true }
      fake.workCodes.push(w)
      return json(route, 201, w)
    }
    if ((m = /^\/work-codes\/([^/]+)$/.exec(path)) && method === 'PATCH') {
      const w = fake.workCodes.find((x) => x.work_code_id === m![1])
      if (!w) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      if (body.is_active === false) {
        const e = needReason(body)
        if (e) return send(route, e)
      }
      const { reason: _r, ...rest } = body
      Object.assign(w, rest)
      return json(route, 200, w)
    }

    // ---- data sources (Core GET/POST; since WO-427 the Extended fields usage_scope / checked_at / restriction_note are stored and PATCH re-checks a source, FR-DATASRC-01)
    if (path === '/data-sources' && method === 'GET') return json(route, 200, { items: fake.sources })
    if (path === '/data-sources' && method === 'POST') {
      if (!body.source_org || !body.source_name || !body.source_url || !body.license_type) return send(route, fieldErr('source_url', 'required', '필수 입력입니다'))
      const s = { source_id: id('s'), source_org: body.source_org, source_name: body.source_name, source_url: body.source_url, license_type: body.license_type, usage_scope: body.usage_scope ?? null, checked_at: body.checked_at ?? null, restriction_note: body.restriction_note ?? null, review_status: body.review_status ?? 'PENDING_REVIEW' }
      fake.sources.push(s)
      return json(route, 201, s)
    }
    if ((m = /^\/data-sources\/([^/]+)$/.exec(path)) && method === 'PATCH') {
      const s = fake.sources.find((x) => x.source_id === m![1])
      if (!s) return send(route, err(404, 'NOT_FOUND', '대상을 찾을 수 없습니다'))
      const e = needReason(body)
      if (e) return send(route, e)
      const { reason: _r, ...rest } = body
      Object.assign(s, rest)
      return json(route, 200, s)
    }
    return send(route, err(404, 'NOT_FOUND', 'fake: no such endpoint'))
  }

  for (const p of ['code-categories', 'code-details', 'crops', 'varieties', 'work-codes', 'data-sources']) {
    await page.route(`**/api/v1/${p}**`, handler)
  }
  return fake
}
