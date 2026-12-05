// @trace FR-PLAN-06
// SCR-NOTIF-01 / SCR-NOTIF-M-02 API calls (API spec Core v1.26 section 15; backend WO-211, qa-reviewed in WO-216). Own resources
// only: no permission code, no farm_business_id. Subscription values are request bodies only: never logged, never echoed.
import { useAuthStore } from '@/stores/auth'
import { parseDevice, parseNotification, parseNotifications, parsePushConfig, parseSubscriptions, type NotificationRecord, type PushConfig, type PushDevice } from './types'
import type { SubscribeBody } from './push'

const api = () => useAuthStore().api()

/** Newest first; the server caps a page at 200 (filters of the screen run on this page). */
export async function listNotifications(): Promise<NotificationRecord[]> {
  return parseNotifications(await api().get('/me/notifications', { query: { limit: 200 } }))
}
export async function markRead(notificationId: string): Promise<NotificationRecord> {
  return parseNotification(await api().patch(`/me/notifications/${encodeURIComponent(notificationId)}/read`))
}
export async function getPushConfig(): Promise<PushConfig> {
  return parsePushConfig(await api().get('/me/push-config'))
}
export async function listDevices(): Promise<PushDevice[]> {
  return parseSubscriptions(await api().get('/me/push-subscriptions'))
}
export async function registerDevice(body: SubscribeBody): Promise<PushDevice> {
  return parseDevice(await api().post('/me/push-subscriptions', body))
}
/** Release = is_active false on the server (204); the one documented DELETE exception (ADR-0019/0086). */
export async function releaseDevice(subscriptionId: string): Promise<void> {
  await api().request('DELETE', `/me/push-subscriptions/${encodeURIComponent(subscriptionId)}`)
}
