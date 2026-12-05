// @trace FR-FIELD-01 FR-FIELD-02 FR-FIELD-03 FR-FIELD-04 FR-FIELD-05
// Pure rules of SCR-FIELD-01/02 (WO-114). No TC- prefix: the defined FE cases are E2E only (test_cases.csv); these
// unit tests claim no case. Field names are the API field names (screen spec = API spec Core v1.26 section 2).
import { describe, expect, it } from 'vitest'
import {
  buildCreateBody,
  buildLeaseBody,
  buildLeasePatch,
  buildPatchBody,
  buildPlotCreateBody,
  buildPlotPatchBody,
  canChangeOwner,
  emptyFieldForm,
  emptyLeaseForm,
  emptyPlotForm,
  formFromField,
  formFromLease,
  isPeriodOver,
  parseCoordinates,
  plotAreaSum,
  polygonToText,
  validateFieldForm,
  validateLeaseForm,
  validateOwnerChange,
  validatePlotForm,
} from '@/features/field/rules'
import type { FieldRecord } from '@/features/field/types'

const SQUARE = '126.46,34.99\n126.47,34.99\n126.47,35.00'
const field = (p: Partial<FieldRecord> = {}): FieldRecord => ({
  field_id: 'f1',
  farm_business_id: 'farm-1',
  field_code: 'A01',
  name: '앞논',
  location: { type: 'Polygon', coordinates: [[[126.46, 34.99], [126.47, 34.99], [126.47, 35.0], [126.46, 34.99]]] },
  address: null,
  lot_number: null,
  area_m2: 3300,
  soil_type: '식양토',
  irrigation_type: null,
  drainage_type: null,
  ownership_type: 'OWNED',
  owner_id: 'owner01',
  cancelled_at: null,
  cancel_reason: null,
  ...p,
})

describe('parseCoordinates', () => {
  it('turns "lng,lat" lines into a closed GeoJSON polygon', () => {
    const r = parseCoordinates(SQUARE)
    expect(r.ok).toBe(true)
    if (r.ok) {
      expect(r.polygon.type).toBe('Polygon')
      const ring = r.polygon.coordinates[0]
      expect(ring).toHaveLength(4)
      expect(ring[0]).toEqual(ring[3])
      expect(ring[0]).toEqual([126.46, 34.99])
    }
  })
  it('accepts an already closed ring without adding another point', () => {
    const r = parseCoordinates(`${SQUARE}\n126.46,34.99`)
    expect(r.ok && r.polygon.coordinates[0]).toHaveLength(4)
  })
  it('rejects fewer than three points, non-numbers and out-of-range values with a message', () => {
    for (const bad of ['', '126.4,34.9\n126.5,34.9', 'a,b\n1,2\n3,4', '200,34\n126,35\n127,35', '126.4;34.9\n1,2\n3,4']) {
      const r = parseCoordinates(bad)
      expect(r.ok).toBe(false)
      if (!r.ok) expect(r.message.length).toBeGreaterThan(0)
    }
  })
  it('round-trips through polygonToText (closing point dropped)', () => {
    const r = parseCoordinates(SQUARE)
    if (!r.ok) throw new Error('parse')
    expect(polygonToText(r.polygon)).toBe('126.46, 34.99\n126.47, 34.99\n126.47, 35')
  })
})

