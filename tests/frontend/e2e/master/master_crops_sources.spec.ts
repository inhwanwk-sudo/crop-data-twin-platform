// @trace FR-MASTER-02 FR-MASTER-03 FR-MASTER-09
// SCR-MASTER-02 (작물/품종, 신뢰등급·검토상태) and SCR-MASTER-04 (외부데이터 소스) screen flows. MOCK MODE (see master_codes.spec.ts).
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { CROPS_URL, SOURCES_URL, dataRows, expectOnScreen, openScreen } from './support/helpers'
import { installMasterFake } from './support/masterFake'

const status = (page: import('@playwright/test').Page) => page.locator('.master-status')
const save = (page: import('@playwright/test').Page) => page.getByRole('button', { name: '저장', exact: true })

test.describe('SCR-MASTER-02 작물·품종', () => {
  test('TC-FR-MASTER-02-11-E2E: 화면 흐름 — SCR-MASTER-02 (품종 신뢰등급·검토상태 관리, 잠정/낮은 등급 표시)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'FARM_OWNER' })
    await openScreen(page, CROPS_URL)
    await expectOnScreen(page, CROPS_URL, '작물·품종 관리')
    await expect(dataRows(page)).toHaveCount(5)
    await page.getByRole('row', { name: /RICE/ }).getByRole('button', { name: /RICE/ }).click()

    // Varieties of the crop with grade and review status; a draft/low-grade one never looks confirmed.
    const varieties = page.getByRole('region', { name: '품종 목록' })
    await expect(varieties.getByRole('row', { name: /SINDONGJIN/ })).toContainText('B등급')
    await expect(varieties.getByRole('row', { name: /SINDONGJIN/ })).toContainText('검토됨')
    const draft = varieties.getByRole('row', { name: /HWANGGEUM/ })
    await expect(draft).toContainText('C등급(낮음)')
    await expect(draft).toContainText('잠정')
    await expect(draft).not.toContainText('승인')

    // 품종 추가: client rules (required, hyphen), then server rules (duplicate).
    await page.getByRole('button', { name: '품종 추가' }).click()
    await save(page).click()
    await expect(page.getByLabel('품종코드')).toHaveAttribute('aria-invalid', 'true')
    await expect(page.getByLabel('품종명')).toHaveAttribute('aria-invalid', 'true')
    await page.getByLabel('품종코드').fill('NEW-VAR')
    await page.getByLabel('품종명').fill('신품종')
    await save(page).click()
    await expect(page.locator('#f-variety-code-error')).toContainText('하이픈(-)은 사용할 수 없습니다')
    expect(fake.writes).toHaveLength(0)
    await page.getByLabel('품종코드').fill('SINDONGJIN')
    await save(page).click()
    await expect(page.locator('#f-variety-code-error')).toContainText('이미 등록된')
    await page.getByLabel('품종코드').fill('NEWVAR')
    await page.getByLabel('신뢰등급').selectOption({ label: 'A등급' })
    await page.getByLabel('검토상태').selectOption({ label: '승인' })
    await save(page).click()
    await expect(status(page)).toContainText('등록했습니다')
    expect(fake.writes.filter((w) => w.call.endsWith('/varieties')).at(-1)!.body).toMatchObject({ variety_code: 'NEWVAR', variety_name: '신품종', confidence_level: 'A', review_status: 'APPROVED', attributes: {} })
    await expect(varieties.getByRole('row', { name: /NEWVAR/ })).toContainText('A등급')

    // 수정: code is locked, grade/status editable; PATCH carries only the changes.
    await varieties.getByRole('row', { name: /NEWVAR/ }).getByRole('button', { name: /NEWVAR/ }).click()
    await page.getByRole('button', { name: '품종 수정' }).click()
    await expect(page.getByLabel('품종코드')).toHaveAttribute('readonly', '')
    await page.getByLabel('신뢰등급').selectOption({ label: 'B등급' })
    await save(page).click()
    await expect(status(page)).toContainText('수정했습니다')
    expect(fake.writes.find((w) => w.call.startsWith('PATCH /varieties'))!.body).toEqual({ confidence_level: 'B' })

    // 사용 종료 (사유 필수) keeps the row, marked, out of new input.
    await page.getByRole('button', { name: '품종 사용 종료' }).click()
    const dialog = page.getByRole('dialog', { name: /품종 사용 종료/ })
    await dialog.getByRole('button', { name: '사용 종료' }).click()
    await expect(dialog.getByLabel('사유')).toHaveAttribute('aria-invalid', 'true')
    await dialog.getByLabel('사유').fill('시험 재배 종료')
    await dialog.getByRole('button', { name: '사용 종료' }).click()
    await expect(status(page)).toContainText('사용 종료했습니다')
    await expect(varieties.getByRole('row', { name: /NEWVAR/ })).toContainText('사용 종료')
    expect(fake.writes.find((w) => w.call.endsWith('/cancel') && w.call.includes('/varieties/'))!.body).toEqual({ reason: '시험 재배 종료' })
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-MASTER-09-13-E2E: 화면 흐름 — SCR-MASTER-02 (확장 작물 4종 등록)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'SYS_ADMIN', crops: ['RICE'] })
    await openScreen(page, CROPS_URL)
    await expect(dataRows(page)).toHaveCount(1)
    const add = async (code: string, name: string, cat: string) => {
      await page.getByRole('button', { name: '작물 추가' }).click()
      await page.getByLabel('작물코드').fill(code)
      await page.getByLabel('작물명').fill(name)
      await page.getByLabel('작물 대분류').selectOption({ label: cat })
      await save(page).click()
      await expect(status(page)).toContainText('등록했습니다')
    }
    // Spec rules first: only the five crop codes, no hyphen.
    await page.getByRole('button', { name: '작물 추가' }).click()
    await page.getByLabel('작물코드').fill('WHEAT')
    await page.getByLabel('작물명').fill('밀')
    await page.getByLabel('작물 대분류').selectOption({ label: '식량작물' })
    await save(page).click()
    await expect(page.locator('#f-crop-code-error')).toContainText('RICE / ONION / GARLIC / SWEETPOTATO / PEPPER')
    await page.getByLabel('작물코드').fill('SWEET-POTATO')
    await save(page).click()
    await expect(page.locator('#f-crop-code-error')).toContainText('하이픈(-)은 사용할 수 없습니다')
    expect(fake.writes).toHaveLength(0)
    await page.getByRole('button', { name: '취소', exact: true }).click()

    await add('ONION', '양파', '채소류')
    await add('GARLIC', '마늘', '채소류')
    await add('SWEETPOTATO', '고구마', '서류')
    await add('PEPPER', '고추', '채소류')
    await expect(dataRows(page)).toHaveCount(5)
    expect(fake.writes.filter((w) => w.call === 'POST /crops').map((w) => w.body.crop_code)).toEqual(['ONION', 'GARLIC', 'SWEETPOTATO', 'PEPPER'])

    // 작물 수정 (코드 고정) and 사용 종료 with reason.
    await page.getByRole('row', { name: /PEPPER/ }).getByRole('button', { name: /PEPPER/ }).click()
    await page.getByRole('button', { name: '작물 수정' }).click()
    await expect(page.getByLabel('작물코드')).toHaveAttribute('readonly', '')
    await page.getByLabel('작물명').fill('풋고추')
    await save(page).click()
    await expect(page.getByRole('row', { name: /PEPPER/ })).toContainText('풋고추')
    await page.getByRole('button', { name: '작물 사용 종료' }).click()
    const dialog = page.getByRole('dialog', { name: /작물 사용 종료/ })
    await dialog.getByLabel('사유').fill('재배 계획 없음')
    await dialog.getByRole('button', { name: '사용 종료' }).click()
    await expect(page.getByRole('row', { name: /PEPPER/ })).toContainText('사용 종료')
    expect(fake.writes.find((w) => w.call.endsWith('/cancel'))!.body).toEqual({ reason: '재배 계획 없음' })
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})

