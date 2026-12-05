// @trace FR-DATASRC-02 FR-RISK-01
// TC-NFR-DATASRC-01-01(E2E) screen half (WO-505): every screen that shows external data shows its source and review status, always (on load, with no click, never folded, never aria-hidden).
// API half: tests/nfr/e2e_api/test_datasource_and_ai_surfaces.py (every market-risk response has the `source` object with review_status). Same TC-ID in both JUnit files: worst result wins.
// MOCK MODE: faked API (market_risk/support/fakeRisk.ts). Inventory of screens: SCR-MASTER-04 (registry list + detail), SCR-RISK-01 (list rows, detail, create form once a source is picked, correction form),
// SCR-RISK-M-01 (alert detail). The inventory is cross-checked against the frontend source: only these components touch a source object, and all of them use the shared SourceBadge.
import { test, expect, type Locator } from '@playwright/test'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { R_HIGH, S_PEND } from '../market_risk/support/fakeRisk'
import { LIST, SOURCES, badges, detail, enter, f, form, list, listReady, mobileUrl, openRow, region } from '../market_risk/support/helpers'

const STATUS = /(검토 대기|제한 사용|사용 가능|사용 금지)$/

async function shown(scope: Locator, expected: number) {
  await expect(badges(scope)).toHaveCount(expected)
  for (let i = 0; i < expected; i++) {
    const b = badges(scope).nth(i)
    await expect(b).toBeVisible()
    await expect(b).toHaveText(STATUS) // the review status is TEXT, not only a colour
    await expect(b).toHaveText(/ · .+ · /) // source name · license · status
    expect(await b.evaluate((el) => el.closest('details:not([open]), [hidden], [aria-hidden="true"]') === null)).toBe(true)
  }
}

test.describe('NFR-DATASRC-01 외부데이터 사용 화면 전수', () => {
  test('TC-NFR-DATASRC-01-01-E2E: SCR-RISK-01 — 목록 모든 행·상세·정정 폼·등록 폼(출처 선택 후)', async ({ page }) => {
    await enter(page, LIST)
    await listReady(page)
    await shown(list(page), 4)
    await openRow(page, '2027-09-20')
    await shown(detail(page), 1)
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    await shown(page.getByRole('form', { name: '시장위험 기록 정정' }), 1)
    await page.getByRole('form', { name: '시장위험 기록 정정' }).getByRole('button', { name: '취소', exact: true }).click()
    await page.getByRole('button', { name: '시장위험 기록', exact: true }).click()
    await f(page, '가격 출처').selectOption(S_PEND)
    await shown(form(page), 1)
    await expect(form(page)).toContainText(/검토 대기/)
  })

  test('TC-NFR-DATASRC-01-01-E2E: SCR-RISK-M-01 — 읽기 전용 알림 상세에서도 접힘 없이', async ({ page }) => {
    await enter(page, mobileUrl(R_HIGH))
    await expect(region(page, '가격 출처')).toBeVisible()
    await shown(page.locator('main'), 1)
  })

  test('TC-NFR-DATASRC-01-01-E2E: SCR-MASTER-04 — 레지스트리 목록 모든 행과 상세에 출처·검토 상태', async ({ page }) => {
    await enter(page, SOURCES, 'SYS_ADMIN')
    const table = page.getByRole('region', { name: '데이터 소스 목록', exact: true })
    await expect(table.getByRole('row')).toHaveCount(5)
    await shown(table, 4)
    await table.getByRole('row', { name: /병해충 예찰 DB/ }).getByRole('button').click()
    await shown(page.getByRole('region', { name: '데이터 소스 상세', exact: true }), 1)
  })

  test('TC-NFR-DATASRC-01-01-E2E: 화면 소스 전수 — 출처 객체를 그리는 컴포넌트는 SourceBadge 를 쓰고, 목록 밖의 화면은 외부데이터를 그리지 않는다', async () => {
    const root = join(process.cwd(), 'src')
    const vue: string[] = []
    const walk = (dir: string) => {
      for (const name of readdirSync(dir)) {
        const p = join(dir, name)
        if (statSync(p).isDirectory()) walk(p)
        else if (p.endsWith('.vue')) vue.push(p)
      }
    }
    walk(root)
    const rel = (p: string) => p.replace(/\\/g, '/').split('/src/')[1]
    const usesSource = vue.filter((p) => /source_name|license_type|price_source_id|usage_scope|data_source|DataSource\b|source_org/.test(readFileSync(p, 'utf8')))
    // inventory: where a data-source object (name, license, usage scope, id) is read. 'review_status' alone is NOT a marker: crop cycles (variety code review),
    // AI advice and quality grade changes have their own review states that are not external data (recorded in RESULT-WO-505).
    const files = usesSource.map(rel).sort()
    // every one of them is either the badge itself, or the registry / risk screens, or a component that renders SourceBadge
    for (const p of usesSource) {
      const src = readFileSync(p, 'utf8')
      const ok = p.endsWith('SourceBadge.vue') || /SourceBadge/.test(src) || /features\/(master|market_risk)\//.test(rel(p).replace(/^/, 'features/').replace('features/features/', 'features/'))
      expect(ok, `${rel(p)} reads a data source without SourceBadge`).toBe(true)
    }
    // screens outside master/market_risk never read a data source (so no other screen shows external data without a badge)
    const outside = files.filter((x) => !/^features\/(master|market_risk)\//.test(x) && !x.startsWith('components/'))
    expect(outside, `unexpected screens that read a data source: ${outside.join(', ')}`).toEqual([])
    const badge = readFileSync(vue.find((p) => p.endsWith('SourceBadge.vue'))!, 'utf8')
    for (const needle of ['review', 'license']) expect(badge.toLowerCase()).toContain(needle)
  })
})
