// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-03 FR-MASTER-05 FR-MASTER-06 FR-MASTER-09 FR-MASTER-10
import { ApiError } from '@/api/errors'
import {
  categoryCreateBody, categoryPatch, cropCreateBody, cropPatch, detailCreateBody, detailPatch, detailRows, hasHyphen, historyChanges,
  isLowConfidence, isProvisional, isSelectable, serverError, sourceCreateBody, validateCategory, validateCrop, validateDetail,
  validateSource, validateVariety, validateWorkCode, varietyCreateBody, varietyPatch, workCodePatch,
} from '@/features/master/rules'
import type { CodeDetail } from '@/features/master/types'

const d = (id: string, parent: string | null = null, o: Partial<CodeDetail> = {}): CodeDetail => ({
  category_id: 'c', detail_id: id, parent_detail_id: parent, detail_code: id.toUpperCase(), detail_name: id, confidence_level: null, review_status: 'APPROVED', is_active: true, ...o,
})

describe('provisional marker (PD-15)', () => {
  it('only DRAFT is provisional; an unverified or C-grade value is low confidence', () => {
    expect(isProvisional('DRAFT')).toBe(true)
    for (const s of ['REVIEWED', 'APPROVED', 'DEPRECATED'] as const) expect(isProvisional(s)).toBe(false)
    expect(isLowConfidence(null)).toBe(true)
    expect(isLowConfidence('C')).toBe(true)
    expect(isLowConfidence('A')).toBe(false)
  })
  it('selectable = active and not DEPRECATED (same meaning as ?selectable=true)', () => {
    expect(isSelectable({ is_active: true, review_status: 'DRAFT' })).toBe(true)
    expect(isSelectable({ is_active: false, review_status: 'APPROVED' })).toBe(false)
    expect(isSelectable({ is_active: true, review_status: 'DEPRECATED' })).toBe(false)
  })
})

describe('detailRows (FR-MASTER-06: parent_detail_id hierarchy)', () => {
  it('puts children right under their parent with depth, keeps roots in order, tolerates a missing parent and cycles', () => {
    const rows = detailRows([d('b1', 'b'), d('a'), d('b'), d('a1', 'a'), d('a11', 'a1'), d('orphan', 'gone'), d('x', 'y'), d('y', 'x')])
    expect(rows.map((r) => [r.detail_id, r.depth])).toEqual([
      ['a', 0], ['a1', 1], ['a11', 2], ['b', 0], ['b1', 1], ['orphan', 0],
    ])
  })
})

describe('hyphen rule (ADR-0159)', () => {
  it('hasHyphen', () => {
    expect(hasHyphen('A-B')).toBe(true)
    expect(hasHyphen('A_B')).toBe(false)
  })
  it('cultivation-type detail codes, crop codes and variety codes reject hyphens; other groups do not care', () => {
    const f = { detail_code: 'DIRECT-DRY', detail_name: 'n', parent_detail_id: '', review_status: 'DRAFT' as const }
    expect(validateDetail(f, 'create', 'CULTIVATION_TYPE').detail_code).toContain('하이픈')
    expect(validateDetail(f, 'create', 'WORK_AREA')).toEqual({})
    expect(validateCrop({ crop_code: 'RI-CE', name: 'n', category_detail_id: 'x' }, 'create').crop_code).toContain('하이픈')
    expect(validateVariety({ variety_code: 'A-1', variety_name: 'n', confidence_level: 'A', review_status: 'DRAFT' }, 'create').variety_code).toContain('하이픈')
  })
  it('crop code must be one of the five species', () => {
    expect(validateCrop({ crop_code: 'WHEAT', name: 'n', category_detail_id: 'x' }, 'create').crop_code).toContain('RICE / ONION')
    expect(validateCrop({ crop_code: 'ONION', name: 'n', category_detail_id: 'x' }, 'create')).toEqual({})
    expect(validateCrop({ crop_code: 'ignored', name: 'n', category_detail_id: 'x' }, 'edit')).toEqual({}) // code is locked on edit
  })
})

