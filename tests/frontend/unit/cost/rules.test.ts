// @trace FR-COST-01 FR-COST-02 FR-COST-03 FR-COST-04 FR-COST-05 FR-COST-06 FR-COST-07 FR-COST-08 FR-COST-09 FR-EQUIP-03
// Pure rules of SCR-COST-01/02 (WO-321): labels, amount parsing in exact cents, the three registration forms, correction/cancel bodies (API field names),
// row action availability (ADR-0057/0061), cost item options. The server stays the final judge of every rule.
import {
  allocationDiffCents,
  allocationLabel,
  amountError,
  buildAllocationBody,
  buildCancelBody,
  buildOtherBody,
  buildPatchBody,
  buildReallocationBody,
  buildSubsidyBody,
  categoryLabel,
  costItemOptions,
  fromCents,
  formFromRow,
  isEquipmentItem,
  kindLabel,
  kindOf,
  monthOf,
  recognitionLabel,
  rowActions,
  subsidyTypeLabel,
  toCents,
  validateAllocation,
  validateCorrection,
  validateOther,
  validateReason,
  validateSubsidy,
  won,
} from '@/features/cost/rules'
import type { CostRow } from '@/features/cost/types'

const row = (o: Partial<CostRow> = {}): CostRow => ({
  cost_log_id: 'r1',
  crop_cycle_id: 'C1',
  cost_category: 'ETC',
  cost_detail_code_id: 'd-other',
  cost_detail_code: 'OTHER_COST',
  cost_detail_name: '기타비용',
  cost_origin: 'DIRECT',
  recognition_basis: 'MANAGEMENT',
  allocation_basis: null,
  allocation_group_id: null,
  amount: 100000,
  subsidy_type_code: null,
  subsidy_name: null,
  source_table: null,
  equipment_code_id: null,
  incurred_date: '2027-05-10',
  is_manual: true,
  editable: true,
  is_cancelled: false,
  cancel_reason: null,
  updated_at: '2027-05-10T01:00:00+00:00',
  ...o,
})

describe('labels', () => {
  it('names the six cost classes, the two recognition bases, the three subsidy types and the allocation bases', () => {
    expect(categoryLabel('MATERIAL')).toBe('자재비')
    expect(categoryLabel('POST_HARVEST')).toBe('수확후관리비')
    expect(categoryLabel('X')).toBe('X')
    expect(recognitionLabel('CASH')).toBe('현금')
    expect(recognitionLabel('MANAGEMENT')).toBe('경영원가')
    expect(subsidyTypeLabel('OPERATING_OFFSET')).toBe('운영비 보전형')
    expect(subsidyTypeLabel('INCOME_OFFSET')).toBe('소득 보전형')
    expect(subsidyTypeLabel('ASSET_INVESTMENT')).toBe('자산성 투자 지원')
    expect(allocationLabel('AREA')).toBe('면적')
    expect(allocationLabel('PERIOD')).toBe('기간')
    expect(allocationLabel('USAGE')).toBe('사용량')
  })
  it('won() shows the server value with thousands separators and a dash for no value', () => {
    expect(won(1234567)).toBe('1,234,567원')
    expect(won(0)).toBe('0원')
    expect(won(null)).toBe('-')
    expect(won(undefined)).toBe('-')
    expect(won(1234.5)).toBe('1,234.5원')
  })
  it('monthOf takes the YYYY-MM of a date', () => {
    expect(monthOf('2027-05-10')).toBe('2027-05')
  })
})

describe('row kind: one source is ONE row with a basis badge (ADR-0110 section 3)', () => {
  it('tells manual, automatic, allocated and subsidy rows apart', () => {
    expect(kindOf(row())).toBe('MANUAL')
    expect(kindOf(row({ source_table: 'input_usage', is_manual: false, editable: false }))).toBe('AUTO')
    expect(kindOf(row({ source_table: 'labor_usage', is_manual: false, editable: false }))).toBe('AUTO')
    expect(kindOf(row({ cost_origin: 'ALLOCATED', allocation_group_id: 'g1', is_manual: false, editable: false }))).toBe('ALLOCATED')
    expect(kindOf(row({ subsidy_type_code: 'INCOME_OFFSET', subsidy_name: '보조' }))).toBe('SUBSIDY')
    expect(kindLabel('MANUAL')).toBe('수기')
    expect(kindLabel('AUTO')).toBe('자동')
    expect(kindLabel('ALLOCATED')).toBe('배분')
    expect(kindLabel('SUBSIDY')).toBe('보조금')
  })
})

