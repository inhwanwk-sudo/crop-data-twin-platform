// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// SCREEN / ACCEPT cases of WO-115: the "데이터 이용 동의" tab of SCR-ACCOUNT-01 (screen spec Core v1.33, API spec Core v1.26 14.1,
// ADR-0074/0154, BMD-0019/0021). MOCK MODE: the API is a network-boundary fake that mirrors the backend of WO-108 (fakeConsent.ts);
// the real backend run is tests/frontend/e2e/consent/real (separate config). The tab is the one WO-112's extension point collects.
import { test, expect, type Page } from '@playwright/test'
import { FARM_1, FARM_2, FARM_1_NAME, a11y, as, historyTable, install, openConsent, openTab, panel, section, selectFarm, spyMoney, TAB } from './support/helpers'
import { openAccounts } from '../farm_business/support/helpers'
import { logRow } from './support/fakeConsent'

const ANON = '익명통계 활용 동의'
const AI = 'AI 학습 활용 동의'

/** Rows of the history table body as text cells: [일시, 유형, 구분, 처리자, 사유]. */
async function historyRows(page: Page): Promise<string[][]> {
  const rows = historyTable(page).locator('tbody tr')
  const n = await rows.count()
  const out: string[][] = []
  for (let i = 0; i < n; i++) out.push((await rows.nth(i).locator('td').allInnerTexts()).map((t) => t.trim()))
  return out
}

