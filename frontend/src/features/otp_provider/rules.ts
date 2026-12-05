// @trace FR-AUTH-27
// SCR-MASTER-05 OTP 발송 사업자 관리: field rules and error mapping (field table of the screen spec, API Core v1.26 section 14).
import { ApiError } from '@/api/errors'
import { GENERIC_RETRY, OFFLINE_RETRY, isOffline } from '@/features/account/errors'

export interface OtpProvider {
  provider_id: string
  provider_name: string
  entrusted_task: string | null
  entrustment_notice: string
  notice_version: string
  effective_start_date: string
  effective_end_date: string | null
  is_active: boolean
}

export const DEFAULT_TASK = 'OTP 문자 발송'

export interface CreateForm {
  provider_name: string
  entrusted_task: string
  entrustment_notice: string
  notice_version: string
  effective_start_date: string
}
export const emptyCreate = (): CreateForm => ({ provider_name: '', entrusted_task: DEFAULT_TASK, entrustment_notice: '', notice_version: '', effective_start_date: '' })

export type FormErrors = Partial<Record<string, string>>

/** Required: 사업자명, 위탁 고지 문구, 고지 버전, 적용 시작일 (위탁 업무 optional, default 'OTP 문자 발송'). */
export function validateCreate(f: CreateForm): FormErrors {
  const e: FormErrors = {}
  if (f.provider_name.trim() === '') e.provider_name = '사업자명을 입력해 주세요'
  else if (f.provider_name.trim().length > 100) e.provider_name = '사업자명은 100자 이내로 입력해 주세요'
  if (f.entrusted_task.trim().length > 200) e.entrusted_task = '위탁 업무는 200자 이내로 입력해 주세요'
  if (f.entrustment_notice.trim() === '') e.entrustment_notice = '위탁 고지 문구를 입력해 주세요'
  else if (f.entrustment_notice.trim().length > 4000) e.entrustment_notice = '위탁 고지 문구는 4000자 이내로 입력해 주세요'
  if (f.notice_version.trim() === '') e.notice_version = '고지 버전을 입력해 주세요'
  else if (f.notice_version.trim().length > 40) e.notice_version = '고지 버전은 40자 이내로 입력해 주세요'
  if (!/^\d{4}-\d{2}-\d{2}$/.test(f.effective_start_date)) e.effective_start_date = '적용 시작일을 입력해 주세요'
  return e
}

export function createBody(f: CreateForm): Record<string, unknown> {
  const body: Record<string, unknown> = {
    provider_name: f.provider_name.trim(),
    entrustment_notice: f.entrustment_notice.trim(),
    notice_version: f.notice_version.trim(),
    effective_start_date: f.effective_start_date,
  }
  body.entrusted_task = f.entrusted_task.trim() === '' ? DEFAULT_TASK : f.entrusted_task.trim()
  return body
}

export interface EditForm {
  entrustment_notice: string
  notice_version: string
  reason: string
}

/** 고지 수정: reason mandatory (audit_log); at least one of notice/version must change. */
export function validateEdit(f: EditForm, current: Pick<OtpProvider, 'entrustment_notice' | 'notice_version'>): FormErrors {
  const e: FormErrors = {}
  if (f.entrustment_notice.trim() === '') e.entrustment_notice = '위탁 고지 문구를 입력해 주세요'
  if (f.notice_version.trim() === '') e.notice_version = '고지 버전을 입력해 주세요'
  if (f.reason.trim() === '') e.reason = '사유를 입력해 주세요'
  if (!e.entrustment_notice && !e.notice_version && f.entrustment_notice.trim() === current.entrustment_notice && f.notice_version.trim() === current.notice_version) {
    e.entrustment_notice = '변경된 내용이 없습니다'
  }
  return e
}

/** Only the changed fields + reason are sent (PATCH is a partial update). */
export function editBody(f: EditForm, current: Pick<OtpProvider, 'entrustment_notice' | 'notice_version'>): Record<string, unknown> {
  const body: Record<string, unknown> = {}
  if (f.entrustment_notice.trim() !== current.entrustment_notice) body.entrustment_notice = f.entrustment_notice.trim()
  if (f.notice_version.trim() !== current.notice_version) body.notice_version = f.notice_version.trim()
  body.reason = f.reason.trim()
  return body
}

export interface EndForm {
  effective_end_date: string
  reason: string
}

export function validateEnd(f: EndForm, startDate: string): FormErrors {
  const e: FormErrors = {}
  if (!/^\d{4}-\d{2}-\d{2}$/.test(f.effective_end_date)) e.effective_end_date = '적용 종료일을 입력해 주세요'
  else if (f.effective_end_date < startDate) e.effective_end_date = '종료일은 적용 시작일 이후여야 합니다'
  if (f.reason.trim() === '') e.reason = '사유를 입력해 주세요'
  return e
}

export interface SaveFailure {
  fields: FormErrors
  message: string
  /** The row changed under us (ended elsewhere): reload the list. */
  reload: boolean
}

/** Server failure of POST/PATCH: 400/422 field_errors land under their fields (dates: 422), 409 = already ended. */
export function mapSaveError(e: unknown): SaveFailure {
  if (isOffline(e)) return { fields: {}, message: OFFLINE_RETRY, reload: false }
  if (e instanceof ApiError) {
    if ((e.status === 400 || e.status === 422) && e.fieldErrors.length > 0) {
      const fields: FormErrors = {}
      for (const f of e.fieldErrors) fields[f.field] ??= f.message
      return { fields, message: '', reload: false }
    }
    if (e.status === 403) return { fields: {}, message: '이 작업을 할 권한이 없습니다', reload: false }
    if (e.status === 409) return { fields: {}, message: '이미 종료된 사업자 행은 수정할 수 없습니다. 목록을 새로 불러옵니다', reload: true }
    if (e.status === 404) return { fields: {}, message: '대상을 찾을 수 없습니다. 목록을 새로 불러옵니다', reload: true }
  }
  return { fields: {}, message: GENERIC_RETRY, reload: false }
}
