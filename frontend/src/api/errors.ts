// Standard error model, API spec 0.5.2: {error_code, message, field_errors[{field,code,message}], correlation_id}.

export interface FieldError {
  field: string
  code: string
  message: string
}

export class ApiError extends Error {
  readonly status: number
  readonly errorCode: string
  readonly fieldErrors: FieldError[]
  readonly correlationId: string | null

  constructor(status: number, errorCode: string, message: string, fieldErrors: FieldError[], correlationId: string | null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.errorCode = errorCode
    this.fieldErrors = fieldErrors
    this.correlationId = correlationId
  }
}

export function isApiError(e: unknown): e is ApiError {
  return e instanceof ApiError
}

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

function parseFieldErrors(raw: unknown): FieldError[] {
  if (!Array.isArray(raw)) return []
  const out: FieldError[] = []
  for (const item of raw) {
    if (isRecord(item) && typeof item.field === 'string' && typeof item.code === 'string' && typeof item.message === 'string') {
      out.push({ field: item.field, code: item.code, message: item.message })
    }
  }
  return out
}

/** Never throws: a proxy/HTML/empty body still yields a usable ApiError. */
export function parseApiError(status: number, body: unknown, headerCorrelationId: string | null): ApiError {
  if (!isRecord(body)) {
    return new ApiError(status, 'HTTP_ERROR', '', [], headerCorrelationId)
  }
  const code = typeof body.error_code === 'string' ? body.error_code : 'HTTP_ERROR'
  const message = typeof body.message === 'string' ? body.message : ''
  const corr = typeof body.correlation_id === 'string' ? body.correlation_id : headerCorrelationId
  return new ApiError(status, code, message, parseFieldErrors(body.field_errors), corr)
}
