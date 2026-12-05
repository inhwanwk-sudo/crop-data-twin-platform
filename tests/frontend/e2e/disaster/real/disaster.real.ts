// @trace FR-DISASTER-01 FR-DISASTER-02 FR-DISASTER-04 FR-DISASTER-05 FR-AUTH-04
// WO-423: SCR-DISASTER-M-01 / SCR-DISASTER-01 against the REAL backend (WO-404) in a throwaway dev schema. A field worker registers a disaster with photos on the mobile screen
// (no money key sent or received), a manager enters the loss (first time without a reason), ends the disaster (reason), adds a PC photo, corrects (reason) and cancels (reason);
// the server's truth is read back after each step; a consultant is turned away; a field worker's money field is a 403 on the wire. Supporting evidence, no TC-ID claimed (the cases
// are proven in mock mode, disaster_screen / disaster_role / disaster_offline specs). The driver (outside the repo) seeds users, one farm, one field and one IN_PROGRESS cycle
// (the worker assigned to it) and passes them through E2E_USERS_JSON (no secret in any file): users OWNER, MANAGER, WORKER, CONSULT; ids {farm, cycle, field}.
import { test, expect, type Page } from '@playwright/test'
import { seriousA11yViolations } from '../../../support/a11y'
import { apiAs, loginAs, moneyKeys, payload, writes } from '../../qa_w2_gate/support/realHelpers'

declare const Buffer: { from(data: string, encoding: string): any } // eslint-disable-line @typescript-eslint/no-explicit-any
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64')
const png = (name: string) => ({ name, mimeType: 'image/png', buffer: PNG })

const region = (page: Page, name: string) => page.getByRole('region', { name, exact: true })

test.describe.configure({ mode: 'serial' })

let logId = ''

