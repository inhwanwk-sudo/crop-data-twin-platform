// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02
// The OFFLINE skeleton cases of the market-risk and data-source FRs ("모바일 — 네트워크 불안정 시 입력 보존·재시도"). There is no mobile INPUT screen for these FRs: SCR-RISK-01 and
// SCR-MASTER-04 are PC screens ("오프라인: PC 미지원") and SCR-RISK-M-01 is read only ("오프라인: 온라인 전용"); a market-risk record is never queued (ADR-0065 spirit, no outbox: that is
// the "해당 없음" part, see RESULT). So "input kept, no duplicate" is proven where input exists: (1) with no connection the save button is blocked with the reason and everything typed
// stays, (2) a dead network or a lost answer during the save keeps the input and offers a retry, (3) the retry produces exactly one record (the screen first looks for what an unanswered
// attempt may have stored). SCR-RISK-M-01: with no connection it says so and offers a retry; it holds no input at all. MOCK MODE (support/fakeRisk.ts): `page.context().setOffline()` = no
// connection at all; `fake.offline` = the API fails like a dead network; `loseNextWriteResponse` = the server applied the write but the answer never arrived.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { R_HIGH, TODAY } from './support/fakeRisk'
import { LIST, SOURCES, createPosts, detail, dialog, enter, f, fillRequired, listReady, mobileUrl, openForm, openRow, patches, readMarks, saveButton, sourcePatches, sourcePosts } from './support/helpers'

const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'
const mine = (rows: Array<{ market_price: number; observed_date: string }>, price: number) => rows.filter((r) => r.observed_date === TODAY && r.market_price === price)

test.describe('SCR-RISK-01 입력 보존·재시도', () => {
  for (const id of ['TC-FR-RISK-01-13-E2E', 'TC-FR-RISK-02-10-E2E', 'TC-FR-RISK-04-09-E2E']) {
    test(`${id}: 연결이 없으면 입력은 유지되고 저장은 사유와 함께 막히며, 복구 후 한 번만 전송된다 (시장위험 기록)`, async ({ page }) => {
      const fake = await enter(page, LIST)
      await listReady(page)
      await openForm(page)
      await page.context().setOffline(true)
      await fillRequired(page, { price: '1234', memo: '오프라인 중 입력' })
      await expect(saveButton(page)).toBeDisabled()
      const note = page.getByRole('status').filter({ hasText: '연결이 없어' })
      await expect(note).toContainText(offlineReason)
      await expect(saveButton(page)).toHaveAttribute('aria-describedby', /.+/) // the reason is wired to the disabled button
      await expect(f(page, '시장가격(원/kg)')).toHaveValue('1234')
      await expect(f(page, '가격 출처 메모')).toHaveValue('오프라인 중 입력')
      expect(createPosts(fake)).toEqual([]) // nothing queued, nothing sent
      await page.context().setOffline(false)
      await expect(saveButton(page)).toBeEnabled()
      await expect(f(page, '시장가격(원/kg)')).toHaveValue('1234')
      await saveButton(page).click()
      await expect(page.getByRole('status').filter({ hasText: '시장위험을 기록했습니다' })).toBeVisible()
      expect(createPosts(fake)).toHaveLength(1)
      expect(mine(fake.risks, 1234)).toHaveLength(1) // no duplicate
    })
  }

  for (const id of ['TC-FR-RISK-01-13-E2E', 'TC-FR-RISK-02-10-E2E', 'TC-FR-RISK-04-09-E2E']) {
    test(`${id} (unstable): 저장 중 네트워크 오류 → 입력 유지, 다시 시도 → 한 번만 등록(응답이 유실돼도 중복 없음)`, async ({ page }) => {
      const fake = await enter(page, LIST)
      await listReady(page)
      await openForm(page)
      await fillRequired(page, { price: '4321', memo: '불안정한 망' })
      const before = fake.risks.length
      // (1) dead network: the request never reaches the server
      fake.offline = true
      await saveButton(page).click()
      await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
      await expect(page.getByRole('alert')).toContainText('입력한 내용은 그대로')
      await expect(f(page, '시장가격(원/kg)')).toHaveValue('4321')
      await expect(f(page, '가격 출처 메모')).toHaveValue('불안정한 망')
      expect(fake.risks).toHaveLength(before)
      // (2) the server stored the record but its answer was lost: the next retry finds it instead of creating a second one
      fake.offline = false
      fake.loseNextWriteResponse = true
      await page.getByRole('button', { name: '다시 시도' }).click()
      await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
      expect(fake.risks).toHaveLength(before + 1)
      await page.getByRole('button', { name: '다시 시도' }).click()
      await expect(page.getByRole('status').filter({ hasText: '시장위험을 기록했습니다' })).toBeVisible()
      expect(mine(fake.risks, 4321)).toHaveLength(1) // exactly one
      expect(createPosts(fake)).toHaveLength(1) // the retry sent nothing: it found the stored record
    })
  }

  test('TC-FR-RISK-02-10-E2E (정정): 정정 저장 중 네트워크 오류·응답 유실 → 사유·입력 유지, 다시 시도해도 한 번만 반영된다', async ({ page }) => {
    const fake = await enter(page, LIST)
    await listReady(page)
    await openRow(page, '2027-10-12')
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    const fix = page.getByRole('form', { name: '시장위험 기록 정정' })
    await fix.getByLabel('위험등급', { exact: true }).selectOption({ label: '낮음' })
    await fix.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
    const dlg = dialog(page, '정정 사유 확인')
    await dlg.getByLabel('사유', { exact: true }).fill('시세 회복')
    // (1) no connection while the dialog is open: save blocked with the reason, the reason text stays
    await page.context().setOffline(true)
    await expect(dlg.getByRole('button', { name: '정정 저장', exact: true })).toBeDisabled()
    await expect(dlg).toContainText('연결이 없어')
    await expect(dlg.getByLabel('사유', { exact: true })).toHaveValue('시세 회복')
    await page.context().setOffline(false)
    // (2) dead network during the save
    fake.offline = true
    await dlg.getByRole('button', { name: '정정 저장', exact: true }).click()
    await expect(dlg).toContainText('저장하지 못했습니다')
    await expect(dlg.getByLabel('사유', { exact: true })).toHaveValue('시세 회복')
    expect(patches(fake)).toEqual([])
    // (3) the server applied the change but the answer was lost: the retry sees the record already holds it
    fake.offline = false
    fake.loseNextWriteResponse = true
    await dlg.getByRole('button', { name: '다시 시도', exact: true }).click()
    await expect(dlg).toContainText('저장하지 못했습니다')
    expect(patches(fake)).toHaveLength(1)
    expect(fake.risks.find((r) => r.risk_id === R_HIGH)!.risk_level).toBe('LOW')
    await dlg.getByRole('button', { name: '다시 시도', exact: true }).click()
    await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
    expect(patches(fake)).toHaveLength(1) // no second PATCH, no "nothing changed" error
    await expect(detail(page)).toContainText('낮음')
  })
})

