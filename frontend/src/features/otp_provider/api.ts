// @trace FR-AUTH-27
// GET/POST /admin/otp-providers, PATCH /admin/otp-providers/{id} (OTP_PROVIDER_MANAGE, SYS_ADMIN only; farm-independent: no farm named).
import { useAuthStore } from '@/stores/auth'
import type { OtpProvider } from './rules'

const api = () => useAuthStore().api()
const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

function asProvider(v: unknown): OtpProvider {
  if (!isObj(v) || typeof v.provider_id !== 'string' || typeof v.provider_name !== 'string' || typeof v.effective_start_date !== 'string') {
    throw new Error('Unexpected otp-providers item')
  }
  const s = (x: unknown) => (typeof x === 'string' ? x : null)
  return {
    provider_id: v.provider_id,
    provider_name: v.provider_name,
    entrusted_task: s(v.entrusted_task),
    entrustment_notice: typeof v.entrustment_notice === 'string' ? v.entrustment_notice : '',
    notice_version: typeof v.notice_version === 'string' ? v.notice_version : '',
    effective_start_date: v.effective_start_date.slice(0, 10),
    effective_end_date: s(v.effective_end_date)?.slice(0, 10) ?? null,
    is_active: v.is_active === true,
  }
}

export async function listProviders(): Promise<OtpProvider[]> {
  const r = await api().get<unknown>('/admin/otp-providers')
  if (!isObj(r) || !Array.isArray(r.items)) throw new Error('Unexpected otp-providers response')
  return r.items.map(asProvider)
}

export async function createProvider(body: Record<string, unknown>): Promise<OtpProvider> {
  return asProvider(await api().post<unknown>('/admin/otp-providers', body))
}

export async function patchProvider(id: string, body: Record<string, unknown>): Promise<OtpProvider> {
  return asProvider(await api().patch<unknown>(`/admin/otp-providers/${encodeURIComponent(id)}`, body))
}
