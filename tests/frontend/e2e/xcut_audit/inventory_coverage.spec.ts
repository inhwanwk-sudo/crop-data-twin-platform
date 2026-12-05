// @trace FR-AUTH-05 FR-AUTH-25
// WO-502 inventory coverage: the inventory table (support/inventory.ts) must list all 59 SCR of the W5 baseline, every route of the router, every
// correction / cancel / end endpoint the frontend calls, and every proof / driver it points to must exist. The static R1 sweep reads the Vue sources
// and lists every button-like element whose label carries the word 삭제; only the allow list below (with its reason) may. Writes
// reports/w5_screen_inventory.json (the WO-502 inventory deliverable). Runs in node (reads sources); no browser needed.
import { test, expect } from '@playwright/test'
import { DRIVERS } from './support/drivers'
import { INVENTORY } from './support/inventory'

declare const process: { cwd(): string }

// Spec Core v1.33 §1 (42 incl. the retired SCR-ACCOUNT-02) + Extended v1.15 §1 (16) + SCR-MENU-01 (spec appendix, FR-MENU-01) = 59.
const EXPECTED_SCR = [
  'SCR-COMMON-01', 'SCR-HOME-PC-01', 'SCR-HOME-M-01', 'SCR-NOTIF-01', 'SCR-NOTIF-M-02', 'SCR-MASTER-01', 'SCR-MASTER-02', 'SCR-MASTER-03', 'SCR-MASTER-04', 'SCR-MASTER-05',
  'SCR-FIELD-01', 'SCR-FIELD-02', 'SCR-CYCLE-01', 'SCR-CYCLE-02', 'SCR-PLAN-01', 'SCR-PLAN-02', 'SCR-WORK-M-01', 'SCR-WORK-M-02', 'SCR-WORK-01', 'SCR-WORK-02',
  'SCR-MATERIAL-01', 'SCR-LABOR-01', 'SCR-EQUIP-01', 'SCR-COST-01', 'SCR-COST-02', 'SCR-HARV-M-01', 'SCR-HARV-01', 'SCR-SALE-01', 'SCR-SALE-02', 'SCR-SALE-03',
  'SCR-SETTLE-01', 'SCR-SETTLE-02', 'SCR-PROFIT-01', 'SCR-ACCOUNT-01', 'SCR-ACCOUNT-02', 'SCR-ACCOUNT-03', 'SCR-ACCOUNT-04', 'SCR-AUTHROLE-01', 'SCR-CLOSE-01', 'SCR-CLOSE-02',
  'SCR-ACCOUNT-05', 'SCR-ACCOUNT-06', 'SCR-MENU-01',
  'SCR-GROW-M-01', 'SCR-GROW-01', 'SCR-GROW-02', 'SCR-PEST-M-01', 'SCR-PEST-01', 'SCR-PEST-02', 'SCR-DISASTER-M-01', 'SCR-DISASTER-01', 'SCR-QUAL-01', 'SCR-QUAL-02',
  'SCR-STORE-01', 'SCR-STORE-02', 'SCR-STORE-M-01', 'SCR-STORE-03', 'SCR-RISK-01', 'SCR-RISK-M-01',
]

/** R1 allow list: label with 삭제 -> reason. WO-439: empty — the draft-row buttons of SCR-WORK-M-01 are now '행 제거', so no interactive label may carry the word. */
const R1_ALLOW: Array<{ file: RegExp; label: RegExp; reason: string }> = []

const root = () => process.cwd().replace(/\\/g, '/').replace(/\/frontend$/, '')

async function fsApi() {
  // @ts-ignore node builtin (the test tsconfig carries no node types, see WO-437/505 notes)
  const fs = (await import('node:fs')) as { readdirSync(p: string, o: { withFileTypes: true }): Array<{ name: string; isDirectory(): boolean }>; readFileSync(p: string, e: 'utf8'): string; existsSync(p: string): boolean; mkdirSync(p: string, o: { recursive: true }): void; writeFileSync(p: string, d: string): void }
  const walk = (dir: string, out: string[] = []): string[] => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
      const p = `${dir}/${e.name}`
      if (e.isDirectory()) walk(p, out)
      else out.push(p)
    }
    return out
  }
  return { fs, walk }
}

