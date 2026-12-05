// @trace FR-WORK-10 FR-WORK-03
// WO-232 (qa): QA-D-053 closed against the REAL backend - the offline queue's photo upload carries `Idempotency-Key = photo_id` (WO-231), the server
// (WO-230, ADR-0177 item 1) replays the first answer for the same key, and a lost response never leaves two photos. Supporting evidence, no TC-ID
// claimed (the mock-mode cases are in work_log_mobile/photo_idempotency.spec.ts). Run through the driver (QA-WO-232 section 2).
import { test, expect, type Page } from '@playwright/test'
import { apiAs, loginAs, payload, token, API } from '../support/realHelpers'

declare const Buffer: { from(data: string, encoding: string): any } // eslint-disable-line @typescript-eslint/no-explicit-any
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64')
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

test.describe.configure({ mode: 'serial' })

test('real: 같은 Idempotency-Key 로 재전송 = 같은 file_id, 새 키 = 새 사진, 키 길이·형식 (API)', async ({ request }) => {
  const { ids } = payload()
  const t = await token(request, 'WORKER')
  const log = await apiAs(request, 'WORKER', 'POST', '/work-logs', { crop_cycle_id: ids.cycle, work_code_id: ids.wc_base, log_date: '2027-05-13' })
  expect(log.status).toBe(201)
  const url = `${API}/work-logs/${log.body.work_log_id}/photos`
  const up = (key: string | null, name = 'a.png') =>
    request.post(url, { headers: { Authorization: `Bearer ${t}`, ...(key ? { 'Idempotency-Key': key } : {}) }, multipart: { file: { name, mimeType: 'image/png', buffer: PNG }, channel: 'MOBILE' } })
  const key = 'c0ffee00-1111-4222-8333-444455556666' // the shape of a client photo_id (UUID)
  expect(UUID.test(key) && key.length <= 128).toBe(true)
  const first = await up(key)
  expect(first.status()).toBe(201)
  const firstBody = await first.json()
  const again = await up(key)
  expect(again.status()).toBe(201)
  expect((await again.json()).file_id).toBe(firstBody.file_id) // same key -> the first answer again
  const list = await apiAs(request, 'WORKER', 'GET', `/work-logs/${log.body.work_log_id}/photos`)
  expect(list.status).toBe(200)
  const items: unknown[] = Array.isArray(list.body) ? list.body : list.body.items
  expect(items).toHaveLength(1)
  const other = await up('c0ffee00-1111-4222-8333-444455556667')
  expect(other.status()).toBe(201)
  expect((await other.json()).file_id).not.toBe(firstBody.file_id) // a new key is a new photo
  const toolong = await up('k'.repeat(129))
  expect(toolong.status()).toBe(400)
})

test('TC-FR-WORK-10-20-E2E: real 응답이 유실돼도(서버는 저장) 같은 키로 재시도하면 사진은 한 장 (FIELD_WORKER, SCR-WORK-M-01)', async ({ page, request }) => {
  const { ids } = payload()
  const marker = '실연동 사진 재시도'
  const posts: Array<{ key: string | undefined; status: number | null }> = []
  let lostFileId: string | null = null
  let lostOnce = false
  await page.route('**/api/v1/work-logs/*/photos', async (route, req) => {
    if (req.method() !== 'POST') return route.continue()
    const key = req.headers()['idempotency-key']
    if (!lostOnce) {
      lostOnce = true
      const real = await route.fetch() // the server receives and stores the photo ...
      lostFileId = (await real.json()).file_id
      posts.push({ key, status: real.status() })
      await route.abort('failed') // ... but the browser never sees the answer
      return
    }
    const real = await route.fetch()
    posts.push({ key, status: real.status() })
    await route.fulfill({ response: real })
  })
  await loginAs(page, 'WORKER', '/m/work/new')
  await expect(page.getByLabel('작업코드').locator('option')).not.toHaveCount(1)
  await page.getByLabel('작형').selectOption(ids.cycle)
  await page.getByLabel('작업코드').selectOption(ids.wc_base)
  await page.getByLabel('작업 내용(메모)').fill(marker)
  const sum = page.locator('summary', { hasText: /사진/ })
  const det = sum.locator('xpath=..')
  if ((await det.getAttribute('open')) === null) await sum.click()
  await page.getByLabel('사진 촬영·선택').setInputFiles([{ name: 'field.png', mimeType: 'image/png', buffer: PNG }])
  await page.getByRole('button', { name: '저장' }).click()
  await expect.poll(() => posts.length, { timeout: 20_000 }).toBeGreaterThanOrEqual(1)
  // the queue shows the photo as waiting for a retry; send it again
  await page.getByRole('link', { name: '동기화 상태' }).click()
  const listEl = page.getByRole('list', { name: '동기화 목록' })
  await expect(listEl).toContainText('사진 1장')
  const now = page.getByRole('button', { name: '지금 보내기' })
  if (await now.count()) await now.click()
  await expect(listEl).toContainText('사진 1장 업로드 완료', { timeout: 30_000 })
  expect(posts.length).toBe(2)
  expect(posts[0].key).toBeTruthy()
  expect(posts[1].key).toBe(posts[0].key) // the retry carries the same key
  expect(UUID.test(posts[0].key as string) && (posts[0].key as string).length <= 128).toBe(true) // the client key shape is accepted by the server
  expect(posts[1].status).toBe(201) // replay of the first answer
  // server truth: one log of this memo, exactly one photo, and it is the one stored by the lost request
  const logs = await apiAs(request, 'OWNER', 'GET', `/work-logs?farm_business_id=${ids.farm}`)
  const rows: any[] = Array.isArray(logs.body) ? logs.body : logs.body.items // eslint-disable-line @typescript-eslint/no-explicit-any
  const mine = rows.filter((l) => l.details === marker)
  expect(mine).toHaveLength(1)
  const photos = await apiAs(request, 'OWNER', 'GET', `/work-logs/${mine[0].work_log_id}/photos`)
  const items: any[] = Array.isArray(photos.body) ? photos.body : photos.body.items // eslint-disable-line @typescript-eslint/no-explicit-any
  expect(items).toHaveLength(1)
  expect(items[0].file_id).toBe(lostFileId)
})
