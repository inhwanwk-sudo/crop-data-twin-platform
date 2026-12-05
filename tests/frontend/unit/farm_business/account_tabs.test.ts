// @trace FR-AUTH-06 FR-AUTH-07 FR-CONSENT-01 (extension point of SCR-ACCOUNT-01; WO-115 adds the consent tab through it)
// `features/*/account-tabs.ts` is collected automatically. No TC- prefix: this claims no defined case.
import { describe, expect, it } from 'vitest'
import { collectAccountTabs, visibleAccountTabs, RESERVED_TAB_KEYS, type AccountTab } from '@/features/farm_business/accountTabs'

const Dummy = { name: 'Dummy', render: () => null }
const tab = (p: Partial<AccountTab> = {}): AccountTab => ({ key: 'consent', label: '데이터 이용 동의', permission: 'CONSENT_VIEW', component: Dummy, ...p })
const mods = (m: Record<string, unknown>) => Object.fromEntries(Object.entries(m).map(([k, v]) => [k, v])) as Record<string, { default?: unknown; accountTabs?: unknown }>

describe('collectAccountTabs', () => {
  it('reads a default-exported tab, an array, or the named export accountTabs, in file path order', () => {
    const out = collectAccountTabs(
      mods({
        '../../consent/account-tabs.ts': { default: tab() },
        '../../audit/account-tabs.ts': { default: [tab({ key: 'audit', label: '변경 이력', permission: undefined }), tab({ key: 'audit2', label: '변경 이력 2' })] },
        '../../zeta/account-tabs.ts': { accountTabs: [tab({ key: 'zeta', label: '제타' })] },
      }),
    )
    expect(out.map((t) => t.key)).toEqual(['audit', 'audit2', 'consent', 'zeta'])
  })
  it('an explicit order sorts before the path order', () => {
    const out = collectAccountTabs(mods({ '../../a/account-tabs.ts': { default: tab({ key: 'a', label: 'A' }) }, '../../b/account-tabs.ts': { default: tab({ key: 'b', label: 'B', order: 1 }) } }))
    expect(out.map((t) => t.key)).toEqual(['b', 'a'])
  })
  it('collects nothing when no feature exports tabs', () => {
    expect(collectAccountTabs(mods({}))).toEqual([])
  })
  it('rejects a tab key that is reserved by the screen or used twice', () => {
    for (const k of RESERVED_TAB_KEYS) {
      expect(() => collectAccountTabs(mods({ '../../x/account-tabs.ts': { default: tab({ key: k }) } }))).toThrow(/reserved/)
    }
    expect(() => collectAccountTabs(mods({ '../../a/account-tabs.ts': { default: tab() }, '../../b/account-tabs.ts': { default: tab() } }))).toThrow(/twice|duplicate/i)
  })
  it('rejects a malformed export (no key, no label, neither component nor loader)', () => {
    expect(() => collectAccountTabs(mods({ '../../x/account-tabs.ts': { default: { label: 'x', component: Dummy } } }))).toThrow(/key/)
    expect(() => collectAccountTabs(mods({ '../../x/account-tabs.ts': { default: tab({ label: '' }) } }))).toThrow(/label/)
    expect(() => collectAccountTabs(mods({ '../../x/account-tabs.ts': { default: tab({ component: undefined }) } }))).toThrow(/component/)
    expect(() => collectAccountTabs(mods({ '../../x/account-tabs.ts': { default: 5 } }))).toThrow()
  })
  it('accepts a lazy loader instead of a component', () => {
    const out = collectAccountTabs(mods({ '../../x/account-tabs.ts': { default: tab({ component: undefined, loader: () => Promise.resolve({ default: Dummy }) }) } }))
    expect(out).toHaveLength(1)
  })
})

describe('visibleAccountTabs', () => {
  const tabs = [tab(), tab({ key: 'open', label: '공개', permission: undefined })]
  it('a tab with a permission is shown only when the user holds it; one without is always shown', () => {
    expect(visibleAccountTabs(tabs, () => false).map((t) => t.key)).toEqual(['open'])
    expect(visibleAccountTabs(tabs, (c) => c === 'CONSENT_VIEW').map((t) => t.key)).toEqual(['consent', 'open'])
  })
})
