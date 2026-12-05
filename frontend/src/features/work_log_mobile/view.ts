// @trace FR-WORK-03 FR-WORK-04 FR-AUTH-04
// Texts and small decisions of the two mobile screens (SCR-WORK-M-01 status badges, SCR-WORK-M-02 cards). Pure, unit-tested.
import type { FailureKind, OutboxLog, OutboxPhoto } from '@/offline/types'

export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger'

export interface Badge {
  text: string
  tone: Tone
}

/** The state badge of an entry (spec: 저장됨 / 동기화 대기 / 실패 + 사유; a conflict is "관리자 검토 대기"). Text always carries the meaning. */
export function badgeOf(l: Pick<OutboxLog, 'status' | 'failure_kind'>): Badge {
  switch (l.status) {
    case 'LOCAL_SAVED':
      return { text: '임시저장 · 동기화 대기', tone: 'info' }
    case 'SYNC_PENDING':
      return { text: '동기화 대기', tone: 'info' }
    case 'SYNCED':
      return { text: '동기화 완료', tone: 'success' }
    default:
      return l.failure_kind === 'CONFLICT' ? { text: '관리자 검토 대기', tone: 'warning' } : { text: '전송 실패', tone: 'danger' }
  }
}

/** Closed-period guidance (ADR-0043, FR-WORK-09): point to the reopen request, never a bare "save failed". */
export const CLOSED_PERIOD_GUIDE = '마감된 기간입니다. 농장 관리자에게 마감 재오픈을 요청한 뒤 동기화 상태 화면에서 \'다시 보내기\'를 눌러 주세요.'

/** Why an entry failed, in words for the worker. */
export function failureText(kind: FailureKind | null, serverMessage: string): string {
  switch (kind) {
    case 'CLOSED_PERIOD':
      return CLOSED_PERIOD_GUIDE
    case 'FORBIDDEN':
      return `이 작업을 기록할 권한이 없거나 배정된 작형이 아닙니다.${serverMessage ? ' (' + serverMessage + ')' : ''}`
    case 'VALIDATION':
      return `입력값을 확인해 주세요.${serverMessage ? ' ' + serverMessage : ''}`
    case 'CONFLICT':
      return '서버에 이미 있는 기록과 내용이 달라 관리자 검토 대기 중입니다. PC 작업일지 화면에서 관리자가 검토해 결정합니다. 이 화면에서는 해결할 수 없습니다.'
    default:
      return `서버가 이 기록을 받지 않았습니다.${serverMessage ? ' ' + serverMessage : ''}`
  }
}

/** Entries that can be opened for editing: never sent (nothing on the server) or refused by the server (nothing stored). */
export const isEditable = (l: OutboxLog): boolean => l.status === 'LOCAL_SAVED' || (l.status === 'SYNC_FAILED' && l.failure_kind !== 'CONFLICT')
/** "다시 보내기" is offered for refusals that can change without editing (closed month reopened, scope fixed); never for conflicts. */
export const canResend = (l: OutboxLog): boolean => l.status === 'SYNC_FAILED' && l.failure_kind !== 'CONFLICT'

/** "사진 2장 업로드 대기" lines of an entry (separate photo queue). Empty list = no photo. */
export function photoLines(photos: Pick<OutboxPhoto, 'status' | 'attempts'>[]): string[] {
  const n = {
    done: photos.filter((p) => p.status === 'DONE').length,
    failed: photos.filter((p) => p.status === 'FAILED').length,
    retry: photos.filter((p) => (p.status === 'QUEUED' || p.status === 'UPLOADING') && p.attempts > 0).length,
    wait: photos.filter((p) => (p.status === 'QUEUED' || p.status === 'UPLOADING') && p.attempts === 0).length,
  }
  const out: string[] = []
  if (n.wait) out.push(`사진 ${n.wait}장 업로드 대기`)
  if (n.retry) out.push(`사진 ${n.retry}장 업로드 재시도 대기`)
  if (n.failed) out.push(`사진 ${n.failed}장 업로드 실패`)
  if (n.done) out.push(`사진 ${n.done}장 업로드 완료`)
  return out
}

const FIELD_LABELS: Record<string, string> = {
  details: '작업 내용',
  actual_qty: '작업량',
  actual_unit: '단위',
  work_plan_id: '작업계획',
  is_exception_work: '예외 작업',
  category: '분류',
  work_code_id: '작업코드',
  log_date: '작업일',
  crop_cycle_id: '작형',
  quantity: '수량',
  unit: '단위',
  material_name: '자재명',
  material_type: '자재 유형',
  labor_type: '인력 구분',
  work_days: '일수',
  work_hours: '시간',
  paid_yn: '유급',
  usage_hours: '사용 시간',
  ownership_type: '소유 구분',
  equipment_code_id: '장비 코드',
}
const GROUP_LABELS: Record<string, string> = { materials: '자재', labor: '인력', equipment: '장비' }

/** `materials[abc].quantity` -> `자재 수량`; unknown keys are shown as they are. */
export function conflictFieldLabel(key: string): string {
  const m = /^(materials|labor|equipment)\[[^\]]*\]\.(.+)$/.exec(key)
  if (m) return `${GROUP_LABELS[m[1]]} ${FIELD_LABELS[m[2]] ?? m[2]}`
  return FIELD_LABELS[key] ?? key
}

/** A price, rate or amount key (judged on the part after the last dot). The server removes them for FIELD_WORKER; the screen never shows them. */
export function isMoneyKey(key: string): boolean {
  const last = key.split('.').pop() ?? key
  return /(price|amount|cost|rate|pay|profit|sale)/i.test(last) && last !== 'paid_yn'
}

export function conflictValueText(v: unknown): string {
  if (v === null || v === undefined || v === '') return '(비어 있음)'
  if (typeof v === 'boolean') return v ? '예' : '아니오'
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}

/** Rows of the read-only comparison (로컬/서버), money keys left out. */
export function conflictRows(data: Record<string, { local: unknown; server: unknown }>): Array<{ key: string; label: string; local: string; server: string }> {
  return Object.entries(data)
    .filter(([k]) => !isMoneyKey(k))
    .map(([k, v]) => ({ key: k, label: conflictFieldLabel(k), local: conflictValueText(v.local), server: conflictValueText(v.server) }))
}

/** HH:MM (Asia/Seoul) of an epoch time, for "마지막 시도". */
export function timeText(ms: number | null): string {
  if (ms === null) return ''
  return new Date(ms + 9 * 3_600_000).toISOString().slice(11, 16)
}
