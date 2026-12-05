import { expect, type Page } from '@playwright/test'
import { login } from '../../menu/support/helpers'
import { installFakeWork, type FakeWork, type RoleCode } from './fakeWork'

export const NEW = '/m/work/new'
export const CONFLICTS = '/m/work/conflicts'

// `Buffer` is a Node global the test tsconfig (types: []) does not declare.
const NodeBuffer = (globalThis as any).Buffer
export const bytes = (text: string) => NodeBuffer.from(text)
export const blank = (n: number) => NodeBuffer.alloc(n)
export const JPEG = (name = 'field.jpg') => ({ name, mimeType: 'image/jpeg', buffer: bytes('fake-jpeg-bytes-' + name) })

/** Login (mock mode) with the fake backend of the role; FIELD_WORKER owns the plans of the plan fake (P1 today, P2 overdue). */
export async function enter(page: Page, url: string, opts: { role?: RoleCode; permissions?: string[] } = {}): Promise<FakeWork> {
  const role = opts.role ?? 'FIELD_WORKER'
  const fake = await installFakeWork(page, { role, meOwnsPlans: role === 'FIELD_WORKER', permissions: opts.permissions })
  await login(page, url)
  return fake
}

/** Rows of the IndexedDB outbox (what survives a reload / a dead network). */
export async function outboxRows(page: Page): Promise<Array<Record<string, any>>> {
  return page.evaluate(
    () =>
      new Promise((resolve, reject) => {
        const open = indexedDB.open('farm-offline')
        open.onerror = () => reject(open.error)
        open.onsuccess = () => {
          const db = open.result
          if (!db.objectStoreNames.contains('outbox_work_log')) {
            db.close()
            resolve([])
            return
          }
          const q = db.transaction('outbox_work_log').objectStore('outbox_work_log').getAll()
          q.onsuccess = () => {
            db.close()
            resolve(q.result)
          }
        }
      }),
  )
}

export async function photoRows(page: Page): Promise<Array<Record<string, any>>> {
  return page.evaluate(
    () =>
      new Promise((resolve, reject) => {
        const open = indexedDB.open('farm-offline')
        open.onerror = () => reject(open.error)
        open.onsuccess = () => {
          const db = open.result
          if (!db.objectStoreNames.contains('outbox_photo')) {
            db.close()
            resolve([])
            return
          }
          const q = db.transaction('outbox_photo').objectStore('outbox_photo').getAll()
          q.onsuccess = () => {
            db.close()
            resolve(q.result.map((p: any) => ({ ...p, blob: p.blob ? { size: p.blob.size, type: p.blob.type } : null })))
          }
        }
      }),
  )
}

/** Fills the minimum (cycle + work code) the way a worker does. */
export async function fillMinimum(page: Page, cycle: string, workCode: string) {
  await page.getByLabel('작형').selectOption(cycle)
  await page.getByLabel('작업코드').selectOption(workCode)
}

export async function openSection(page: Page, name: RegExp | string) {
  const summary = page.locator('summary', { hasText: name })
  const details = summary.locator('xpath=..')
  if ((await details.getAttribute('open')) === null) await summary.click()
  return details
}

/** The form is ready when its lookups (cycles, work codes) are loaded. */
export async function formReady(page: Page) {
  await expect(page.getByRole('heading', { level: 1, name: '작업일지 입력' })).toBeVisible()
  await expect(page.getByLabel('작업코드')).toBeEnabled()
  await expect(page.getByLabel('작업코드').locator('option')).not.toHaveCount(1)
}
