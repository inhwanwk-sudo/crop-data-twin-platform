// @trace FR-PLAN-01 FR-PLAN-02 FR-PLAN-04 FR-PLAN-05
// Pure rules of SCR-PLAN-01/02 (WO-222): form modes (ADR-0142), action availability (ADR-0057/0061), calendar grid, KPI text.
import { describe, expect, it } from 'vitest'
import {
  EDITABLE_FIELDS,
  buildCreateBody,
  buildPatchBody,
  buildReassignBody,
  groupByDate,
  isOverdue,
  monthGrid,
  pctText,
  planActions,
  todayKst,
  validateEdit,
  validateReassign,
  validateRegister,
  type PlanPerms,
} from '@/features/work_plan/rules'
import type { PlanRecord } from '@/features/work_plan/types'

const plan = (over: Partial<PlanRecord> = {}): PlanRecord => ({
  work_plan_id: 'p1',
  crop_cycle_id: '2027-A01-RICE-KOS-TG-0001',
  work_code_id: 'wc1',
  work_code: 'W-SEED',
  work_name: '파종',
  planned_date: '2027-05-10',
  target_quantity: 100,
  target_unit: 'kg',
  expected_cost_amount: 50000,
  assignee_id: 'u1',
  status: 'PLANNED',
  ...over,
})
const ALL: PlanPerms = { view: true, create: true, update: true, reassign: true, logCreate: true }

describe('formMode field separation (ADR-0142)', () => {
  it('register edits everything, edit only date/quantity/reason, reassign only assignee/reason', () => {
    expect(EDITABLE_FIELDS.register).toEqual(['crop_cycle_id', 'work_code_id', 'planned_date', 'target_quantity', 'target_unit', 'expected_cost_amount', 'assignee_id'])
    expect(EDITABLE_FIELDS.edit).toEqual(['planned_date', 'target_quantity', 'reason'])
    expect(EDITABLE_FIELDS.reassign).toEqual(['new_assignee_id', 'reason'])
  })
  it('the edit body never names the assignee and the reassign body never names date/quantity', () => {
    const edit = buildPatchBody(plan(), { planned_date: '2027-05-12', target_quantity: '120', reason: '비로 연기' })
    expect(edit).toEqual({ planned_date: '2027-05-12', target_quantity: 120, reason: '비로 연기' })
    expect(Object.keys(edit)).not.toContain('assignee_id')
    const re = buildReassignBody({ new_assignee_id: 'u2', reason: '휴가' })
    expect(re).toEqual({ new_assignee_id: 'u2', reason: '휴가' })
  })
  it('an unchanged edit sends nothing (empty body = no change)', () => {
    expect(buildPatchBody(plan(), { planned_date: '2027-05-10', target_quantity: '100', reason: '' })).toEqual({})
  })
  it('register body carries only what was filled in', () => {
    expect(
      buildCreateBody({ crop_cycle_id: 'c', work_code_id: 'w', planned_date: '2027-05-10', target_quantity: '12.5', target_unit: ' kg ', expected_cost_amount: '', assignee_id: 'u1' }),
    ).toEqual({ crop_cycle_id: 'c', work_code_id: 'w', planned_date: '2027-05-10', target_quantity: 12.5, target_unit: 'kg', assignee_id: 'u1' })
  })
})

describe('validation (field names are API names)', () => {
  it('register requires cycle, work code, date, quantity > 0 and assignee', () => {
    const e = validateRegister({ crop_cycle_id: '', work_code_id: '', planned_date: '', target_quantity: '0', target_unit: '', expected_cost_amount: '-1', assignee_id: '' })
    expect(Object.keys(e).sort()).toEqual(['assignee_id', 'crop_cycle_id', 'expected_cost_amount', 'planned_date', 'target_quantity', 'work_code_id'])
  })
  it('edit needs a reason and a changed value', () => {
    expect(validateEdit(plan(), { planned_date: '2027-05-10', target_quantity: '100', reason: '' }).reason).toBeTruthy()
    expect(validateEdit(plan(), { planned_date: '', target_quantity: 'abc', reason: 'x' })).toMatchObject({ planned_date: expect.any(String), target_quantity: expect.any(String) })
    expect(validateEdit(plan(), { planned_date: '2027-05-12', target_quantity: '100', reason: '연기' })).toEqual({})
  })
  it('reassign needs a different assignee and a reason', () => {
    expect(validateReassign(plan(), { new_assignee_id: '', reason: '' })).toMatchObject({ new_assignee_id: expect.any(String), reason: expect.any(String) })
    expect(validateReassign(plan(), { new_assignee_id: 'u1', reason: '같음' }).new_assignee_id).toBeTruthy()
    expect(validateReassign(plan(), { new_assignee_id: 'u2', reason: '휴가' })).toEqual({})
  })
})

