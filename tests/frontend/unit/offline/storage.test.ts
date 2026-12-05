// @trace FR-WORK-03
// Storage quota rule (ADR-0085): above 80 % of the quota a warning is shown and NEW photos are not stored; input values keep saving.
import { describe, expect, it } from 'vitest'
import { photoStorageState } from '@/offline/storage'

describe('photoStorageState', () => {
  it('blocks above 80 percent, not at 80', () => {
    expect(photoStorageState({ usage: 800, quota: 1000 }).blocked).toBe(false)
    expect(photoStorageState({ usage: 801, quota: 1000 }).blocked).toBe(true)
  })
  it('unknown estimate never blocks', () => {
    expect(photoStorageState(null).blocked).toBe(false)
    expect(photoStorageState({ usage: 5, quota: 0 }).blocked).toBe(false)
    expect(photoStorageState({}).blocked).toBe(false)
  })
  it('reports a rounded percentage', () => {
    expect(photoStorageState({ usage: 855, quota: 1000 }).percent).toBe(86)
  })
})
