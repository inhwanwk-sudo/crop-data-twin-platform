// @trace FR-WORK-06 FR-WORK-07 FR-WORK-08 FR-WORK-10
// Pure rules of SCR-WORK-01/02 (WO-224): labels, action availability (ADR-0057/0061), correction form -> PATCH body (partial update,
// reason mandatory, optimistic lock), conflict rows (ADR-0148), photo limits and file checks (ADR-0150, ADR-0087), cascade text.
import { describe, expect, it } from 'vitest'
import {
  CLOSED_REASON,
  MAX_PC_PHOTOS,
  MAX_PHOTOS,
  achievementText,
  buildPatch,
  cascadeText,
  changedFields,
  conflictFieldNames,
  conflictRows,
  editFormOf,
  fieldLabel,
  formatDateTime,
  logActions,
  photoCancelAction,
  photoLimits,
  quantityText,
  syncLabel,
  validateEdit,
  validatePhotoFile,
} from '@/features/work_log_admin/rules'
import type { Photo, WorkLog } from '@/features/work_log_admin/types'

const log = (o: Partial<WorkLog> = {}): WorkLog => ({
  work_log_id: 'l1',
  crop_cycle_id: '2027-A01-RICE-KOS-TG-0001',
  work_plan_id: null,
  work_code_id: 'wc1',
  work_code: 'W-SEED',
  work_name: '파종',
  user_id: 'u1',
  log_date: '2027-05-09',
  is_exception_work: false,
  category: '정상',
  details: '못자리 파종',
  actual_qty: 10,
  actual_unit: 'kg',
  sync_status: 'SYNCED',
  sync_conflict_data: null,
  out_of_plan: true,
  plan_comparison: null,
  updated_at: '2027-05-09T01:00:00+00:00',
  cancelled_at: null,
  cancel_reason: null,
  ...o,
})
const photo = (o: Partial<Photo> = {}): Photo => ({ file_id: 'p1', work_log_id: 'l1', description: null, upload_channel: 'MOBILE', created_at: '2027-05-09T01:00:00+00:00', created_by: 'u1', ...o })

describe('labels', () => {
  it('sync status wording, unknown values pass through', () => {
    expect(syncLabel('SYNCED')).toBe('동기화 완료')
    expect(syncLabel('SYNC_FAILED')).toBe('충돌 검토 대기')
    expect(syncLabel('LOCAL_SAVED')).toBe('로컬 저장')
    expect(syncLabel('SYNC_PENDING')).toBe('동기화 대기')
    expect(syncLabel('X')).toBe('X')
  })
  it('history field names are shown in Korean, unknown names kept', () => {
    expect(fieldLabel('details')).toBe('작업내용')
    expect(fieldLabel('category')).toBe('분류')
    expect(fieldLabel('actual_qty')).toBe('실적 작업량')
    expect(fieldLabel('work_plan_id')).toBe('작업계획')
    expect(fieldLabel('labor[0].work_days')).toBe('labor[0].work_days')
  })
  it('numbers and dates', () => {
    expect(quantityText(10, 'kg')).toBe('10 kg')
    expect(quantityText(null, null)).toBe('-')
    expect(formatDateTime('2027-05-09T01:30:00+00:00')).toBe('2027-05-09 10:30')
    expect(formatDateTime(null)).toBe('-')
    expect(achievementText(null)).toBe('계획 외 작업')
    expect(achievementText({ planned_date: '2027-05-09', target_quantity: 20, target_unit: 'kg', plan_status: 'PLANNED', actual_log_count: 1, actual_total_qty: 10, diff_qty: -10, achievement_pct: 50 })).toBe('50% (실적 10 / 계획 20 kg)')
  })
})

