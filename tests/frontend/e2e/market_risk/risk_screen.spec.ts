// @trace FR-RISK-01 FR-RISK-02 FR-RISK-04 FR-DATASRC-02
// SCREEN / ACCEPT cases of the market-risk screens (WO-427): SCR-RISK-01 (PC: record, correct, decide, cancel; the cost is pre-filled from the server; a price source is mandatory) and
// SCR-RISK-M-01 (mobile alert detail, read only, opened from the push). MOCK MODE (support/fakeRisk.ts, which follows API spec Extended v1.10 and the real backend of WO-411/410).
// The real-backend run is real/market_risk.real.ts. The OFFLINE and ROLE cases are in risk_offline.spec.ts / risk_role.spec.ts.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { CROP_ONION, CROP_RICE, CY_CANCELLED, CY_ONION, CY_RICE, CY_RICE2, N_HIGH, R_CLOSED, R_HIGH, R_LOW, R_MED, S_BAN, S_OK, S_PEND, S_RESTRICT, TODAY } from './support/fakeRisk'
import { LIST, badges, cancels, createPosts, detail, dialog, enter, f, fillRequired, filters, form, kpi, list, listReady, mobileUrl, openForm, openRow, patches, readMarks, region, saveButton } from './support/helpers'

const status = (page: import('@playwright/test').Page) => page.getByRole('status').filter({ hasText: /기록했습니다|정정했습니다|취소했습니다/ })

