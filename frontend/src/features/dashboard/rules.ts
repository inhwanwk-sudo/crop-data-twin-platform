// @trace FR-PROFIT-03 FR-PROFIT-05 FR-SALE-04 FR-SETTLE-01
// Pure rules of the home dashboard (SCR-HOME-PC-01): which widgets the server granted, the season years offered, where an approval item leads, bar widths.
// Nothing here calculates money; the figures are the server's.

export interface Widgets {
  finance: boolean
  cost: boolean
  operations: boolean
  approvals: boolean
}
/** `views` of GET /dashboard/metrics: FINANCE (sales, profit, settlement), COST (cost only), OPERATIONS (plans, logs), APPROVALS (pending counts). */
export function widgetsFor(views: readonly string[]): Widgets {
  return { finance: views.includes('FINANCE'), cost: views.includes('COST'), operations: views.includes('OPERATIONS'), approvals: views.includes('APPROVALS') }
}

/** The season years offered: this year and the two before (period = 재배연도, API Core v1.26). */
export function yearOptions(current: number): number[] {
  return [current, current - 1, current - 2]
}
const YEAR = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Seoul', year: 'numeric' })
export function kstYear(now: Date): number {
  return Number(YEAR.format(now))
}

export interface ApprovalLike {
  type: string
  target_id: string
  crop_cycle_id: string
}
export interface ApprovalTarget {
  /** Screen prefix of the screen that handles the item (the route is looked up by meta.screenPrefix). */
  prefix: string
  query: Record<string, string>
  /** Name used in "<screen>은 아직 제공되지 않습니다" when that screen is not built yet. */
  screen: string
}
/** Spec SCR-HOME-PC-01: 승인 대기 항목 → SCR-SALE-02 (판매 확정) / SCR-SETTLE-01 (정산 확정) / SCR-CLOSE-02 (재오픈 승인) / SCR-STORE-03 (폐기 승인) / SCR-QUAL-02 (등급 변경 승인). Types without a screen here give null. */
export function approvalTarget(item: ApprovalLike): ApprovalTarget | null {
  switch (item.type) {
    case 'SALES_CONFIRM':
      return { prefix: 'SCR-SALE', query: { crop_cycle_id: item.crop_cycle_id, sales_log_id: item.target_id }, screen: '판매 확정 화면' }
    case 'SETTLEMENT_CONFIRM':
      // SCR-SETTLE-01 (/settlements) lists its own pending sales from GET /approvals/pending; it reads no other query than settlement_id (WO-324), so none is sent.
      return { prefix: 'SCR-SETTLE', query: {}, screen: '정산 화면' }
    case 'CLOSE_PERIOD_REOPEN':
      // target_id of a reopen item is the close_period_id; SCR-CLOSE-02 (/close/reopen, WO-326) resolves the request from it.
      return { prefix: 'SCR-CLOSE-02', query: { close_period_id: item.target_id }, screen: '마감 화면' }
    case 'STORAGE_DISPOSAL':
      // WO-428, ADR-0180 section 7: the response type of a disposal item. SCR-STORE-03 (/storage/disposals) lists the pending disposals itself, so no query is sent.
      return { prefix: 'SCR-STORE-03', query: {}, screen: '폐기 승인 화면' }
    case 'QUALITY_APPROVE':
      // WO-428: grade-change approvals are decided on SCR-QUAL-02 (/quality/grade-changes), which reads its own pending list (GET /quality-grade-changes?status=PENDING).
      return { prefix: 'SCR-QUAL-02', query: {}, screen: '품질 등급 변경 승인 화면' }
    default:
      return null
  }
}

/** Bar length in percent: the share of the largest absolute value, within 1..100 (a zero or an empty chart still draws a hairline). */
export function barWidth(value: number, maxAbs: number): number {
  if (!(maxAbs > 0)) return 1
  return Math.min(100, Math.max(1, Math.round((Math.abs(value) / maxAbs) * 100)))
}
