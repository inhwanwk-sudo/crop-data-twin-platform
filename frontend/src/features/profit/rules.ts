// @trace FR-PROFIT-01 FR-PROFIT-02 FR-PROFIT-07 FR-PROFIT-08 FR-COST-04
// Pure display rules of the profit detail (SCR-PROFIT-01). The screen shows the server's figures as received: nothing here calculates profit. Helpers only
// format (thousands grouping, sign, KST time) and map codes to labels.
import type { SubsidyBreakdown } from './types'

const NUMBER = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2 })

export function formatNumber(n: number): string {
  return NUMBER.format(Object.is(n, -0) ? 0 : n)
}
export const formatMoney = (n: number): string => `${formatNumber(n)}원`

/** A gap value with an explicit sign (+ / -); zero has none. Won attaches to the number, other units are separated by a space. */
export function formatSigned(n: number, unit: string): string {
  const body = formatNumber(Math.abs(n))
  const sign = n > 0 ? '+' : n < 0 ? '-' : ''
  return unit === '원' ? `${sign}${body}원` : `${sign}${body} ${unit}`
}
/** One decimal; `signed` adds + for positive gaps. */
export function formatPct(n: number, signed = false): string {
  const t = n.toFixed(1)
  return signed && n > 0 ? `+${t}%` : `${t}%`
}

export const BASES = ['CASH', 'MANAGEMENT'] as const
export type Basis = (typeof BASES)[number]
export function basisLabel(b: string): string {
  return b === 'CASH' ? '현금 기준' : '관리 기준'
}

const STATUS_TEXT: Record<string, string> = { PROVISIONAL: '예상손익', PARTIALLY_CONFIRMED: '예상손익(부분확정)', CONFIRMED: '확정' }
/** FR-PROFIT-07: the server's label is shown; the status code is only the fallback. */
export function confirmationText(status: string, label: string): string {
  return label !== '' ? label : (STATUS_TEXT[status] ?? status)
}

const KST = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
})
/** 'YYYY-MM-DD HH:mm:ss' in Asia/Seoul, or '' when the value is not a time. */
export function formatKst(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const p = Object.fromEntries(KST.formatToParts(d).map((x) => [x.type, x.value]))
  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}:${p.second}`
}

export interface SubsidyRow {
  key: keyof SubsidyBreakdown
  label: string
  amount: number
  note: string
}
/** ADR-0156 §5·§6, ADR-0037: the three subsidy kinds with how each is treated; kinds without an amount are not listed. */
export function subsidyRows(b: SubsidyBreakdown): SubsidyRow[] {
  const all: SubsidyRow[] = [
    { key: 'operating_offset_amount', label: '운영비 보전', amount: b.operating_offset_amount, note: '비용에서 차감되어 총비용에 반영됩니다.' },
    { key: 'income_offset_amount', label: '소득 보전(기타수익)', amount: b.income_offset_amount, note: '기타수익으로 순이익에 더해집니다.' },
    { key: 'asset_investment_amount', label: '자산성 투자 지원', amount: b.asset_investment_amount, note: '손익에서 제외되고 별도로 표시됩니다.' },
  ]
  return all.filter((r) => r.amount !== 0)
}