describe('field form (SCR-FIELD-01)', () => {
  const ok = () => ({
    ...emptyFieldForm(),
    name: '앞논',
    location_text: SQUARE,
    area_m2: '3300',
    soil_type: '식양토',
  })
  it('requires name, location, area and soil type; ownership defaults to OWNED; no field_code input exists', () => {
    expect(emptyFieldForm().ownership_type).toBe('OWNED')
    expect('field_code' in emptyFieldForm()).toBe(false)
    const e = validateFieldForm(emptyFieldForm(), 'create')
    expect(Object.keys(e).sort()).toEqual(['area_m2', 'location_text', 'name', 'soil_type'])
    expect(validateFieldForm(ok(), 'create')).toEqual({})
  })
  it('area must be a number above zero', () => {
    for (const v of ['0', '-1', 'abc', '1e400']) expect(validateFieldForm({ ...ok(), area_m2: v }, 'create').area_m2).toBeTruthy()
    expect(validateFieldForm({ ...ok(), area_m2: '12,345.5' }, 'create').area_m2).toBeUndefined()
  })
  it('create body carries only API fields, never field_code, and omits empty optionals', () => {
    const body = buildCreateBody({ ...ok(), drainage_type: 'GOOD', address: ' 무안군 ' })
    expect(body).toEqual({
      name: '앞논',
      location: { type: 'Polygon', coordinates: [[[126.46, 34.99], [126.47, 34.99], [126.47, 35], [126.46, 34.99]]] },
      area_m2: 3300,
      soil_type: '식양토',
      ownership_type: 'OWNED',
      drainage_type: 'GOOD',
      address: '무안군',
    })
    expect('field_code' in body).toBe(false)
  })
  it('edit mode checks only editable fields (area/soil/irrigation are not in PATCH)', () => {
    const f = formFromField(field())
    // WO-437 (ADR-0182): an unchanged form asks for no reason (nothing is sent); the call now passes the record it edits.
    expect(validateFieldForm(f, 'edit', field())).toEqual({})
    expect(validateFieldForm({ ...f, name: ' ' }, 'edit', field()).name).toBeTruthy()
  })
  it('edit requires a reason once something changes (ADR-0182 decision 1)', () => {
    const f = { ...formFromField(field()), name: '앞논 2' }
    expect(validateFieldForm(f, 'edit', field()).reason).toBe('변경 사유를 입력해 주세요.')
    expect(validateFieldForm({ ...f, reason: '   ' }, 'edit', field()).reason).toBeTruthy()
    expect(validateFieldForm({ ...f, reason: '정정' }, 'edit', field())).toEqual({})
    expect(validateFieldForm(f, 'create').reason).toBeUndefined()
  })
  it('patch body holds only changed fields, clears optionals with null and passes the optional reason', () => {
    const before = field({ address: '무안군', drainage_type: 'POOR' })
    const f = formFromField(before)
    expect(buildPatchBody(before, f)).toEqual({})
    expect(buildPatchBody(before, { ...f, name: '뒷논', address: '', drainage_type: '', ownership_type: 'LEASED', reason: '정정' })).toEqual({
      name: '뒷논',
      address: null,
      drainage_type: null,
      ownership_type: 'LEASED',
      reason: '정정',
    })
  })
  it('an unchanged location text does not resend the location', () => {
    const before = field()
    const f = formFromField(before)
    expect('location' in buildPatchBody(before, { ...f, name: 'x' })).toBe(false)
    const moved = buildPatchBody(before, { ...f, location_text: '126.5,35\n126.6,35\n126.6,35.1' })
    expect(moved.location?.coordinates[0]).toHaveLength(4)
  })
})

describe('owner change (ADR-0156 section 3)', () => {
  it('only FARM_OWNER and SYS_ADMIN may change the owner', () => {
    expect(canChangeOwner(['FARM_OWNER'])).toBe(true)
    expect(canChangeOwner(['SYS_ADMIN'])).toBe(true)
    expect(canChangeOwner(['FARM_MANAGER'])).toBe(false)
    expect(canChangeOwner(['FIELD_WORKER', 'CONSULTANT'])).toBe(false)
    expect(canChangeOwner([])).toBe(false)
  })
  it('needs a login id of 4-20 lowercase letters/digits, a different owner and a reason', () => {
    expect(Object.keys(validateOwnerChange({ owner_id: '', reason: '' }, 'owner01')).sort()).toEqual(['owner_id', 'reason'])
    expect(validateOwnerChange({ owner_id: 'Bad Id', reason: 'x' }, 'owner01').owner_id).toBeTruthy()
    expect(validateOwnerChange({ owner_id: 'owner01', reason: 'x' }, 'owner01').owner_id).toBeTruthy()
    expect(validateOwnerChange({ owner_id: 'worker02', reason: '  ' }, 'owner01').reason).toBeTruthy()
    expect(validateOwnerChange({ owner_id: 'worker02', reason: '대표 변경' }, 'owner01')).toEqual({})
  })
})

