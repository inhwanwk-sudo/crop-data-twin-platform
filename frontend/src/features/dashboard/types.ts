// @trace FR-PROFIT-03 FR-PROFIT-05 FR-SALE-04 FR-SETTLE-01 FR-AUTH-04
// Response shapes of GET /dashboard/metrics (backend WO-309), GET /dashboard/worker and GET /approvals/pending (ADR-0063, WO-305), qa-checked in WO-316.
// Parsed strictly at the boundary. The metrics body differs by role: the keys of a view the role does not hold are ABSENT, so every figure is `number | null`
// and null means "not granted", never zero. The worker view is money-free by construction: only an allow-list of keys is copied, so a money key that arrived by
// mistake can never reach the screen.
import { isObj, num, numOrNull, obj, optStr, str } from '@/features/profit/types'

export interface Figures {
  cycle_count: number
  total_cost_amount: number | null
  total_sales_amount: number | null
  other_income_amount: number | null
  asset_investment_amount: number | null
  net_profit_amount: number | null
  profit_rate_pct: number | null
  settled_amount: number | null
  received_amount: number | null
  outstanding_amount: number | null
  confirmation_status: string | null
  confirmation_label: string | null
  plan_total_count: number | null
  plan_completed_count: number | null
  plan_delayed_count: number | null
  work_log_count: number | null
}
export interface Group extends Figures {
  group_key: string
  group_type: string
  name: string | null
}
export interface Operations {
  today_plan_count: number
  delayed_plan_count: number
  open_plan_count: number
  work_log_count: number
}
export interface ApprovalCounts {
  pending_sales_confirm_count: number
  pending_settlement_count: number
}
export interface Metrics {
  farm_business_id: string
  scope: string
  period: number
  basis: string
  role_view: string
  views: string[]
  cycle_count: number
  totals: Figures
  groups: Group[]
  operations: Operations | null
  approvals: ApprovalCounts | null
}

function figures(o: Record<string, unknown>, what: string): Figures {
  const n = (k: string) => numOrNull(o, k, what)
  return {
    cycle_count: n('cycle_count') ?? 0,
    total_cost_amount: n('total_cost_amount'),
    total_sales_amount: n('total_sales_amount'),
    other_income_amount: n('other_income_amount'),
    asset_investment_amount: n('asset_investment_amount'),
    net_profit_amount: n('net_profit_amount'),
    profit_rate_pct: n('profit_rate_pct'),
    settled_amount: n('settled_amount'),
    received_amount: n('received_amount'),
    outstanding_amount: n('outstanding_amount'),
    confirmation_status: optStr(o.confirmation_status),
    confirmation_label: optStr(o.confirmation_label),
    plan_total_count: n('plan_total_count'),
    plan_completed_count: n('plan_completed_count'),
    plan_delayed_count: n('plan_delayed_count'),
    work_log_count: n('work_log_count'),
  }
}

export function parseMetrics(body: unknown): Metrics {
  const o = obj(body, 'dashboard metrics')
  if (!Array.isArray(o.views) || o.views.some((v) => typeof v !== 'string')) throw new Error('Unexpected dashboard.views')
  if (!Array.isArray(o.groups)) throw new Error('Unexpected dashboard.groups')
  const ops = isObj(o.operations) ? o.operations : null
  const appr = isObj(o.approvals) ? o.approvals : null
  return {
    farm_business_id: str(o, 'farm_business_id', 'dashboard'),
    scope: str(o, 'scope', 'dashboard'),
    period: num(o, 'period', 'dashboard'),
    basis: str(o, 'basis', 'dashboard'),
    role_view: str(o, 'role_view', 'dashboard'),
    views: o.views as string[],
    cycle_count: num(o, 'cycle_count', 'dashboard'),
    totals: figures(obj(o.totals, 'dashboard.totals'), 'totals'),
    groups: o.groups.map((raw) => {
      const g = obj(raw, 'dashboard.group')
      return { ...figures(g, 'group'), group_key: str(g, 'group_key', 'group'), group_type: str(g, 'group_type', 'group'), name: optStr(g.name) }
    }),
    operations: ops
      ? {
          today_plan_count: num(ops, 'today_plan_count', 'operations'),
          delayed_plan_count: num(ops, 'delayed_plan_count', 'operations'),
          open_plan_count: num(ops, 'open_plan_count', 'operations'),
          work_log_count: num(ops, 'work_log_count', 'operations'),
        }
      : null,
    approvals: appr
      ? { pending_sales_confirm_count: num(appr, 'pending_sales_confirm_count', 'approvals'), pending_settlement_count: num(appr, 'pending_settlement_count', 'approvals') }
      : null,
  }
}

export interface WorkerCycle {
  crop_cycle_id: string
  field_name: string | null
  crop_name: string | null
  status: string | null
}
export interface WorkerPlan {
  work_plan_id: string
  crop_cycle_id: string
  planned_date: string
  status: string
  work_code: string | null
  work_name: string | null
  target_quantity: number | null
  target_unit: string | null
}
export interface WorkerView {
  role_view: string
  cycles: WorkerCycle[]
  plans: WorkerPlan[]
  today_plans: WorkerPlan[]
  today_plan_count: number
  my_work_log_count: number
}

function plan(raw: unknown): WorkerPlan {
  const p = obj(raw, 'worker plan')
  return {
    work_plan_id: str(p, 'work_plan_id', 'plan'),
    crop_cycle_id: str(p, 'crop_cycle_id', 'plan'),
    planned_date: str(p, 'planned_date', 'plan'),
    status: str(p, 'status', 'plan'),
    work_code: optStr(p.work_code),
    work_name: optStr(p.work_name),
    target_quantity: numOrNull(p, 'target_quantity', 'plan'),
    target_unit: optStr(p.target_unit),
  }
}
export function parseWorker(body: unknown): WorkerView {
  const o = obj(body, 'worker dashboard')
  if (!Array.isArray(o.cycles) || !Array.isArray(o.plans) || !Array.isArray(o.today_plans)) throw new Error('Unexpected worker dashboard lists')
  return {
    role_view: str(o, 'role_view', 'worker'),
    cycles: o.cycles.map((raw) => {
      const c = obj(raw, 'worker cycle')
      return { crop_cycle_id: str(c, 'crop_cycle_id', 'cycle'), field_name: optStr(c.field_name), crop_name: optStr(c.crop_name), status: optStr(c.status) }
    }),
    plans: o.plans.map(plan),
    today_plans: o.today_plans.map(plan),
    today_plan_count: num(o, 'today_plan_count', 'worker'),
    my_work_log_count: num(o, 'my_work_log_count', 'worker'),
  }
}

export interface PendingItem {
  type: string
  target_id: string
  title: string
  crop_cycle_id: string
  requested_at: string | null
}
export interface PendingList {
  items: PendingItem[]
  total: number
}
/** The money field `amount` of an item is deliberately not copied: the home card shows titles, the approval screens show amounts. */
export function parsePending(body: unknown): PendingList {
  const o = obj(body, 'pending approvals')
  if (!Array.isArray(o.items)) throw new Error('Unexpected approvals.items')
  const items = o.items.map((raw) => {
    const i = obj(raw, 'approval item')
    return { type: str(i, 'type', 'item'), target_id: str(i, 'target_id', 'item'), title: str(i, 'title', 'item'), crop_cycle_id: str(i, 'crop_cycle_id', 'item'), requested_at: optStr(i.requested_at) }
  })
  const total = typeof o.total === 'number' ? o.total : items.length
  return { items, total }
}
