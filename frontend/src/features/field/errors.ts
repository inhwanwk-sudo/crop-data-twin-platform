// @trace FR-FIELD-01 FR-FIELD-02 FR-FIELD-04
// Standard error model (API spec 0.5.2) -> what the screens show: field_errors go under their field, everything else
// in one banner. Never a bare "save failed": the server message (e.g. why a field cannot be ended) is passed on.
import { isApiError } from '@/api'

export interface ErrorView {
  /** form key -> message, shown under the field */
  fields: Record<string, string>
  /** everything that does not belong to a field */
  banner: string
}

const NETWORK = '요청을 처리하지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'

/**
 * @param known form keys that exist on the screen; a field_error for another key goes to the banner.
 * @param alias API field name -> form key (e.g. location -> location_text).
 */
export function describeError(e: unknown, known: readonly string[], alias: Record<string, string> = {}): ErrorView {
  if (!isApiError(e)) return { fields: {}, banner: NETWORK }
  const fields: Record<string, string> = {}
  const stray: string[] = []
  for (const f of e.fieldErrors) {
    const key = alias[f.field] ?? f.field
    if (known.includes(key)) fields[key] = f.message
    else stray.push(f.message)
  }
  if (e.status === 403) return { fields, banner: '이 작업을 할 권한이 없습니다.' }
  if (Object.keys(fields).length > 0 && stray.length === 0) return { fields, banner: '' }
  const banner = stray.length > 0 ? stray.join(' ') : e.message || NETWORK
  return { fields, banner }
}