test.describe('SCR-RISK-01 시장위험 기록·판매의사결정 (PC)', () => {
  test('TC-FR-RISK-01-11-E2E: 화면 흐름 — SCR-RISK-01 (목록·필터 → 기록: 내부원가 미리 채움·출처 필수 → 취소(사유 필수))', async ({ page }) => {
    const fake = await enter(page, LIST)
    await listReady(page)

    // list: live records only (a cancelled one would be left out by the server), newest observation first, the source badge on every row
    await expect(list(page).getByRole('row')).toHaveCount(5) // header + 4
    for (const c of ['관찰일', '작물', '작형', '시장가격(원/kg)', '내부원가(원/kg)', '위험유형', '위험등급', '의사결정', '가격 출처']) await expect(list(page).getByRole('columnheader', { name: c, exact: true })).toBeAttached()
    await expect(list(page).getByRole('row').nth(1)).toContainText('2027-10-12')
    await expect(list(page).getByRole('row').nth(1)).toContainText('높음')
    await expect(badges(list(page))).toHaveCount(4)
    await expect(page.getByText('시장가는 직접 입력한 값입니다')).toBeVisible()

    // filters (HG-18): crop and risk level go to the server
    await filters(page).getByLabel('작물', { exact: true }).selectOption({ label: '양파' })
    await expect(list(page).getByRole('row')).toHaveCount(2)
    expect(fake.urls.some((u) => u.startsWith('/api/v1/market-risks') && u.includes(`crop_id=${CROP_ONION}`))).toBe(true)
    await filters(page).getByLabel('작물', { exact: true }).selectOption({ label: '전체' })
    await filters(page).getByLabel('위험등급', { exact: true }).selectOption({ label: '높음' })
    await expect(list(page).getByRole('row')).toHaveCount(2)
    expect(fake.urls.some((u) => u.includes('risk_level=HIGH'))).toBe(true)
    await filters(page).getByLabel('위험등급', { exact: true }).selectOption({ label: '전체' })
    await expect(list(page).getByRole('row')).toHaveCount(5)

    // 기록: the required fields are named, nothing is sent
    await openForm(page)
    await saveButton(page).click()
    for (const l of ['작물', '시장가격(원/kg)', '가격 출처', '가격 출처 메모', '위험유형', '위험등급']) await expect(f(page, l)).toHaveAttribute('aria-invalid', 'true')
    await expect(form(page)).toContainText('가격 출처를 선택해 주세요.')
    expect(createPosts(fake)).toEqual([])

    // the internal cost is pre-filled from the server: crop level = weighted average of the cycles (1 cycle left out), cycle level = that cycle's own cost; editable
    await f(page, '작물').selectOption({ label: '벼' })
    await expect(f(page, '내부원가(원/kg)')).toHaveValue('1075')
    await expect(form(page)).toContainText('작형 원가의 생산량 가중평균')
    await expect(form(page)).toContainText('제외 작형 1개')
    const cycleOptions = await f(page, '작형').locator('option').allTextContents()
    expect(cycleOptions.join('|')).toContain(CY_RICE)
    expect(cycleOptions.join('|')).toContain(CY_RICE2)
    expect(cycleOptions.join('|')).not.toContain(CY_ONION) // another crop
    expect(cycleOptions.join('|')).not.toContain(CY_CANCELLED) // a cancelled cycle is never offered
    await f(page, '작형').selectOption(CY_RICE2)
    await expect(f(page, '내부원가(원/kg)')).toHaveValue('')
    await expect(form(page)).toContainText('상품 수량이 없어')
    await f(page, '작형').selectOption(CY_RICE)
    await expect(f(page, '내부원가(원/kg)')).toHaveValue('1075')
    expect(fake.calls).toContain(`GET /crop-cycles/${CY_RICE}/unit-cost`)
    expect(fake.calls).toContain(`GET /crops/${CROP_RICE}/unit-cost`)

    // price source mandatory: with everything else filled, no source -> no request
    await f(page, '시장가격(원/kg)').fill('1200')
    await f(page, '가격 출처 메모').fill('10월 셋째 주 도매시세')
    await f(page, '위험유형').selectOption({ label: '가격 하락' })
    await f(page, '위험등급').selectOption({ label: '보통' })
    await saveButton(page).click()
    await expect(f(page, '가격 출처')).toHaveAttribute('aria-invalid', 'true')
    expect(createPosts(fake)).toEqual([])
    await f(page, '가격 출처').selectOption(S_OK)
    await f(page, '목표가(원/kg)').fill('1500')
    await expect(form(page)).toContainText('원가 -10.42%') // reference gap preview: (1075 - 1200) / 1200
    await saveButton(page).click()
    await expect(status(page)).toContainText('시장위험을 기록했습니다')
    expect(createPosts(fake)).toHaveLength(1)
    expect(createPosts(fake)[0].body).toEqual({
      crop_id: CROP_RICE,
      crop_cycle_id: CY_RICE,
      observed_date: TODAY,
      market_price: 1200,
      price_source: '10월 셋째 주 도매시세',
      price_source_id: S_OK,
      internal_cost_per_kg: 1075,
      target_price: 1500,
      risk_type: 'PRICE_DROP',
      risk_level: 'MEDIUM',
    })
    await expect(list(page).getByRole('row')).toHaveCount(6)

    // the new record opens in the detail panel with the reference gap of the SERVER (answer of the POST)
    await expect(detail(page)).toBeVisible()
    await expect(detail(page)).toContainText('시장가 대비 원가 -10.42%')
    await expect(detail(page)).toContainText('시장가 대비 목표가 +25%')
    await expect(badges(detail(page))).toContainText('동네예보 · 공공누리 1유형 · 사용 가능')
    await expect(kpi(page)).toContainText('1,075원')

    // 기록 취소: the reason is mandatory; the record leaves the list
    await detail(page).getByRole('button', { name: '기록 취소', exact: true }).click()
    const dlg = dialog(page, '시장위험 기록 취소')
    await expect(dlg).toBeVisible()
    await dlg.getByRole('button', { name: '기록 취소', exact: true }).click()
    await expect(dlg).toContainText('사유를 입력해 주세요.')
    expect(cancels(fake)).toEqual([])
    await dlg.getByLabel('사유', { exact: true }).fill('입력 오류')
    await dlg.getByRole('button', { name: '기록 취소', exact: true }).click()
    await expect(status(page)).toContainText('시장위험 기록을 취소했습니다')
    expect(cancels(fake)).toHaveLength(1)
    expect(cancels(fake)[0].body).toEqual({ reason: '입력 오류' })
    await expect(list(page).getByRole('row')).toHaveCount(5)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-RISK-02-08-E2E: 화면 흐름 — SCR-RISK-01 (판매 결정 남기기 4값·정정: 변경 전후 + 사유 필수, 마감 월 안내)', async ({ page }) => {
    const fake = await enter(page, LIST)
    await listReady(page)
    await openRow(page, '2027-10-12')
    await expect(detail(page)).toContainText('아직 기록한 판매 결정이 없습니다')

    // 판매 결정 남기기: the four decisions; the change is shown before/after and the reason is mandatory
    await detail(page).getByRole('button', { name: '판매 결정 남기기', exact: true }).click()
    const decisionForm = page.getByRole('form', { name: '판매 결정 기록' })
    const options = await decisionForm.getByLabel('의사결정', { exact: true }).locator('option').allTextContents()
    for (const label of ['즉시판매', '저장유지', '분할판매', '계약검토']) expect(options).toContain(label)
    await decisionForm.getByLabel('의사결정', { exact: true }).selectOption({ label: '분할판매' })
    await decisionForm.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
    const dlg = dialog(page, '판매 결정 기록 확인')
    await expect(dlg).toContainText('의사결정')
    await expect(dlg).toContainText('없음')
    await expect(dlg).toContainText('분할판매')
    await dlg.getByRole('button', { name: '기록 저장', exact: true }).click()
    await expect(dlg).toContainText('사유를 입력해 주세요.')
    expect(patches(fake)).toEqual([])
    await dlg.getByLabel('사유', { exact: true }).fill('수매가가 낮아 일부만 판매')
    await dlg.getByRole('button', { name: '기록 저장', exact: true }).click()
    await expect(status(page)).toContainText('판매 결정을 기록했습니다')
    expect(patches(fake)).toHaveLength(1)
    expect(patches(fake)[0].body).toEqual({ decision_action: 'PARTIAL_SALE', reason: '수매가가 낮아 일부만 판매' })
    await expect(detail(page)).toContainText('분할판매')
    await expect(list(page).getByRole('row').filter({ hasText: '2027-10-12' })).toContainText('분할판매')

    // 정정: price and level; only the changed fields + the reason go out; the gap is the server's
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    const fix = page.getByRole('form', { name: '시장위험 기록 정정' })
    await fix.getByRole('button', { name: '변경 내용 확인', exact: true }).click() // nothing changed
    await expect(fix).toContainText('변경한 내용이 없습니다.')
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await fix.getByLabel('시장가격(원/kg)', { exact: true }).fill('1100')
    await fix.getByLabel('위험등급', { exact: true }).selectOption({ label: '낮음' })
    await fix.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
    const dlg2 = dialog(page, '정정 사유 확인')
    await expect(dlg2).toContainText('1,200원')
    await expect(dlg2).toContainText('1,100원')
    await expect(dlg2).toContainText('높음')
    await expect(dlg2).toContainText('낮음')
    await expect(dlg2).not.toContainText('알림이 발송됩니다') // it turns LOW, no alert
    await dlg2.getByLabel('사유', { exact: true }).fill('시세 재확인')
    await dlg2.getByRole('button', { name: '정정 저장', exact: true }).click()
    await expect(status(page)).toContainText('시장위험 기록을 정정했습니다')
    expect(patches(fake)).toHaveLength(2)
    expect(patches(fake)[1].body).toEqual({ risk_level: 'LOW', market_price: 1100, reason: '시세 재확인' })
    await expect(detail(page)).toContainText('시장가 대비 원가 +36.36%') // (1500 - 1100) / 1100
    await expect(detail(page)).toContainText('낮음')

    // a correction that turns a record HIGH tells that an alert goes out
    await openRow(page, '2027-09-20')
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    await page.getByRole('form', { name: '시장위험 기록 정정' }).getByLabel('위험등급', { exact: true }).selectOption({ label: '높음' })
    await page.getByRole('form', { name: '시장위험 기록 정정' }).getByRole('button', { name: '변경 내용 확인', exact: true }).click()
    const dlg3 = dialog(page, '정정 사유 확인')
    await expect(dlg3).toContainText('알림이 발송됩니다')
    await dlg3.getByLabel('사유', { exact: true }).fill('가격 급락')
    await dlg3.getByRole('button', { name: '정정 저장', exact: true }).click()
    await expect(status(page)).toContainText('시장위험 기록을 정정했습니다')
    expect(fake.notifications.filter((n) => n.related_entity_id === R_MED)).toHaveLength(1)

    // a closed month: the screen guides to the reopen request instead of a generic failure
    await openRow(page, '2027-06-10')
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    const fix2 = page.getByRole('form', { name: '시장위험 기록 정정' })
    await fix2.getByLabel('위험등급', { exact: true }).selectOption({ label: '높음' })
    await fix2.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
    const dlg4 = dialog(page, '정정 사유 확인')
    await dlg4.getByLabel('사유', { exact: true }).fill('마감 월 정정 시도')
    await dlg4.getByRole('button', { name: '정정 저장', exact: true }).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
    await expect(banner.getByRole('link', { name: '재오픈 요청 작성' })).toBeVisible()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-RISK-01-11-E2E (마감 월): 마감된 월로 기록하거나 그 월의 기록을 취소하면 입력은 그대로 두고 재오픈 요청 안내(링크)가 나온다', async ({ page }) => {
    const fake = await enter(page, LIST)
    await listReady(page)
    await openForm(page)
    await fillRequired(page)
    await f(page, '관찰일').fill('2027-06-15')
    await saveButton(page).click()
    const banner = page.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner).toContainText('재오픈')
    await expect(banner.getByRole('link', { name: '재오픈 요청 작성' })).toHaveAttribute('href', /\/close\/reopen\?.*month=2027-06/)
    expect(fake.risks).toHaveLength(4) // nothing stored
    await expect(f(page, '시장가격(원/kg)')).toHaveValue('1200') // the typed input stays
    // a cancel inside the closed month ends in the same guidance, the record stays
    await openRow(page, '2027-06-10')
    await detail(page).getByRole('button', { name: '기록 취소', exact: true }).click()
    const dlg = dialog(page, '시장위험 기록 취소')
    await dlg.getByLabel('사유', { exact: true }).fill('마감 월 취소 시도')
    await dlg.getByRole('button', { name: '기록 취소', exact: true }).click()
    const banner2 = dlg.getByRole('alert').filter({ hasText: '마감' })
    await expect(banner2).toContainText('재오픈')
    // WO-439: the dialog stays open and the typed reason is kept
    await expect(dlg).toBeVisible()
    await expect(dlg.getByLabel('사유', { exact: true })).toHaveValue('마감 월 취소 시도')
    await expect(banner2.getByRole('link', { name: '재오픈 요청 작성' })).toBeVisible()
    expect(cancels(fake)).toHaveLength(1)
    expect(fake.risks.find((r) => r.risk_id === R_CLOSED)!.cancelled_at).toBeNull()
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-RISK-04-07-E2E: 화면 흐름 — SCR-RISK-01 (높음 등급 저장 시 알림 확인창, 알림 진입 시 해당 기록 강조)', async ({ page }) => {
    const fake = await enter(page, LIST)
    await listReady(page)
    await openForm(page)
    await fillRequired(page, { level: '높음', price: '1000' })
    await saveButton(page).click()
    const dlg = dialog(page, '높음 등급 저장 확인')
    await expect(dlg).toContainText('알림이 발송됩니다')
    await dlg.getByRole('button', { name: '돌아가기', exact: true }).click()
    expect(createPosts(fake)).toEqual([])
    await expect(f(page, '시장가격(원/kg)')).toHaveValue('1000') // the form is untouched
    await saveButton(page).click()
    await dialog(page, '높음 등급 저장 확인').getByRole('button', { name: '확인하고 저장', exact: true }).click()
    await expect(status(page)).toContainText('시장위험을 기록했습니다')
    expect(createPosts(fake)).toHaveLength(1)
    expect(createPosts(fake)[0].body.risk_level).toBe('HIGH')
    expect(fake.notifications.filter((n) => n.notification_type === 'MARKET_RISK_ALERT')).toHaveLength(2) // the seeded one + the new one
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-RISK-04-07-E2E (알림에서 진입): /market-risk?risk_id= 는 해당 기록을 강조하고 상세를 연다', async ({ page }) => {
    await enter(page, `${LIST}?risk_id=${R_HIGH}`)
    await expect(page.getByRole('heading', { level: 1, name: '시장위험' })).toBeVisible()
    await expect(detail(page)).toBeVisible()
    await expect(detail(page)).toContainText('2027-10-12')
    const row = list(page).getByRole('row').filter({ hasText: '2027-10-12' })
    await expect(row).toHaveClass(/is-selected/)
    await expect(row.getByRole('button', { name: '2027-10-12', exact: true })).toHaveAttribute('aria-current', 'true')
  })
})

