// @trace FR-PLAN-06
// Response shapes of the notification / push API (API spec Core v1.26 section 15; backend WO-211, qa-reviewed in WO-216).
// List bodies are `{"items":[...]}`. Parsed strictly at the boundary: a body of another shape is an error (shown as a load
// failure), never "empty list". Field names are the API field names. Notification bodies carry no amount (server guarantee).

export interface NotificationRecord {
  notification_id: string
  trigger_domain: string
  notification_type: string
  related_entity_type: string | null
  related_entity_id: string | null
  /** ISO time the notification happened (the spec's 시각 field; the API names it occurred_at). */
  occurred_at: string
  message: string
  related_data: Record<string, unknown> | null
  delivery_status: string
  read_at: string | null
  is_read: boolean
}

export interface PushDevice {
  subscription_id: string
  /** Host of the push service only; the endpoint itself is a secret of the device and is never returned. */
  push_service: string
  is_active: boolean
  created_at: string
}

export interface PushConfig {
  /** Public VAPID key; null = not configured on the server. */
  vapid_public_key: string | null
}

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
const str = (v: unknown, what: string): string => {
  if (typeof v !== 'string') throw new Error(`unexpected response: ${what}`)
  return v
}
const strOrNull = (v: unknown, what: string): string | null => {
  if (v === null || v === undefined) return null
  return str(v, what)
}

export function parseNotification(raw: unknown): NotificationRecord {
  if (!isRecord(raw)) throw new Error('unexpected response: notification')
  if (typeof raw.is_read !== 'boolean') throw new Error('unexpected response: is_read')
  return {
    notification_id: str(raw.notification_id, 'notification_id'),
    trigger_domain: str(raw.trigger_domain, 'trigger_domain'),
    notification_type: str(raw.notification_type, 'notification_type'),
    related_entity_type: strOrNull(raw.related_entity_type, 'related_entity_type'),
    related_entity_id: strOrNull(raw.related_entity_id, 'related_entity_id'),
    occurred_at: str(raw.occurred_at, 'occurred_at'),
    message: typeof raw.message === 'string' ? raw.message : '',
    related_data: isRecord(raw.related_data) ? raw.related_data : null,
    delivery_status: str(raw.delivery_status, 'delivery_status'),
    read_at: strOrNull(raw.read_at, 'read_at'),
    is_read: raw.is_read,
  }
}

function items(raw: unknown): unknown[] {
  if (!isRecord(raw) || !Array.isArray(raw.items)) throw new Error('unexpected response: items')
  return raw.items
}

export const parseNotifications = (raw: unknown): NotificationRecord[] => items(raw).map(parseNotification)

export function parsePushConfig(raw: unknown): PushConfig {
  if (!isRecord(raw)) throw new Error('unexpected response: push config')
  const k = raw.vapid_public_key
  if (k !== null && typeof k !== 'string') throw new Error('unexpected response: vapid_public_key')
  return { vapid_public_key: k === '' ? null : k }
}

export function parseDevice(raw: unknown): PushDevice {
  if (!isRecord(raw) || typeof raw.is_active !== 'boolean') throw new Error('unexpected response: subscription')
  return {
    subscription_id: str(raw.subscription_id, 'subscription_id'),
    push_service: str(raw.push_service, 'push_service'),
    is_active: raw.is_active,
    created_at: str(raw.created_at, 'created_at'),
  }
}

export const parseSubscriptions = (raw: unknown): PushDevice[] => items(raw).map(parseDevice)
