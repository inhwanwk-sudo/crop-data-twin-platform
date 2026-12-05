// @trace FR-WORK-10 FR-WORK-03
// QAD053 (ADR-0177 item 1, WO-231 item 5): the offline queue sends a client Idempotency-Key with every photo upload and a retry of the same photo
// uses the same key, so a lost response never leaves two photos. MOCK MODE: the fake records the header; "real backend not run" until WO-230
// has passed (see RESULT-WO-231).
import { test, expect, type Page } from '@playwright/test'
import { C1, WC1 } from './support/fakeWork'
import { JPEG, NEW, enter, fillMinimum, formReady, openSection, photoRows } from './support/helpers'

const status = (page: Page) => page.getByRole('status').filter({ hasText: /저장|전송|검토/ })

test.describe('사진 업로드 멱등 키 (QAD053)', () => {
  test('QAD053-key: 사진마다 키를 보내고(photo_id), 실패 뒤 재시도는 같은 키를 쓴다', async ({ page, context }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await openSection(page, /사진/)
    await page.getByLabel('사진 촬영·선택').setInputFiles([JPEG('k1.jpg')])
    await context.setOffline(true)
    await page.getByRole('button', { name: '임시저장' }).click()
    await expect(status(page)).toContainText('임시 저장되었습니다')
    const [row] = await photoRows(page)
    expect(typeof row.photo_id).toBe('string')
    fake.failPhoto = { status: 503, times: 1 }
    await context.setOffline(false)
    await expect.poll(() => fake.photoCalls).toBeGreaterThanOrEqual(1)
    await page.getByRole('link', { name: '동기화 상태' }).click()
    await expect(page.getByRole('list', { name: '동기화 목록' })).toContainText('사진 1장 업로드 재시도 대기')
    await page.getByRole('button', { name: '지금 보내기' }).click()
    await expect(page.getByRole('list', { name: '동기화 목록' })).toContainText('사진 1장 업로드 완료')
    expect(fake.photoKeys).toHaveLength(2)
    expect(fake.photoKeys[0]).toBe(row.photo_id)
    expect(fake.photoKeys[1]).toBe(row.photo_id)
    expect(fake.logs[0].photos).toHaveLength(1)
  })

  test('QAD053-two: 사진 두 장은 서로 다른 키를 쓴다', async ({ page }) => {
    const fake = await enter(page, NEW)
    await formReady(page)
    await fillMinimum(page, C1, WC1)
    await openSection(page, /사진/)
    await page.getByLabel('사진 촬영·선택').setInputFiles([JPEG('a.jpg'), JPEG('b.jpg')])
    await page.getByRole('button', { name: '저장' }).click()
    await expect(status(page)).toContainText('저장되었습니다')
    await expect.poll(() => fake.photoKeys.length).toBe(2)
    expect(new Set(fake.photoKeys).size).toBe(2)
    expect(fake.photoKeys.every((k) => typeof k === 'string' && k.length > 0)).toBe(true)
  })
})
