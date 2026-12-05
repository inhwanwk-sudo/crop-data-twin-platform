// @trace FR-MENU-01
import { validateForm, buildCreateBody, buildPatchBody, type MenuForm } from '@/features/menu/rules'

const base = (o: Partial<MenuForm> = {}): MenuForm => ({ kind: 'child', parent_id: 'g1', menu_key: 'n', icon: '', screen_prefix: '', sort_order: '1', permission_code: '', ...o })

describe('validateForm', () => {
  it('requires a name, an integer sort order and (for sub-menus) a parent group', () => {
    const e = validateForm(base({ menu_key: ' ', sort_order: '', parent_id: '' }))
    expect(Object.keys(e).sort()).toEqual(['menu_key', 'parent_id', 'sort_order'])
  })
  it('rejects non-integer sort order and bad permission codes (ADR-0040 DOMAIN_ACTION)', () => {
    expect(validateForm(base({ sort_order: '1.5' })).sort_order).toBeTruthy()
    expect(validateForm(base({ sort_order: 'a' })).sort_order).toBeTruthy()
    expect(validateForm(base({ permission_code: 'lower_case' })).permission_code).toBeTruthy()
    expect(validateForm(base({ permission_code: 'NAV_MENU_MANAGE' }))).toEqual({})
  })
  it('does not ask a group for a parent', () => {
    expect(validateForm(base({ kind: 'group', parent_id: '', icon: '⭐' }))).toEqual({})
  })
})

describe('request bodies use the API field names', () => {
  it('group POST carries icon and no screen_prefix/parent_id; empty optionals are omitted', () => {
    expect(buildCreateBody(base({ kind: 'group', parent_id: '', menu_key: ' 그룹 ', icon: '⭐', screen_prefix: 'SCR-X', sort_order: '3' }))).toEqual({ menu_key: '그룹', icon: '⭐', sort_order: 3 })
  })
  it('child POST carries parent_id, screen_prefix, permission_code and no icon', () => {
    expect(buildCreateBody(base({ icon: '⭐', screen_prefix: 'SCR-X', permission_code: 'A_B' }))).toEqual({ parent_id: 'g1', menu_key: 'n', screen_prefix: 'SCR-X', sort_order: 1, permission_code: 'A_B' })
  })
  it('PATCH sends only changed fields and never parent_id', () => {
    const before = { menu_key: 'n', icon: null, screen_prefix: 'SCR-X', sort_order: 1, permission_code: null }
    expect(buildPatchBody(before, base({ screen_prefix: 'SCR-X', sort_order: '2' }))).toEqual({ sort_order: 2 })
    expect(buildPatchBody(before, base({ screen_prefix: 'SCR-X' }))).toEqual({})
  })
})

describe('PATCH clears an emptied optional field with null', () => {
  it('sends null for a removed permission_code / screen_prefix (child) and icon (group)', () => {
    const before = { menu_key: 'n', icon: '⭐', screen_prefix: 'SCR-X', sort_order: 1, permission_code: 'A_B' }
    expect(buildPatchBody(before, base({ screen_prefix: '', permission_code: '' }))).toEqual({ screen_prefix: null, permission_code: null })
    expect(buildPatchBody(before, base({ kind: 'group', icon: '' }))).toEqual({ icon: null })
  })
})
