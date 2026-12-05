// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// Consent API calls of SCR-ACCOUNT-01 (API spec Core v1.26 section 14.1). Backend WO-108 passed qa (WO-116).
// The bodies carry only what the API accepts: scope_type / scope_ref_id / terms_version / data_category are refused (400) and never sent.
import { useAuthStore } from '@/stores/auth'
import { parseConsentItem, parseConsentList, parsePolicy, type ConsentItem, type ConsentList, type ConsentType, type DataPolicy, type DataUseScope } from './types'

const api = () => useAuthStore().api()
const base = (farmId: string) => `/farm-businesses/${farmId}`

export async function getPolicy(farmId: string): Promise<DataPolicy> {
  return parsePolicy(await api().get(`${base(farmId)}/data-policy`))
}
export async function patchPolicy(farmId: string, body: { data_use_scope: DataUseScope; reason: string }): Promise<DataPolicy> {
  return parsePolicy(await api().patch(`${base(farmId)}/data-policy`, body))
}
export async function listConsents(farmId: string): Promise<ConsentList> {
  return parseConsentList(await api().get(`${base(farmId)}/consents`))
}
/** A grant and a revoke each add a NEW row to the history (ADR-0074); nothing is updated. */
export async function grantConsent(farmId: string, body: { consent_type: ConsentType; reason?: string }): Promise<ConsentItem> {
  return parseConsentItem(await api().post(`${base(farmId)}/consents`, body))
}
export async function revokeConsent(farmId: string, body: { consent_type: ConsentType; reason?: string }): Promise<ConsentItem> {
  return parseConsentItem(await api().post(`${base(farmId)}/consents/revoke`, body))
}
