// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// Adds the "데이터 이용 동의" tab to SCR-ACCOUNT-01 through the extension point of WO-112 (features/farm_business/accountTabs.ts):
// collected automatically, features/farm_business is not touched. CONSENT_VIEW (FARM_OWNER, ACCOUNT_MANAGER) in the SELECTED account
// shows the tab; the changes inside need CONSENT_MANAGE (FARM_OWNER). Loaded lazily: it is not needed for the other tabs.
import type { AccountTab } from '@/features/farm_business/accountTabs'

export default {
  key: 'consent',
  label: '데이터 이용 동의',
  permission: 'CONSENT_VIEW',
  order: 100,
  loader: () => import('./components/ConsentTab.vue'),
} satisfies AccountTab