test.describe('SCR-RISK-M-01 온라인 전용(읽기 전용)', () => {
  for (const id of ['TC-FR-RISK-01-13-E2E', 'TC-FR-RISK-02-10-E2E', 'TC-FR-RISK-04-09-E2E']) {
    test(`${id} (SCR-RISK-M-01): 연결이 없으면 온라인 전용 안내와 다시 시도를 보이고, 입력란이 없으며, 복구 후 상세를 연다`, async ({ page }) => {
      const fake = await enter(page, mobileUrl(R_HIGH), 'FARM_OWNER', undefined, (x) => {
        x.offline = true
      })
      await expect(page.getByRole('heading', { level: 1, name: '시장위험 알림' })).toBeVisible()
      await expect(page.getByRole('alert')).toContainText('불러오지 못했습니다')
      await expect(page.getByText('온라인에서만 확인할 수 있습니다')).toBeVisible()
      await expect(page.locator('main input, main select, main textarea')).toHaveCount(0) // nothing to lose
      expect(fake.writes).toEqual([])
      fake.offline = false
      await page.getByRole('button', { name: '다시 시도', exact: true }).click()
      await expect(page.getByText('PC에서 의사결정을 기록하세요')).toBeVisible()
      await expect(page.getByRole('region', { name: '가격', exact: true })).toContainText('1,200원')
      await expect.poll(() => readMarks(fake).length).toBe(1) // the alert is marked read once, after the record was shown
    })
  }
})

