// @trace FR-QUAL-01 FR-QUAL-02 FR-QUAL-03 FR-QUAL-04 FR-QUAL-06
// Pure rules of SCR-QUAL-01 / SCR-QUAL-02 (WO-424): registration check and body, correction body (changed measured values + reason, never a grade), KPI wording, grade choices
// from the QUALITY_GRADE_SYSTEM codes (group = system, never a choice; unconfirmed criteria marked), approval / request availability (own request, preparation account, pending).
import {
  approveState, blankCreateForm, fixFormFromTest, formatPct, gradeOptions, parseNumber, rejectState, requestState, toCreateBody, toPatchBody, todayKst, validateCreate, validateFix,
  type CreateForm,
} from '@/features/quality/rules'
import type { GradeChange, QualityTest } from '@/features/quality/types'

const TODAY = '2027-10-20'
const ok = (p: Partial<CreateForm> = {}): CreateForm => ({ ...blankCreateForm(TODAY), harvest_log_id: 'h1', moisture_percent: '14.2', ...p })
const ctx = { today: TODAY, harvestDate: '2027-09-20' }

const test_: QualityTest = {
  quality_test_id: 'q1', harvest_log_id: 'h1', crop_cycle_id: 'C1', test_date: '2027-09-25', moisture_percent: 14.5, defect_rate: 3, marketable_rate: 95, whole_grain_rate: 70,
  official_grade: { detail_id: 'g1', detail_code: 'GRADE1', detail_name: '상', review_status: 'DRAFT', is_confirmed: false }, buyer_grade: null, updated_at: 'T0', cancelled: false, cancel_reason: null,
}
const change = (p: Partial<GradeChange> = {}): GradeChange => ({
  history_id: 'p1', quality_test_id: 'q1', crop_cycle_id: 'C1', test_date: '2027-10-06', grade_type: 'BUYER', previous_grade_detail_id: null, new_grade_detail_id: 'n', previous_grade_code: null,
  new_grade_code: 'X', reason: 'r', approval_status: 'PENDING', requested_by: 'other', requested_at: 'T', approved_by: null, approved_at: null, ...p,
})

describe('todayKst / parseNumber / formatPct', () => {
  it('Korean calendar day', () => expect(todayKst(new Date('2027-10-19T16:00:00Z'))).toBe('2027-10-20'))
  it('plain decimals only', () => {
    expect(parseNumber('14.2')).toBe(14.2)
    expect(parseNumber(' 7 ')).toBe(7)
    expect(parseNumber('1e3')).toBeNull()
    expect(parseNumber('abc')).toBeNull()
  })
  it('one decimal and a percent sign, a dash for no value', () => {
    expect(formatPct(54.79)).toBe('54.8%')
    expect(formatPct(15)).toBe('15.0%')
    expect(formatPct(null)).toBe('-')
  })
})

describe('validateCreate', () => {
  it('a complete form has no error', () => expect(validateCreate(ok(), ctx)).toEqual({}))
  it('required: harvest, date, moisture', () => {
    const e = validateCreate({ ...blankCreateForm(TODAY), test_date: '' }, ctx)
    expect(e.harvest_log_id).toBe('수확 기록을 선택해 주세요.')
    expect(e.test_date).toBe('검사일을 입력해 주세요.')
    expect(e.moisture_percent).toBe('수분율을 입력해 주세요.')
  })
  it('rates are 0..100 inclusive', () => {
    expect(validateCreate(ok({ moisture_percent: '0', defect_rate: '100' }), ctx)).toEqual({})
    expect(validateCreate(ok({ moisture_percent: '100.1' }), ctx).moisture_percent).toBe('수분율은 0 이상 100 이하의 숫자여야 합니다.')
    expect(validateCreate(ok({ defect_rate: '-1' }), ctx).defect_rate).toBe('불량률은 0 이상 100 이하의 숫자여야 합니다.')
    expect(validateCreate(ok({ marketable_rate: 'x' }), ctx).marketable_rate).toBe('상품률은 0 이상 100 이하의 숫자여야 합니다.')
    expect(validateCreate(ok({ whole_grain_rate: '101' }), ctx).whole_grain_rate).toBe('완전미율은 0 이상 100 이하의 숫자여야 합니다.')
  })
  it('the test date is not before the harvest date and not in the future', () => {
    expect(validateCreate(ok({ test_date: '2027-09-19' }), ctx).test_date).toBe('검사일은 수확일(2027-09-20) 이후여야 합니다.')
    expect(validateCreate(ok({ test_date: '2027-09-20' }), ctx)).toEqual({})
    expect(validateCreate(ok({ test_date: '2027-10-21' }), ctx).test_date).toBe('검사일은 오늘 이후일 수 없습니다.')
    expect(validateCreate(ok({ test_date: '2027-13-01' }), ctx).test_date).toBe('검사일은 YYYY-MM-DD 날짜여야 합니다.')
  })
})