describe('amount parsing in exact cents (no float drift, no rounding rule of our own)', () => {
  it('toCents / fromCents', () => {
    expect(toCents('100000')).toBe(10000000)
    expect(toCents('1,234.5')).toBe(123450)
    expect(toCents('0.1')).toBe(10)
    expect(toCents('19.99')).toBe(1999)
    expect(toCents('0.30')).toBe(30)
    expect(toCents('')).toBeNull()
    expect(toCents('abc')).toBeNull()
    expect(toCents('1.234')).toBeNull() // more than two decimals is refused, never rounded
    expect(toCents('-5')).toBeNull()
    expect(fromCents(123450)).toBe(1234.5)
    expect(fromCents(1999)).toBe(19.99)
  })
  it('amountError: required, > 0, at most 2 decimals, below the bound', () => {
    expect(amountError('')).toMatch(/금액/)
    expect(amountError('0')).toMatch(/0보다/)
    expect(amountError('-1')).toMatch(/0보다|숫자/)
    expect(amountError('abc')).toMatch(/숫자/)
    expect(amountError('1.234')).toMatch(/소수/)
    expect(amountError('1000000000000')).toMatch(/너무/)
    expect(amountError('100000')).toBe('')
    expect(amountError('0.01')).toBe('')
  })
})

const details = [
  { detail_id: 'm', parent_detail_id: null, detail_code: 'MATERIAL', detail_name: '자재비', is_active: true },
  { detail_id: 'l', parent_detail_id: null, detail_code: 'LABOR', detail_name: '인건비', is_active: true },
  { detail_id: 'e', parent_detail_id: null, detail_code: 'EQUIPMENT', detail_name: '장비비', is_active: true },
  { detail_id: 'x', parent_detail_id: null, detail_code: 'ETC', detail_name: '기타비용', is_active: true },
  { detail_id: 'fert', parent_detail_id: 'm', detail_code: 'FERTILIZER_COST', detail_name: '비료비', is_active: true },
  { detail_id: 'lab', parent_detail_id: 'l', detail_code: 'LABOR_COST', detail_name: '인건비', is_active: true },
  { detail_id: 'eq', parent_detail_id: 'e', detail_code: 'EQUIPMENT_COST', detail_name: '장비비', is_active: true },
  { detail_id: 'dep', parent_detail_id: 'eq', detail_code: 'DEPRECIATION_COST', detail_name: '감가상각비', is_active: true },
  { detail_id: 'fuel', parent_detail_id: 'eq', detail_code: 'FUEL_COST', detail_name: '연료비', is_active: true },
  { detail_id: 'oth', parent_detail_id: 'x', detail_code: 'OTHER_COST', detail_name: '기타비용', is_active: true },
  { detail_id: 'rent', parent_detail_id: 'x', detail_code: 'LAND_RENT_COST', detail_name: '임차료(농지)', is_active: true },
  { detail_id: 'old', parent_detail_id: 'x', detail_code: 'OLD_COST', detail_name: '옛 항목', is_active: false },
]

describe('cost item options of SCR-COST-02 (labor and material come from the work log, ADR-0067)', () => {
  it('lists leaf items with their class, without material/labor items, without stopped codes and without a parent that has children', () => {
    const o = costItemOptions(details)
    expect(o.map((x) => x.code)).toEqual(['DEPRECIATION_COST', 'FUEL_COST', 'OTHER_COST', 'LAND_RENT_COST'])
    expect(o.find((x) => x.code === 'FUEL_COST')).toMatchObject({ id: 'fuel', category: 'EQUIPMENT', categoryName: '장비비' })
    expect(o.find((x) => x.code === 'OTHER_COST')).toMatchObject({ category: 'ETC' })
  })
  it('the five ADR-0053 items are the equipment items', () => {
    expect(isEquipmentItem('DEPRECIATION_COST')).toBe(true)
    expect(isEquipmentItem('FUEL_COST')).toBe(true)
    expect(isEquipmentItem('REPAIR_COST')).toBe(true)
    expect(isEquipmentItem('INSURANCE_COST')).toBe(true)
    expect(isEquipmentItem('EQUIPMENT_RENTAL_COST')).toBe(true)
    expect(isEquipmentItem('OTHER_COST')).toBe(false)
  })
})

