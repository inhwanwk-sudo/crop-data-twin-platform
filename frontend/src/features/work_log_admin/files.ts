// @trace FR-WORK-10
// Binary calls of the photo review (ADR-0084/0157), through the shared API client's `getBlob` / `postForm` (QA-D-054): bearer, silent token
// refresh with one resend and the standard error body are handled there. Images are requested by `file_id` only (`GET /files/{file_id}`);
// an <img src> cannot carry the token, hence the Blob.
import { useAuthStore } from '@/stores/auth'

const TIMEOUT_MS = 60_000

/** `GET /files/{file_id}`: the id is the only handle (no query, no path, ADR-0157); the server checks the parent record's permission. */
export async function fetchPhotoBlob(fileId: string): Promise<Blob> {
  return useAuthStore().api().getBlob(`/files/${encodeURIComponent(fileId)}`, { timeoutMs: TIMEOUT_MS })
}

export async function postPhoto(workLogId: string, file: File, channel: 'PC' | 'MOBILE', description: string, farmBusinessId: string | null): Promise<unknown> {
  const form = new FormData()
  form.append('file', file, file.name)
  form.append('channel', channel)
  if (description.trim() !== '') form.append('description', description.trim())
  return useAuthStore()
    .api()
    .postForm(`/work-logs/${encodeURIComponent(workLogId)}/photos`, form, { query: { farm_business_id: farmBusinessId ?? undefined }, timeoutMs: TIMEOUT_MS })
}