describe('toCreateBody', () => {
  it('API field names, numbers, empty optionals left out', () => {
    expect(toCreateBody(ok(), 'C1')).toEqual({ harvest_log_id: 'h1', crop_cycle_id: 'C1', test_date: TODAY, moisture_percent: 14.2 })
  })
  it('all fields; never inspection_org / certificate_no (no server column, RESULT-WO-405)', () => {
    const b = toCreateBody(ok({ defect_rate: '2.5', marketable_rate: '96', whole_grain_rate: '71.5', official_grade_detail_id: 'o', buyer_grade_detail_id: 'b' }), 'C1')
    expect(b).toEqual({ harvest_log_id: 'h1', crop_cycle_id: 'C1', test_date: TODAY, moisture_percent: 14.2, defect_rate: 2.5, marketable_rate: 96, whole_grain_rate: 71.5, official_grade_detail_id: 'o', buyer_grade_detail_id: 'b' })
    expect(Object.keys(b)).not.toContain('inspection_org')
    expect(Object.keys(b)).not.toContain('certificate_no')
  })
})

describe('correction', () => {
  it('the form starts from the stored measured values', () => {
    expect(fixFormFromTest(test_)).toEqual({ test_date: '2027-09-25', moisture_percent: '14.5', defect_rate: '3', marketable_rate: '95', whole_grain_rate: '70' })
  })
  it('validateFix: moisture and date stay required, cleared optional rates are fine', () => {
    expect(validateFix({ ...fixFormFromTest(test_), defect_rate: '' }, TODAY)).toEqual({})
    expect(validateFix({ ...fixFormFromTest(test_), moisture_percent: '' }, TODAY).moisture_percent).toBe('수분율을 입력해 주세요.')
    expect(validateFix({ ...fixFormFromTest(test_), test_date: '2027-10-21' }, TODAY).test_date).toBe('검사일은 오늘 이후일 수 없습니다.')
  })
  it('toPatchBody: changed fields + reason + lock value; null when nothing changed; a cleared rate is null', () => {
    const f = fixFormFromTest(test_)
    expect(toPatchBody(test_, f, '사유')).toBeNull()
    expect(toPatchBody(test_, { ...f, moisture_percent: '13.8' }, ' 재측정 ')).toEqual({ moisture_percent: 13.8, reason: '재측정', expected_updated_at: 'T0' })
    expect(toPatchBody(test_, { ...f, defect_rate: '' }, 'x')?.defect_rate).toBeNull()
  })
  it('a grade key can never be in the body', () => {
    const b = toPatchBody(test_, { ...fixFormFromTest(test_), moisture_percent: '1' }, 'x') as Record<string, unknown>
    expect(Object.keys(b).some((k) => k.includes('grade'))).toBe(false)
  })
})

