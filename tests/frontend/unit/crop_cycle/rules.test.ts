// @trace FR-CYCLE-01 FR-CYCLE-02 FR-CYCLE-03 FR-CYCLE-05 FR-CYCLE-07 FR-CYCLE-08
// Pure rules of SCR-CYCLE-01/02 (WO-221): form validation and request bodies, the state table as the UI offers it,
// the display name. Field names are the API field names. No TC- prefix: the defined FE cases are E2E only.
import { describe, expect, it } from 'vitest'
import {
  buildCreateBody,
  buildTargetPatch,
  cycleTitle,
  emptyCycleForm,
  formFromCycle,
  interruptReason,
  nextStep,
  targetEditReason,
  validateCycleForm,
  validateTargetForm,
  type CycleForm,
} from '@/features/crop_cycle/rules'
import type { CycleRecord } from '@/features/crop_cycle/types'

const filled = (p: Partial<CycleForm> = {}): CycleForm => ({
  ...emptyCycleForm(),
  field_id: 'f1',
  season_year: '2027',
  crop_id: 'c1',
  variety_id: 'v1',
  cultivation_type: 'TRANSPLANT_GENERAL',
  ...p,
})
const cycle = (p: Partial<CycleRecord> = {}): CycleRecord => ({
  crop_cycle_id: '2027-A01-RICE-SINDONGJIN-TRANSPLANT_GENERAL-0001',
  farm_business_id: 'farm-1',
  field_id: 'f1',
  field_plot_id: null,
  plot_code: null,
  season_year: 2027,
  crop_id: 'c1',
  variety_id: 'v1',
  cultivation_type: 'TRANSPLANT_GENERAL',
  cycle_seq: 1,
  cultivation_area_m2: null,
  status: 'PLANNED',
  planned_start_date: null,
  actual_start_date: null,
  end_date: null,
  target_harvest_qty: 5000,
  target_revenue_amount: 9000000,
  crop_code: 'RICE',
  variety_code: 'SINDONGJIN',
  variety_review_status: 'APPROVED',
  cultivation_type_review_status: 'DRAFT',
  ...p,
})

describe('create form (FR-CYCLE-01/05/07)', () => {
  it('requires year, field, crop, variety and cultivation type; the five choices alone are valid', () => {
    expect(validateCycleForm(emptyCycleForm())).toEqual({
      season_year: expect.any(String),
      field_id: expect.any(String),
      crop_id: expect.any(String),
      variety_id: expect.any(String),
      cultivation_type: expect.any(String),
    })
    expect(validateCycleForm(filled())).toEqual({})
  })
  it('rejects a year outside 2000..2100 and a non-integer', () => {
    expect(validateCycleForm(filled({ season_year: '1999' })).season_year).toBeDefined()
    expect(validateCycleForm(filled({ season_year: '2101' })).season_year).toBeDefined()
    expect(validateCycleForm(filled({ season_year: '2027.5' })).season_year).toBeDefined()
    expect(validateCycleForm(filled({ season_year: '2100' })).season_year).toBeUndefined()
  })
  it('targets and area: harvest > 0, revenue >= 0, area > 0; optional when blank', () => {
    expect(validateCycleForm(filled({ target_harvest_qty: '0' })).target_harvest_qty).toBeDefined()
    expect(validateCycleForm(filled({ target_harvest_qty: '-1' })).target_harvest_qty).toBeDefined()
    expect(validateCycleForm(filled({ target_revenue_amount: '-1' })).target_revenue_amount).toBeDefined()
    expect(validateCycleForm(filled({ target_revenue_amount: '0' })).target_revenue_amount).toBeUndefined()
    expect(validateCycleForm(filled({ cultivation_area_m2: '0' })).cultivation_area_m2).toBeDefined()
    expect(validateCycleForm(filled({ target_harvest_qty: 'abc' })).target_harvest_qty).toBeDefined()
    expect(validateCycleForm(filled({ target_harvest_qty: '', target_revenue_amount: '', cultivation_area_m2: '' }))).toEqual({})
  })
  it('the end date may not be before the start date', () => {
    expect(validateCycleForm(filled({ planned_start_date: '2027-05-01', end_date: '2027-04-30' })).end_date).toBeDefined()
    expect(validateCycleForm(filled({ planned_start_date: '2027-05-01', end_date: '2027-05-01' })).end_date).toBeUndefined()
  })
  it('the body carries only the API fields, numbers as numbers, blanks omitted, and never an id or a sequence', () => {
    const body = buildCreateBody(filled({ field_plot_id: 'p1', planned_start_date: '2027-04-01', end_date: '2027-10-31', cultivation_area_m2: '3000', target_harvest_qty: '5,000', target_revenue_amount: '9000000' }))
    expect(body).toEqual({
      field_id: 'f1',
      field_plot_id: 'p1',
      season_year: 2027,
      crop_id: 'c1',
      variety_id: 'v1',
      cultivation_type: 'TRANSPLANT_GENERAL',
      planned_start_date: '2027-04-01',
      end_date: '2027-10-31',
      cultivation_area_m2: 3000,
      target_harvest_qty: 5000,
      target_revenue_amount: 9000000,
    })
    const minimal = buildCreateBody(filled())
    expect(Object.keys(minimal).sort()).toEqual(['crop_id', 'cultivation_type', 'field_id', 'season_year', 'variety_id'])
    expect(JSON.stringify(minimal)).not.toMatch(/crop_cycle_id|cycle_seq|status/)
  })
})

