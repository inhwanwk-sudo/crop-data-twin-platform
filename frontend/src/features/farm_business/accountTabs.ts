// @trace FR-AUTH-06 FR-AUTH-07 FR-CONSENT-01
// Extension point of SCR-ACCOUNT-01 (PD-32): other features add a tab to the account detail panel WITHOUT touching this feature.
// A feature creates `src/features/<name>/account-tabs.ts` and exports `default` (one tab or an array) or the named `accountTabs`:
//
//   export default { key: 'consent', label: '데이터 이용 동의', permission: 'CONSENT_VIEW', component: ConsentTab } satisfies AccountTab
//
// The component receives the props `{ farm: FarmBusiness }` (the selected account, API field names). `loader` (a dynamic import)
// may replace `component` for a lazy tab. `permission` is a Permission code: the tab is shown only when the user holds it in THAT
// account (UI convenience, the API still decides); omit it for a tab every viewer of the screen may see. Keys are unique and must
// not use a key the screen itself owns. Collected with import.meta.glob, in order of `order` then file path.
import type { Component } from 'vue'

export interface AccountTab {
  key: string
  label: string
  permission?: string
  order?: number
  component?: Component
  loader?: () => Promise<{ default: Component }>
}

/** Keys of the tabs SCR-ACCOUNT-01 owns itself. */
export const RESERVED_TAB_KEYS = ['info', 'verification', 'members'] as const

type TabModule = { default?: unknown; accountTabs?: unknown }

function asTab(v: unknown, file: string): AccountTab {
  if (typeof v !== 'object' || v === null || Array.isArray(v)) throw new Error(`${file}: an account tab must be an object {key, label, component}`)
  const t = v as Record<string, unknown>
  if (typeof t.key !== 'string' || t.key === '') throw new Error(`${file}: account tab needs a key`)
  if (typeof t.label !== 'string' || t.label.trim() === '') throw new Error(`${file}: account tab "${t.key}" needs a label`)
  if (t.permission !== undefined && typeof t.permission !== 'string') throw new Error(`${file}: account tab "${t.key}" permission must be a string`)
  if (t.component === undefined && typeof t.loader !== 'function') throw new Error(`${file}: account tab "${t.key}" needs a component (or a loader)`)
  return t as unknown as AccountTab
}

export function collectAccountTabs(
  modules: Record<string, TabModule> = import.meta.glob('../*/account-tabs.ts', { eager: true }) as Record<string, TabModule>,
): AccountTab[] {
  const out: Array<{ tab: AccountTab; file: string }> = []
  const seen = new Set<string>()
  for (const file of Object.keys(modules).sort()) {
    const m = modules[file]
    const exported = m.default ?? m.accountTabs
    if (exported === undefined) continue
    for (const raw of Array.isArray(exported) ? exported : [exported]) {
      const tab = asTab(raw, file)
      if ((RESERVED_TAB_KEYS as readonly string[]).includes(tab.key)) throw new Error(`${file}: account tab key "${tab.key}" is reserved by SCR-ACCOUNT-01`)
      if (seen.has(tab.key)) throw new Error(`${file}: account tab key "${tab.key}" is used twice`)
      seen.add(tab.key)
      out.push({ tab, file })
    }
  }
  return out.sort((a, b) => (a.tab.order ?? Number.MAX_SAFE_INTEGER) - (b.tab.order ?? Number.MAX_SAFE_INTEGER) || a.file.localeCompare(b.file)).map((x) => x.tab)
}

export function visibleAccountTabs(tabs: readonly AccountTab[], can: (permission: string) => boolean): AccountTab[] {
  return tabs.filter((t) => !t.permission || can(t.permission))
}
