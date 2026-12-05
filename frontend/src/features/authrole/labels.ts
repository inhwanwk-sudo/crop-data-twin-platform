// @trace FR-AUTH-16 FR-AUTH-18
// Display names for the 7 RBAC roles and the 5 Data Scope kinds (ADR-0031/0041). Role names match the other account screens;
// the scope descriptions are provisional wording of the ADR-0041 meanings (no approved text in the screen spec).

export const ROLE_ORDER = ['SYS_ADMIN', 'FARM_OWNER', 'FARM_MANAGER', 'FIELD_WORKER', 'SALES_MANAGER', 'ACCOUNT_MANAGER', 'CONSULTANT'] as const

export const ROLE_LABEL: Record<string, string> = {
  SYS_ADMIN: '시스템관리자',
  FARM_OWNER: '농장주',
  FARM_MANAGER: '농장관리자',
  FIELD_WORKER: '현장작업자',
  SALES_MANAGER: '판매담당자',
  ACCOUNT_MANAGER: '회계담당자',
  CONSULTANT: '컨설턴트',
}
export const roleLabel = (code: string): string => ROLE_LABEL[code] ?? code

export const SCOPE_ORDER = ['ALL_FARM', 'ASSIGNED_FIELDS', 'SALES_DATA', 'FINANCIAL_DATA', 'READ_ONLY'] as const

export const SCOPE_DESCRIPTION: Record<string, string> = {
  ALL_FARM: '영농경영계정의 모든 데이터',
  ASSIGNED_FIELDS: '배정받은 필지(작형)의 데이터만',
  SALES_DATA: '판매 관련 데이터',
  FINANCIAL_DATA: '비용·정산·재무 관련 데이터',
  READ_ONLY: '조회만 가능(쓰기 없음)',
}
export const scopeDescription = (code: string): string => SCOPE_DESCRIPTION[code] ?? ''
