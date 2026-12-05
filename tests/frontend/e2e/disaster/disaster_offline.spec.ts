// @trace FR-DISASTER-01 FR-DISASTER-02 FR-DISASTER-04 FR-DISASTER-05
// The OFFLINE skeleton cases of the disaster FRs ("모바일 — 네트워크 불안정 시 입력 보존·재시도"). A disaster record is ONLINE ONLY (ADR-0065: growth, pest, disaster and disposal
// registrations are never queued): so "input kept, no duplicate" means (1) with no connection the save button is blocked with the reason and everything typed (and the chosen
// photos) stays, (2) a dead network or a lost answer during the save keeps the input and offers a retry, (3) the retry creates exactly one record (the screen first looks for
// the record an unanswered attempt may have stored; a photo upload resends the SAME Idempotency-Key). There is no outbox for disasters (that is the "해당 없음" part, see RESULT).
// MOCK MODE (support/fakeDisaster.ts): `page.context().setOffline()` = no connection at all; `fake.offline` = the disaster API fails like a dead network; `loseNextPostResponse`
// = the server stored the record but the answer never arrived.
import { test, expect } from '@playwright/test'
import { seriousA11yViolations } from '../../support/a11y'
import { C1, D_LODGING, D_TYPHOON, L_MINE_OPEN } from './support/fakeDisaster'
import { LIST, NEW, TODAY, cause, createPosts, detail, enter, fillRequired, formReady, listReady, openRow, patches, photoPosts, png, region, save } from './support/helpers'

const offlineReason = '연결이 없어 저장할 수 없습니다. 입력한 내용은 그대로 유지됩니다. 연결되면 다시 저장해 주세요.'
const mine = (rows: Array<{ crop_cycle_id: string; start_date: string; created_by: string; damaged_area_m2: number }>, area: number) => rows.filter((r) => r.crop_cycle_id === C1 && r.start_date === TODAY && r.damaged_area_m2 === area)

test('TC-FR-DISASTER-01-16-E2E: 연결이 없으면 입력(사진 포함)은 유지되고 저장은 사유와 함께 막히며, 복구 후 한 번만 전송된다', async ({ page }) => {
  const fake = await enter(page, NEW, 'FIELD_WORKER')
  await formReady(page)
  await page.context().setOffline(true)
  await fillRequired(page, { photos: 2, area: '777' })
  await expect(save(page)).toBeDisabled()
  const status = page.getByRole('status').filter({ hasText: '연결이 없어' })
  await expect(status).toContainText(offlineReason)
  await expect(save(page)).toHaveAttribute('aria-describedby', /.+/) // the reason is wired to the disabled button
  await expect(page.getByLabel('피해면적(㎡)', { exact: true })).toHaveValue('777')
  await expect(cause(page, '태풍')).toBeChecked()
  await expect(page.getByText('증빙사진 2/5장')).toBeVisible()
  expect(createPosts(fake)).toEqual([]) // nothing queued, nothing sent
  await page.context().setOffline(false)
  await expect(save(page)).toBeEnabled()
  await expect(page.getByLabel('피해면적(㎡)', { exact: true })).toHaveValue('777')
  await save(page).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(createPosts(fake)).toHaveLength(1)
  expect(createPosts(fake)[0].files).toHaveLength(2)
  expect(mine(fake.rows, 777)).toHaveLength(1) // no duplicate
})

test('TC-FR-DISASTER-01-16-E2E (unstable): 저장 중 네트워크 오류 → 입력·사진 유지, 다시 시도 → 한 번만 등록(응답이 유실돼도 중복 없음)', async ({ page }) => {
  const fake = await enter(page, NEW, 'FIELD_WORKER')
  await formReady(page)
  await fillRequired(page, { photos: 3, area: '555' })
  const before = fake.rows.length
  // (1) dead network: the request never reaches the server
  fake.offline = true
  await save(page).click()
  await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
  await expect(page.getByRole('alert')).toContainText('입력한 내용은 그대로')
  await expect(page.getByLabel('피해면적(㎡)', { exact: true })).toHaveValue('555')
  await expect(page.getByText('증빙사진 3/5장')).toBeVisible()
  await expect(cause(page, '태풍')).toBeChecked()
  expect(fake.rows).toHaveLength(before)
  // (2) the server stored the record but its answer was lost: the next retry finds it instead of creating a second one
  fake.offline = false
  fake.loseNextPostResponse = true
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('alert')).toContainText('저장하지 못했습니다')
  expect(fake.rows).toHaveLength(before + 1)
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(fake.rows).toHaveLength(before + 1) // still exactly one
  expect(mine(fake.rows, 555)).toHaveLength(1)
  expect(createPosts(fake)).toHaveLength(2) // the dead one + the stored one; the retry sent nothing new
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-DISASTER-02-06-E2E: 손실액 입력 저장 중 네트워크 오류 → 입력 유지, 다시 저장하면 같은 입력이 한 번 반영된다 / 조회 중 끊기면 마지막 목록이 남고 다시 조회로 복구', async ({ page }) => {
  const fake = await enter(page, LIST, 'FARM_MANAGER')
  await listReady(page)
  await openRow(page, '2027-10-01')
  await detail(page).getByRole('button', { name: '손실액 입력' }).click()
  const form = page.getByRole('form', { name: '손실액 입력' })
  await form.getByLabel('손실추정액(원)').fill('1,250,000')
  fake.offline = true
  await form.getByRole('button', { name: '손실액 저장' }).click()
  await expect(page.getByRole('alert').filter({ hasText: '저장하지 못했습니다' })).toBeVisible()
  await expect(form.getByLabel('손실추정액(원)')).toHaveValue('1,250,000')
  expect(fake.rows.find((r) => r.disaster_log_id === L_MINE_OPEN)!.estimated_loss_amount).toBeNull()
  fake.offline = false
  await form.getByRole('button', { name: '손실액 저장' }).click()
  await expect(page.getByRole('status').filter({ hasText: '손실액을 입력했습니다' })).toBeVisible()
  expect(fake.rows.find((r) => r.disaster_log_id === L_MINE_OPEN)!.estimated_loss_amount).toBe(1250000)
  expect(patches(fake)).toHaveLength(2)
  expect(patches(fake)[1].body).toEqual(patches(fake)[0].body) // the same input, resent unchanged
  // reading: the last list stays on screen while the network is down
  fake.offline = true
  await page.getByRole('button', { name: '조회' }).click()
  await expect(page.getByRole('alert')).toContainText('연결')
  await expect(region(page, '재해 기록').getByRole('row', { name: /2027-09-10/ })).toBeVisible()
  fake.offline = false
  await page.getByRole('button', { name: '다시 조회' }).click()
  await expect(page.getByRole('alert')).toHaveCount(0)
  expect(await seriousA11yViolations(page)).toEqual([])
})