describe('logActions (ADR-0057/0061: no permission = hidden, impossible = disabled with the reason)', () => {
  it('no WORK_LOG_UPDATE: edit and cancel are hidden', () => {
    const a = logActions(log(), { canUpdate: false, closed: false })
    expect(a.edit.visible).toBe(false)
    expect(a.cancel.visible).toBe(false)
    expect(a.resolve.visible).toBe(false)
  })
  it('open and live: edit and cancel enabled; resolve only with conflict data', () => {
    const a = logActions(log(), { canUpdate: true, closed: false })
    expect(a.edit).toEqual({ visible: true, enabled: true, reason: '' })
    expect(a.cancel.enabled).toBe(true)
    expect(a.resolve.visible).toBe(false)
    const c = logActions(log({ sync_status: 'SYNC_FAILED', sync_conflict_data: { details: { local: 'a', server: 'b' } } }), { canUpdate: true, closed: false })
    expect(c.resolve).toEqual({ visible: true, enabled: true, reason: '' })
  })
  it('a closed period disables edit, cancel and resolve with the reopen guidance', () => {
    const a = logActions(log({ sync_conflict_data: { details: { local: 'a', server: 'b' } } }), { canUpdate: true, closed: true })
    for (const s of [a.edit, a.cancel, a.resolve]) {
      expect(s.visible).toBe(true)
      expect(s.enabled).toBe(false)
      expect(s.reason).toBe(CLOSED_REASON)
    }
    expect(CLOSED_REASON).toContain('재오픈')
  })
  it('a cancelled log cannot be edited or cancelled again', () => {
    const a = logActions(log({ cancelled_at: '2027-05-10T00:00:00+00:00', cancel_reason: '중복' }), { canUpdate: true, closed: false })
    expect(a.edit.enabled).toBe(false)
    expect(a.edit.reason).toContain('취소')
    expect(a.cancel.enabled).toBe(false)
  })
})

describe('correction form -> PATCH body', () => {
  it('only changed fields go into the body, with the reason and the optimistic-lock stamp', () => {
    const f = { ...editFormOf(log()), details: '못자리 파종 (정정)', reason: '  오기 정정  ' }
    expect(changedFields(f, log())).toEqual([{ field: 'details', label: '작업내용', before: '못자리 파종', after: '못자리 파종 (정정)' }])
    expect(buildPatch(f, log())).toEqual({ details: '못자리 파종 (정정)', reason: '오기 정정', expected_updated_at: '2027-05-09T01:00:00+00:00' })
  })
  it('both fields changed are both sent; unchanged category is not', () => {
    const f = { ...editFormOf(log()), details: 'x', category: '재작업', reason: 'r' }
    expect(Object.keys(buildPatch(f, log())).sort()).toEqual(['category', 'details', 'expected_updated_at', 'reason'])
    expect(changedFields({ ...f, category: '정상' }, log()).map((c) => c.field)).toEqual(['details'])
  })
  it('a log without details/category: empty stays empty (not a change), a value is a change from empty', () => {
    const l = log({ details: null, category: null })
    expect(changedFields(editFormOf(l), l)).toEqual([])
    const f = { ...editFormOf(l), details: '메모' }
    expect(changedFields(f, l)).toEqual([{ field: 'details', label: '작업내용', before: '', after: '메모' }])
  })
  it('validation: reason required, nothing changed, cannot be cleared, length limits, conflict-held fields', () => {
    const base = editFormOf(log())
    expect(validateEdit({ ...base, details: 'y', reason: '' }, log(), [])).toEqual({ reason: '정정 사유를 입력해 주세요.' })
    expect(validateEdit({ ...base, reason: 'r' }, log(), [])._form).toContain('바꾼 값이 없습니다')
    expect(validateEdit({ ...base, details: '   ', reason: 'r' }, log(), []).details).toContain('비울 수 없')
    expect(validateEdit({ ...base, details: 'a'.repeat(2001), reason: 'r' }, log(), []).details).toContain('2000')
    expect(validateEdit({ ...base, category: 'a'.repeat(101), reason: 'r' }, log(), []).category).toContain('100')
    expect(validateEdit({ ...base, details: 'y', reason: 'a'.repeat(501) }, log(), []).reason).toContain('500')
    expect(validateEdit({ ...base, details: 'y', reason: 'r' }, log(), ['details']).details).toContain('충돌')
    expect(validateEdit({ ...base, details: 'y', reason: 'r' }, log(), [])).toEqual({})
  })
})

