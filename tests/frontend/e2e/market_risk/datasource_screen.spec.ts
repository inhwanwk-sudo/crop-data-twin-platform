// @trace FR-DATASRC-01 FR-DATASRC-02
// SCR-MASTER-04 외부데이터 소스 관리 (WO-427): the MVP-Extended fields (이용범위, 확인일, 제한사항) are ACTIVE and required, the review status has four values (검토 대기 / 제한 사용 / 사용 가능 /
// 사용 금지, each a text badge with an icon), a re-check is a PATCH with the changes shown before/after and a mandatory reason, 사용 금지 needs a reason. MOCK MODE (support/fakeRisk.ts follows
// API spec Extended v1.10 section 7 and RESULT-WO-410). The older W1 case TC-FR-MASTER-03-05 (master/master_crops_sources.spec.ts) is kept and its Extended parts follow this change (RESULT).
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { S_PEND } from './support/fakeRisk'
import { SOURCES, badges, dialog, enter, sourcePatches, sourcePosts } from './support/helpers'

const panel = (page: Page) => page.getByRole('region', { name: '데이터 소스 상세', exact: true })
const table = (page: Page) => page.getByRole('region', { name: '데이터 소스 목록', exact: true })
const row = (page: Page, name: RegExp | string) => table(page).getByRole('row', { name })
const save = (page: Page) => page.getByRole('button', { name: '저장', exact: true })
const lbl = (page: Page, l: string) => page.getByLabel(l, { exact: true })
const ready = async (page: Page) => {
  await expect(page.getByRole('heading', { level: 1, name: '외부데이터 소스 관리' })).toBeVisible()
  await expect(table(page).getByRole('row')).not.toHaveCount(0)
}

