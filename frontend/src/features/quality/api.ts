// @trace FR-QUAL-01 FR-QUAL-02 FR-QUAL-03 FR-QUAL-04 FR-QUAL-05 FR-QUAL-06
// Quality API calls (API spec Extended v1.10 section 4; backend WO-405 / WO-406, qa-reviewed in WO-416). Online only (ADR-0065 spirit: PC, no offline). Registration, correction, cancel and the
// change request are plain writes (the screen prevents double sends); approve / reject are approval endpoints of API 0.5.3: one Idempotency-Key per intent (see intent.ts), the key is owned by
// the caller and a lost response is retried with the SAME key. Everything goes through the shared ApiClient; no direct fetch.
import { useAuthStore } from '@/stores/auth'
import { listSelectableByGroup } from '@/features/master/api'
import { parseChange, parseChangeList, parseCycles, parseDecision, parseHarvests, parseRates, parseTest, parseTestList, type ChangeList, type CycleOption, type Decision, type GradeChange, type HarvestOption, type QualityTest, type Rates, type TestList } from './types'
import type { CodeLike } from './rules'

const api = () => useAuthStore().api()
export const TIMEOUT_MS = 30_000
export const WRITE_TIMEOUT_MS = 20_000
export const LIST_LIMIT = 500

export async function listCycles(farm: string): Promise<CycleOption[]> {
  return parseCycles(await api().get('/crop-cycles', { query: { farm_business_id: farm } }))
}
/** Harvest records of a cycle (HARVEST_VIEW; only the roles that register a test need them). */
export async function listHarvests(cycle: string): Promise<HarvestOption[]> {
  return parseHarvests(await api().get('/harvest-logs', { query: { crop_cycle_id: cycle }, timeoutMs: TIMEOUT_MS }))
}
/** QUALITY_GRADE_SYSTEM codes (Core /code-details?selectable=true): the two systems (groups) and their grades. */
export async function loadGradeCodes(): Promise<CodeLike[]> {
  return (await listSelectableByGroup('QUALITY_GRADE_SYSTEM')).map((d) => ({ detail_id: d.detail_id, parent_detail_id: d.parent_detail_id, detail_code: d.detail_code, detail_name: d.detail_name, review_status: d.review_status }))
}
export async function listTests(cycle: string, farm: string): Promise<TestList> {
  return parseTestList(await api().get('/quality-tests', { query: { crop_cycle_id: cycle, farm_business_id: farm, limit: LIST_LIMIT }, timeoutMs: TIMEOUT_MS }))
}
export async function getTest(id: string, farm: string): Promise<QualityTest> {
  return parseTest(await api().get(`/quality-tests/${encodeURIComponent(id)}`, { query: { farm_business_id: farm }, timeoutMs: TIMEOUT_MS }))
}
export async function getRates(cycle: string, farm: string): Promise<Rates> {
  return parseRates(await api().get(`/crop-cycles/${encodeURIComponent(cycle)}/quality-rates`, { query: { farm_business_id: farm }, timeoutMs: TIMEOUT_MS }))
}
export async function createTest(body: Record<string, unknown>, farm: string): Promise<QualityTest> {
  return parseTest(await api().post('/quality-tests', body, { query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function patchTest(id: string, body: Record<string, unknown>, farm: string): Promise<QualityTest> {
  return parseTest(await api().patch(`/quality-tests/${encodeURIComponent(id)}`, body, { query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function cancelTest(id: string, reason: string, farm: string): Promise<QualityTest> {
  return parseTest(await api().post(`/quality-tests/${encodeURIComponent(id)}/cancel`, { reason }, { query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
/** GET /quality-grade-changes?status=PENDING (QUALITY_VIEW): the approval queue of the account. */
export async function listPending(farm: string): Promise<ChangeList> {
  return parseChangeList(await api().get('/quality-grade-changes', { query: { status: 'PENDING', farm_business_id: farm, limit: LIST_LIMIT }, timeoutMs: TIMEOUT_MS }))
}
export async function historyOf(testId: string, farm: string): Promise<ChangeList> {
  return parseChangeList(await api().get(`/quality-tests/${encodeURIComponent(testId)}/history`, { query: { farm_business_id: farm, limit: LIST_LIMIT }, timeoutMs: TIMEOUT_MS }))
}
export async function requestChange(testId: string, body: { grade_type: string; new_grade_detail_id: string; reason: string }, farm: string): Promise<GradeChange> {
  return parseChange(await api().post(`/quality-tests/${encodeURIComponent(testId)}/grade-changes`, body, { query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
/** Approval endpoint: Idempotency-Key required; an empty body is allowed (the optional comment is not used). */
export async function approveChange(historyId: string, key: string, farm: string): Promise<Decision> {
  return parseDecision(await api().post(`/quality-grade-changes/${encodeURIComponent(historyId)}/approve`, {}, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
export async function rejectChange(historyId: string, reason: string, key: string, farm: string): Promise<Decision> {
  return parseDecision(await api().post(`/quality-grade-changes/${encodeURIComponent(historyId)}/reject`, { reason }, { idempotencyKey: key, query: { farm_business_id: farm }, timeoutMs: WRITE_TIMEOUT_MS }))
}