describe('gradeOptions', () => {
  const codes = [
    { detail_id: 'GO', parent_detail_id: null, detail_code: 'OFFICIAL', detail_name: '공식 등급', review_status: 'APPROVED' },
    { detail_id: 'GB', parent_detail_id: null, detail_code: 'BUYER', detail_name: '거래처 등급', review_status: 'APPROVED' },
    { detail_id: 'a', parent_detail_id: 'GO', detail_code: 'PREMIUM', detail_name: '특', review_status: 'DRAFT' },
    { detail_id: 'b', parent_detail_id: 'GO', detail_code: 'GRADE1', detail_name: '상', review_status: 'REVIEWED' },
    { detail_id: 'c', parent_detail_id: 'GB', detail_code: 'BUYER_A', detail_name: 'A사 특등', review_status: 'APPROVED' },
  ]
  it('only the children of the system; the group itself is never a choice', () => {
    expect(gradeOptions(codes, 'OFFICIAL').map((o) => o.id)).toEqual(['a', 'b'])
    expect(gradeOptions(codes, 'BUYER').map((o) => o.id)).toEqual(['c'])
  })
  it('criteria that are not approved are marked, approved ones are not', () => {
    expect(gradeOptions(codes, 'OFFICIAL').map((o) => o.label)).toEqual(['특 (기준 미확정)', '상 (기준 미확정)'])
    expect(gradeOptions(codes, 'BUYER')[0].label).toBe('A사 특등')
    expect(gradeOptions(codes, 'BUYER')[0].confirmed).toBe(true)
  })
})

describe('approve / reject availability (ADR-0056, FR-AUTH-06)', () => {
  const held = { approve: true }
  const open = { me: 'me', prep: false }
  it('no QUALITY_APPROVE: hidden', () => {
    expect(approveState(change(), { approve: false }, open)).toEqual({ show: false, enabled: false, reason: '' })
    expect(rejectState(change(), { approve: false }, open).show).toBe(false)
  })
  it('another user\'s pending request: enabled', () => {
    expect(approveState(change(), held, open)).toEqual({ show: true, enabled: true, reason: '' })
    expect(rejectState(change(), held, open).enabled).toBe(true)
  })
  it('own request: disabled with the spec wording', () => {
    expect(approveState(change({ requested_by: 'me' }), held, open)).toEqual({ show: true, enabled: false, reason: '본인이 요청한 건은 승인할 수 없습니다.' })
    expect(rejectState(change({ requested_by: 'me' }), held, open).reason).toBe('본인이 요청한 건은 반려할 수 없습니다.')
  })
  it('preparation account: disabled with a reason', () => {
    const s = approveState(change(), held, { me: 'me', prep: true })
    expect(s.enabled).toBe(false)
    expect(s.reason).toBe('준비 계정에서는 승인·반려할 수 없습니다. 정식 계정으로 전환한 뒤 이용해 주세요.')
  })
  it('not pending any more: disabled', () => {
    expect(approveState(change({ approval_status: 'APPROVED' }), held, open).enabled).toBe(false)
  })
  it('unknown me never counts as the requester', () => {
    expect(approveState(change({ requested_by: null }), held, { me: null, prep: false }).enabled).toBe(true)
  })
})

describe('requestState (one pending request per test and grade type)', () => {
  const hist = [change({ grade_type: 'BUYER' }), change({ history_id: 'p2', grade_type: 'OFFICIAL', approval_status: 'APPROVED' })]
  it('pending of the same type blocks, other type and decided ones do not', () => {
    expect(requestState(hist, 'BUYER', { cancelled: false }).enabled).toBe(false)
    expect(requestState(hist, 'BUYER', { cancelled: false }).reason).toBe('같은 검사·같은 등급 구분에 대기 중인 요청이 있어 새로 요청할 수 없습니다.')
    expect(requestState(hist, 'OFFICIAL', { cancelled: false }).enabled).toBe(true)
  })
  it('a cancelled test cannot get a request', () => {
    expect(requestState([], 'OFFICIAL', { cancelled: true })).toEqual({ show: true, enabled: false, reason: '취소된 품질검사에는 등급 변경을 요청할 수 없습니다.' })
  })
})