test.describe('SCR-MASTER-04 (Extended 필드 활성)', () => {
  test('TC-FR-DATASRC-01-07-E2E: 화면 흐름 — SCR-MASTER-04 (4값 검토상태 배지, 등록: Extended 3필드 필수, 재확인: 변경 전후 + 사유 필수, 사용 금지)', async ({ page }) => {
    const fake = await enter(page, SOURCES, 'SYS_ADMIN')
    await ready(page)
    for (const c of ['제공기관', '데이터명', '라이선스 유형', '검토상태', '확인일']) await expect(table(page).getByRole('columnheader', { name: c, exact: true })).toBeAttached()
    await expect(table(page).getByRole('row')).toHaveCount(5) // header + 4

    // four values, each a badge with its text (colour is only a second cue)
    await expect(row(page, /동네예보/)).toContainText('사용 가능')
    await expect(row(page, /병해충 예찰 DB/)).toContainText('검토 대기')
    await expect(row(page, /도매시세/)).toContainText('제한 사용')
    await expect(row(page, /시세 크롤링/)).toContainText('사용 금지')
    await expect(row(page, /동네예보/)).toContainText('2027-09-01')

    // detail: the Extended fields are shown (no "MVP-Extended" disabled notice any more) and the actions are enabled for a manager
    await row(page, /병해충 예찰 DB/).getByRole('button').click()
    await expect(panel(page)).toContainText('이용범위')
    await expect(panel(page)).toContainText('조회·참고용')
    await expect(panel(page)).toContainText('제한사항')
    await expect(panel(page)).toContainText('약관 확인 중')
    await expect(panel(page)).not.toContainText('MVP-Extended')
    await expect(panel(page).getByRole('button', { name: '수정', exact: true })).toBeEnabled()
    await expect(panel(page).getByRole('button', { name: '사용 금지', exact: true })).toBeEnabled()

    // 수정 (재확인): change the status and the restriction; before/after + reason; only the changed fields go out
    await panel(page).getByRole('button', { name: '수정', exact: true }).click()
    for (const l of ['라이선스 유형', '이용범위', '확인일', '제한사항', '검토상태']) await expect(lbl(page, l)).toBeEnabled()
    await expect(page.getByRole('button', { name: '변경 내용 확인', exact: true })).toBeVisible()
    await page.getByRole('button', { name: '변경 내용 확인', exact: true }).click() // nothing changed
    await expect(page.getByText('변경한 내용이 없습니다.')).toBeVisible()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await lbl(page, '검토상태').selectOption({ label: '제한 사용' })
    await lbl(page, '제한사항').fill('비영리 목적에 한해 사용')
    await page.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
    const dlg = dialog(page, '정정 사유 확인')
    await expect(dlg).toContainText('검토 대기')
    await expect(dlg).toContainText('제한 사용')
    await expect(dlg).toContainText('약관 확인 중')
    await expect(dlg).toContainText('비영리 목적에 한해 사용')
    await dlg.getByRole('button', { name: '정정 저장', exact: true }).click()
    await expect(dlg).toContainText('사유를 입력해 주세요.')
    expect(sourcePatches(fake)).toEqual([])
    await dlg.getByLabel('사유', { exact: true }).fill('제공기관 약관 재확인')
    await dlg.getByRole('button', { name: '정정 저장', exact: true }).click()
    await expect(page.getByText('재확인 결과를 기록했습니다')).toBeVisible()
    expect(sourcePatches(fake)).toHaveLength(1)
    expect(sourcePatches(fake)[0].key).toBe(`PATCH /data-sources/${S_PEND}`)
    expect(sourcePatches(fake)[0].body).toEqual({ review_status: 'RESTRICTED_USE', restriction_note: '비영리 목적에 한해 사용', reason: '제공기관 약관 재확인' })
    await expect(row(page, /병해충 예찰 DB/)).toContainText('제한 사용')

    // 사용 금지: a reason is mandatory; afterwards the source is shown as banned
    await row(page, /병해충 예찰 DB/).getByRole('button').click()
    await panel(page).getByRole('button', { name: '사용 금지', exact: true }).click()
    const ban = dialog(page, '사용 금지')
    await ban.getByRole('button', { name: '사용 금지', exact: true }).click()
    await expect(ban).toContainText('사유를 입력해 주세요.')
    await ban.getByLabel('사유', { exact: true }).fill('재배포 금지 조항 확인')
    await ban.getByRole('button', { name: '사용 금지', exact: true }).click()
    await expect(row(page, /병해충 예찰 DB/)).toContainText('사용 금지')
    expect(sourcePatches(fake)[1].body).toEqual({ review_status: 'PROHIBITED', reason: '재배포 금지 조항 확인' })
    await row(page, /병해충 예찰 DB/).getByRole('button').click()
    await expect(panel(page)).toContainText('사용 금지입니다')
    await expect(panel(page).getByRole('button', { name: '사용 금지', exact: true })).toHaveCount(0) // nothing left to ban
    await expect(panel(page).getByRole('button', { name: '수정', exact: true })).toBeEnabled() // a re-check can lift it again
    expect(fake.sources.find((s) => s.source_id === S_PEND)!.review_status).toBe('PROHIBITED')
    expect(await seriousA11yViolations(page)).toEqual([])
  })

  test('TC-FR-DATASRC-01-07-E2E (등록): 필수 8항목(이용범위·확인일·제한사항 포함)을 검증하고, 기본 검토상태 PENDING_REVIEW로 등록한다', async ({ page }) => {
    const fake = await enter(page, SOURCES, 'SYS_ADMIN')
    await ready(page)
    await page.getByRole('button', { name: '소스 추가', exact: true }).click()
    await save(page).click()
    for (const l of ['제공기관', '데이터명', '출처 URL', '라이선스 유형', '이용범위', '확인일', '제한사항']) await expect(lbl(page, l)).toHaveAttribute('aria-invalid', 'true')
    for (const l of ['이용범위', '확인일', '제한사항']) await expect(lbl(page, l)).toBeEnabled() // active, not the old disabled MVP-Extended block
    await expect(page.getByText('Extended 단계에서 활성화')).toHaveCount(0)
    expect(sourcePosts(fake)).toEqual([])
    await expect(lbl(page, '검토상태')).toHaveValue('PENDING_REVIEW')
    await lbl(page, '제공기관').fill('통계청')
    await lbl(page, '데이터명').fill('농가경제조사')
    await lbl(page, '출처 URL').fill('not a url')
    await lbl(page, '라이선스 유형').fill('공공누리 1유형')
    await lbl(page, '이용범위').fill('조회·통계 참고')
    await lbl(page, '확인일').fill('2027-10-01')
    await lbl(page, '제한사항').fill('출처 표시')
    await save(page).click()
    await expect(lbl(page, '출처 URL')).toHaveAttribute('aria-invalid', 'true') // http(s) URL
    expect(sourcePosts(fake)).toEqual([])
    await lbl(page, '확인일').fill('2027-10-21') // tomorrow of the fixed "today"
    await lbl(page, '출처 URL').fill('https://example.invalid/kosis')
    await save(page).click()
    await expect(lbl(page, '확인일')).toHaveAttribute('aria-invalid', 'true') // PastOnly
    await lbl(page, '확인일').fill('2027-10-01')
    await save(page).click()
    await expect(page.getByText('데이터 소스를 등록했습니다')).toBeVisible()
    expect(sourcePosts(fake)).toHaveLength(1)
    expect(sourcePosts(fake)[0].body).toEqual({
      source_org: '통계청',
      source_name: '농가경제조사',
      source_url: 'https://example.invalid/kosis',
      license_type: '공공누리 1유형',
      usage_scope: '조회·통계 참고',
      checked_at: '2027-10-01',
      restriction_note: '출처 표시',
      review_status: 'PENDING_REVIEW',
    })
    await expect(row(page, /농가경제조사/)).toContainText('검토 대기')
    expect(fake.calls.some((c) => c.startsWith('DELETE'))).toBe(false)
  })

  test('TC-FR-DATASRC-01-10-E2E: 외부데이터 소스 관리 — 등록(기본 검토 대기) → 검토상태 변경, 사용 금지는 사유 입력 후 적용, Extended 필드 활성', async ({ page }) => {
    const fake = await enter(page, SOURCES, 'SYS_ADMIN')
    await ready(page)
    await page.getByRole('button', { name: '소스 추가', exact: true }).click()
    await lbl(page, '제공기관').fill('농림축산식품부')
    await lbl(page, '데이터명').fill('농업관측 월보')
    await lbl(page, '출처 URL').fill('https://example.invalid/kreia')
    await lbl(page, '라이선스 유형').fill('공공누리 2유형')
    await lbl(page, '이용범위').fill('내부 참고')
    await lbl(page, '확인일').fill('2027-10-02')
    await lbl(page, '제한사항').fill('변형 금지')
    await save(page).click()
    await expect(row(page, /농업관측 월보/)).toContainText('검토 대기')
    // review: 검토 대기 -> 제한 사용 -> 사용 가능 (each a re-check with a reason)
    for (const [to, reason] of [
      ['제한 사용', '조건부 허용 확인'],
      ['사용 가능', '공공누리 2유형 확인'],
    ] as const) {
      await row(page, /농업관측 월보/).getByRole('button').click()
      await panel(page).getByRole('button', { name: '수정', exact: true }).click()
      await lbl(page, '검토상태').selectOption({ label: to })
      await page.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
      const dlg = dialog(page, '정정 사유 확인')
      await dlg.getByLabel('사유', { exact: true }).fill(reason)
      await dlg.getByRole('button', { name: '정정 저장', exact: true }).click()
      await expect(row(page, /농업관측 월보/)).toContainText(to)
    }
    expect(sourcePatches(fake).map((p) => p.body.review_status)).toEqual(['RESTRICTED_USE', 'APPROVED'])
    // 사용 금지 applies only after the reason is given
    await row(page, /농업관측 월보/).getByRole('button').click()
    await panel(page).getByRole('button', { name: '사용 금지', exact: true }).click()
    await dialog(page, '사용 금지').getByRole('button', { name: '돌아가기', exact: true }).click()
    expect(sourcePatches(fake)).toHaveLength(2)
    await expect(row(page, /농업관측 월보/)).toContainText('사용 가능')
  })

  test('TC-FR-DATASRC-02-03-E2E (SCR-MASTER-04): 검토상태 배지 4종이 목록·상세에 문자와 함께 보이고, 사용 금지 출처에는 안내가 붙는다', async ({ page }) => {
    await enter(page, SOURCES, 'FARM_OWNER')
    await ready(page)
    await expect(badges(table(page))).toHaveCount(4)
    const texts = await badges(table(page)).allTextContents()
    for (const label of ['검토 대기', '제한 사용', '사용 가능', '사용 금지']) expect(texts.some((t) => t.includes(label))).toBe(true)
    await row(page, /시세 크롤링/).getByRole('button').click()
    await expect(panel(page)).toContainText('이 출처는 사용 금지입니다')
    await expect(badges(panel(page))).toContainText('사용 금지')
    await row(page, /도매시세/).getByRole('button').click()
    await expect(panel(page)).toContainText('비영리 목적만 사용')
    await expect(badges(panel(page))).toContainText('제한 사용')
    expect(await seriousA11yViolations(page)).toEqual([])
  })
})