test.describe('SCR-RISK-M-01 시장위험 알림 상세 (mobile)', () => {
  test('TC-FR-RISK-04-07-E2E (SCR-RISK-M-01): 푸시에서 연 상세는 위험·가격·출처·결정을 보이고 알림을 읽음 처리한다(입력 없음)', async ({ page }) => {
    const fake = await enter(page, mobileUrl(R_HIGH, N_HIGH))
    await expect(page.getByRole('heading', { level: 1, name: '시장위험 알림' })).toBeVisible()
    const summary = region(page, '위험 요약')
    await expect(summary).toContainText('가격 하락')
    await expect(summary).toContainText('높음')
    await expect(summary).toContainText('2027-10-12')
    const price = region(page, '가격')
    await expect(price).toContainText('1,200원')
    await expect(price).toContainText('1,500원')
    await expect(price).toContainText('1,800원')
    await expect(price).toContainText('+25%')
    await expect(badges(region(page, '가격 출처'))).toContainText('도매시세 · 이용 허락 필요 · 제한 사용')
    await expect(region(page, '기록된 의사결정')).toContainText('아직 기록한 판매 결정이 없습니다')
    await expect(page.getByText('PC에서 의사결정을 기록하세요')).toBeVisible()
    // read only: no input, no save, no correction
    await expect(page.locator('main input, main select, main textarea')).toHaveCount(0)
    await expect(page.getByRole('button', { name: /저장|정정|기록 취소|판매 결정/ })).toHaveCount(0)
    // the alert is marked read (once), the record was read by its id
    await expect.poll(() => readMarks(fake).length).toBe(1)
    expect(readMarks(fake)[0].key).toBe(`PATCH /me/notifications/${N_HIGH}/read`)
    expect(fake.calls).toContain(`GET /market-risks/${R_HIGH}`)
    expect(fake.notifications[0].is_read).toBe(true)
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-RISK-04-07-E2E (SCR-NOTIF-01): 알림함에서 시장위험 알림을 열면 SCR-RISK-M-01 이 그 기록을 보여 주고 그 알림이 읽음 처리된다', async ({ page }) => {
    const fake = await enter(page, '/notifications')
    const item = page.getByRole('list', { name: '알림 목록' }).getByRole('listitem').filter({ hasText: '시장위험 등급이 높음' }).first()
    await expect(item).toBeVisible()
    await expect(item.getByText('MVP-Extended')).toHaveCount(0)
    await item.getByRole('button').click()
    const panel = page.getByRole('region', { name: '알림 상세' })
    await expect(panel).not.toContainText('Extended 단계에서 활성화')
    await panel.getByRole('button', { name: '알림 열기' }).click()
    await expect(page).toHaveURL((u) => u.pathname === `/m/market-risks/${R_HIGH}` && u.searchParams.has('notification_id'))
    await expect(page.getByRole('heading', { level: 1, name: '시장위험 알림' })).toBeVisible()
    await expect(region(page, '위험 요약')).toBeVisible()
    expect(fake.calls).toContain(`GET /market-risks/${R_HIGH}`)
    await page.waitForTimeout(300)
    expect(readMarks(fake).length).toBeGreaterThanOrEqual(1) // the inbox marks it read when opened; SCR-RISK-M-01 marks the named alert again (idempotent PATCH, same id)
    expect(new Set(readMarks(fake).map((w) => w.key)).size).toBe(1)
    expect(fake.notifications.find((n) => n.related_entity_id === R_HIGH)?.is_read).toBe(true)
  })

  test('TC-FR-RISK-04-07-E2E (SCR-RISK-M-01, 알림 id 없이): 같은 기록의 읽지 않은 알림을 찾아 읽음 처리하고, 이미 읽은 알림은 다시 처리하지 않는다', async ({ page }) => {
    const fake = await enter(page, mobileUrl(R_HIGH))
    await expect(region(page, '위험 요약')).toBeVisible()
    await expect.poll(() => readMarks(fake).length).toBe(1)
    await page.reload() // a reload logs the in-memory session out in this app: sign in again on the same record
    await page.getByLabel('사용자 ID').fill('farmer01')
    await page.getByLabel('비밀번호', { exact: true }).fill('password1')
    await page.getByRole('button', { name: '로그인' }).click()
    await expect(region(page, '위험 요약')).toBeVisible()
    await page.waitForTimeout(300)
    expect(readMarks(fake)).toHaveLength(1) // already read: nothing more is sent
  })

  test('TC-FR-RISK-04-07-E2E (SCR-RISK-M-01, 취소된 기록): 취소된 기록은 취소 안내와 사유를 보인다', async ({ page }) => {
    const fake = await enter(page, mobileUrl(R_MED), 'FARM_OWNER', undefined, (x) => {
      const r = x.risks.find((v) => v.risk_id === R_MED)
      if (r) {
        r.cancelled_at = '2027-10-15T00:00:00+00:00'
        r.cancel_reason = '입력 오류'
      }
    })
    await expect(page.getByRole('heading', { level: 1, name: '시장위험 알림' })).toBeVisible()
    await expect(page.getByText('취소된 기록입니다')).toBeVisible()
    await expect(page.getByText('입력 오류')).toBeVisible()
    expect(fake.writes.filter((w) => w.key.includes('/read'))).toEqual([])
  })
})