describe('other-cost form (POST /cost-logs)', () => {
  const ok = { crop_cycle_id: 'C1', cost_detail_code_id: 'oth', amount: '100000', incurred_date: '2027-05-10', equipment_code_id: '' }
  it('requires cycle, item, amount > 0 and the date', () => {
    expect(validateOther(ok)).toEqual({})
    expect(Object.keys(validateOther({ ...ok, crop_cycle_id: '', cost_detail_code_id: '', amount: '', incurred_date: '' })).sort()).toEqual(['amount', 'cost_detail_code_id', 'crop_cycle_id', 'incurred_date'])
    expect(validateOther({ ...ok, amount: '0' }).amount).toMatch(/0보다/)
  })
  it('has no VAT field: the body carries only the API names and the class derived from the item', () => {
    const body = buildOtherBody({ ...ok, equipment_code_id: '' }, 'ETC')
    expect(body).toEqual({ crop_cycle_id: 'C1', cost_category: 'ETC', cost_detail_code_id: 'oth', amount: 100000, incurred_date: '2027-05-10' })
    expect(Object.keys(body).some((k) => /vat|tax/i.test(k))).toBe(false)
  })
  it('an equipment item carries the chosen machine', () => {
    expect(buildOtherBody({ ...ok, equipment_code_id: 'tr' }, 'EQUIPMENT').equipment_code_id).toBe('tr')
  })
})

describe('allocation form (POST /cost-logs/allocations): the shares must add up to the amount', () => {
  const f = {
    cost_detail_code_id: 'oth',
    amount: '100000',
    allocation_basis: 'AREA',
    incurred_date: '2027-05-10',
    targets: [
      { crop_cycle_id: 'C1', selected: true, amount: '60000' },
      { crop_cycle_id: 'C2', selected: true, amount: '40000' },
      { crop_cycle_id: 'C3', selected: false, amount: '' },
    ],
  }
  it('the difference is in exact cents', () => {
    expect(allocationDiffCents(f)).toBe(0)
    expect(allocationDiffCents({ ...f, amount: '100000.10' })).toBe(10)
    expect(allocationDiffCents({ ...f, targets: [{ crop_cycle_id: 'C1', selected: true, amount: '0.1' }, { crop_cycle_id: 'C2', selected: true, amount: '0.2' }], amount: '0.3' })).toBe(0)
  })
  it('valid when two or more cycles are chosen, each share is > 0 and the sum matches', () => {
    expect(validateAllocation(f)).toEqual({})
  })
  it('refuses fewer than two cycles, a missing basis, a missing share and a sum mismatch', () => {
    expect(validateAllocation({ ...f, targets: [f.targets[0]] }).targets).toMatch(/2개 이상/)
    expect(validateAllocation({ ...f, allocation_basis: '' }).allocation_basis).toMatch(/배분 기준/)
    expect(validateAllocation({ ...f, targets: [{ ...f.targets[0], amount: '' }, f.targets[1]] }).targets).toBeTruthy()
    expect(validateAllocation({ ...f, amount: '120000' }).sum).toMatch(/다릅니다/)
  })
  it('the body lists the chosen cycles and the share of each, with the API names', () => {
    expect(buildAllocationBody(f, 'ETC')).toEqual({
      cost_category: 'ETC',
      cost_detail_code_id: 'oth',
      amount: 100000,
      allocation_basis: 'AREA',
      incurred_date: '2027-05-10',
      target_crop_cycle_ids: ['C1', 'C2'],
      allocated_amounts: [{ crop_cycle_id: 'C1', amount: 60000 }, { crop_cycle_id: 'C2', amount: 40000 }],
    })
  })
  it('the re-allocation body carries total, basis, targets, shares, the reason and the version read (expected_updated_at)', () => {
    const body = buildReallocationBody({ ...f, amount: '100000' }, '단가 정정', '2027-05-05T00:00:00+00:00')
    expect(body).toEqual({
      amount: 100000,
      allocation_basis: 'AREA',
      target_crop_cycle_ids: ['C1', 'C2'],
      allocated_amounts: [{ crop_cycle_id: 'C1', amount: 60000 }, { crop_cycle_id: 'C2', amount: 40000 }],
      reason: '단가 정정',
      expected_updated_at: '2027-05-05T00:00:00+00:00',
    })
  })
})

describe('subsidy form (POST /cost-logs/subsidies): three types, a free-text name', () => {
  const ok = { crop_cycle_id: 'C1', subsidy_type_code: 'OPERATING_OFFSET', subsidy_name: '영농자재 지원', amount: '20000', incurred_date: '2027-05-06' }
  it('is valid with type, name, amount and cycle', () => {
    expect(validateSubsidy(ok)).toEqual({})
    expect(buildSubsidyBody(ok)).toEqual({ crop_cycle_id: 'C1', subsidy_type_code: 'OPERATING_OFFSET', subsidy_name: '영농자재 지원', amount: 20000, incurred_date: '2027-05-06' })
  })
  it('requires one of the three types, a name (trimmed, <= 200) and the amount', () => {
    expect(validateSubsidy({ ...ok, subsidy_type_code: '' }).subsidy_type_code).toBeTruthy()
    expect(validateSubsidy({ ...ok, subsidy_type_code: 'OTHER' }).subsidy_type_code).toBeTruthy()
    expect(validateSubsidy({ ...ok, subsidy_name: '   ' }).subsidy_name).toBeTruthy()
    expect(validateSubsidy({ ...ok, subsidy_name: 'x'.repeat(201) }).subsidy_name).toMatch(/200/)
    expect(validateSubsidy({ ...ok, amount: '' }).amount).toBeTruthy()
    expect(buildSubsidyBody({ ...ok, subsidy_name: '  지원금  ' }).subsidy_name).toBe('지원금')
  })
})