test('TC-FR-DISASTER-04-08-E2E: 재해유형(원인)·피해증상 선택은 연결이 끊겨도 유지되고, 복구 후 저장하면 두 코드가 같은 요청에 한 번 실린다', async ({ page }) => {
  const fake = await enter(page, NEW, 'FARM_MANAGER')
  await formReady(page)
  await page.context().setOffline(true)
  await fillRequired(page, { cause: '태풍', area: '444' })
  await page.getByLabel('피해증상', { exact: true }).selectOption({ label: '도복' })
  await expect(save(page)).toBeDisabled()
  await expect(cause(page, '태풍')).toBeChecked()
  await expect(page.getByLabel('피해증상', { exact: true })).toHaveValue(D_LODGING)
  await page.context().setOffline(false)
  await save(page).click()
  await expect(page).toHaveURL(/\/m\/home$/)
  expect(createPosts(fake)).toHaveLength(1)
  expect(createPosts(fake)[0].body).toMatchObject({ disaster_detail_id: D_TYPHOON, symptom_detail_id: D_LODGING, damaged_area_m2: '444' })
  expect(mine(fake.rows, 444)).toHaveLength(1)
})

test('TC-FR-DISASTER-05-08-E2E: 증빙 사진 추가(PC) 중 네트워크 오류 → 파일·설명 유지, 다시 추가해도 같은 Idempotency-Key로 한 장만 늘어난다(응답 유실 포함)', async ({ page }) => {
  const fake = await enter(page, LIST, 'FARM_OWNER')
  await listReady(page)
  await openRow(page, '2027-10-01') // 4 photos
  await detail(page).getByRole('button', { name: '사진 보기' }).click()
  const dlg = page.getByRole('dialog', { name: '증빙 사진' })
  await dlg.getByLabel('사진 파일').setInputFiles(png('retry.png'))
  await dlg.getByLabel('사진 설명').fill('재시도 사진')
  const count = () => fake.photos.filter((p) => p.disaster_log_id === L_MINE_OPEN).length
  expect(count()).toBe(4)
  // (1) dead network
  fake.offline = true
  await dlg.getByRole('button', { name: '사진 추가' }).click()
  await expect(dlg.getByRole('alert')).toContainText('추가하지 못했습니다')
  await expect(dlg.getByLabel('사진 설명')).toHaveValue('재시도 사진')
  expect(count()).toBe(4)
  // (2) stored, answer lost: the retry replays the first answer (same key), no second photo
  fake.offline = false
  fake.loseNextPostResponse = true
  await dlg.getByRole('button', { name: '사진 추가' }).click()
  await expect(dlg.getByRole('alert')).toContainText('추가하지 못했습니다')
  expect(count()).toBe(5)
  await dlg.getByRole('button', { name: '사진 추가' }).click()
  await expect(dlg.getByText('사진을 추가했습니다.')).toBeVisible()
  expect(count()).toBe(5) // exactly one more
  const sent = photoPosts(fake)
  expect(sent).toHaveLength(3)
  const keys = sent.map((w) => w.headers['idempotency-key'])
  expect(new Set(keys).size).toBe(1) // one user action = one key, reused by every retry
  expect(keys[0]).toMatch(/^[0-9a-f-]{36}$/)
  // a NEW user action (another photo) takes a new key; here the log is full, so the screen refuses it without a request
  await expect(dlg.getByRole('button', { name: '사진 추가' })).toBeDisabled()
})