describe('action availability: unavailable = visible but disabled with a reason, no permission = hidden', () => {
  it('open plans allow every action the role may do', () => {
    const a = planActions(plan(), ALL)
    for (const k of ['logRecord', 'edit', 'reassign', 'cancel'] as const) expect(a[k]).toEqual({ visible: true, enabled: true, reason: '' })
  })
  it('a completed plan keeps the actions but disables them with a reason', () => {
    const a = planActions(plan({ status: 'COMPLETED' }), ALL)
    expect(a.logRecord).toMatchObject({ visible: true, enabled: false })
    expect(a.logRecord.reason).toBe('완료됨')
    for (const k of ['edit', 'reassign', 'cancel'] as const) {
      expect(a[k].enabled).toBe(false)
      expect(a[k].reason).not.toBe('')
    }
  })
  it('a cancelled plan is read-only', () => {
    const a = planActions(plan({ status: 'CANCELLED' }), ALL)
    for (const k of ['logRecord', 'edit', 'reassign', 'cancel'] as const) expect(a[k].enabled).toBe(false)
  })
  it('a missing permission hides the action', () => {
    const a = planActions(plan(), { ...ALL, reassign: false, logCreate: false })
    expect(a.reassign.visible).toBe(false)
    expect(a.logRecord.visible).toBe(false)
    expect(a.edit.visible).toBe(true)
  })
  it('a delayed plan is still open', () => {
    expect(planActions(plan({ status: 'DELAYED' }), ALL).edit.enabled).toBe(true)
  })
})

describe('overdue and dates', () => {
  it('overdue = open plan before today (KPI counts it as delayed)', () => {
    expect(isOverdue(plan({ planned_date: '2027-05-09' }), '2027-05-10')).toBe(true)
    expect(isOverdue(plan({ planned_date: '2027-05-10' }), '2027-05-10')).toBe(false)
    expect(isOverdue(plan({ planned_date: '2027-05-09', status: 'COMPLETED' }), '2027-05-10')).toBe(false)
    expect(isOverdue(plan({ planned_date: '2027-05-09', status: 'CANCELLED' }), '2027-05-10')).toBe(false)
  })
  it('today is the Asia/Seoul calendar day', () => {
    expect(todayKst(new Date('2027-05-09T16:30:00Z'))).toBe('2027-05-10')
    expect(todayKst(new Date('2027-05-09T14:59:00Z'))).toBe('2027-05-09')
  })
})

describe('calendar grid (CSS grid, no library)', () => {
  it('covers whole weeks starting on Sunday and flags the days of the month', () => {
    const g = monthGrid(2027, 5) // May 2027 starts on a Saturday
    expect(g.length).toBe(6)
    expect(g.every((w) => w.length === 7)).toBe(true)
    expect(g[0][0]).toEqual({ date: '2027-04-25', inMonth: false })
    expect(g[0][6]).toEqual({ date: '2027-05-01', inMonth: true })
    expect(g.flat().filter((d) => d.inMonth).length).toBe(31)
  })
  it('a month of exactly four weeks has four rows (Feb 2026)', () => {
    expect(monthGrid(2026, 2).length).toBe(4)
  })
  it('groups plans by planned date', () => {
    const m = groupByDate([plan({ work_plan_id: 'a' }), plan({ work_plan_id: 'b' }), plan({ work_plan_id: 'c', planned_date: '2027-05-11' })])
    expect(m.get('2027-05-10')?.map((p) => p.work_plan_id)).toEqual(['a', 'b'])
    expect(m.get('2027-05-11')?.length).toBe(1)
  })
})

describe('KPI text', () => {
  it('null (no plans) is shown as a dash, numbers with one decimal', () => {
    expect(pctText(null)).toBe('-')
    expect(pctText(66.7)).toBe('66.7%')
    expect(pctText(100)).toBe('100.0%')
  })
})
