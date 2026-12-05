// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// Bodies of the data-use policy / consent API (API spec Core v1.26 section 14.1; backend WO-108). Parsed at the boundary: a body of an
// unexpected shape throws instead of rendering a half-filled screen. Field names are the API names.
// ADR-0154/BMD-0021: scope_type, scope_ref_id, terms_version, data_category exist in the log but are never shown or sent by this screen.

export type DataUseScope = 'FARM_ONLY' | 'ANONYMOUS_STATISTICS_OPT_IN'
export type ConsentType = 'ANONYMOUS_STATISTICS' | 'AI_TRAINING'
export type ConsentStatus = 'NONE' | 'GRANTED' | 'REVOKED'
export type ConsentAction = 'GRANT' | 'REVOKE'

export interface DataPolicy {
  data_use_scope: DataUseScope
  updated_at: string | null
  updated_by: string | null
}

/** One row of the append-only history (never edited, never deleted: ADR-0074). */
export interface ConsentItem {
  consent_id: string
  consent_type: ConsentType
  action: ConsentAction
  /** Time of the grant or of the revoke. */
  processed_at: string
  processed_by: string | null
  reason: string | null
}

export interface ConsentCurrent {
  consent_type: ConsentType
  status: ConsentStatus
}

export interface ConsentList {
  items: ConsentItem[]
  current: ConsentCurrent[]
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
function obj(v: unknown, what: string): Record<string, unknown> {
  if (!isObj(v)) throw new Error(`Unexpected ${what}`)
  return v
}
function str(r: Record<string, unknown>, k: string, what: string): string {
  const v = r[k]
  if (typeof v !== 'string' || v === '') throw new Error(`Unexpected ${what}.${k}`)
  return v
}
const strOrNull = (r: Record<string, unknown>, k: string): string | null => (typeof r[k] === 'string' ? (r[k] as string) : null)
function oneOf<T extends string>(v: string, allowed: readonly T[], what: string): T {
  if (!(allowed as readonly string[]).includes(v)) throw new Error(`Unexpected ${what}: ${v}`)
  return v as T
}
const TYPES = ['ANONYMOUS_STATISTICS', 'AI_TRAINING'] as const

export function parsePolicy(raw: unknown): DataPolicy {
  const r = obj(raw, 'data-policy')
  return {
    data_use_scope: oneOf(str(r, 'data_use_scope', 'data-policy'), ['FARM_ONLY', 'ANONYMOUS_STATISTICS_OPT_IN'] as const, 'data_use_scope'),
    updated_at: strOrNull(r, 'updated_at'),
    updated_by: strOrNull(r, 'updated_by'),
  }
}

export function parseConsentItem(raw: unknown): ConsentItem {
  const r = obj(raw, 'consent')
  return {
    consent_id: str(r, 'consent_id', 'consent'),
    consent_type: oneOf(str(r, 'consent_type', 'consent'), TYPES, 'consent_type'),
    action: oneOf(str(r, 'action', 'consent'), ['GRANT', 'REVOKE'] as const, 'action'),
    processed_at: str(r, 'processed_at', 'consent'),
    processed_by: strOrNull(r, 'processed_by'),
    reason: strOrNull(r, 'reason'),
  }
}

export function parseConsentList(raw: unknown): ConsentList {
  const r = obj(raw, 'consents')
  if (!Array.isArray(r.items) || !Array.isArray(r.current)) throw new Error('Unexpected consents body')
  return {
    items: r.items.map(parseConsentItem),
    current: r.current.map((c) => {
      const o = obj(c, 'consent current')
      return {
        consent_type: oneOf(str(o, 'consent_type', 'current'), TYPES, 'consent_type'),
        status: oneOf(str(o, 'status', 'current'), ['NONE', 'GRANTED', 'REVOKED'] as const, 'status'),
      }
    }),
  }
}
