// @trace FR-WORK-03 FR-WORK-04 FR-WORK-10
// Real transport of the outbox: POST /work-logs/sync (JSON) and POST /work-logs/{id}/photos (multipart), both through the shared API client
// (QA-D-054): bearer, the single silent refresh on 401 TOKEN_EXPIRED with one resend, the standard error body and the timeout live there.
// Photos carry the Idempotency-Key header = the photo's own client id (`photo_id`, ADR-0177 item 1): every retry of the same queued photo uses
// the same key, so a lost response never leaves two photos. The backend side is WO-230; until it is live the header is simply ignored.
import { ApiError } from '@/api'
import { useAuthStore } from '@/stores/auth'
import type { OutboxPhoto, Transport, WorkLogPayload } from './types'

const PHOTO_TIMEOUT_MS = 60_000

export const apiTransport: Transport = {
  async syncBatch(items: WorkLogPayload[]): Promise<unknown> {
    return useAuthStore().api().post('/work-logs/sync', { items })
  },

  async uploadPhoto(workLogId: string, photo: OutboxPhoto): Promise<void> {
    if (!photo.blob) throw new ApiError(400, 'PHOTO_MISSING', '사진 파일이 없습니다', [], null)
    const form = new FormData()
    form.append('file', photo.blob, photo.name)
    form.append('channel', 'MOBILE')
    await useAuthStore()
      .api()
      .postForm(`/work-logs/${encodeURIComponent(workLogId)}/photos`, form, { idempotencyKey: photo.photo_id, timeoutMs: PHOTO_TIMEOUT_MS })
  },
}