describe('plots (FR-FIELD-02)', () => {
  it('create needs plot_code and an area above zero; body matches the API', () => {
    expect(Object.keys(validatePlotForm(emptyPlotForm(), 'create')).sort()).toEqual(['area_m2', 'plot_code'])
    const f = { ...emptyPlotForm(), plot_code: ' A ', plot_name: '', area_m2: '6,000' }
    expect(validatePlotForm(f, 'create')).toEqual({})
    expect(buildPlotCreateBody(f)).toEqual({ plot_code: 'A', area_m2: 6000 })
    expect(buildPlotCreateBody({ ...f, plot_name: '동쪽' })).toEqual({ plot_code: 'A', plot_name: '동쪽', area_m2: 6000 })
  })
  it('edit needs a reason and never sends plot_code', () => {
    const f = { ...emptyPlotForm(), plot_code: 'A', plot_name: '동쪽', area_m2: '5000', reason: '' }
    expect(validatePlotForm(f, 'edit').reason).toBeTruthy()
    const plot = { plot_id: 'p1', field_id: 'f1', plot_code: 'A', plot_name: '동쪽', area_m2: 6000, cancelled_at: null }
    const patch = buildPlotPatchBody(plot, { ...f, reason: '면적 정정' })
    expect(patch).toEqual({ area_m2: 5000, reason: '면적 정정' })
    expect('plot_code' in patch).toBe(false)
  })
  it('sums active plot areas', () => {
    expect(plotAreaSum([{ area_m2: 6000 }, { area_m2: 6345 }])).toBe(12345)
  })
})

describe('lease contract (SCR-FIELD-02)', () => {
  const ok = () => ({ ...emptyLeaseForm(), lessor_name: '김임대', contract_start_date: '2027-03-01', contract_end_date: '2028-02-29', rent_amount: '1,200,000' })
  it('requires lessor, start, end and rent; end must not precede start; rent is not negative', () => {
    expect(Object.keys(validateLeaseForm(emptyLeaseForm(), 'create')).sort()).toEqual(['contract_end_date', 'contract_start_date', 'lessor_name', 'rent_amount'])
    expect(validateLeaseForm(ok(), 'create')).toEqual({})
    expect(validateLeaseForm({ ...ok(), contract_end_date: '2027-02-28' }, 'create').contract_end_date).toContain('시작일')
    expect(validateLeaseForm({ ...ok(), rent_amount: '-1' }, 'create').rent_amount).toBeTruthy()
    expect(validateLeaseForm({ ...ok(), rent_amount: 'abc' }, 'create').rent_amount).toBeTruthy()
  })
  it('create body uses API names; patch carries only is_renewed and contract_end_date', () => {
    expect(buildLeaseBody({ ...ok(), is_renewed: true })).toEqual({
      lessor_name: '김임대',
      contract_start_date: '2027-03-01',
      contract_end_date: '2028-02-29',
      rent_amount: 1200000,
      is_renewed: true,
    })
    const before = { lease_contract_id: 'c1', field_id: 'f1', lessor_name: '김임대', contract_start_date: '2027-03-01', contract_end_date: '2028-02-29', rent_amount: 1200000, is_renewed: false, cancelled_at: null, cancel_reason: null }
    expect(buildLeasePatch(before, { ...ok(), is_renewed: false })).toEqual({})
    expect(buildLeasePatch(before, { ...ok(), is_renewed: true, contract_end_date: '2029-02-28' })).toEqual({ is_renewed: true, contract_end_date: '2029-02-28' })
  })
  it('edit requires a reason once something changes and the patch carries it (ADR-0182 decision 1)', () => {
    const before = { lease_contract_id: 'c1', field_id: 'f1', lessor_name: '김임대', contract_start_date: '2027-03-01', contract_end_date: '2028-02-29', rent_amount: 1200000, is_renewed: false, cancelled_at: null, cancel_reason: null }
    const f = { ...formFromLease(before), is_renewed: true }
    expect(validateLeaseForm(f, 'edit', before).reason).toBe('변경 사유를 입력해 주세요.')
    expect(validateLeaseForm(formFromLease(before), 'edit', before)).toEqual({})
    expect(validateLeaseForm({ ...f, reason: '갱신 합의' }, 'edit', before)).toEqual({})
    expect(buildLeasePatch(before, { ...f, reason: ' 갱신 합의 ' })).toEqual({ is_renewed: true, reason: '갱신 합의' })
    expect(validateLeaseForm(f, 'create').reason).toBeUndefined()
  })
  it('flags a finished period (end date before today)', () => {
    expect(isPeriodOver('2026-11-18', new Date('2026-11-19T09:00:00+09:00'))).toBe(true)
    expect(isPeriodOver('2026-11-19', new Date('2026-11-19T09:00:00+09:00'))).toBe(false)
    expect(isPeriodOver(null, new Date())).toBe(false)
  })
})