const norm = (p: string) => p.replace(/^\/farm-businesses\/\{[^}]*\}/, '{}').replace(/\$\{[^}]*\}/g, '{}').replace(/\{[^}]*\}/g, '{}').replace(/\?.*$/, '')

test.describe('WO-502 inventory coverage', () => {
  test('인벤토리: SCR 59개 전수, 중복 없음, 동작 없는 화면은 사유 기재, driver·proof 연결', async () => {
    const ids = INVENTORY.map((s) => s.scr)
    expect(new Set(ids).size, 'no duplicates').toBe(ids.length)
    expect(ids.slice().sort()).toEqual(EXPECTED_SCR.slice().sort())
    expect(ids).toHaveLength(59)
    const driverIds = new Set(DRIVERS.map((d) => d.id))
    const { fs } = await fsApi()
    for (const s of INVENTORY) {
      if (s.actions.length === 0) expect(s.none, `${s.scr} needs the reason for "동작 없음"`).toBeTruthy()
      for (const a of s.actions) {
        expect(a.label, 'R1 inventory label').not.toMatch(/삭제/) // WO-439: no exemption left
        if (a.driver) expect(driverIds.has(a.driver), `${s.scr}/${a.label}: unknown driver ${a.driver}`).toBe(true)
        else if (a.proof) expect(fs.existsSync(`${root()}/tests/frontend/e2e/${a.proof}`), `${s.scr}/${a.label}: proof file ${a.proof}`).toBe(true)
        else expect(a.kind === 'state' || a.kind === 'release' || a.reason === 'none', `${s.scr}/${a.label}: needs a driver or a proof`).toBe(true)
        if (a.kind === 'cancel' || a.kind === 'end' || a.kind === 'correct') expect(['required', 'optional'], `${s.scr}/${a.label}: reason mode`).toContain(a.reason)
      }
    }
    for (const d of DRIVERS) for (const scr of d.scr) expect(ids, `driver ${d.id}`).toContain(scr)
  })

  test('인벤토리: 라우터의 screenPrefix와 프런트가 호출하는 정정·취소·종료·회수·반려 엔드포인트가 모두 인벤토리에 있다', async () => {
    const { fs, walk } = await fsApi()
    const base = `${root()}/frontend/src/features`
    const files = walk(base)
    const prefixes = new Set<string>()
    for (const f of files.filter((x) => x.endsWith('/routes.ts'))) for (const m of fs.readFileSync(f, 'utf8').matchAll(/screenPrefix:\s*'([^']+)'/g)) prefixes.add(m[1])
    const known = INVENTORY.map((s) => s.scr)
    for (const p of prefixes) expect(known.some((k) => k === p || k.startsWith(p + '-') || p.startsWith(k + '-')), `router prefix ${p} has no inventory screen`).toBe(true)

    const inv = new Set(INVENTORY.flatMap((s) => s.actions.map((a) => norm(a.api))))
    const found: string[] = []
    for (const f of files.filter((x) => /\/api\.ts$|correctionApi\.ts$/.test(x))) {
      const src = fs.readFileSync(f, 'utf8')
      for (const m of src.matchAll(/\.(post|put|patch|delete)(?:<[^>]*>)?\(\s*[`']([^`']+)[`']|\.request\(\s*'(DELETE)',\s*`([^`]+)`/g)) {
        const path = norm(m[2] ?? m[4] ?? '')
        if (/(cancel|\/end$|revoke|deactivate|reject|decline|reopen|resolve-conflict|transitions|reassign|review|push-subscriptions\/\{\})/.test(path) || m[1] === 'patch' || m[3] === 'DELETE') found.push(path)
      }
    }
    const missing = [...new Set(found)].filter((p) => !inv.has(p) && !/^\/me\/notifications|^\/farm-businesses\/\{\}$|^\/auth\//.test(p) && ![...inv].some((i) => i === p || i.replace(/\{\}/g, '') === p.replace(/\{\}/g, '')))
    expect(missing, 'endpoints that exist in the frontend but not in the inventory').toEqual([])
  })

  test('R1 정적 점검: 버튼·링크·메뉴 라벨의 "삭제"는 허용 항목 0건이다(WO-439: 초안 행 버튼은 행 제거)', async () => {
    const { fs, walk } = await fsApi()
    const vue = walk(`${root()}/frontend/src`).filter((f) => f.endsWith('.vue'))
    const hits: Array<{ file: string; line: number; text: string; allowed: string | null }> = []
    for (const f of vue) {
      const lines = fs.readFileSync(f, 'utf8').split('\n')
      lines.forEach((line, i) => {
        if (!/삭제/.test(line)) return
        const t = line.trim()
        // prose (hints, notes, comments, lead texts) is allowed to say "삭제가 아닙니다"; interactive labels are not
        const interactive = /<(BaseButton|button|a|RouterLink|router-link)\b[^>]*>[^<]*삭제|aria-label="[^"]*삭제|:aria-label="`[^`]*삭제|title="[^"]*삭제|>\s*삭제\s*</.test(t) || /^\s*삭제\s*<\/(BaseButton|button)>/.test(t)
        if (!interactive) return
        const rel = f.replace(`${root()}/`, '')
        const allow = R1_ALLOW.find((r) => r.file.test(f) && r.label.test(t))
        hits.push({ file: rel, line: i + 1, text: t.slice(0, 140), allowed: allow?.reason ?? null })
      })
    }
    test.info().annotations.push({ type: 'R1 labels with 삭제', description: JSON.stringify(hits.map((h) => `${h.file}:${h.line}${h.allowed ? ' (allowed)' : ' (VIOLATION)'}`)) })
    expect(R1_ALLOW, 'R1 allow list is empty').toEqual([])
    expect(hits, 'R1: no interactive label carries 삭제 (allowed 0)').toEqual([])
  })

  test('산출물: reports/w5_screen_inventory.json 기록', async () => {
    const { fs } = await fsApi()
    const driverOf = new Map(DRIVERS.map((d) => [d.id, d]))
    const out = {
      work_order: 'WO-502',
      baseline: 'screen spec Core v1.33 + Extended v1.15 (59 SCR incl. retired SCR-ACCOUNT-02 and SCR-MENU-01)',
      screens: INVENTORY.map((s) => ({
        scr: s.scr,
        name: s.name,
        surface: s.surface,
        route: s.route,
        no_action_reason: s.none ?? null,
        actions: s.actions.map((a) => ({
          label: a.label,
          kind: a.kind,
          method: a.method,
          api: a.api,
          reason_input: a.reason,
          permission: a.perm,
          audited_by: a.driver ? `driver ${a.driver} (R1-R6${driverOf.get(a.driver)?.prep ? ', R7' : ''})` : a.proof ? `existing spec ${a.proof} (static entry)` : 'local only (no request)',
          note: a.note ?? null,
        })),
      })),
      totals: {
        screens: INVENTORY.length,
        screens_without_action: INVENTORY.filter((s) => s.actions.length === 0).length,
        actions: INVENTORY.reduce((n, s) => n + s.actions.length, 0),
        actions_with_driver: INVENTORY.reduce((n, s) => n + s.actions.filter((a) => a.driver).length, 0),
        drivers: DRIVERS.length,
      },
    }
    fs.mkdirSync(`${root()}/reports`, { recursive: true })
    fs.writeFileSync(`${root()}/reports/w5_screen_inventory.json`, JSON.stringify(out, null, 2) + '\n')
    expect(out.totals.screens).toBe(59)
  })
})
