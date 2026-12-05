// WO-008 foundation tests (no FR/TC claimed; names deliberately carry no TC- prefix).
import { ApiError, parseApiError, isApiError } from '@/api/errors'

describe('api error model (API spec 0.5.2)', () => {
  it('parses the standard body into ApiError', () => {
    const e = parseApiError(
      400,
      {
        error_code: 'VALIDATION_FAILED',
        message: 'bad',
        field_errors: [{ field: 'user_id', code: 'PATTERN', message: 'x' }],
        correlation_id: 'abc12345',
      },
      null,
    )
    expect(e).toBeInstanceOf(ApiError)
    expect(e.status).toBe(400)
    expect(e.errorCode).toBe('VALIDATION_FAILED')
    expect(e.fieldErrors).toEqual([{ field: 'user_id', code: 'PATTERN', message: 'x' }])
    expect(e.correlationId).toBe('abc12345')
  })

  it('falls back to the X-Correlation-ID header when the body has none', () => {
    const e = parseApiError(500, { error_code: 'INTERNAL_ERROR', message: 'm' }, 'hdr-corr-1')
    expect(e.correlationId).toBe('hdr-corr-1')
    expect(e.fieldErrors).toEqual([])
  })

  it('never throws on a non-standard body (HTML, null, wrong types)', () => {
    for (const body of [null, undefined, '<html>', 42, [], { error_code: 5, field_errors: 'x' }]) {
      const e = parseApiError(502, body, null)
      expect(e.status).toBe(502)
      expect(typeof e.errorCode).toBe('string')
      expect(Array.isArray(e.fieldErrors)).toBe(true)
    }
  })

  it('drops malformed field_errors entries but keeps valid ones', () => {
    const e = parseApiError(
      400,
      {
        error_code: 'VALIDATION_FAILED',
        message: 'm',
        field_errors: [{ field: 'a', code: 'c', message: 'm' }, 'junk', { field: 1 }],
      },
      null,
    )
    expect(e.fieldErrors).toHaveLength(1)
  })

  it('isApiError narrows only real ApiError instances', () => {
    expect(isApiError(new ApiError(400, 'X', 'm', [], null))).toBe(true)
    expect(isApiError(new Error('x'))).toBe(false)
  })
})
