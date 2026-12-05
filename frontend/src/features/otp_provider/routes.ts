import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-MASTER-05 (OTP 발송 사업자 관리, PC). FR-AUTH-27. OTP_PROVIDER_MANAGE = SYS_ADMIN only (Permission map v1.12).
// nav_menu row: 기준정보관리 > OTP 발송 사업자 (screen prefix SCR-MASTER-05, DDL 17). The exact prefix keeps it apart from the
// SCR-MASTER code screen of the master feature.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/admin/otp-providers',
    name: 'admin-otp-providers',
    component: () => import('./pages/OtpProviderPage.vue'),
    meta: { screenPrefix: 'SCR-MASTER-05', permission: 'OTP_PROVIDER_MANAGE' },
    beforeEnter: requirePermission('OTP_PROVIDER_MANAGE'),
  },
])

export default routes
