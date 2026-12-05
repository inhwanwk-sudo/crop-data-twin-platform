import type { RouteRecordRaw } from 'vue-router'
import { requirePermission } from '@/shell/guard'
import { withShell } from '@/shell/layout'

// SCR-RISK-01 시장위험 기록·판매의사결정 (PC, /market-risk; Sidebar leaf '시장위험', nav_menu screen_prefix SCR-RISK) and SCR-RISK-M-01 시장위험 알림 상세 (mobile, /m/market-risks/:riskId, PD-35;
// opened from the HIGH push notification). Both need MARKET_RISK_VIEW (FARM_OWNER, FARM_MANAGER, SALES_MANAGER; FIELD_WORKER holds none and is kept out BEFORE anything is requested).
// Writing (record, correct, decide, cancel) is decided on SCR-RISK-01 by MARKET_RISK_CREATE (FARM_OWNER, SALES_MANAGER). FR-RISK-01, 02, 04, FR-DATASRC-02.
const routes: RouteRecordRaw[] = withShell([
  {
    path: '/market-risk',
    name: 'market-risk',
    component: () => import('./pages/MarketRiskPage.vue'),
    meta: { screenPrefix: 'SCR-RISK', permission: 'MARKET_RISK_VIEW' },
    beforeEnter: requirePermission('MARKET_RISK_VIEW'),
  },
  {
    path: '/m/market-risks/:riskId',
    name: 'market-risk-alert',
    component: () => import('./pages/RiskAlertPage.vue'),
    meta: { screenPrefix: 'SCR-RISK-M-01', permission: 'MARKET_RISK_VIEW' },
    beforeEnter: requirePermission('MARKET_RISK_VIEW'),
  },
])

export default routes
