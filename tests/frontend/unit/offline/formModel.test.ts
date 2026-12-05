// @trace FR-WORK-01 FR-WORK-02 FR-WORK-03 FR-AUTH-04
// Pure rules of the mobile quick-entry form (SCR-WORK-M-01, screen spec Core v1.33): defaults, required fields, the payload sent to
// POST /work-logs/sync, and the FIELD_WORKER rule that no price / amount field exists on this screen (ADR-0176 item 2).
import { describe, expect, it } from 'vitest'
import { QUICK_PATH_STEPS, applyPlan, buildPayload, draftFromPayload, newDraft, newLaborRow, newMaterialRow, newEquipmentRow, validateDraft, type Draft } from '@/features/work_log_mobile/formModel'

let n = 0
const id = () => `tmp-${++n}`
const CYCLE = '2027-A01-RICE-KOS-TG-0001'
const WC = '40000000-0000-4000-8000-000000000001'

function filled(over: Partial<Draft> = {}): Draft {
  return { ...newDraft('2027-05-10', id), crop_cycle_id: CYCLE, work_code_id: WC, ...over }
}
const MONEY = /price|amount|cost|rate|pay|profit|sale/i
function keysOf(v: unknown, out: string[] = []): string[] {
  if (Array.isArray(v)) v.forEach((x) => keysOf(x, out))
  else if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) (out.push(k), keysOf(x, out))
  return out
}

describe('defaults and the quick path', () => {
  it('work date is today, no plan, not an exception, ids are generated once', () => {
    const d = newDraft('2027-05-10', id)
    expect(d).toMatchObject({ log_date: '2027-05-10', work_plan_id: '', is_exception_work: false, complete_plan: false, materials: [], labor: [], equipment: [] })
    expect(d.client_temp_id).toMatch(/^tmp-/)
  })
  it('the default path has 3 steps (작형 확인 → 작업코드 → 저장), spec item 11', () => {
    expect(QUICK_PATH_STEPS).toEqual(['작형 확인', '작업코드', '저장'])
  })
  it('choosing a plan fills cycle, work code and unit and marks the plan to be completed (ADR-0064)', () => {
    const d = applyPlan(newDraft('2027-05-10', id), { work_plan_id: 'p1', crop_cycle_id: CYCLE, work_code_id: WC, target_unit: 'kg', target_quantity: 100 })
    expect(d).toMatchObject({ work_plan_id: 'p1', crop_cycle_id: CYCLE, work_code_id: WC, actual_unit: 'kg', complete_plan: true, is_exception_work: false })
  })
  it('an exception work clears the plan (FR-PLAN-03)', () => {
    const d = applyPlan(newDraft('2027-05-10', id), { work_plan_id: 'p1', crop_cycle_id: CYCLE, work_code_id: WC, target_unit: null, target_quantity: null })
    const e = { ...d, is_exception_work: true }
    expect(buildPayload(e)).not.toHaveProperty('work_plan_id')
    expect(buildPayload(e).complete_plan).toBe(false)
  })
})

describe('validation', () => {
  it('cycle, work code and date are required', () => {
    const e = validateDraft({ ...newDraft('2027-05-10', id), log_date: '' })
    expect(Object.keys(e).sort()).toEqual(['crop_cycle_id', 'log_date', 'work_code_id'])
  })
  it('a minimal draft is valid', () => {
    expect(validateDraft(filled())).toEqual({})
  })
  it('the work date cannot be in the future (PastOnly) ', () => {
    expect(validateDraft(filled({ log_date: '2027-05-11' }), '2027-05-10').log_date).toBeTruthy()
  })
  it('actual quantity must be a number of 0 or more; a quantity needs a unit', () => {
    expect(validateDraft(filled({ actual_qty: '-1', actual_unit: 'kg' })).actual_qty).toBeTruthy()
    expect(validateDraft(filled({ actual_qty: 'abc', actual_unit: 'kg' })).actual_qty).toBeTruthy()
    expect(validateDraft(filled({ actual_qty: '3', actual_unit: '' })).actual_unit).toBeTruthy()
    expect(validateDraft(filled({ actual_qty: '0', actual_unit: 'kg' }))).toEqual({})
  })
  it('sub rows are indexed by their position', () => {
    const m = { ...newMaterialRow(id), material_type: 'FERTILIZER' as const, material_name: '', quantity: '0', unit: '' }
    const l = { ...newLaborRow(id), labor_type: '' as const, amount: '' }
    const q = { ...newEquipmentRow(id), equipment_code_id: '', usage_hours: '' }
    const e = validateDraft(filled({ materials: [m], labor: [l], equipment: [q] }))
    expect(Object.keys(e).sort()).toEqual(['equipment[0].equipment_code_id', 'equipment[0].usage_hours', 'labor[0].amount', 'labor[0].labor_type', 'materials[0].material_name', 'materials[0].quantity', 'materials[0].unit'])
  })
})

