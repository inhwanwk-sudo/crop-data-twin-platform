// @trace FR-MENU-01
// SCR-MENU-01 API calls (API spec Core v1.26 section 14.2). The list is the same GET the Sidebar uses.
import { useAuthStore } from '@/stores/auth'
import { parseNavTree, type NavGroup } from '@/shell/navTree'
import type { CreateBody, PatchBody } from './rules'

export async function fetchTree(): Promise<NavGroup[]> {
  return parseNavTree(await useAuthStore().api().get('/nav-menu-items'))
}
export function createItem(body: CreateBody): Promise<unknown> {
  return useAuthStore().api().post('/nav-menu-items', body)
}
export function updateItem(id: string, body: PatchBody): Promise<unknown> {
  return useAuthStore().api().patch(`/nav-menu-items/${id}`, body)
}
export function deactivateItem(id: string, reason: string): Promise<unknown> {
  return useAuthStore().api().patch(`/nav-menu-items/${id}/deactivate`, { reason })
}
