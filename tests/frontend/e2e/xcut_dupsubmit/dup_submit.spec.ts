// @trace FR-DISASTER-01 FR-RISK-01 FR-STORE-01 FR-STORE-04 FR-QUAL-01
// WO-437 / QA-D-083 (1): the registration POST of the Extended forms is sent once when the Save button is double-clicked (the button is disabled while the request runs).
// Growth (TC-FR-GROW-01-11-E2E) and pest (TC-FR-PEST-01-10-E2E) already carry their own dblclick assertion; this file proves the other Extended registration forms.
// MOCK MODE: each feature's own fake backend. No server-side key or de-duplication is involved (design follow-up), the screens prevent the double send themselves.
import { test, expect } from '@playwright/test'
import { NEW as DISASTER_NEW, createPosts as disasterPosts, enter as enterDisaster, fillRequired as fillDisaster, formReady as disasterReady, save as disasterSave } from '../disaster/support/helpers'
import { LIST as RISK_LIST, createPosts as riskPosts, enter as enterRisk, fillRequired as fillRisk, listReady as riskReady, openForm as openRiskForm, saveButton as riskSave } from '../market_risk/support/helpers'
import { C1 as STORE_C1 } from '../storage/support/fakeStorage'
import { LIST as STORE_LIST, MOBILE as DISPOSAL_NEW, disposalPosts, enter as enterStore, entryForm, fillDisposal, listReady as storeReady, lotPosts, mobileReady, requestButton } from '../storage/support/helpers'
import { LIST as QUAL_LIST, createPosts as qualityPosts, enter as enterQuality, pickCycle, qualityReady, region } from '../quality/support/helpers'
import { H1 } from '../quality/support/fakeQuality'

test.describe('등록 POST 중복 제출 방지 (QA-D-083 1)', () => {
  test('TC-FR-DISASTER-01-14-E2E (double tap): 재해 기록 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterDisaster(page, DISASTER_NEW, 'FIELD_WORKER')
    await disasterReady(page)
    await fillDisaster(page)
    await disasterSave(page).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '재해 기록을 저장했습니다' })).toBeVisible()
    expect(disasterPosts(fake)).toHaveLength(1)
  })

  test('TC-FR-RISK-01-11-E2E (double tap): 시장위험 기록 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterRisk(page, RISK_LIST)
    await riskReady(page)
    await openRiskForm(page)
    await fillRisk(page)
    await riskSave(page).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '기록했습니다' })).toBeVisible()
    expect(riskPosts(fake)).toHaveLength(1)
  })

  test('TC-FR-STORE-01-08-E2E (double tap): 저장 로트 입고 등록을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterStore(page, `${STORE_LIST}?cycle=${STORE_C1}`, 'FARM_OWNER')
    await storeReady(page)
    const f = entryForm(page)
    await f.getByLabel('입고량(kg)', { exact: true }).fill('300')
    await f.getByLabel('위치', { exact: true }).fill('창고 G')
    await f.getByRole('button', { name: '입고 등록', exact: true }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '저장 로트를 입고했습니다.' })).toBeVisible()
    expect(lotPosts(fake)).toHaveLength(1)
  })

  test('TC-FR-STORE-04-15-E2E (double tap): 모바일 폐기 승인 요청을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterStore(page, DISPOSAL_NEW, 'FIELD_WORKER')
    await mobileReady(page)
    await page.getByLabel('로트', { exact: true }).selectOption({ index: 1 })
    await fillDisposal(page, { qty: '40', reason: '곰팡이 발생', photos: 1 })
    await requestButton(page).dblclick()
    await expect(page).toHaveURL(/\/m\/home$/)
    expect(disposalPosts(fake)).toHaveLength(1)
  })

  test('TC-FR-QUAL-01-08-E2E (double tap): 품질검사 등록 저장을 두 번 눌러도 요청은 1건이다', async ({ page }) => {
    const fake = await enterQuality(page, QUAL_LIST)
    await qualityReady(page)
    await pickCycle(page)
    const form = region(page, '품질검사 등록')
    await form.getByLabel('수확 기록', { exact: true }).selectOption(H1)
    await form.getByLabel('검사일', { exact: true }).fill('2027-10-20')
    await form.getByLabel('수분율(%)', { exact: true }).fill('14.2')
    await form.getByRole('button', { name: '저장', exact: true }).dblclick()
    await expect(page.getByRole('status').filter({ hasText: '품질검사를 등록했습니다.' })).toBeVisible()
    expect(qualityPosts(fake)).toHaveLength(1)
  })
})