describe('payload for POST /work-logs/sync', () => {
  it('sends only what was entered; numbers are numbers; every sub row carries its own client_temp_id', () => {
    const d = filled({
      work_plan_id: 'p1', complete_plan: true, details: ' 논두렁 정리 ', actual_qty: '12.5', actual_unit: 'a',
      materials: [{ ...newMaterialRow(id), material_type: 'FERTILIZER', material_name: '요소', quantity: '2.5', unit: 'kg' }],
      labor: [{ ...newLaborRow(id), labor_type: 'HIRED', paid_yn: true, measure: 'HOURS', amount: '4' }],
      equipment: [{ ...newEquipmentRow(id), equipment_code_id: 'eq-1', ownership_type: 'RENTED', usage_hours: '1.5' }],
    })
    const p = buildPayload(d)
    expect(p).toMatchObject({ client_temp_id: d.client_temp_id, crop_cycle_id: CYCLE, work_code_id: WC, log_date: '2027-05-10', work_plan_id: 'p1', complete_plan: true, is_exception_work: false, details: '논두렁 정리', actual_qty: 12.5, actual_unit: 'a' })
    expect(p.materials).toEqual([{ client_temp_id: d.materials[0].id, material_type: 'FERTILIZER', material_name: '요소', quantity: 2.5, unit: 'kg', unit_price_type: 'STANDARD' }])
    expect(p.labor).toEqual([{ client_temp_id: d.labor[0].id, labor_type: 'HIRED', paid_yn: true, work_hours: 4 }])
    expect(p.equipment).toEqual([{ client_temp_id: d.equipment[0].id, equipment_code_id: 'eq-1', ownership_type: 'RENTED', usage_hours: 1.5 }])
  })
  it('labor measured in days sends work_days', () => {
    const p = buildPayload(filled({ labor: [{ ...newLaborRow(id), labor_type: 'SELF', paid_yn: false, measure: 'DAYS', amount: '1' }] }))
    expect(p.labor).toEqual([{ client_temp_id: expect.any(String), labor_type: 'SELF', paid_yn: false, work_days: 1 }])
  })
  it('empty optional fields and empty sections are left out', () => {
    const p = buildPayload(filled())
    expect(Object.keys(p).sort()).toEqual(['client_temp_id', 'complete_plan', 'crop_cycle_id', 'is_exception_work', 'log_date', 'work_code_id'])
  })
  it('no price, rate, amount or worker field exists anywhere in the payload (FIELD_WORKER would be answered 403, ADR-0176 item 2)', () => {
    const d = filled({
      materials: [{ ...newMaterialRow(id), material_type: 'SEED', material_name: '볍씨', quantity: '1', unit: 'kg' }],
      labor: [{ ...newLaborRow(id), labor_type: 'HIRED', paid_yn: true, measure: 'DAYS', amount: '1' }],
      equipment: [{ ...newEquipmentRow(id), equipment_code_id: 'eq-1', usage_hours: '1' }],
    })
    const bad = keysOf(buildPayload(d)).filter((k) => MONEY.test(k) && k !== 'unit_price_type' && k !== 'paid_yn')
    expect(bad).toEqual([])
    expect(keysOf(buildPayload(d))).not.toContain('worker_id')
  })
  it('round trip: an entry opened for editing yields the same payload again (same ids, idempotent resend)', () => {
    const d = filled({ work_plan_id: 'p1', complete_plan: true, details: 'x', actual_qty: '3', actual_unit: 'kg', materials: [{ ...newMaterialRow(id), material_type: 'OTHER', material_name: '비닐', quantity: '5', unit: '장' }] })
    const p = buildPayload(d)
    expect(buildPayload(draftFromPayload(p))).toEqual(p)
  })
})
