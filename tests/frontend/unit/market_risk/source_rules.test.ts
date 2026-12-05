// @trace FR-DATASRC-01 FR-DATASRC-02
// Pure rules of SCR-MASTER-04 since the Extended fields are active (WO-427, RESULT-WO-410): the registration needs 이용범위, 확인일 (PastOnly) and 제한사항 besides the Core fields, the re-check sends only
// the CHANGED fields, the before/after rows of the re-check dialog use the four review-status labels (검토 대기 / 제한 사용 / 사용 가능 / 사용 금지). The W1 Core functions stay as they were
// (tests/frontend/unit/master/rules.test.ts). Written after the first E2E run, which already exercised them through the screen (junit-first-WO-427.xml).
import {
  SOURCE_STATUS_LABEL,
  emptySourceExt,
  sourceChangeRows,
  sourceCreateBodyExt,
  sourceEditFormOf,
  sourcePatchOf,
  validateSourceEdit,
  validateSourceExt,
  type SourceFormExt,
} from '@/features/master/rules'
import type { DataSource } from '@/features/master/types'

const TODAY = '2027-10-20'
const ok = (p: Partial<SourceFormExt> = {}): SourceFormExt => ({
  ...emptySourceExt(),
  source_org: '통계청',
  source_name: '농가경제조사',
  source_url: 'https://example.invalid/kosis',
  license_type: '공공누리 1유형',
  usage_scope: '조회·통계 참고',
  checked_at: '2027-10-01',
  restriction_note: '출처 표시',
  ...p,
})
const src = (p: Partial<DataSource> = {}): DataSource => ({
  source_id: 's1',
  source_org: '기상청',
  source_name: '동네예보',
  source_url: 'https://example.invalid/kma',
  license_type: '공공누리 1유형',
  usage_scope: '조회',
  checked_at: '2027-09-01',
  restriction_note: '출처 표시',
  review_status: 'PENDING_REVIEW',
  ...p,
})

describe('review status labels follow the screen design (section 0.7)', () => {
  it('four values', () => {
    expect(SOURCE_STATUS_LABEL).toEqual({ PENDING_REVIEW: '검토 대기', RESTRICTED_USE: '제한 사용', APPROVED: '사용 가능', PROHIBITED: '사용 금지' })
  })
})

describe('validateSourceExt', () => {
  it('a complete form is valid and defaults to PENDING_REVIEW', () => {
    expect(validateSourceExt(ok(), TODAY)).toEqual({})
    expect(emptySourceExt().review_status).toBe('PENDING_REVIEW')
  })
  it('the three Extended fields are required besides the Core ones', () => {
    const e = validateSourceExt(emptySourceExt(), TODAY)
    expect(Object.keys(e).sort()).toEqual(['checked_at', 'license_type', 'restriction_note', 'source_name', 'source_org', 'source_url', 'usage_scope'])
  })
  it('the URL is http(s), the checked date is a real date and not in the future', () => {
    expect(validateSourceExt(ok({ source_url: 'not a url' }), TODAY).source_url).toContain('http')
    expect(validateSourceExt(ok({ source_url: 'ftp://x.invalid/a' }), TODAY).source_url).toBeTruthy()
    expect(validateSourceExt(ok({ checked_at: '2027-10-21' }), TODAY).checked_at).toBe('확인일은 오늘 이후로 정할 수 없습니다.')
    expect(validateSourceExt(ok({ checked_at: '2027-13-40' }), TODAY).checked_at).toBe('확인일은 YYYY-MM-DD 날짜로 입력해 주세요.')
    expect(validateSourceExt(ok({ checked_at: TODAY }), TODAY)).toEqual({})
  })
})

describe('sourceCreateBodyExt', () => {
  it('eight fields, trimmed, the date as typed', () => {
    expect(sourceCreateBodyExt(ok({ source_org: ' 통계청 ', usage_scope: ' 조회 ' }))).toEqual({
      source_org: '통계청',
      source_name: '농가경제조사',
      source_url: 'https://example.invalid/kosis',
      license_type: '공공누리 1유형',
      usage_scope: '조회',
      checked_at: '2027-10-01',
      restriction_note: '출처 표시',
      review_status: 'PENDING_REVIEW',
    })
  })
})

describe('re-check (PATCH of the changed fields)', () => {
  it('the edit form starts from the source and a blank field is an error', () => {
    const f = sourceEditFormOf(src({ checked_at: '2027-09-01T00:00:00+00:00' }))
    expect(f).toEqual({ license_type: '공공누리 1유형', usage_scope: '조회', checked_at: '2027-09-01', restriction_note: '출처 표시', review_status: 'PENDING_REVIEW' })
    expect(Object.keys(validateSourceEdit({ ...f, usage_scope: ' ', restriction_note: '' }, TODAY)).sort()).toEqual(['restriction_note', 'usage_scope'])
    expect(validateSourceEdit(f, TODAY)).toEqual({})
  })
  it('nothing changed -> empty patch; a change sends only that field', () => {
    const before = src()
    expect(sourcePatchOf(before, sourceEditFormOf(before))).toEqual({})
    expect(sourcePatchOf(before, { ...sourceEditFormOf(before), review_status: 'RESTRICTED_USE', restriction_note: '비영리만' })).toEqual({ review_status: 'RESTRICTED_USE', restriction_note: '비영리만' })
  })
  it('before/after rows use the status labels and 없음 for an empty value', () => {
    const rows = sourceChangeRows(src({ usage_scope: null }), { review_status: 'RESTRICTED_USE', usage_scope: '내부 참고' })
    expect(rows).toEqual([
      { field: 'usage_scope', label: '이용범위', before: '없음', after: '내부 참고' },
      { field: 'review_status', label: '검토상태', before: '검토 대기', after: '제한 사용' },
    ])
  })
})