describe('correction of a manual row (PATCH /cost-logs/{id}) and cancel', () => {
  const r = row()
  it('starts from the row values with an empty reason', () => {
    expect(formFromRow(r)).toEqual({ cost_detail_code_id: 'd-other', amount: '100000', incurred_date: '2027-05-10', reason: '' })
  })
  it('the reason is mandatory and something must change', () => {
    expect(validateCorrection(formFromRow(r), r).reason).toMatch(/사유/)
    expect(validateCorrection({ ...formFromRow(r), reason: '오기입' }, r)._form).toMatch(/변경/)
    expect(validateCorrection({ ...formFromRow(r), amount: '110000', reason: '오기입' }, r)).toEqual({})
    expect(validateCorrection({ ...formFromRow(r), amount: '0', reason: '오기입' }, r).amount).toMatch(/0보다/)
  })
  it('the PATCH body holds only the changed fields, the reason and the version read', () => {
    expect(buildPatchBody({ ...formFromRow(r), amount: '110000', reason: ' 오기입 ' }, r)).toEqual({ amount: 110000, reason: '오기입', expected_updated_at: '2027-05-10T01:00:00+00:00' })
    expect(buildPatchBody({ cost_detail_code_id: 'd2', amount: '100000', incurred_date: '2027-05-11', reason: 'x' }, r)).toEqual({ cost_detail_code_id: 'd2', incurred_date: '2027-05-11', reason: 'x', expected_updated_at: '2027-05-10T01:00:00+00:00' })
  })
  it('cancel needs a reason; the body carries it with the version read', () => {
    expect(validateReason('')).toMatch(/사유/)
    expect(validateReason('  ')).toMatch(/사유/)
    expect(validateReason('중복 등록')).toBe('')
    expect(buildCancelBody(' 중복 등록 ', r)).toEqual({ reason: '중복 등록', expected_updated_at: '2027-05-10T01:00:00+00:00' })
  })
})

describe('row actions (ADR-0057/0061): no permission = hidden; impossible = visible, disabled, with the reason', () => {
  const can = { canEdit: true, lockedMonths: new Set<string>() }
  it('a manual row can be corrected and cancelled', () => {
    const a = rowActions(row(), can)
    expect(a.edit).toEqual({ visible: true, enabled: true, reason: '' })
    expect(a.cancel).toEqual({ visible: true, enabled: true, reason: '' })
    expect(a.group.visible).toBe(false)
  })
  it('without COST_CREATE nothing is shown', () => {
    const a = rowActions(row(), { ...can, canEdit: false })
    expect([a.edit.visible, a.cancel.visible, a.group.visible]).toEqual([false, false, false])
  })
  it('an automatic row is disabled with the pointer to the source work log', () => {
    const a = rowActions(row({ source_table: 'input_usage', is_manual: false, editable: false }), can)
    expect(a.edit).toMatchObject({ visible: true, enabled: false })
    expect(a.edit.reason).toMatch(/원천 작업일지/)
    expect(a.cancel.enabled).toBe(false)
  })
  it('an allocated row is changed only as a whole group', () => {
    const a = rowActions(row({ cost_origin: 'ALLOCATED', allocation_group_id: 'g1', is_manual: false, editable: false }), can)
    expect(a.edit.enabled).toBe(false)
    expect(a.edit.reason).toMatch(/묶음/)
    expect(a.group).toMatchObject({ visible: true, enabled: true })
  })
  it('a cancelled row is final; a month known to be closed is locked with the reopen guidance', () => {
    expect(rowActions(row({ is_cancelled: true }), can).edit).toMatchObject({ enabled: false })
    const locked = rowActions(row({ incurred_date: '2027-04-15' }), { ...can, lockedMonths: new Set(['2027-04']) })
    expect(locked.edit.enabled).toBe(false)
    expect(locked.edit.reason).toMatch(/재오픈/)
    const lockedGroup = rowActions(row({ cost_origin: 'ALLOCATED', allocation_group_id: 'g', incurred_date: '2027-04-15', is_manual: false, editable: false }), { ...can, lockedMonths: new Set(['2027-04']) })
    expect(lockedGroup.group.enabled).toBe(false)
    expect(lockedGroup.group.reason).toMatch(/재오픈/)
  })
})
