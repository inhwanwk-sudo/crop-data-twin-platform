// @trace FR-MENU-01
// Accessibility sweep (WO-505 task 6; auxiliary gate, not a PRD NFR - ADR-0157 names axe-core): every screen that the Sidebar of each of the 7 roles reaches, plus the static mobile routes (/m/*),
// is opened against the REAL backend (throwaway schema, driver QA-WO-505-axe-real-driver.py) and checked with axe (wcag2a, 2aa, 21a, 21aa); serious/critical violations are collected
// into docs/orchestration/ops_checks/axe_sweep_<project>.json and make the test fail at the end of each role (the sweep itself never stops at the first screen).
// Not covered by design: routes with an id parameter (detail pages), correction/cancel dialogs (WO-502). Users arrive through E2E_USERS_JSON only.
import { test, expect, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { loginAs } from '../qa_w2_gate/support/realHelpers'
import { expandAllGroups, sidebar } from '../menu/support/helpers'

const ROLES = ['FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT', 'SYS_ADMIN']
const MOBILE_ROUTES = ['/m/home', '/m/work/new', '/m/work/mine', '/m/work/conflicts', '/m/pest/new', '/m/growth/new', '/m/disaster/new', '/m/harvest/new', '/m/storage/disposal/new', '/m/notifications/settings']
const OUT = join(process.cwd(), '..', 'docs', 'orchestration', 'ops_checks')

interface Hit { role: string; route: string; rule: string; impact: string; nodes: string[] }
const hits: Record<string, Hit[]> = {}
const visited: Record<string, Array<{ role: string; route: string; title: string }>> = {}

async function openInApp(page: Page, path: string) {
  await page.evaluate((p) => {
    window.history.pushState({}, '', p)
    window.dispatchEvent(new PopStateEvent('popstate', { state: {} }))
  }, path)
  await page.waitForLoadState('networkidle').catch(() => undefined)
  await page.waitForTimeout(400)
}

async function check(page: Page, project: string, role: string, route: string) {
  await openInApp(page, route)
  const title = (await page.locator('h1').first().textContent({ timeout: 3000 }).catch(() => '')) ?? ''
  const res = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  ;(visited[project] ??= []).push({ role, route, title: title.trim() })
  for (const v of res.violations)
    if (v.impact === 'serious' || v.impact === 'critical')
      (hits[project] ??= []).push({ role, route, rule: v.id, impact: String(v.impact), nodes: v.nodes.slice(0, 3).map((n) => n.target.join(' ')) })
}

test.describe.configure({ mode: 'serial' })
test.afterAll(async ({}, info) => {
  const project = info.project.name
  mkdirSync(OUT, { recursive: true })
  writeFileSync(join(OUT, `axe_sweep_${project}.json`), JSON.stringify({ project, visited: visited[project] ?? [], violations: hits[project] ?? [] }, null, 1), 'utf8')
})

for (const role of ROLES) {
  test(`LOCAL-A11Y: ${role} - Sidebar로 닿는 모든 화면 axe serious/critical 0`, async ({ page }, info) => {
    const project = info.project.name
    await loginAs(page, role, '/forbidden')
    await expandAllGroups(page)
    const hrefs = await sidebar(page).locator('li.nav-leaf a[href]').evaluateAll((as) => [...new Set(as.map((a) => (a as HTMLAnchorElement).getAttribute('href') ?? ''))].filter((h) => h.startsWith('/')))
    expect(hrefs.length).toBeGreaterThan(0)
    const before = (hits[project] ?? []).length
    for (const href of hrefs) await check(page, project, role, href)
    if (project === 'mobile-chromium' && (role === 'FIELD_WORKER' || role === 'FARM_OWNER')) for (const r of MOBILE_ROUTES) await check(page, project, role, r)
    const mine = (hits[project] ?? []).slice(before)
    expect(mine, JSON.stringify(mine)).toEqual([])
  })
}
