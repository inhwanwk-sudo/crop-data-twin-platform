// @trace FR-MENU-01 (unit level; the case-bound E2E tests are in tests/frontend/e2e/menu)
import { parseNavTree, visibleTree, type NavGroup } from '@/shell/navTree'

const item = (o: Record<string, unknown>) => ({
  nav_menu_id: 'i', parent_id: null, menu_key: 'x', icon: null, screen_prefix: null, sort_order: 0,
  is_active: true, permission_code: null, deactivated_at: null, children: [], ...o,
})

describe('parseNavTree', () => {
  it('keeps the API field names and sorts by sort_order then name', () => {
    const t = parseNavTree({ items: [item({ menu_key: 'B', sort_order: 2 }), item({ menu_key: 'A', sort_order: 1, children: [item({ menu_key: 'c2', sort_order: 2, screen_prefix: 'SCR-B' }), item({ menu_key: 'c1', sort_order: 1, screen_prefix: 'SCR-A' })] })] })
    expect(t.map((g) => g.menu_key)).toEqual(['A', 'B'])
    expect(t[0].children.map((c) => c.menu_key)).toEqual(['c1', 'c2'])
  })
  it('drops deactivated entries even if the server sent them', () => {
    const t = parseNavTree({ items: [item({ menu_key: 'A', children: [item({ menu_key: 'gone', is_active: false }), item({ menu_key: 'gone2', deactivated_at: '2026-01-01' }), item({ menu_key: 'ok' })] }), item({ menu_key: 'off', is_active: false })] })
    expect(t.map((g) => g.menu_key)).toEqual(['A'])
    expect(t[0].children.map((c) => c.menu_key)).toEqual(['ok'])
  })
  it('rejects a malformed body instead of rendering garbage', () => {
    expect(() => parseNavTree({ items: 'nope' })).toThrow()
    expect(() => parseNavTree(null)).toThrow()
  })
})

describe('visibleTree', () => {
  const tree = (): NavGroup[] =>
    parseNavTree({ items: [
      item({ menu_key: 'G1', children: [item({ menu_key: 'open', screen_prefix: 'SCR-OPEN' }), item({ menu_key: 'coded', screen_prefix: 'SCR-CODED', permission_code: 'AUTH_ROLE_GRANT' })] }),
      item({ menu_key: 'G2', children: [item({ menu_key: 'routeGated', screen_prefix: 'SCR-GATED' })] }),
      item({ menu_key: 'G3', children: [] }),
    ] })
  const none = { can: () => false, target: (p: string) => (p === 'SCR-GATED' ? { path: '/g', permission: 'NAV_MENU_MANAGE' } : p === 'SCR-OPEN' ? { path: '/o' } : undefined) }
  it('hides entries whose permission_code or route permission the user lacks', () => {
    const v = visibleTree(tree(), none)
    expect(v.map((g) => g.menu_key)).toEqual(['G1', 'G3'])
    expect(v[0].children.map((c) => c.menu_key)).toEqual(['open'])
  })
  it('hides a group when every child was filtered out, but keeps a group that never had children', () => {
    const v = visibleTree(tree(), none)
    expect(v.find((g) => g.menu_key === 'G2')).toBeUndefined()
    expect(v.find((g) => g.menu_key === 'G3')).toBeDefined()
  })
  it('shows everything the user may use, linking only screens that exist', () => {
    const v = visibleTree(tree(), { can: () => true, target: none.target })
    expect(v.map((g) => g.menu_key)).toEqual(['G1', 'G2', 'G3'])
    expect(v[0].children.map((c) => [c.menu_key, c.path ?? null])).toEqual([['coded', null], ['open', '/o']])
  })
})

// WO-428 (RESULT-WO-421 / 422 section 6): a user whose active roles are all FIELD_WORKER does not see the PC screens SCR-PEST and SCR-GROW
// (their field screens are SCR-PEST-M-01 / SCR-GROW-M-01, reached from the mobile home). Every other leaf and every other rule is unchanged.
describe('visibleTree - field-worker-only exclusion (WO-428)', () => {
  const tree = (): NavGroup[] =>
    parseNavTree({ items: [
      item({ menu_key: 'G1', children: [item({ menu_key: 'pest', screen_prefix: 'SCR-PEST' }), item({ menu_key: 'grow', screen_prefix: 'SCR-GROW' }), item({ menu_key: 'disaster', screen_prefix: 'SCR-DISASTER' })] }),
      item({ menu_key: 'G2', children: [item({ menu_key: 'pest2', screen_prefix: 'SCR-PEST' })] }),
    ] })
  const ctx = (fieldWorkerOnly?: boolean) => ({ can: () => true, target: (p: string) => ({ path: `/${p}` }), fieldWorkerOnly })
  it('hides SCR-PEST and SCR-GROW (and a group left empty) only when fieldWorkerOnly is set', () => {
    const v = visibleTree(tree(), ctx(true))
    expect(v.map((g) => g.menu_key)).toEqual(['G1'])
    expect(v[0].children.map((c) => c.menu_key)).toEqual(['disaster'])
  })
  it('keeps everything when the flag is false or absent (managers, consultants, mixed roles)', () => {
    for (const flag of [false, undefined]) {
      const v = visibleTree(tree(), ctx(flag))
      expect(v.map((g) => g.menu_key)).toEqual(['G1', 'G2'])
      expect(v[0].children.map((c) => c.menu_key).sort()).toEqual(['disaster', 'grow', 'pest'])
    }
  })
})

