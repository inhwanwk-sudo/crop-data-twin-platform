// @trace FR-MENU-01
// Form rules for SCR-MENU-01. Field names are the API field names of nav_menu (screen spec = API spec 14.2).

export type MenuKind = 'group' | 'child'

export interface MenuForm {
  kind: MenuKind
  parent_id: string
  menu_key: string
  icon: string
  screen_prefix: string
  /** Text so that "" and "1.5" can be reported; converted to an integer on submit. */
  sort_order: string
  permission_code: string
}

export type FormErrors = Partial<Record<keyof MenuForm, string>>

/** ADR-0040: {도메인코드}_{동작}; same pattern the API validates. */
export const PERMISSION_CODE_RE = /^[A-Z0-9]+(_[A-Z0-9]+)+$/

export function emptyForm(kind: MenuKind): MenuForm {
  return { kind, parent_id: '', menu_key: '', icon: '', screen_prefix: '', sort_order: '', permission_code: '' }
}

export function validateForm(f: MenuForm): FormErrors {
  const e: FormErrors = {}
  if (f.kind === 'child' && f.parent_id.trim() === '') e.parent_id = '소속 그룹을 선택해 주세요.'
  if (f.menu_key.trim() === '') e.menu_key = f.kind === 'group' ? '그룹명을 입력해 주세요.' : '하위메뉴명을 입력해 주세요.'
  if (f.sort_order.trim() === '') e.sort_order = '정렬순서를 입력해 주세요.'
  else if (!/^-?\d+$/.test(f.sort_order.trim())) e.sort_order = '정렬순서는 정수로 입력해 주세요.'
  if (f.kind === 'child' && f.permission_code.trim() !== '' && !PERMISSION_CODE_RE.test(f.permission_code.trim())) {
    e.permission_code = 'Permission 코드는 대문자와 밑줄(예: NAV_MENU_MANAGE) 형식이어야 합니다.'
  }
  return e
}

const opt = (v: string) => (v.trim() === '' ? undefined : v.trim())

export interface CreateBody {
  parent_id?: string
  menu_key: string
  icon?: string
  screen_prefix?: string
  sort_order: number
  permission_code?: string
}

/** Group: no screen_prefix/parent_id. Child: no icon (DDL 12 CHECK; the API answers 400 otherwise). */
export function buildCreateBody(f: MenuForm): CreateBody {
  const body: CreateBody = { menu_key: f.menu_key.trim(), sort_order: Number(f.sort_order.trim()) }
  if (f.kind === 'group') {
    const icon = opt(f.icon)
    if (icon) body.icon = icon
  } else {
    body.parent_id = f.parent_id
    const sp = opt(f.screen_prefix)
    if (sp) body.screen_prefix = sp
    const pc = opt(f.permission_code)
    if (pc) body.permission_code = pc
  }
  return body
}

export interface MenuRecord {
  menu_key: string
  icon: string | null
  screen_prefix: string | null
  sort_order: number
  permission_code: string | null
}

export type PatchBody = Partial<{
  menu_key: string
  icon: string | null
  screen_prefix: string | null
  sort_order: number
  permission_code: string | null
}>

/** PATCH carries only changed fields; an emptied optional field becomes null; parent_id is never sent. */
export function buildPatchBody(before: MenuRecord, f: MenuForm): PatchBody {
  const out: PatchBody = {}
  if (f.menu_key.trim() !== before.menu_key) out.menu_key = f.menu_key.trim()
  const so = Number(f.sort_order.trim())
  if (so !== before.sort_order) out.sort_order = so
  const optional = f.kind === 'group' ? (['icon'] as const) : (['screen_prefix', 'permission_code'] as const)
  for (const k of optional) {
    const next = opt(f[k]) ?? null
    if (next !== (before[k] ?? null)) out[k] = next
  }
  return out
}
