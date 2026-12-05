// @trace FR-DATASRC-02
// NFR-DATASRC-01 (WO-427 dedicated proof; the release-gate case row NFR-DATASRC-01-01 belongs to qa / W5): a screen that shows external data shows its source badge (name, license,
// review status) ALWAYS - on load, with no click needed, never folded into a <details>, never hidden. Screens that use external data in this release: SCR-RISK-01 (list rows, detail panel,
// registration form once a source is chosen, correction form), SCR-RISK-M-01 (alert detail) and the registry SCR-MASTER-04 itself (list rows, detail panel). MOCK MODE (support/fakeRisk.ts).
import { test, expect, type Locator } from '@playwright/test'
import { R_HIGH, R_LOW, S_PEND } from './support/fakeRisk'
import { LIST, SOURCES, badges, detail, enter, f, form, list, listReady, mobileUrl, openForm, openRow, region } from './support/helpers'

/** Every badge is visible, has text with its status, and sits in no collapsed container and no aria-hidden branch. */
async function expectAlwaysShown(scope: Locator, expected: number) {
  await expect(badges(scope)).toHaveCount(expected)
  for (let i = 0; i < expected; i++) {
    const b = badges(scope).nth(i)
    await expect(b).toBeVisible()
    await expect(b).toHaveText(/ · .+ · (검토 대기|제한 사용|사용 가능|사용 금지)$/)
    expect(await b.evaluate((el) => el.closest('details, [hidden], [aria-hidden="true"]') === null)).toBe(true)
  }
}

test.describe('NFR-DATASRC-01 외부데이터 사용 화면 전수 출처 배지', () => {
  test('SCR-RISK-01: 목록 모든 행·상세·등록 폼(출처 선택 후)·정정 폼에 배지가 상시 보인다', async ({ page }) => {
    await enter(page, LIST)
    await listReady(page)
    await expectAlwaysShown(list(page), 4) // one per row, with no interaction
    await openRow(page, '2027-09-20')
    await expectAlwaysShown(detail(page), 1)
    await expect(badges(detail(page))).toHaveText('병해충 예찰 DB · 조건부 · 검토 대기')
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    await expectAlwaysShown(page.getByRole('form', { name: '시장위험 기록 정정' }), 1)
    await page.getByRole('form', { name: '시장위험 기록 정정' }).getByRole('button', { name: '취소', exact: true }).click()
    await page.getByRole('button', { name: '시장위험 기록', exact: true }).click()
    await expect(form(page)).toBeVisible()
    await expect(badges(form(page))).toHaveCount(0) // nothing chosen yet: no source, nothing to badge
    await f(page, '가격 출처').selectOption(S_PEND)
    await expectAlwaysShown(form(page), 1)
  })

  test('SCR-RISK-M-01: 알림 상세의 출처 배지는 읽기 전용 화면에서도 접힘 없이 보인다', async ({ page }) => {
    await enter(page, mobileUrl(R_HIGH))
    await expect(region(page, '가격 출처')).toBeVisible()
    await expectAlwaysShown(page.locator('main'), 1)
  })

  test('SCR-MASTER-04: 레지스트리 목록 모든 행과 상세 패널에 배지가 상시 보인다', async ({ page }) => {
    await enter(page, SOURCES, 'SYS_ADMIN')
    const table = page.getByRole('region', { name: '데이터 소스 목록', exact: true })
    await expect(table.getByRole('row')).toHaveCount(5)
    await expectAlwaysShown(table, 4)
    await table.getByRole('row', { name: /병해충 예찰 DB/ }).getByRole('button').click()
    await expectAlwaysShown(page.getByRole('region', { name: '데이터 소스 상세', exact: true }), 1)
  })

  test('한 기록이 출처 없이 저장돼 있어도(구 데이터) 배지 자리에 "출처 미연결"이 보인다', async ({ page }) => {
    await enter(page, mobileUrl(R_LOW), 'FARM_OWNER', undefined, (x) => {
      const r = x.risks.find((v) => v.risk_id === R_LOW)!
      r.price_source_id = '00000000-0000-4000-8000-00000000dead' // the server answers `source: null` for a source it does not know
    })
    await expect(region(page, '가격 출처')).toContainText('출처 미연결')
    await expect(region(page, '가격 출처')).toContainText('기상청 연계 시세') // the free-text source memo is still shown
  })
})

