// @trace FR-PLAN-02 FR-PLAN-05
// Names for assignee ids and the assignee candidates of a cycle. There is no candidate-list endpoint (RESULT-WO-202 B-1): the
// candidates shown are the current assignments of the cycle (GET /fields/{id}/assignments, FIELD_ASSIGN); the server applies
// the real rule (role FIELD_WORKER/FARM_MANAGER, active member) on save and answers 422 UNPROCESSABLE otherwise.
import { listFieldAssignments } from './api'
import type { Candidate, CycleOption } from './types'

/** All current assignments of the fields behind `cycleIds`; a field whose list cannot be read (no FIELD_ASSIGN) is skipped. */
export async function loadAssignments(cycles: CycleOption[], cycleIds: Iterable<string>): Promise<Candidate[]> {
  const fieldIds = new Set<string>()
  for (const id of cycleIds) {
    const c = cycles.find((x) => x.crop_cycle_id === id)
    if (c) fieldIds.add(c.field_id)
  }
  const results = await Promise.allSettled([...fieldIds].map((f) => listFieldAssignments(f)))
  return results.flatMap((r) => (r.status === 'fulfilled' ? r.value : []))
}

/** Distinct people assigned to a cycle, in the order the server listed them. */
export function candidatesOf(assignments: Candidate[], cycleId: string): Candidate[] {
  const seen = new Set<string>()
  const out: Candidate[] = []
  for (const a of assignments) {
    if (a.crop_cycle_id !== cycleId || seen.has(a.app_user_id)) continue
    seen.add(a.app_user_id)
    out.push(a)
  }
  return out
}

export function nameBook(assignments: Candidate[]): Map<string, Candidate> {
  const m = new Map<string, Candidate>()
  for (const a of assignments) if (!m.has(a.app_user_id)) m.set(a.app_user_id, a)
  return m
}

export const candidateLabel = (c: Candidate): string => (c.user_id && c.user_id !== c.username ? `${c.username} (${c.user_id})` : c.username)

export function assigneeText(book: Map<string, Candidate>, id: string | null): string {
  if (!id) return '미지정'
  return book.get(id)?.username ?? '담당자(이름 확인 불가)'
}
