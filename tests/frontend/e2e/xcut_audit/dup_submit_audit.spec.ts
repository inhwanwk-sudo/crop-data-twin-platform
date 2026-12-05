// @trace FR-AUTH-25
// WO-502 step 5 / QA-D-083: the save button of a registration form is disabled while the request runs, so a fast double tap sends ONE request.
// WO-437 proved growth/pest/disaster/market-risk/storage/quality (xcut_dupsubmit, growth_mobile, pest_mobile, harvest_mobile specs); this audit adds the
// registration screens WO-437 did not touch: field, lease contract, labor rate, work plan, sale (SCR-FIELD-01/02, SCR-LABOR-01, SCR-PLAN-02, SCR-SALE-01) and
// re-runs the five Extended screens named in the work order (growth M-01, pest M-01, disaster M-01, disposal M-01, market risk) through their own helpers.
// Each case delays the answer (the fake's write delay or a routed delay) so that the second tap lands while the first request is still open.
// MOCK MODE. A failing case is marked strict xfail with the reason (QA-D-083, FE follow-up WO) and listed in RESULT-WO-502 "후속 수정 요청".
import { test, expect, type Page } from '@playwright/test'
import { login } from '../menu/support/helpers'
import { installFakeField } from '../field/support/fakeField'
import { installFakeLabor } from '../labor/support/fakeLabor'
import { C1 as PLAN_C1, installFakePlan, W1 } from '../work_plan/support/fakePlan'
import { C1 as SALE_C1, installFakeSales } from '../sales/support/fakeSales'
import { NEW as DISASTER_NEW, createPosts as disasterPosts, enter as enterDisaster, fillRequired as fillDisaster, formReady as disasterReady, save as disasterSave } from '../disaster/support/helpers'
import { C1 as GROWTH_C1 } from '../growth/support/fakeGrowth'
import { C1 as PEST_C1 } from '../pest/support/fakePest'
import { NEW as GROWTH_NEW, enter as enterGrowth, fillGrowth, formReady as growthReady, growthWrites } from '../growth/support/helpers'
import { NEW as PEST_NEW, enter as enterPest, fillMobile as fillPest, formReady as pestReady, pestWrites } from '../pest/support/helpers'
import { LIST as RISK_LIST, createPosts as riskPosts, enter as enterRisk, fillRequired as fillRisk, listReady as riskReady, openForm as openRiskForm, saveButton as riskSave } from '../market_risk/support/helpers'
import { MOBILE as DISPOSAL_NEW, disposalPosts, enter as enterStore, fillDisposal, mobileReady, requestButton } from '../storage/support/helpers'

const COORDS = '126.46,34.99\n126.47,34.99\n126.47,35.00'

/** Counts writes of one method+path while the page lives. */
function countWrites(page: Page, method: string, path: RegExp) {
  const seen: string[] = []
  page.on('request', (r) => {
    if (r.method() === method && path.test(new URL(r.url()).pathname.replace('/api/v1', ''))) seen.push(r.url())
  })
  return seen
}
/** Delays the answers of a write so that the second tap happens while the first request is open (registered AFTER the fake: it wins). */
async function slowWrites(page: Page, method: string, path: RegExp, ms = 600) {
  await page.route(
    (url) => path.test(url.pathname.replace('/api/v1', '')),
    async (route) => {
      if (route.request().method() !== method) return route.fallback()
      await new Promise((r) => setTimeout(r, ms))
      return route.fallback()
    },
  )
}

