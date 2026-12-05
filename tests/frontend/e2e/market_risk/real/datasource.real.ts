// @trace FR-DATASRC-01 FR-DATASRC-02 FR-AUTH-04
// WO-427: SCR-MASTER-04 against the REAL backend (WO-410, DDL 29 build) in a throwaway dev schema. A SYS_ADMIN registers a source with the three Extended fields (the server's truth is read back),
// re-checks it (before/after + reason -> PATCH), bans another with a reason; a FARM_MANAGER only reads (no write button); a FIELD_WORKER is turned away without one data-source request.
// Supporting evidence, no TC-ID claimed (the cases are proven in mock mode). The driver (outside the repo) seeds users, one farm, a field and a rice cycle and passes them through E2E_USERS_JSON (no
// secret in any file): users SYSADMIN, OWNER, SALES, MANAGER, WORKER; ids {farm, cycle, crop_id}.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, payload, writes } from '../../qa_w2_gate/support/realHelpers'

const panel = (page: Page) => page.getByRole('region', { name: '데이터 소스 상세', exact: true })
const table = (page: Page) => page.getByRole('region', { name: '데이터 소스 목록', exact: true })
const lbl = (page: Page, l: string) => page.getByLabel(l, { exact: true })

test.describe.configure({ mode: 'serial' })

let sourceId = ''