test.describe('SCR-MASTER-04 외부데이터 소스', () => {
  test('TC-FR-MASTER-03-05-E2E: 화면 흐름 — SCR-MASTER-04 (출처·라이선스·검토상태, 금지 표시, Extended 항목 비활성)', async ({ page }) => {
    const fake = await installMasterFake(page, { role: 'SYS_ADMIN' })
    await openScreen(page, SOURCES_URL)
    await expectOnScreen(page, SOURCES_URL, '외부데이터 소스 관리')
    await expect(dataRows(page)).toHaveCount(3)
    for (const c of ['제공기관', '데이터명', '라이선스 유형', '검토상태', '확인일']) await expect(page.getByRole('columnheader', { name: c })).toBeAttached()
    await expect(page.getByRole('row', { name: /시세 크롤링/ })).toContainText('사용 금지')
    await expect(page.getByRole('row', { name: /병해충 예찰 DB/ })).toContainText('검토 대기')
    await expect(page.getByRole('row', { name: /동네예보/ })).toContainText('2026-10-01')

    // Detail: since WO-427 (FR-DATASRC-01, MVP-Extended active) a manager can edit / ban: the buttons are enabled and no "MVP-Extended" notice is left (the PATCH flows are in market_risk/datasource_screen.spec.ts).
    await page.getByRole('row', { name: /동네예보/ }).getByRole('button').click()
    const panel = page.getByRole('region', { name: '데이터 소스 상세' })
    await expect(panel).toContainText('공공누리 1유형')
    await expect(panel.getByRole('button', { name: '수정' })).toBeEnabled()
    await expect(panel.getByRole('button', { name: '사용 금지' })).toBeEnabled()
    await expect(panel).not.toContainText('MVP-Extended')

    // 추가: required fields; the three Extended fields are now ACTIVE and required (input added: 이용범위, 확인일, 제한사항) and are sent.
    await page.getByRole('button', { name: '소스 추가' }).click()
    await save(page).click()
    for (const l of ['제공기관', '데이터명', '출처 URL', '라이선스 유형', '이용범위', '확인일', '제한사항']) await expect(page.getByLabel(l, { exact: true })).toHaveAttribute('aria-invalid', 'true')
    for (const l of ['이용범위', '확인일', '제한사항']) await expect(page.getByLabel(l, { exact: true })).toBeEnabled()
    await page.getByLabel('제공기관', { exact: true }).fill('통계청')
    await page.getByLabel('데이터명', { exact: true }).fill('농가경제조사')
    await page.getByLabel('출처 URL').fill('https://example.invalid/kosis')
    await page.getByLabel('라이선스 유형').fill('공공누리 1유형')
    await page.getByLabel('이용범위', { exact: true }).fill('조회·통계 참고')
    await page.getByLabel('확인일', { exact: true }).fill('2026-11-01')
    await page.getByLabel('제한사항', { exact: true }).fill('출처 표시')
    await save(page).click()
    await expect(status(page)).toContainText('등록했습니다')
    await expect(dataRows(page)).toHaveCount(4)
    const created = fake.writes.find((w) => w.call === 'POST /data-sources')!.body
    expect(created).toEqual({ source_org: '통계청', source_name: '농가경제조사', source_url: 'https://example.invalid/kosis', license_type: '공공누리 1유형', usage_scope: '조회·통계 참고', checked_at: '2026-11-01', restriction_note: '출처 표시', review_status: 'PENDING_REVIEW' })
    expect(fake.calls.some((c) => c.startsWith('PATCH') || c.startsWith('DELETE'))).toBe(false)
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})