test.describe('QA-D-083 등록 POST 중복 제출 점검 (WO-502)', () => {
  test('QA-D-083 (WO-502 audit): 필지 등록 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, '/fields')
    const posts = countWrites(page, 'POST', /^\/fields$/)
    await slowWrites(page, 'POST', /^\/fields$/)
    await page.getByRole('button', { name: '필지 등록' }).first().click()
    await page.getByLabel('필지명', { exact: true }).fill('새 논')
    await page.getByLabel('위치(좌표)').fill(COORDS)
    await page.getByLabel('면적(㎡)', { exact: true }).fill('3300')
    await page.getByLabel('토양유형').fill('식양토')
    await page.getByRole('button', { name: '저장', exact: true }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    expect(posts).toHaveLength(1)
  })

  test('QA-D-083 (WO-502 audit): 임대차 계약 등록 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    await installFakeField(page, { role: 'FARM_OWNER' })
    await login(page, '/fields')
    await page.getByRole('row', { name: /뒷밭/ }).getByRole('button', { name: '뒷밭', exact: true }).click()
    await page.getByRole('region', { name: '필지 상세' }).getByRole('link', { name: '임대차 계약' }).click()
    const posts = countWrites(page, 'POST', /^\/fields\/[^/]+\/lease-contracts$/)
    await slowWrites(page, 'POST', /^\/fields\/[^/]+\/lease-contracts$/)
    await page.getByRole('button', { name: '계약 등록' }).click()
    await page.getByLabel('임대인').fill('박임대')
    await page.getByLabel('계약시작일').fill('2028-04-01')
    await page.getByLabel('계약종료일').fill('2030-03-31')
    await page.getByLabel('임차료(원)').fill('1,500,000')
    await page.getByRole('button', { name: '저장', exact: true }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '등록했습니다' })).toBeVisible()
    expect(posts).toHaveLength(1)
  })

  test('QA-D-083 (WO-502 audit): 표준단가 추가 등록을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    await installFakeLabor(page, { role: 'FARM_OWNER' })
    await login(page, '/labor')
    const posts = countWrites(page, 'POST', /^\/labor\/standard-rates$/)
    await slowWrites(page, 'POST', /^\/labor\/standard-rates$/)
    await page.getByRole('button', { name: '단가 추가' }).first().click()
    const form = page.getByRole('region', { name: '단가 추가' })
    await form.getByRole('radio', { name: '자가' }).check()
    await form.getByLabel('표준일당(원)').fill('110000')
    await form.getByLabel('적용시작일').fill('2027-07-01')
    await form.getByRole('button', { name: '등록' }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '표준일당을 등록했습니다' })).toBeVisible()
    expect(posts).toHaveLength(1)
  })

  test('QA-D-083 (WO-502 audit): 작업계획 등록을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    await installFakePlan(page, { role: 'FARM_MANAGER' })
    await login(page, `/work-plans/new?crop_cycle_id=${PLAN_C1}`)
    const posts = countWrites(page, 'POST', /^\/work-plans$/)
    await slowWrites(page, 'POST', /^\/work-plans$/)
    await page.getByLabel('작업코드').selectOption({ label: '방제' })
    await page.getByLabel('예정일').fill('2027-06-01')
    await page.getByLabel('목표작업량').fill('40')
    await page.getByLabel('단위').fill('kg')
    await page.getByLabel('담당자', { exact: true }).selectOption(W1)
    await page.getByRole('button', { name: '계획 등록', exact: true }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '계획을 등록했습니다' })).toBeVisible()
    expect(posts).toHaveLength(1)
  })

  test('QA-D-083 (WO-502 audit): 판매 등록을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    await installFakeSales(page, { role: 'FARM_MANAGER' })
    await login(page, '/sales/new')
    const posts = countWrites(page, 'POST', /^\/sales-logs$/)
    await slowWrites(page, 'POST', /^\/sales-logs$/)
    const form = page.getByRole('form', { name: '판매 등록' })
    await form.getByLabel('작형', { exact: true }).selectOption(SALE_C1)
    await form.getByLabel('구매처', { exact: true }).fill('신안수협')
    await form.getByLabel('판매채널', { exact: true }).selectOption('AUCTION_MARKET')
    await form.getByLabel('판매수량', { exact: true }).fill('1,200')
    await form.getByLabel('단가(원)', { exact: true }).fill('3,100')
    await form.getByRole('button', { name: '판매 등록' }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '판매를 등록했습니다' })).toBeVisible()
    expect(posts).toHaveLength(1)
  })

  // ---- Extended registration screens named in the work order (through their own helpers) -----------------------------------------------
  test('QA-D-083 (WO-502 audit): SCR-GROW-M-01 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterGrowth(page, GROWTH_NEW, 'FIELD_WORKER')
    await growthReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(GROWTH_C1)
    await fillGrowth(page, { stage: '분얼기', tillers: '20', height: '50', method: '10포기 평균' })
    await page.getByRole('button', { name: '저장', exact: true }).dblclick()
    await expect.poll(() => growthWrites(fake).filter((w) => w.key === 'POST /growth-observations').length).toBe(1)
    await page.waitForTimeout(500)
    expect(growthWrites(fake).filter((w) => w.key === 'POST /growth-observations')).toHaveLength(1)
  })

  test('QA-D-083 (WO-502 audit): SCR-PEST-M-01 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterPest(page, PEST_NEW, 'FIELD_WORKER')
    await pestReady(page)
    await page.getByLabel('작형', { exact: true }).selectOption(PEST_C1)
    await fillPest(page, { pest: '벼멸구', severity: '높음', area: '350', action: '논둑 주변 확인' })
    await page.getByRole('button', { name: '저장', exact: true }).dblclick()
    await expect.poll(() => pestWrites(fake).filter((w) => w.key === 'POST /pest-logs').length).toBe(1)
    await page.waitForTimeout(500)
    expect(pestWrites(fake).filter((w) => w.key === 'POST /pest-logs')).toHaveLength(1)
  })

  test('QA-D-083 (WO-502 audit): SCR-DISASTER-M-01 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterDisaster(page, DISASTER_NEW, 'FIELD_WORKER')
    await disasterReady(page)
    await fillDisaster(page)
    await disasterSave(page).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '재해 기록을 저장했습니다' })).toBeVisible()
    expect(disasterPosts(fake)).toHaveLength(1)
  })

  test('QA-D-083 (WO-502 audit): SCR-STORE-M-01 폐기 승인 요청을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterStore(page, DISPOSAL_NEW, 'FIELD_WORKER')
    await mobileReady(page)
    await page.getByLabel('로트', { exact: true }).selectOption({ index: 1 })
    await fillDisposal(page, { qty: '40', reason: '곰팡이 발생', photos: 1 })
    await requestButton(page).dblclick()
    await expect(page).toHaveURL(/\/m\/home$/)
    expect(disposalPosts(fake)).toHaveLength(1)
  })

  test('QA-D-083 (WO-502 audit): SCR-RISK-01 기록 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterRisk(page, RISK_LIST)
    await riskReady(page)
    await openRiskForm(page)
    await fillRisk(page)
    await riskSave(page).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '기록했습니다' })).toBeVisible()
    expect(riskPosts(fake)).toHaveLength(1)
  })
})