test('real: SYS_ADMIN이 Extended 3필드를 포함해 출처를 등록하고(기본 검토 대기), 재확인(변경 전후+사유)으로 제한 사용으로 바꾼다', async ({ page, request }) => {
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'SYSADMIN', '/master/data-sources')
  await expect(page.getByRole('heading', { level: 1, name: '외부데이터 소스 관리' })).toBeVisible()
  await page.getByRole('button', { name: '소스 추가', exact: true }).click()
  await lbl(page, '제공기관').fill('실연동 유통공사')
  await lbl(page, '데이터명').fill('실연동 도매시세')
  await lbl(page, '출처 URL').fill('https://example.invalid/real/wholesale')
  await lbl(page, '라이선스 유형').fill('이용 허락 필요')
  await lbl(page, '이용범위').fill('내부 참고용')
  await lbl(page, '확인일').fill('2026-12-01')
  await lbl(page, '제한사항').fill('재배포 금지')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByText('데이터 소스를 등록했습니다')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /data-sources'))).toEqual(['POST /data-sources 201'])
  const row = table(page).getByRole('row', { name: /실연동 도매시세/ })
  await expect(row).toContainText('검토 대기')

  const truth = await apiAs(request, 'SYSADMIN', 'GET', '/data-sources')
  expect(truth.status).toBe(200)
  const made = truth.body.items.find((s: { source_name: string }) => s.source_name === '실연동 도매시세')
  expect(made).toMatchObject({ source_org: '실연동 유통공사', review_status: 'PENDING_REVIEW', usage_scope: '내부 참고용', restriction_note: '재배포 금지' })
  expect(String(made.checked_at).slice(0, 10)).toBe('2026-12-01')
  sourceId = made.source_id as string

  // re-check: status + restriction, shown before/after, reason mandatory
  await row.getByRole('button').click()
  await panel(page).getByRole('button', { name: '수정', exact: true }).click()
  await lbl(page, '검토상태').selectOption({ label: '제한 사용' })
  await lbl(page, '제한사항').fill('비영리 목적만 사용')
  await page.getByRole('button', { name: '변경 내용 확인', exact: true }).click()
  const dlg = page.getByRole('dialog', { name: '정정 사유 확인' })
  await expect(dlg).toContainText('검토 대기')
  await expect(dlg).toContainText('비영리 목적만 사용')
  await dlg.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(dlg).toContainText('사유를 입력해 주세요.')
  await dlg.getByLabel('사유', { exact: true }).fill('약관 재확인')
  await dlg.getByRole('button', { name: '정정 저장', exact: true }).click()
  await expect(page.getByText('재확인 결과를 기록했습니다')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH /data-sources'))).toEqual(['PATCH /data-sources/:id 200'])
  await expect(table(page).getByRole('row', { name: /실연동 도매시세/ })).toContainText('제한 사용')
  const after = await apiAs(request, 'SYSADMIN', 'GET', `/data-sources/${sourceId}`)
  expect(after.body).toMatchObject({ review_status: 'RESTRICTED_USE', restriction_note: '비영리 목적만 사용' })
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('real: 출처 사용 금지는 사유 입력 후에만 적용되고, 서버에도 사유 없는 변경은 400이다', async ({ page, request }) => {
  const created = await apiAs(request, 'SYSADMIN', 'POST', '/data-sources', {
    source_org: '실연동 포털',
    source_name: '실연동 시세 크롤링',
    source_url: 'https://example.invalid/real/crawl',
    license_type: '이용 불가',
    usage_scope: '없음',
    checked_at: '2026-12-01',
    restriction_note: '재배포 금지',
  })
  expect(created.status).toBe(201)
  const id = created.body.source_id as string
  const noReason = await apiAs(request, 'SYSADMIN', 'PATCH', `/data-sources/${id}`, { review_status: 'PROHIBITED' })
  expect(noReason.status).toBe(400)

  await loginAs(page, 'SYSADMIN', '/master/data-sources')
  await expect(page.getByRole('heading', { level: 1, name: '외부데이터 소스 관리' })).toBeVisible()
  await table(page).getByRole('row', { name: /실연동 시세 크롤링/ }).getByRole('button').click()
  await panel(page).getByRole('button', { name: '사용 금지', exact: true }).click()
  const dlg = page.getByRole('dialog', { name: '사용 금지' })
  await dlg.getByRole('button', { name: '사용 금지', exact: true }).click()
  await expect(dlg).toContainText('사유를 입력해 주세요.')
  await dlg.getByLabel('사유', { exact: true }).fill('재배포 금지 조항 확인')
  await dlg.getByRole('button', { name: '사용 금지', exact: true }).click()
  await expect(table(page).getByRole('row', { name: /실연동 시세 크롤링/ })).toContainText('사용 금지')
  const truth = await apiAs(request, 'SYSADMIN', 'GET', `/data-sources/${id}`)
  expect(truth.body.review_status).toBe('PROHIBITED')
})

test('real: FARM_MANAGER는 조회만(쓰기 버튼 없음), FIELD_WORKER는 URL 직접 진입도 차단되고 요청 0건', async ({ page, request }) => {
  await loginAs(page, 'MANAGER', '/master/data-sources')
  await expect(page.getByRole('heading', { level: 1, name: '외부데이터 소스 관리' })).toBeVisible()
  await expect(table(page).getByRole('row')).not.toHaveCount(1)
  await expect(page.getByRole('button', { name: '소스 추가', exact: true })).toHaveCount(0)
  await table(page).getByRole('row').nth(1).getByRole('button').click()
  await expect(panel(page).getByRole('button', { name: /^수정$|사용 금지/ })).toHaveCount(0)
  await expect(page.getByText('조회 전용입니다').first()).toBeVisible()
  // the server agrees: a manager's write is refused
  const denied = await apiAs(request, 'MANAGER', 'PATCH', `/data-sources/${sourceId}`, { review_status: 'APPROVED', reason: 'x' })
  expect(denied.status).toBe(403)

  const urls: string[] = []
  const w = await page.context().newPage()
  w.on('request', (r) => urls.push(new URL(r.url()).pathname))
  await loginAs(w, 'WORKER', '/master/data-sources')
  await expect(w).toHaveURL(/\/forbidden/)
  expect(urls.filter((u) => u.includes('data-sources'))).toEqual([])
  const wk = await apiAs(request, 'WORKER', 'GET', '/data-sources')
  expect(wk.status).toBe(403)
  expect(payload().ids.farm).toBeTruthy()
})