describe('request bodies use API field names and never the immutable values', () => {
  it('category create sends category_code = category_group (DDL 18 convention) and omits an empty description', () => {
    expect(categoryCreateBody({ category_group: ' X_Y ', category_name: ' 이름 ', description: '', is_active: true, reason: '' })).toEqual({ category_group: 'X_Y', category_code: 'X_Y', category_name: '이름' })
  })
  it('category patch: only changes; deactivation carries the reason; validation asks for it', () => {
    const before = { category_id: '1', category_group: 'G', category_code: 'G', category_name: 'n', description: null, is_active: true }
    const f = { category_group: 'G', category_name: 'n2', description: '', is_active: false, reason: ' 사유 ' }
    expect(categoryPatch(before, f)).toEqual({ category_name: 'n2', is_active: false, reason: '사유' })
    expect(validateCategory({ ...f, reason: '' }, 'edit', true).reason).toBeTruthy()
    expect(validateCategory({ ...f, reason: '' }, 'edit', false).reason).toBeUndefined()
    expect(validateCategory({ category_group: '', category_name: '', description: '', is_active: true, reason: '' }, 'create')).toEqual({ category_group: expect.any(String), category_name: expect.any(String) })
  })
  it('detail create sends the category (context) and an optional parent; detail patch has no detail_code', () => {
    expect(detailCreateBody({ detail_code: 'A', detail_name: 'n', parent_detail_id: '', review_status: 'DRAFT' }, 'cat')).toEqual({ category_id: 'cat', detail_code: 'A', detail_name: 'n' })
    expect(detailCreateBody({ detail_code: 'A', detail_name: 'n', parent_detail_id: 'p', review_status: 'DRAFT' }, 'cat')).toMatchObject({ parent_detail_id: 'p' })
    const before = d('a', null, { review_status: 'DRAFT' })
    expect(detailPatch(before, { detail_code: 'CHANGED', detail_name: 'new', parent_detail_id: '', review_status: 'REVIEWED' })).toEqual({ detail_name: 'new', review_status: 'REVIEWED' })
    expect(detailPatch(before, { detail_code: 'A', detail_name: 'a', parent_detail_id: '', review_status: 'DRAFT' })).toEqual({})
  })
  it('crop / variety / work-code / data-source bodies', () => {
    expect(cropCreateBody({ crop_code: ' RICE ', name: ' 벼 ', category_detail_id: 'g' })).toEqual({ crop_code: 'RICE', name: '벼', category_detail_id: 'g' })
    expect(cropPatch({ crop_id: '1', crop_code: 'RICE', category_detail_id: 'g', name: '벼', cancelled_at: null, cancel_reason: null }, { crop_code: 'XX', name: '쌀', category_detail_id: 'g' })).toEqual({ name: '쌀' })
    expect(varietyCreateBody({ variety_code: 'V1', variety_name: '품종', confidence_level: 'B', review_status: 'DRAFT' })).toEqual({ variety_code: 'V1', variety_name: '품종', confidence_level: 'B', review_status: 'DRAFT', attributes: {} })
    expect(varietyPatch({ variety_id: '1', crop_id: 'c', variety_code: 'V1', variety_name: 'n', confidence_level: null, review_status: 'DRAFT' }, { variety_code: 'V1', variety_name: 'n', confidence_level: 'A', review_status: 'DRAFT' })).toEqual({ confidence_level: 'A' })
    expect(workCodePatch({ work_code_id: '1', work_code: 'W', work_area_detail_id: 'a', growth_stage_detail_id: null, work_name: 'n', is_active: true }, { work_code: 'W', work_name: 'n', work_area_detail_id: 'a', growth_stage_detail_id: 's' })).toEqual({ growth_stage_detail_id: 's' })
    expect(sourceCreateBody({ source_org: ' o ', source_name: 'n', source_url: 'u', license_type: 'l', review_status: 'PENDING_REVIEW' })).toEqual({ source_org: 'o', source_name: 'n', source_url: 'u', license_type: 'l', review_status: 'PENDING_REVIEW' })
  })
  it('required fields', () => {
    expect(Object.keys(validateWorkCode({ work_code: '', work_name: '', work_area_detail_id: '', growth_stage_detail_id: '' })).sort()).toEqual(['growth_stage_detail_id', 'work_area_detail_id', 'work_code', 'work_name'])
    expect(Object.keys(validateSource({ source_org: '', source_name: '', source_url: '', license_type: '', review_status: 'PENDING_REVIEW' })).sort()).toEqual(['license_type', 'source_name', 'source_org', 'source_url'])
  })
})

describe('serverError (standard error model)', () => {
  const err = (status: number, fields: Array<{ field: string; code: string; message: string }>, message = 'm') => new ApiError(status, 'X', message, fields, null)
  it('puts a known field error under its field and keeps the banner empty', () => {
    expect(serverError(err(400, [{ field: 'detail_code', code: 'duplicate', message: '중복' }]), ['detail_code'])).toEqual({ fields: { detail_code: '중복' }, message: '' })
  })
  it('falls back to one message for unknown fields, 403, 409 and network failures', () => {
    expect(serverError(err(400, [{ field: 'zzz', code: 'c', message: 'x' }], '입력 오류'), ['detail_code'])).toEqual({ fields: {}, message: '입력 오류' })
    expect(serverError(err(403, []), []).message).toBe('이 작업을 할 권한이 없습니다.')
    expect(serverError(err(409, [{ field: 'detail_code', code: 'c', message: 'x' }], '충돌'), ['detail_code']).message).toBe('충돌')
    expect(serverError(null, []).message).toContain('네트워크')
  })
})

describe('historyChanges (FR-MASTER-04/05)', () => {
  const e = (o: Partial<Parameters<typeof historyChanges>[0]>) => ({ audit_log_id: '1', action_type: 'UPDATE', before_value: null, after_value: null, reason: null, performed_at: '2026-11-19T00:00:00Z', actor_role: 'FARM_OWNER', ...o })
  it('shows old -> new for the changed display fields only, in Korean', () => {
    expect(historyChanges(e({ before_value: { detail_name: 'a', review_status: 'DRAFT', is_active: true }, after_value: { detail_name: 'b', review_status: 'DRAFT', is_active: true } }))).toEqual(['상세코드명: a → b'])
    expect(historyChanges(e({ before_value: { review_status: 'DRAFT' }, after_value: { review_status: 'REVIEWED' } }))).toEqual(['검토상태: 잠정 → 검토됨'])
    expect(historyChanges(e({ action_type: 'CANCEL', before_value: { is_active: true }, after_value: { is_active: false } }))).toEqual(['사용여부: 사용 → 사용 중지'])
    expect(historyChanges(e({ action_type: 'CREATE', after_value: { detail_name: '새 코드' } }))).toEqual(['상세코드명: 새 코드'])
  })
})