describe('sync conflict (ADR-0148)', () => {
  const data = { details: { local: '로컬 내용', server: '서버 내용' }, actual_qty: { local: 12, server: null } }
  it('rows show both values side by side; missing = (없음)', () => {
    expect(conflictRows(data)).toEqual([
      { field: 'details', label: '작업내용', local: '로컬 내용', server: '서버 내용' },
      { field: 'actual_qty', label: '실적 작업량', local: '12', server: '(없음)' },
    ])
    expect(conflictFieldNames(data)).toEqual(['details', 'actual_qty'])
    expect(conflictRows(null)).toEqual([])
    expect(conflictFieldNames(null)).toEqual([])
  })
  it('a nested value is shown as JSON text', () => {
    expect(conflictRows({ extra_data: { local: { a: 1 }, server: { a: 2 } } })[0].local).toBe('{"a":1}')
  })
})

describe('cancel cascade text', () => {
  it('lists what was cancelled with it', () => {
    expect(cascadeText({ materials: 2, labor: 1, equipment: 0, photos: 3, plan_reverted: true })).toBe('자재 투입 2건, 인력 투입 1건, 사진 3장도 함께 취소했고, 완료 처리된 작업계획을 예정으로 되돌렸습니다.')
    expect(cascadeText({ materials: 0, labor: 0, equipment: 0, photos: 0, plan_reverted: false })).toBe('함께 취소할 투입·사진이 없었습니다.')
  })
})

describe('photos (ADR-0150 PC 3, total 5; ADR-0087 jpeg/png/heic 10MB)', () => {
  it('limits count live photos by channel', () => {
    expect(MAX_PHOTOS).toBe(5)
    expect(MAX_PC_PHOTOS).toBe(3)
    expect(photoLimits([photo(), photo({ file_id: 'p2' })])).toMatchObject({ total: 2, pc: 0, canAdd: true, reason: '' })
    const three = [photo({ upload_channel: 'PC' }), photo({ file_id: 'b', upload_channel: 'PC' }), photo({ file_id: 'c', upload_channel: 'PC' })]
    const l = photoLimits(three)
    expect(l.canAdd).toBe(false)
    expect(l.reason).toContain('PC')
    expect(l.reason).toContain('3장')
    const five = [...three, photo({ file_id: 'd' }), photo({ file_id: 'e' })]
    expect(photoLimits(five).reason).toContain('5장')
    expect(photoLimits([photo({ upload_channel: 'PC' }), photo({ file_id: 'x', upload_channel: 'PC' }), photo({ file_id: 'm1' }), photo({ file_id: 'm2' })]).canAdd).toBe(true)
  })
  it('file check: type, size, empty', () => {
    expect(validatePhotoFile({ name: 'a.jpg', type: 'image/jpeg', size: 1000 })).toBe('')
    expect(validatePhotoFile({ name: 'a.PNG', type: 'image/png', size: 1000 })).toBe('')
    expect(validatePhotoFile({ name: 'a.heic', type: '', size: 1000 })).toBe('')
    expect(validatePhotoFile({ name: 'a.gif', type: 'image/gif', size: 1000 })).toContain('jpeg')
    expect(validatePhotoFile({ name: 'a.jpg', type: 'image/jpeg', size: 11 * 1024 * 1024 })).toContain('10MB')
    expect(validatePhotoFile({ name: 'a.jpg', type: 'image/jpeg', size: 0 })).toContain('비어')
  })
  it('cancel is for the log author or the uploader only (administrators otherwise: disabled with the reason), and not in a closed month', () => {
    const own = photoCancelAction(photo({ created_by: 'me' }), { meId: 'me', logUserId: 'other', closed: false, logCancelled: false })
    expect(own).toEqual({ visible: true, enabled: true, reason: '' })
    const author = photoCancelAction(photo({ created_by: 'x' }), { meId: 'me', logUserId: 'me', closed: false, logCancelled: false })
    expect(author.enabled).toBe(true)
    const other = photoCancelAction(photo({ created_by: 'x' }), { meId: 'me', logUserId: 'other', closed: false, logCancelled: false })
    expect(other.visible).toBe(true)
    expect(other.enabled).toBe(false)
    expect(other.reason).toContain('작성자')
    const closed = photoCancelAction(photo({ created_by: 'me' }), { meId: 'me', logUserId: 'me', closed: true, logCancelled: false })
    expect(closed.enabled).toBe(false)
    expect(closed.reason).toBe(CLOSED_REASON)
    expect(photoCancelAction(photo({ created_by: 'me' }), { meId: 'me', logUserId: 'me', closed: false, logCancelled: true }).enabled).toBe(false)
  })
})
