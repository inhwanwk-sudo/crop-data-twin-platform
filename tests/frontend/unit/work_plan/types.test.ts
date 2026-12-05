// @trace FR-PLAN-02 FR-PLAN-04
// Strict parsing of the work-plan API bodies (API spec Core v1.26 section 4; backend WO-202/203/211).
import { describe, expect, it } from 'vitest'
import { parseHistory, parseKpi, parseOverdue, parsePlans } from '@/features/work_plan/types'

describe('parsePlans', () => {
  it('keeps the API field names and leaves expected_cost_amount undefined when the server omitted it (FIELD_WORKER)', () => {
    const [p] = parsePlans({ items: [{ work_plan_id: 'a', crop_cycle_id: 'c', work_code_id: 'w', work_code: 'X', work_name: '파종', planned_date: '2027-05-10', target_quantity: 5, target_unit: 'kg', assignee_id: null, status: 'PLANNED' }] })
    expect(p.work_name).toBe('파종')
    expect(p.expected_cost_amount).toBeUndefined()
    expect(p.assignee_id).toBeNull()
  })
  it('a body of another shape is an error, never an empty list', () => {
    expect(() => parsePlans({ plans: [] })).toThrow()
    expect(() => parsePlans({ items: [{ nothing: 1 }] })).toThrow()
  })
})
describe('parseKpi / parseOverdue / parseHistory', () => {
  it('reads the three rates and the counts; null rates stay null', () => {
    const k = parseKpi({ crop_cycle_id: 'c', scope: 'ALL_PLANS', total_plans: 0, completed_count: 0, delayed_count: 0, on_time_count: 0, cancelled_excluded: 1, completion_rate_pct: null, delay_rate_pct: null, on_time_rate_pct: null })
    expect(k.completion_rate_pct).toBeNull()
    expect(k.cancelled_excluded).toBe(1)
    expect(() => parseKpi({})).toThrow()
  })
  it('overdue items carry overdue_days', () => {
    const [o] = parseOverdue({ items: [{ work_plan_id: 'a', crop_cycle_id: 'c', work_code: 'X', work_name: '파종', planned_date: '2027-05-01', assignee_id: 'u', status: 'DELAYED', overdue_days: 9, field_id: 'f' }] })
    expect(o.overdue_days).toBe(9)
  })
  it('history rows', () => {
    const [h] = parseHistory({ work_plan_id: 'a', items: [{ history_id: 'h', work_plan_id: 'a', changed_field: 'assignee_id', before_value: 'u1', after_value: 'u2', reason: '휴가', changed_by: 'x', changed_at: '2027-05-01T00:00:00+00:00' }] })
    expect(h.changed_field).toBe('assignee_id')
    expect(h.reason).toBe('휴가')
  })
})
