// @trace FR-PEST-02 FR-PEST-03
// TC-NFR-PEST-01-01(E2E) screen half (WO-505): EVERY screen surface that shows an AI advice shows the fixed '참고용' banner, the confidence level (A/B/C), the disclaimer
// and the review status, above the advice text. The API half is tests/nfr/e2e_api/test_datasource_and_ai_surfaces.py; the same TC-ID in both JUnit files means the case passes only when both do.
// MOCK MODE: faked API at the network boundary (pest/support/fakePest.ts, shaped like the real WO-403 backend incl. the stub-mode 503). Each surface is one test; each runs on desktop and mobile.
// Surface inventory (SCR-PEST-M-01 card new / reused / tagged, SCR-PEST-01 detail summary, SCR-PEST-02 pending list detail before and after review, 503 = no advice) is
// cross-checked against the frontend source by the inventory test below, so a new component that renders advice text without the shared card fails here.
import { test, expect, type Page } from '@playwright/test'
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { C1, P2, P4, P5, R1, type RoleCode } from '../pest/support/fakePest'
import { LIST, NEW, REFERENCE_BANNER, REVIEW, enter, fillMobile, formReady, openRow, roleRegion } from '../pest/support/helpers'

const save = (page: Page) => page.getByRole('button', { name: '저장', exact: true })
const askAdvice = (page: Page) => page.getByRole('button', { name: 'AI 조언 받기' })
const aiRegion = (page: Page) => page.getByRole('region', { name: 'AI 조언 결과' })
const card = (scope: ReturnType<Page['locator']> | Page) => scope.getByRole('region', { name: 'AI 조언(참고용)' })
const detail = (page: Page) => roleRegion(page, '병해충 상세')
const reviewDetail = (page: Page) => roleRegion(page, 'AI 조언 상세')

/** All four marks of NFR-PEST-01 in one card, visible, banner above the advice text. */
async function expectAllMarks(c: ReturnType<typeof card>, conf: 'A' | 'B' | 'C', status: string | RegExp) {
  await expect(c).toBeVisible()
  await expect(c.getByText(REFERENCE_BANNER, { exact: true })).toBeVisible()
  await expect(c.getByText(`신뢰도 ${conf}`).first()).toBeVisible()
  await expect(c.getByText('확정 진단이나 방제 지시가 아닙니다')).toBeVisible()
  await expect(c.getByText(status).first()).toBeVisible()
  const banner = await c.getByText(REFERENCE_BANNER, { exact: true }).boundingBox()
  const body = await c.locator('.ai-advice-text').first().boundingBox()
  if (banner && body) expect(banner.y).toBeLessThan(body.y)
  // not folded away and not aria-hidden
  expect(await c.evaluate((el) => el.closest('details:not([open]), [hidden], [aria-hidden="true"]') === null)).toBe(true)
}

async function savedRecord(page: Page) {
  await formReady(page)
  await page.getByLabel('작형', { exact: true }).selectOption(C1)
  await fillMobile(page, { pest: '도열병', severity: '보통', area: '30' })
  await save(page).click()
  await expect(page.getByRole('status').filter({ hasText: '병해충 기록을 저장했습니다' })).toBeVisible()
}

