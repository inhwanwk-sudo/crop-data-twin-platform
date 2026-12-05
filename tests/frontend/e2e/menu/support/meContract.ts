// ADR-0170 #3 / ADR-0171 #1: the two /auth/me fields every fake adds to its answer.
// primary_role_code = SYS_ADMIN for a user who holds the SYS_ADMIN role anywhere (the platform operator), otherwise the first role
// (display aid only). global_permissions = the ADR-0163 global set the DDL seed grants SYS_ADMIN, only for such a user.
import { SEED_PERMISSIONS } from './seedPermissions'

export const GLOBAL_CODES = ['NAV_MENU_MANAGE', 'OTP_PROVIDER_MANAGE', 'AUTH_ROLE_GRANT', 'ACCOUNT_UNLOCK', 'CODE_MASTER_MANAGE', 'CODE_MASTER_VIEW', 'DATA_SOURCE_MANAGE', 'DATA_SOURCE_VIEW']

export function meContract(roleCodes: readonly string[], platformAdmin = roleCodes.includes('SYS_ADMIN')): { primary_role_code: string | null; global_permissions: string[] } {
  if (!platformAdmin) return { primary_role_code: roleCodes[0] ?? null, global_permissions: [] }
  const seeded = new Set(SEED_PERMISSIONS.SYS_ADMIN)
  return { primary_role_code: 'SYS_ADMIN', global_permissions: GLOBAL_CODES.filter((c) => seeded.has(c)).sort() }
}
