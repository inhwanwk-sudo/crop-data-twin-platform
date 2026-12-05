// @trace FR-WORK-03
// Storage quota rule (ADR-0085, architecture v1.2 section 8): above 80 % of the quota a warning is shown and NEW photos are not stored;
// the input values keep saving (they are tiny).

export interface StorageEstimateLike {
  usage?: number
  quota?: number
}
export interface PhotoStorageState {
  blocked: boolean
  percent: number | null
}

export const PHOTO_BLOCK_RATIO = 0.8

export function photoStorageState(est: StorageEstimateLike | null | undefined): PhotoStorageState {
  const usage = est?.usage
  const quota = est?.quota
  if (typeof usage !== 'number' || typeof quota !== 'number' || quota <= 0) return { blocked: false, percent: null }
  return { blocked: usage / quota > PHOTO_BLOCK_RATIO, percent: Math.round((usage / quota) * 100) }
}

/** Reads the browser estimate; a browser without the API reports "unknown" (never blocks). */
export async function readPhotoStorageState(): Promise<PhotoStorageState> {
  try {
    const est = await globalThis.navigator?.storage?.estimate?.()
    return photoStorageState(est)
  } catch {
    return { blocked: false, percent: null }
  }
}