describe('target edit (FR-CYCLE-07)', () => {
  it('starts from the cycle values and sends only what changed; a cleared target is an explicit null', () => {
    const c = cycle()
    const f = formFromCycle(c)
    expect(f.target_harvest_qty).toBe('5000')
    expect(buildTargetPatch(c, f, '')).toEqual({})
    expect(buildTargetPatch(c, { ...f, target_harvest_qty: '5200' }, '')).toEqual({ target_harvest_qty: 5200 })
    expect(buildTargetPatch(c, { ...f, target_revenue_amount: '' }, '')).toEqual({ target_revenue_amount: null })
    expect(buildTargetPatch(c, { ...f, target_harvest_qty: '5200' }, ' 시세 반영 ')).toEqual({ target_harvest_qty: 5200, reason: '시세 반영' })
  })
  it('a FIELD_WORKER payload (no target_revenue_amount) never produces a revenue patch', () => {
    const c = cycle({ target_revenue_amount: undefined })
    expect(formFromCycle(c).target_revenue_amount).toBe('')
    expect(buildTargetPatch(c, formFromCycle(c), '')).toEqual({})
  })
  it('validates the two targets only', () => {
    expect(validateTargetForm(filled({ target_harvest_qty: '0' })).target_harvest_qty).toBeDefined()
    expect(validateTargetForm(filled({ target_revenue_amount: '-5' })).target_revenue_amount).toBeDefined()
    expect(validateTargetForm(filled({ season_year: '' }))).toEqual({})
  })
  it('requires the correction reason once a target changes (ADR-0182 decision 1)', () => {
    const c = cycle()
    const changed = { ...formFromCycle(c), target_harvest_qty: '5200' }
    expect(validateTargetForm(changed, '', c).reason).toBe('수정 사유를 입력해 주세요.')
    expect(validateTargetForm(changed, '  ', c).reason).toBeTruthy()
    expect(validateTargetForm(changed, '시세 반영', c)).toEqual({})
    expect(validateTargetForm(formFromCycle(c), '', c)).toEqual({}) // nothing changed: nothing is sent
    expect(validateTargetForm(filled({ target_harvest_qty: '0' }), '', c).reason).toBeUndefined() // the field error comes first
  })
  it('explains why the targets cannot be edited (spec: 계획 확정 후 수정 불가)', () => {
    expect(targetEditReason('PLANNED')).toBeNull()
    expect(targetEditReason('IN_PROGRESS')).toBe('계획 확정 후 수정 불가')
    expect(targetEditReason('CANCELLED')).toMatch(/읽기 전용/)
  })
})

describe('state table as the UI offers it (FR-CYCLE-03, FR-CYCLE-06)', () => {
  it('the next step: 작업 시작 / 수확 완료, none after harvest (season close lives on SCR-CLOSE-01)', () => {
    expect(nextStep('PLANNED')).toMatchObject({ to: 'IN_PROGRESS', label: '작업 시작' })
    expect(nextStep('IN_PROGRESS')).toMatchObject({ to: 'HARVESTED', label: '수확 완료' })
    for (const s of ['HARVESTED', 'SETTLED', 'CLOSED', 'CANCELLED', 'FAILED'] as const) expect(nextStep(s)).toBeNull()
  })
  it('only a cycle not yet harvested can be interrupted; the reason of a refusal is given', () => {
    expect(interruptReason('PLANNED')).toBeNull()
    expect(interruptReason('IN_PROGRESS')).toBeNull()
    expect(interruptReason('HARVESTED')).toMatch(/수확/)
    expect(interruptReason('CANCELLED')).toMatch(/읽기 전용/)
    expect(interruptReason('CLOSED')).toMatch(/읽기 전용/)
  })
})

describe('display name', () => {
  it('"2027 · 벼 · 신동진 · 일반이앙", with codes as the fallback and the DRAFT mark kept out of the name', () => {
    expect(cycleTitle(cycle(), { crop: '벼', variety: '신동진', cultivation: '일반이앙' })).toBe('2027 · 벼 · 신동진 · 일반이앙')
    expect(cycleTitle(cycle(), {})).toBe('2027 · RICE · SINDONGJIN · TRANSPLANT_GENERAL')
  })
})