test.describe('SCR-MASTER-04 입력 보존·재시도', () => {
  const fillSource = async (page: import('@playwright/test').Page, name: string) => {
    await page.getByLabel('제공기관', { exact: true }).fill('통계청')
    await page.getByLabel('데이터명', { exact: true }).fill(name)
    await page.getByLabel('출처 URL', { exact: true }).fill('https://example.invalid/kosis')
    await page.getByLabel('라이선스 유형', { exact: true }).fill('공공누리 1유형')
    await page.getByLabel('이용범위', { exact: true }).fill('조회·통계 참고')
    await page.getByLabel('확인일', { exact: true }).fill('2027-10-01')
    await page.getByLabel('제한사항', { exact: true }).fill('출처 표시')
  }
  const sourceSave = (page: import('@playwright/test').Page) => page.getByRole('button', { name: '저장', exact: true })

  test('TC-FR-DATASRC-02-05-E2E: 연결이 없으면 입력은 유지되고 저장은 사유와 함께 막히며, 복구 후 한 번만 등록된다', async ({ page }) => {
    const fake = await enter(page, SOURCES, 'SYS_ADMIN')
    await expect(page.getByRole('heading', { level: 1, name: '외부데이터 소스 관리' })).toBeVisible()
    await page.getByRole('button', { name: '소스 추가', exact: true }).click()
    await page.context().setOffline(true)
    await fillSource(page, '농가경제조사')
    await expect(sourceSave(page)).toBeDisabled()
    await expect(page.getByRole('status').filter({ hasText: '연결이 없어' })).toContainText(offlineReason)
    await expect(page.getByLabel('데이터명', { exact: true })).toHaveValue('농가경제조사')
    await expect(page.getByLabel('제한사항', { exact: true })).toHaveValue('출처 표시')
    expect(sourcePosts(fake)).toEqual([])
    await page.context().setOffline(false)
    await expect(sourceSave(page)).toBeEnabled()
    await sourceSave(page).click()
    await expect(page.getByText('데이터 소스를 등록했습니다')).toBeVisible()
    expect(sourcePosts(fake)).toHaveLength(1)
    expect(fake.sources.filter((s) => s.source_name === '농가경제조사')).toHaveLength(1)
  })

  test('TC-FR-DATASRC-02-05-E2E (unstable): 저장 중 네트워크 오류·응답 유실 → 입력 유지, 다시 시도해도 한 번만 등록된다', async ({ page }) => {
    const fake = await enter(page, SOURCES, 'SYS_ADMIN')
    await expect(page.getByRole('heading', { level: 1, name: '외부데이터 소스 관리' })).toBeVisible()
    await page.getByRole('button', { name: '소스 추가', exact: true }).click()
    await fillSource(page, '농업관측 시세')
    const before = fake.sources.length
    fake.offline = true
    await sourceSave(page).click()
    await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
    await expect(page.getByLabel('데이터명', { exact: true })).toHaveValue('농업관측 시세')
    expect(fake.sources).toHaveLength(before)
    fake.offline = false
    fake.loseNextWriteResponse = true
    await page.getByRole('button', { name: '다시 시도', exact: true }).click()
    await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
    expect(fake.sources).toHaveLength(before + 1)
    await page.getByRole('button', { name: '다시 시도', exact: true }).click()
    await expect(page.getByText('데이터 소스를 등록했습니다')).toBeVisible()
    expect(fake.sources.filter((s) => s.source_name === '농업관측 시세')).toHaveLength(1)
    expect(sourcePosts(fake)).toHaveLength(1) // the retry found the stored source and sent nothing
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DATASRC-02-05-E2E (재확인): 재확인 저장 중 응답이 유실돼도 사유·입력이 유지되고 한 번만 반영된다', async ({ page }) => {
    const fake = await enter(page, SOURCES, 'SYS_ADMIN')
    await expect(page.getByRole('heading', { level: 1, name: '외부데이터 소스 관리' })).toBeVisible()
    await page.getByRole('row', { name: /병해충 예찰 DB/ }).getByRole('button').click()
    await page.getByRole('region', { name: '데이터 소스 상세' }).getByRole('button', { name: '수정', exact: true }).click()
    await page.getByLabel('검토상태', { exact: true }).selectOption({ label: '사용 가능' })
    await page.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
    const dlg = dialog(page, '정정 사유 확인')
    await dlg.getByLabel('사유', { exact: true }).fill('약관 확인 완료')
    fake.loseNextWriteResponse = true
    await dlg.getByRole('button', { name: '정정 저장', exact: true }).click()
    await expect(dlg).toContainText('저장하지 못했습니다')
    await expect(dlg.getByLabel('사유', { exact: true })).toHaveValue('약관 확인 완료')
    expect(sourcePatches(fake)).toHaveLength(1)
    await dlg.getByRole('button', { name: '다시 시도', exact: true }).click()
    await expect(page.getByText('재확인 결과를 기록했습니다')).toBeVisible()
    expect(sourcePatches(fake)).toHaveLength(1) // the retry saw the source already holds the new status
  })
})
