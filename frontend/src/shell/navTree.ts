// @trace FR-MENU-01 (ADR-0143/0144: the Sidebar is data from GET /nav-menu-items, never a hard-coded list)

/** Field names are the API names of `nav_menu` (API spec Core v1.26 section 14.2). */
export interface NavItem {
  nav_menu_id: string
  parent_id: string | null
  menu_key: string
  icon: string | null
  screen_prefix: string | null
  sort_order: number
  permission_code: string | null
  is_active?: boolean
  deactivated_at?: string | null
  created_at?: string
  updated_at?: string
}

export interface NavGroup extends NavItem {
  children: NavItem[]
}

/** A visible leaf: `path` is set only when a route for the screen prefix exists. */
export interface NavLeaf extends NavItem {
  path?: string
}
export interface VisibleGroup extends NavItem {
  children: NavLeaf[]
}

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

function asItem(v: unknown): NavItem {
  if (!isRecord(v) || typeof v.nav_menu_id !== 'string' || typeof v.menu_key !== 'string' || typeof v.sort_order !== 'number') {
    throw new Error('Unexpected nav-menu-items item')
  }
  const str = (x: unknown) => (typeof x === 'string' ? x : null)
  return {
    nav_menu_id: v.nav_menu_id,
    parent_id: str(v.parent_id),
    menu_key: v.menu_key,
    icon: str(v.icon),
    screen_prefix: str(v.screen_prefix),
    sort_order: v.sort_order,
    permission_code: str(v.permission_code),
    is_active: v.is_active !== false,
    deactivated_at: str(v.deactivated_at),
    created_at: str(v.created_at) ?? undefined,
    updated_at: str(v.updated_at) ?? undefined,
  }
}

const live = (i: NavItem) => i.is_active !== false && !i.deactivated_at
const bySort = (a: NavItem, b: NavItem) => a.sort_order - b.sort_order || a.menu_key.localeCompare(b.menu_key, 'ko')

/** Body of GET /nav-menu-items -> sorted tree. Deactivated entries are dropped even if the server sent them. */
export function parseNavTree(body: unknown): NavGroup[] {
  if (!isRecord(body) || !Array.isArray(body.items)) throw new Error('Unexpected nav-menu-items response')
  const groups: NavGroup[] = []
  for (const raw of body.items) {
    const g = asItem(raw)
    if (!live(g)) continue
    const kids = isRecord(raw) && Array.isArray(raw.children) ? raw.children.map(asItem).filter(live).sort(bySort) : []
    groups.push({ ...g, children: kids })
  }
  return groups.sort(bySort)
}

export interface VisibilityContext {
  /** Does the current user hold this permission code? */
  can: (permissionCode: string) => boolean
  /** The route registered for a screen prefix (route meta `screenPrefix`), if that screen is implemented. */
  target: (screenPrefix: string) => { path: string; permission?: string } | undefined
  /** WO-428: every active role of the user is FIELD_WORKER (the same test the PC guards of SCR-PEST / SCR-GROW use to send them to the mobile screens). */
  fieldWorkerOnly?: boolean
}

/** WO-428: PC screens a field-worker-only user does not get a menu entry for; their field screens are SCR-PEST-M-01 / SCR-GROW-M-01 (mobile home). */
export const FIELD_WORKER_ONLY_HIDDEN = new Set(['SCR-PEST', 'SCR-GROW'])

/**
 * Role-aware view of the tree (ADR-0031/0040: UI defense in depth, the API is the enforcement).
 * A leaf is hidden when its own `permission_code` or the permission of its implemented route is missing.
 * A group whose children were all hidden is hidden too; a group that never had children stays.
 */
export function visibleTree(groups: NavGroup[], ctx: VisibilityContext): VisibleGroup[] {
  const out: VisibleGroup[] = []
  for (const g of groups) {
    if (g.permission_code && !ctx.can(g.permission_code)) continue
    const leaves: NavLeaf[] = []
    for (const c of g.children) {
      if (c.permission_code && !ctx.can(c.permission_code)) continue
      if (ctx.fieldWorkerOnly && c.screen_prefix && FIELD_WORKER_ONLY_HIDDEN.has(c.screen_prefix)) continue
      const t = c.screen_prefix ? ctx.target(c.screen_prefix) : undefined
      if (t?.permission && !ctx.can(t.permission)) continue
      leaves.push({ ...c, path: t?.path })
    }
    if (g.children.length > 0 && leaves.length === 0) continue
    out.push({ ...g, children: leaves })
  }
  return out
}