test.describe('NFR-PEST-01 AI 조언 표시 전수', () => {
  for (const role of ['FIELD_WORKER', 'FARM_MANAGER'] as RoleCode[]) {
    test(`TC-NFR-PEST-01-01-E2E: SCR-PEST-M-01 (${role}) — 새 조언 카드·다시 받은(reused) 카드·미검토 수치가 있는 카드 모두 4개 표시`, async ({ page }) => {
      const fake = await enter(page, NEW, role)
      fake.ai.tags = true
      fake.ai.text = '수화제를 1000배로 희석하세요. 도열병이 의심됩니다.'
      await savedRecord(page)
      await askAdvice(page).click()
      await expectAllMarks(card(aiRegion(page)), 'C', '공식 근거 필요')
      await page.getByRole('button', { name: '조언 다시 받기' }).click()
      await expect(page.getByText('방금 받은 조언을 다시 보여 드립니다')).toBeVisible()
      await expectAllMarks(card(aiRegion(page)), 'C', '공식 근거 필요') // reused=true shows the same marks
      await page.context().setOffline(true) // an already received card keeps every mark offline
      await expectAllMarks(card(aiRegion(page)), 'C', '공식 근거 필요')
    })
  }

  test('TC-NFR-PEST-01-01-E2E: SCR-PEST-01 (PC) — 병해충 상세의 AI 조언 요약(초안·검토 완료 모두)에 4개 표시, 조언이 없는 기록에는 카드가 없다', async ({ page }) => {
    await enter(page, LIST, 'FARM_OWNER')
    await expect(roleRegion(page, '병해충 발생 기록')).toBeVisible()
    await openRow(page, '2027-10-12') // P2: advice R1 (DRAFT, B)
    await expectAllMarks(card(detail(page)), 'B', '초안')
    await openRow(page, '2027-10-15') // P5: advice R2 (REVIEWED)
    await expectAllMarks(card(detail(page)), 'A', '검토 완료')
    await openRow(page, '2027-10-10') // P1: no advice
    await expect(card(detail(page))).toHaveCount(0)
    void P2
    void P4
    void P5
  })

  test('TC-NFR-PEST-01-01-E2E: SCR-PEST-02 — 검토 대기 상세와 검토 완료로 바꾼 뒤에도 4개 표시가 그대로, 이력 영역에도 상태가 있다', async ({ page }) => {
    await enter(page, `${REVIEW}?response_id=${R1}`, 'FARM_MANAGER')
    await expect(page.getByRole('heading', { level: 1, name: 'AI 조언 검토' })).toBeVisible()
    const d = reviewDetail(page)
    await expectAllMarks(card(d), 'B', '초안')
    const f = page.getByRole('form', { name: 'AI 조언 검토' })
    await f.getByLabel('검토상태').selectOption('REVIEWED')
    await f.getByLabel('사유').fill('센터 회신 확인')
    await f.getByLabel('기관명').fill('무안 농업기술센터')
    await f.getByLabel('자료명').fill('벼 병해충 방제 지침')
    await f.getByLabel('확인일').fill('2027-10-19')
    await f.getByRole('button', { name: '검토상태 변경' }).click()
    await expect(page.getByRole('status').filter({ hasText: '검토상태를 변경했습니다' })).toBeVisible()
    await expectAllMarks(card(d), 'B', '검토 완료')
  })

  test('TC-NFR-PEST-01-01-E2E: AI 조언을 받을 수 없을 때(503 AI_UNAVAILABLE)는 조언 카드가 없고 신뢰도 표시도 만들어 내지 않는다(기록은 그대로)', async ({ page }) => {
    const fake = await enter(page, NEW, 'FIELD_WORKER')
    fake.ai.mode = 'unavailable'
    await savedRecord(page)
    await askAdvice(page).click()
    await expect(page.getByRole('alert').filter({ hasText: '지금은 AI 조언을 받을 수 없습니다' })).toBeVisible()
    await expect(card(page)).toHaveCount(0)
    await expect(page.getByText(/신뢰도 [ABC]/)).toHaveCount(0)
  })

  test('TC-NFR-PEST-01-01-E2E: 화면 소스 전수 — 조언 본문을 그리는 컴포넌트는 공통 카드(AiAdviceCard) 하나뿐이고 카드가 4개 표시를 모두 가진다', async () => {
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
    const renders = vue.filter((p) => /advice\.summary|ai_advice|response_text|\.advice\b/.test(readFileSync(p, 'utf8')))
    const names = renders.map((p) => p.replace(/\\/g, '/').split('/src/')[1])
    // every file that touches an advice either IS the card or uses it
    for (const p of renders) {
      const src = readFileSync(p, 'utf8')
      if (!p.endsWith('AiAdviceCard.vue')) expect(src, `${p} renders an advice without AiAdviceCard`).toMatch(/AiAdviceCard/)
    }
    const cardSrc = readFileSync(vue.find((p) => p.endsWith('AiAdviceCard.vue'))!, 'utf8')
    for (const needle of ['confidence', 'disclaimer', 'review']) expect(cardSrc.toLowerCase()).toContain(needle)
    expect(names.sort(), `components that touch an advice: ${names.join(', ')}`).toHaveLength(2) // the card and its one user (pest)
  })
})