test.describe('출처 배지·가격 출처 선택 (FR-DATASRC-02)', () => {
  test('TC-FR-DATASRC-02-07-E2E: 선택한 출처에 배지(검토 대기/제한 사용/사용 가능), 사용 금지 출처는 선택 불가, 출처 없이는 저장 불가', async ({ page }) => {
    const fake = await enter(page, LIST)
    await listReady(page)
    await openForm(page)
    const select = f(page, '가격 출처')

    // the pick list: every source with its review status; a PROHIBITED one is listed as not selectable, with the reason
    const labels = await select.locator('option').allTextContents()
    expect(labels.some((l) => l.includes('동네예보') && l.includes('사용 가능'))).toBe(true)
    expect(labels.some((l) => l.includes('병해충 예찰 DB') && l.includes('검토 대기'))).toBe(true)
    expect(labels.some((l) => l.includes('도매시세') && l.includes('제한 사용'))).toBe(true)
    await expect(select.locator(`option[value="${S_BAN}"]`)).toBeDisabled()
    await expect(select.locator(`option[value="${S_BAN}"]`)).toContainText('사용 금지')
    await expect(form(page)).toContainText('사용 금지 출처는 선택할 수 없습니다')
    await expect(select.locator(`option[value="${S_OK}"]`)).toBeEnabled()

    // the badge follows the choice (name, license, status) and says what to watch for
    await select.selectOption(S_OK)
    await expect(badges(form(page))).toHaveText('동네예보 · 공공누리 1유형 · 사용 가능')
    await select.selectOption(S_PEND)
    await expect(badges(form(page))).toHaveText('병해충 예찰 DB · 조건부 · 검토 대기')
    await expect(form(page)).toContainText('검토 대기')
    await select.selectOption(S_RESTRICT)
    await expect(badges(form(page))).toHaveText('도매시세 · 이용 허락 필요 · 제한 사용')
    await expect(form(page)).toContainText('비영리 목적만 사용') // the restriction of the source

    // no source -> not saved; a source that became PROHIBITED meanwhile is refused by the server and shown at the field
    await select.selectOption('')
    await fillRequired(page, { source: '' })
    await saveButton(page).click()
    await expect(select).toHaveAttribute('aria-invalid', 'true')
    expect(createPosts(fake).length).toBe(0)
    await select.selectOption(S_OK)
    fake.sources.find((s) => s.source_id === S_OK)!.review_status = 'PROHIBITED'
    await saveButton(page).click()
    await expect(form(page)).toContainText('사용 금지된 출처는 선택할 수 없습니다')
    await expect(select).toHaveAttribute('aria-invalid', 'true')
    expect(fake.risks.length).toBe(4) // nothing was stored
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DATASRC-02-03-E2E (SCR-RISK-01): 목록·상세·정정 화면에서 출처명·라이선스·검토 상태가 상시 보이고, 정정에서도 사용 금지 출처는 고를 수 없다', async ({ page }) => {
    await enter(page, LIST)
    await listReady(page)
    const high = list(page).getByRole('row').filter({ hasText: '2027-10-12' })
    await expect(badges(high)).toHaveText('도매시세 · 이용 허락 필요 · 제한 사용')
    await expect(badges(list(page).getByRole('row').filter({ hasText: '2027-10-05' }))).toHaveText('동네예보 · 공공누리 1유형 · 사용 가능')
    await expect(badges(list(page).getByRole('row').filter({ hasText: '2027-09-20' }))).toHaveText('병해충 예찰 DB · 조건부 · 검토 대기')
    await openRow(page, '2027-10-12')
    await expect(badges(detail(page))).toHaveText('도매시세 · 이용 허락 필요 · 제한 사용')
    await expect(detail(page)).toContainText('유통공사 10월 둘째 주 시세') // the free-text source memo
    await detail(page).getByRole('button', { name: '정정', exact: true }).click()
    const fix = page.getByRole('form', { name: '시장위험 기록 정정' })
    await expect(fix.getByLabel('가격 출처', { exact: true }).locator(`option[value="${S_BAN}"]`)).toBeDisabled()
    await expect(badges(fix)).toHaveText('도매시세 · 이용 허락 필요 · 제한 사용')
    // a source change goes through the reason dialog with both names
    await fix.getByLabel('가격 출처', { exact: true }).selectOption(S_OK)
    await fix.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
    const dlg = dialog(page, '정정 사유 확인')
    await expect(dlg).toContainText('도매시세')
    await expect(dlg).toContainText('동네예보')
  })

  test('TC-FR-DATASRC-02-03-E2E (SCR-RISK-M-01): 모바일 알림 상세에도 출처 배지가 접힘 없이 보인다', async ({ page }) => {
    await enter(page, mobileUrl(R_LOW))
    await expect(badges(region(page, '가격 출처'))).toHaveText('동네예보 · 공공누리 1유형 · 사용 가능')
    await expect(region(page, '기록된 의사결정')).toContainText('즉시판매')
    await expect(region(page, '위험 요약')).toContainText('가격 급등')
  })
})