test.describe('SCREEN: SCR-ACCOUNT-01 데이터 이용 동의 탭', () => {
  test('TC-FR-CONSENT-01-06-E2E: 화면 흐름 — 탭을 열면 이용 범위(기본 자가 전용)를 보이고 사유와 함께 저장한다', async ({ page }) => {
    const money = spyMoney(page)
    const env = await install(page, as('FARM_OWNER'))
    await openConsent(page)
    // default: no policy row -> FARM_ONLY (opt-in model)
    await expect(panel(page).getByText('현재 설정: 자가 전용 (기본값)')).toBeVisible()
    await expect(panel(page).getByRole('combobox', { name: '데이터 이용 범위' })).toHaveValue('FARM_ONLY')

    // unchanged value -> nothing is sent
    await panel(page).getByRole('button', { name: '이용 범위 저장' }).click()
    await expect(panel(page).getByText('현재 설정과 같습니다. 다른 이용 범위를 선택해 주세요.')).toBeVisible()
    // a reason is required: error under the field, nothing is sent
    await panel(page).getByRole('combobox', { name: '데이터 이용 범위' }).selectOption('ANONYMOUS_STATISTICS_OPT_IN')
    await panel(page).getByRole('button', { name: '이용 범위 저장' }).click()
    await expect(panel(page).getByText('변경 사유를 입력해 주세요.')).toBeVisible()
    expect(env.consent.writes).toEqual([])

    await panel(page).getByLabel('변경 사유').fill('익명통계 참여를 시작합니다')
    await panel(page).getByRole('button', { name: '이용 범위 저장' }).click()
    await expect(panel(page).getByRole('status').filter({ hasText: '데이터 이용 범위를 저장했습니다' })).toBeVisible()
    expect(env.consent.writes).toEqual([{ call: 'PATCH /farm-businesses/farm-1/data-policy', body: { data_use_scope: 'ANONYMOUS_STATISTICS_OPT_IN', reason: '익명통계 참여를 시작합니다' } }])
    await expect(panel(page).getByText('현재 설정: 익명통계 참여')).toBeVisible()
    expect(money).toEqual([])
    await a11y(page)
  })

  test('TC-FR-CONSENT-01-06-E2E: 화면 흐름 — 저장 실패는 서버 안내를 보이고 화면 값은 바뀌지 않는다', async ({ page }) => {
    const env = await install(page, as('FARM_OWNER'))
    await openConsent(page)
    env.consent.failNext = { status: 400, body: { error_code: 'VALIDATION_FAILED', message: 'invalid', field_errors: [{ field: 'reason', code: 'required', message: '서버: 사유가 필요합니다' }], correlation_id: 'x' } }
    await panel(page).getByRole('combobox', { name: '데이터 이용 범위' }).selectOption('ANONYMOUS_STATISTICS_OPT_IN')
    await panel(page).getByLabel('변경 사유').fill('사유')
    await panel(page).getByRole('button', { name: '이용 범위 저장' }).click()
    await expect(panel(page).getByText('서버: 사유가 필요합니다')).toBeVisible()
    await expect(panel(page).getByText('현재 설정: 자가 전용 (기본값)')).toBeVisible()
    await a11y(page)
  })

  test('TC-FR-CONSENT-01-10-E2E: 동의 섹션 — 이용 범위 저장 후 상태가 표시되고 다시 열어도 유지된다', async ({ page }) => {
    const env = await install(page, as('FARM_OWNER', { memberships: [{ farm_business_id: FARM_1, role_code: 'FARM_OWNER' }, { farm_business_id: FARM_2, role_code: 'FARM_OWNER' }] }))
    await openConsent(page)
    await panel(page).getByRole('combobox', { name: '데이터 이용 범위' }).selectOption('ANONYMOUS_STATISTICS_OPT_IN')
    await panel(page).getByLabel('변경 사유').fill('참여')
    await panel(page).getByRole('button', { name: '이용 범위 저장' }).click()
    await expect(panel(page).getByText('현재 설정: 익명통계 참여')).toBeVisible()
    await expect(panel(page).getByText(/최종 변경 2026-11-19 \d\d:\d\d · farmer01/)).toBeVisible()
    // another account and back: the state comes from the server again
    await selectFarm(page, '무안 영농조합 2농장')
    await openTab(page, TAB)
    await expect(panel(page).getByText('현재 설정: 자가 전용 (기본값)')).toBeVisible()
    await selectFarm(page, FARM_1_NAME)
    await openTab(page, TAB)
    await expect(panel(page).getByText('현재 설정: 익명통계 참여')).toBeVisible()
    expect(env.consent.calls.filter((c) => c.startsWith('GET') && c.endsWith('/data-policy'))).toHaveLength(3)
    await a11y(page)
  })

  test('TC-FR-CONSENT-02-06-E2E: 화면 흐름 — 익명통계 동의 부여는 사유와 함께 새 이력 행(부여 일시·처리자)을 남긴다', async ({ page }) => {
    const money = spyMoney(page)
    const env = await install(page, as('FARM_OWNER'))
    await openConsent(page)
    const s = section(page, ANON)
    await expect(s.getByText('현재 상태: 미동의')).toBeVisible()
    await expect(page.getByText('동의 이력이 없습니다.')).toBeVisible()
    // grant is available, revoke is visible but disabled with the reason
    await expect(s.getByRole('button', { name: '동의 철회' })).toBeDisabled()
    await expect(s.getByText('동의한 상태에서만 철회할 수 있습니다.')).toBeVisible()
    await s.getByRole('button', { name: '동의 부여' }).click()
    await s.getByRole('button', { name: '부여 확정' }).click()
    await expect(s.getByText('동의 사유를 입력해 주세요.')).toBeVisible()
    expect(env.consent.writes).toEqual([])
    await s.getByLabel('동의 사유').fill('통계 활용에 동의')
    await s.getByRole('button', { name: '부여 확정' }).click()
    await expect(panel(page).getByRole('status').filter({ hasText: '동의를 기록했습니다' })).toBeVisible()
    expect(env.consent.writes).toEqual([{ call: 'POST /farm-businesses/farm-1/consents', body: { consent_type: 'ANONYMOUS_STATISTICS', reason: '통계 활용에 동의' } }])
    await expect(s.getByText('현재 상태: 동의함')).toBeVisible()
    const rows = await historyRows(page)
    expect(rows).toHaveLength(1)
    expect(rows[0][0]).toMatch(/^2026-11-19 \d\d:\d\d$/)
    expect(rows[0].slice(1)).toEqual([ANON, '동의 부여', 'farmer01', '통계 활용에 동의'])
    // the other consent type is untouched
    await expect(section(page, AI).getByText('현재 상태: 미동의')).toBeVisible()
    expect(money).toEqual([])
    await a11y(page)
  })

  test('TC-FR-CONSENT-03-06-E2E: 화면 흐름 — 철회는 사유와 함께 새 행으로 남고 이전 부여 행은 그대로다', async ({ page }) => {
    const env = await install(page, as('FARM_OWNER'), {
      rows: { [FARM_1]: [logRow({ consent_type: 'ANONYMOUS_STATISTICS', action: 'GRANT', processed_by: 'owner02', reason: '처음 동의' })] },
    })
    await openConsent(page)
    const s = section(page, ANON)
    await expect(s.getByText('현재 상태: 동의함')).toBeVisible()
    await expect(s.getByRole('button', { name: '동의 부여' })).toBeDisabled()
    await expect(s.getByText('이미 동의한 상태입니다. 동의를 바꾸려면 먼저 철회해 주세요.')).toBeVisible()
    await s.getByRole('button', { name: '동의 철회' }).click()
    await s.getByRole('button', { name: '철회 확정' }).click()
    await expect(s.getByText('철회 사유를 입력해 주세요.')).toBeVisible()
    expect(env.consent.writes).toEqual([])
    await s.getByLabel('철회 사유').fill('더 이상 공유하지 않음')
    await s.getByRole('button', { name: '철회 확정' }).click()
    await expect(panel(page).getByRole('status').filter({ hasText: '철회를 기록했습니다' })).toBeVisible()
    expect(env.consent.writes).toEqual([{ call: 'POST /farm-businesses/farm-1/consents/revoke', body: { consent_type: 'ANONYMOUS_STATISTICS', reason: '더 이상 공유하지 않음' } }])
    await expect(s.getByText('현재 상태: 철회함')).toBeVisible()
    const rows = await historyRows(page)
    expect(rows).toHaveLength(2)
    // newest first: the revoke on top, the earlier grant row is unchanged below it
    expect(rows[0].slice(1)).toEqual([ANON, '동의 철회', 'farmer01', '더 이상 공유하지 않음'])
    expect(rows[1].slice(1)).toEqual([ANON, '동의 부여', 'owner02', '처음 동의'])
    // after a revoke the type can be granted again (a new row again)
    await expect(s.getByRole('button', { name: '동의 부여' })).toBeEnabled()
    await expect(s.getByRole('button', { name: '동의 철회' })).toBeDisabled()
    await a11y(page)
  })

  test('TC-FR-CONSENT-03-06-E2E: 이력은 읽기 전용 — 수정·삭제 버튼이 없고 이력 표 안에 조작 요소가 없다', async ({ page }) => {
    await install(page, as('FARM_OWNER'), {
      rows: {
        [FARM_1]: [
          logRow({ consent_type: 'ANONYMOUS_STATISTICS', action: 'GRANT' }),
          logRow({ consent_type: 'ANONYMOUS_STATISTICS', action: 'REVOKE', reason: '철회함' }),
          logRow({ consent_type: 'AI_TRAINING', action: 'GRANT' }),
        ],
      },
    })
    await openConsent(page)
    expect(await historyRows(page)).toHaveLength(3)
    await expect(historyTable(page).getByRole('button')).toHaveCount(0)
    await expect(historyTable(page).getByRole('link')).toHaveCount(0)
    await expect(historyTable(page).locator('input, select, textarea')).toHaveCount(0)
    await expect(panel(page).getByRole('button', { name: /수정|삭제/ })).toHaveCount(0)
    await expect(panel(page).getByText('이력은 수정·삭제할 수 없으며 부여와 철회는 새 행으로 추가됩니다.')).toBeVisible()
    // columns of the spec: time, type, kind (grant/revoke), handler, reason
    await expect(historyTable(page).getByRole('columnheader')).toHaveText(['일시', '동의 유형', '구분', '처리자', '사유'])
    await a11y(page)
  })

  test('TC-FR-CONSENT-03-06-E2E: 상태가 먼저 바뀌어 있으면(409) 안내하고 최신 상태를 다시 불러온다', async ({ page }) => {
    const env = await install(page, as('FARM_OWNER'), { rows: { [FARM_1]: [logRow({ consent_type: 'ANONYMOUS_STATISTICS', action: 'GRANT' })] } })
    await openConsent(page)
    const s = section(page, ANON)
    // somebody else revoked meanwhile: the fake answers 409 and the state on the server is REVOKED now
    env.consent.rows[FARM_1].push(logRow({ consent_type: 'ANONYMOUS_STATISTICS', action: 'REVOKE' }))
    await s.getByRole('button', { name: '동의 철회' }).click()
    await s.getByLabel('철회 사유').fill('중복 철회')
    await s.getByRole('button', { name: '철회 확정' }).click()
    await expect(s.getByText('동의한 상태가 아니어서 철회할 수 없습니다. 최신 상태를 다시 불러왔습니다.')).toBeVisible()
    await expect(s.getByText('현재 상태: 철회함')).toBeVisible()
    expect(await historyRows(page)).toHaveLength(2)
    await a11y(page)
  })

  test('TC-FR-CONSENT-04-05-E2E: 화면 흐름 — 익명통계 동의와 AI 학습 동의는 별도 항목으로 분리되어 서로 영향을 주지 않는다', async ({ page }) => {
    const env = await install(page, as('FARM_OWNER'), { rows: { [FARM_1]: [logRow({ consent_type: 'ANONYMOUS_STATISTICS', action: 'GRANT' })] } })
    await openConsent(page)
    const anon = section(page, ANON)
    const ai = section(page, AI)
    await expect(anon.getByText('현재 상태: 동의함')).toBeVisible()
    await expect(ai.getByText('현재 상태: 미동의')).toBeVisible()
    // the exclusion rule is told; the training itself is not part of this screen
    await expect(ai.getByText(/동의하지 않은 농가의 데이터는 학습 데이터셋에서 제외/)).toBeVisible()
    await expect(panel(page).getByText('익명통계 집계 제외와 AI 학습 실행 기능은 이 화면에 없습니다(후속 단계).')).toBeVisible()

    await ai.getByRole('button', { name: '동의 부여' }).click()
    await ai.getByLabel('동의 사유').fill('AI 학습 동의')
    await ai.getByRole('button', { name: '부여 확정' }).click()
    await expect(ai.getByText('현재 상태: 동의함')).toBeVisible()
    expect(env.consent.writes.at(-1)).toEqual({ call: 'POST /farm-businesses/farm-1/consents', body: { consent_type: 'AI_TRAINING', reason: 'AI 학습 동의' } })

    // revoking AI leaves the anonymous statistics consent as it is
    await ai.getByRole('button', { name: '동의 철회' }).click()
    await ai.getByLabel('철회 사유').fill('AI 학습 철회')
    await ai.getByRole('button', { name: '철회 확정' }).click()
    await expect(ai.getByText('현재 상태: 철회함')).toBeVisible()
    await expect(anon.getByText('현재 상태: 동의함')).toBeVisible()
    expect(env.consent.writes.at(-1)?.body).toEqual({ consent_type: 'AI_TRAINING', reason: 'AI 학습 철회' })
    const types = (await historyRows(page)).map((r) => r[1])
    expect(types).toEqual([AI, AI, ANON])
    // no physical-AI / scope / terms fields are ever sent (ADR-0154, BMD-0021)
    for (const w of env.consent.writes) expect(Object.keys(w.body).sort()).toEqual(['consent_type', 'reason'])
    await a11y(page)
  })

  test('TC-FR-CONSENT-04-05-E2E: 이력 불러오기 실패는 안내와 다시 시도를 보이고 동의 조작을 막는다', async ({ page }) => {
    const env = await install(page, as('FARM_OWNER'))
    env.consent.failNextRead = { status: 500, body: { error_code: 'INTERNAL_ERROR', message: '서버 오류', field_errors: [], correlation_id: 'c1' } }
    await openAccounts(page)
    await selectFarm(page)
    await openTab(page, TAB)
    await expect(panel(page).getByText('서버 오류')).toBeVisible()
    await expect(panel(page).getByRole('button', { name: '동의 부여' })).toHaveCount(0)
    await panel(page).getByRole('button', { name: '다시 불러오기' }).click()
    await expect(section(page, ANON).getByText('현재 상태: 미동의')).toBeVisible()
    await a11y(page)
  })

  test('TC-FR-CONSENT-04-05-E2E: 계정을 바꾸면 선택한 계정의 동의 상태를 보인다(계정별 독립)', async ({ page }) => {
    await install(page, as('FARM_OWNER', { memberships: [{ farm_business_id: FARM_1, role_code: 'FARM_OWNER' }, { farm_business_id: FARM_2, role_code: 'FARM_OWNER' }] }), {
      rows: { [FARM_2]: [logRow({ consent_type: 'AI_TRAINING', action: 'GRANT' })] },
    })
    await openConsent(page)
    await expect(section(page, AI).getByText('현재 상태: 미동의')).toBeVisible()
    await selectFarm(page, '무안 영농조합 2농장')
    await openTab(page, TAB)
    await expect(section(page, AI).getByText('현재 상태: 동의함')).toBeVisible()
    await expect(section(page, ANON).getByText('현재 상태: 미동의')).toBeVisible()
    await a11y(page)
  })
})