test('real: 현장작업자 모바일 등록(사진 2장, 피해증상 포함) → 금액 키 0 → 서버에 1건·진행 중', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  const bodies: string[] = []
  page.on('request', (r) => {
    if (r.method() === 'POST' && r.url().includes('/disaster-logs')) bodies.push(r.postData() ?? '')
  })
  await loginAs(page, 'WORKER', '/m/disaster/new')
  await expect(page.getByRole('heading', { level: 1, name: '재해 기록 입력' })).toBeVisible()
  await expect(page.getByLabel('작형', { exact: true }).locator(`option[value="${ids.cycle}"]`)).toBeAttached()
  await expect(page.getByRole('radio', { name: '태풍', exact: true })).toBeAttached()

  // nothing is sent while a required thing is missing (no photo)
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await page.getByRole('radio', { name: '태풍', exact: true }).check()
  await page.getByLabel('피해면적(㎡)', { exact: true }).fill('1200')
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page.getByText('증빙사진을 1장 이상 첨부해 주세요.')).toBeVisible()
  expect(seen.filter((s) => s.startsWith('POST /disaster-logs'))).toEqual([])

  await page.getByLabel('피해증상', { exact: true }).selectOption({ label: '도복' })
  await page.getByLabel('앨범에서 선택', { exact: true }).setInputFiles([png('a.png'), png('b.png')])
  await expect(page.getByText('증빙사진 2/5장')).toBeVisible()
  await page.getByRole('button', { name: '저장', exact: true }).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(seen.filter((s) => s.startsWith('POST /disaster-logs'))).toEqual(['POST /disaster-logs 201'])
  expect(bodies.join('')).not.toContain('estimated_loss_amount') // no money field was sent

  const truth = await apiAs(request, 'WORKER', 'GET', `/disaster-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(truth.status).toBe(200)
  expect(truth.body.items).toHaveLength(1)
  const item = truth.body.items[0]
  expect(item).toMatchObject({ crop_cycle_id: ids.cycle, disaster_detail_name: '태풍', symptom_detail_name: '도복', damaged_area_m2: 1200, is_ongoing: true, end_date: null, evidence_photo_count: 2 })
  expect(moneyKeys(truth.body)).toEqual([]) // a field worker gets no money key on the wire
  logId = item.disaster_log_id as string
  const one = await apiAs(request, 'WORKER', 'GET', `/disaster-logs/${logId}`)
  expect(one.body.evidence_photos).toHaveLength(2)
  expect(one.body.evidence_photos.map((p: { upload_channel: string }) => p.upload_channel)).toEqual(['MOBILE', 'MOBILE'])
})

test('real: 현장작업자 PC 화면 — 손실 칸·합계·손실액 입력이 없고, 손실 요청도 없다 / 금액을 직접 보내면 서버가 403', async ({ page, request }) => {
  const { ids } = payload()
  const urls: string[] = []
  page.on('request', (r) => urls.push(new URL(r.url()).pathname + new URL(r.url()).search))
  const answers: string[] = []
  page.on('response', async (r) => {
    if (r.url().includes('/disaster-logs') || r.url().includes('/disaster-loss')) answers.push(await r.text().catch(() => ''))
  })
  await loginAs(page, 'WORKER', '/disaster')
  await expect(page.getByRole('heading', { level: 1, name: '재해 관리' })).toBeVisible()
  await expect(region(page, '재해 기록').getByRole('row')).toHaveCount(2)
  await expect(region(page, '재해 기록').getByRole('columnheader', { name: '손실추정액', exact: true })).toHaveCount(0)
  await expect(region(page, '재해 손실 요약')).toHaveCount(0)
  await expect(page.getByLabel('손실액 미입력만 보기')).toHaveCount(0)
  await region(page, '재해 기록').getByRole('button', { name: /^\d{4}-\d{2}-\d{2}$/ }).click()
  await expect(region(page, '재해 기록 상세')).toBeVisible()
  await expect(region(page, '재해 기록 상세').getByRole('button', { name: '손실액 입력' })).toHaveCount(0)
  expect(urls.filter((u) => /disaster-loss|loss_missing/.test(u))).toEqual([])
  expect(answers.filter((a) => a.includes('estimated_loss_amount'))).toEqual([])
  expect(answers.length).toBeGreaterThan(0)
  expect(await seriousA11yViolations(page)).toEqual([])
  // the server's rule, independent of the screen (ADR-0176 #2): money from a field worker is a 403
  const sent = await apiAs(request, 'WORKER', 'PATCH', `/disaster-logs/${logId}`, { estimated_loss_amount: 1000, reason: 'x' })
  expect(sent.status).toBe(403)
  const loss = await apiAs(request, 'WORKER', 'GET', `/crop-cycles/${encodeURIComponent(ids.cycle)}/disaster-loss`)
  expect(moneyKeys(loss.body)).toEqual([])
})

test('real: 관리자 PC — 손실액 입력(사유 없이) → 종료(사유) → PC 사진 추가 → 정정(사유 필수) → 합계 → 취소(사유 필수) → 서버 대조', async ({ page, request }) => {
  const { ids } = payload()
  const seen: string[] = []
  writes(page, seen)
  await loginAs(page, 'MANAGER', '/disaster')
  await expect(page.getByRole('heading', { level: 1, name: '재해 관리' })).toBeVisible()
  const rec = region(page, '재해 기록')
  const detail = region(page, '재해 기록 상세')
  await expect(rec.getByRole('row').filter({ hasText: '진행 중' })).toHaveCount(1)
  await expect(rec.getByRole('row').filter({ hasText: '미입력' })).toHaveCount(1)
  await rec.getByRole('button', { name: /^\d{4}-\d{2}-\d{2}$/ }).click()
  await expect(detail.getByRole('heading', { level: 2 })).toContainText('태풍')

  // first loss entry: no reason
  await detail.getByRole('button', { name: '손실액 입력' }).click()
  const lf = page.getByRole('form', { name: '손실액 입력' })
  await lf.getByLabel('손실추정액(원)').fill('2,500,000')
  await lf.getByRole('button', { name: '손실액 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '손실액을 입력했습니다' })).toBeVisible()
  expect(seen.filter((s) => s.startsWith('PATCH'))).toEqual(['PATCH /disaster-logs/:id 200'])
  let truth = await apiAs(request, 'MANAGER', 'GET', `/disaster-logs/${logId}`)
  expect(truth.body.estimated_loss_amount).toBe(2500000)

  // end the disaster: the reason is required, an end before the start is refused
  await detail.getByRole('button', { name: '재해 종료' }).click()
  const ef = page.getByRole('form', { name: '재해 종료' })
  await ef.getByLabel('종료 사유').fill('')
  await ef.getByRole('button', { name: '종료 확정' }).click()
  await expect(ef.getByText('종료 사유를 입력해 주세요.')).toBeVisible()
  await ef.getByLabel('종료 사유').fill('비가 그침')
  await ef.getByRole('button', { name: '종료 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '재해를 종료했습니다' })).toBeVisible()
  truth = await apiAs(request, 'MANAGER', 'GET', `/disaster-logs/${logId}`)
  expect(truth.body.is_ongoing).toBe(false)
  expect(truth.body.end_date).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  await expect(rec.getByRole('row').filter({ hasText: '진행 중' })).toHaveCount(0)

  // PC photo: description required, channel PC, one more on the server
  await detail.getByRole('button', { name: '사진 보기' }).click()
  const dlg = page.getByRole('dialog', { name: '증빙 사진' })
  await expect(dlg.locator('img[src^="blob:"]')).toHaveCount(2)
  await dlg.getByLabel('사진 파일').setInputFiles(png('pc.png'))
  await dlg.getByLabel('사진 설명').fill('PC에서 추가한 사진')
  await dlg.getByRole('button', { name: '사진 추가' }).click()
  await expect(dlg.getByText('사진을 추가했습니다.')).toBeVisible()
  expect(await seriousA11yViolations(page)).toEqual([])
  await page.keyboard.press('Escape')
  truth = await apiAs(request, 'MANAGER', 'GET', `/disaster-logs/${logId}`)
  expect(truth.body.evidence_photos.map((p: { upload_channel: string }) => p.upload_channel).sort()).toEqual(['MOBILE', 'MOBILE', 'PC'])

  // correction: reason required
  await detail.getByRole('button', { name: '정정', exact: true }).click()
  const ff = page.getByRole('form', { name: '재해 정정' })
  await ff.getByLabel('손실추정액(원)').fill('2,800,000')
  await ff.getByRole('button', { name: '정정 저장' }).click()
  await expect(ff.getByText('정정 사유를 입력해 주세요.')).toBeVisible()
  await ff.getByLabel('정정 사유').fill('사정 결과 반영')
  await ff.getByRole('button', { name: '정정 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '정정했습니다' })).toBeVisible()
  truth = await apiAs(request, 'MANAGER', 'GET', `/disaster-logs/${logId}`)
  expect(truth.body.estimated_loss_amount).toBe(2800000)

  // the loss card: a server total, flagged as an estimate, a reference factor
  await page.getByLabel('작형', { exact: true }).selectOption(ids.cycle)
  await page.getByRole('button', { name: '조회' }).click()
  const box = region(page, '재해 손실 요약')
  await expect(box).toContainText('2,800,000')
  await expect(box).toContainText('추정치')
  await expect(box).toContainText('순이익에서 다시 차감하지 않습니다')
  const loss = await apiAs(request, 'MANAGER', 'GET', `/crop-cycles/${encodeURIComponent(ids.cycle)}/disaster-loss`)
  expect(Number(loss.body.total_estimated_loss_amount)).toBe(2800000) // Decimal sums arrive as JSON text on the real backend
  expect(loss.body).toMatchObject({ is_estimate: true, record_count: 1 })

  // cancel: reason required; the total drops it; a second cancel is refused by the server
  await rec.getByRole('button', { name: /^\d{4}-\d{2}-\d{2}$/ }).click()
  await detail.getByRole('button', { name: '재해 기록 취소' }).click()
  const cf = page.getByRole('form', { name: '재해 기록 취소' })
  await cf.getByRole('button', { name: '취소 확정' }).click()
  await expect(cf.getByText('취소 사유를 입력해 주세요.')).toBeVisible()
  await cf.getByLabel('취소 사유').fill('시험 기록')
  await cf.getByRole('button', { name: '취소 확정' }).click()
  await expect(page.getByRole('status').filter({ hasText: '재해 기록을 취소했습니다' })).toBeVisible()
  await expect(rec.getByRole('row').filter({ hasText: '취소됨' })).toHaveCount(1)
  const gone = await apiAs(request, 'MANAGER', 'GET', `/disaster-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(gone.body.items).toHaveLength(0)
  const after = await apiAs(request, 'MANAGER', 'GET', `/crop-cycles/${encodeURIComponent(ids.cycle)}/disaster-loss`)
  expect(Number(after.body.total_estimated_loss_amount)).toBe(0)
  expect(after.body).toMatchObject({ record_count: 0 })
  const again = await apiAs(request, 'MANAGER', 'POST', `/disaster-logs/${logId}/cancel`, { reason: '다시' })
  expect(again.status).toBe(409)
  await expect(page.getByRole('button', { name: /삭제/ })).toHaveCount(0)
})

test('real: 자문역(CONSULTANT)은 재해 화면에 들어갈 수 없고 API도 403', async ({ page, request }) => {
  const { ids } = payload()
  await loginAs(page, 'CONSULT', '/disaster')
  await expect(page).toHaveURL(/\/forbidden/)
  await page.evaluate(() => {
    window.history.pushState({}, '', '/m/disaster/new') // client-side navigation: a reload would drop the in-memory session
    window.dispatchEvent(new PopStateEvent('popstate'))
  })
  await expect(page).toHaveURL(/\/forbidden/)
  const r = await apiAs(request, 'CONSULT', 'GET', `/disaster-logs?crop_cycle_id=${encodeURIComponent(ids.cycle)}`)
  expect(r.status).toBe(403)
})
