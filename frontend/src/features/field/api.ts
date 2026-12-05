// @trace FR-FIELD-01 FR-FIELD-02 FR-FIELD-03 FR-FIELD-04 FR-FIELD-05 FR-AUTH-02
// SCR-FIELD-01/02 API calls (API spec Core v1.26 section 2; backend WO-107 passed qa review WO-116).
// farm_business_id comes from the active farm of the user (/auth/me, ADR-0162) and only the list/create calls need it.
// There is no GET /fields/{id} in the spec: the list row is the detail (RESULT-WO-107 section 5 C.10).
import { useAuthStore } from '@/stores/auth'
import type { CreateFieldBody, FieldPatchBody } from './rules'
import {
  parseAssignments,
  parseCycles,
  parseFields,
  parseLeases,
  parsePlots,
  type AssignmentRecord,
  type CycleRef,
  type FieldRecord,
  type LeaseRecord,
  type PlotRecord,
} from './types'

const api = () => useAuthStore().api()

// ---- fields
export async function listFields(farmBusinessId: string, includeCancelled: boolean): Promise<FieldRecord[]> {
  return parseFields(await api().get('/fields', { query: { farm_business_id: farmBusinessId, include_cancelled: includeCancelled ? true : undefined } }))
}
export function createField(farmBusinessId: string, body: CreateFieldBody): Promise<unknown> {
  return api().post('/fields', body, { query: { farm_business_id: farmBusinessId } })
}
export function patchField(fieldId: string, body: FieldPatchBody | { owner_id: string; reason: string }): Promise<unknown> {
  return api().patch(`/fields/${fieldId}`, body)
}
export function cancelField(fieldId: string, reason: string): Promise<unknown> {
  return api().post(`/fields/${fieldId}/cancel`, { reason })
}

// ---- plots
export async function listPlots(fieldId: string): Promise<PlotRecord[]> {
  return parsePlots(await api().get(`/fields/${fieldId}/plots`))
}
export function createPlot(fieldId: string, body: { plot_code: string; plot_name?: string; area_m2: number }): Promise<unknown> {
  return api().post(`/fields/${fieldId}/plots`, body)
}
export function patchPlot(plotId: string, body: Record<string, unknown>): Promise<unknown> {
  return api().patch(`/plots/${plotId}`, body)
}
export function cancelPlot(plotId: string, reason: string): Promise<unknown> {
  return api().post(`/plots/${plotId}/cancel`, { reason })
}

// ---- lease contracts
export async function listLeases(fieldId: string, includeCancelled: boolean): Promise<LeaseRecord[]> {
  return parseLeases(await api().get(`/fields/${fieldId}/lease-contracts`, { query: { include_cancelled: includeCancelled ? true : undefined } }))
}
export function createLease(fieldId: string, body: Record<string, unknown>): Promise<unknown> {
  return api().post(`/fields/${fieldId}/lease-contracts`, body)
}
export function patchLease(leaseId: string, body: Record<string, unknown>): Promise<unknown> {
  return api().patch(`/lease-contracts/${leaseId}`, body)
}
export function cancelLease(leaseId: string, reason: string): Promise<unknown> {
  return api().post(`/lease-contracts/${leaseId}/cancel`, { reason })
}

// ---- assignments (ADR-0108 / ADR-0168)
export async function listAssignments(fieldId: string): Promise<AssignmentRecord[]> {
  return parseAssignments(await api().get(`/fields/${fieldId}/assignments`))
}
export function createAssignment(fieldId: string, body: { user_id: string; crop_cycle_id: string }): Promise<unknown> {
  return api().post(`/fields/${fieldId}/assignments`, body)
}
export function endAssignment(assignmentId: string, reason: string): Promise<unknown> {
  return api().post(`/field-assignments/${assignmentId}/end`, { reason })
}

// ---- crop cycles of a field (GET /crop-cycles?field_id=, CROP_CYCLE_VIEW)
// The crop-cycle API exists since backend WO-201 (qa WO-216). WO-221 checked this adapter against the real answer
// `{items:[{crop_cycle_id, field_id, field_plot_id, status, ...}]}`: the shape matches `parseCycles` (no change needed; the
// account is derived from the field, so no `farm_business_id` is sent). A failure is still treated as "unknown" by the
// callers, and the server's 409/422 answers remain the final judge.
export async function listCyclesOfField(fieldId: string): Promise<CycleRef[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { field_id: fieldId } }))
}
