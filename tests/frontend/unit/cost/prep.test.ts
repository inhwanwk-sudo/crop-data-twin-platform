// @trace FR-COST-02 FR-AUTH-06
// WO-330 (ADR-0179 decision 2): on a preparation account every cost row action that would write is shown disabled with the preparation reason (no permission
// still hides it). No TC- prefix: supporting evidence.
import { describe, expect, it } from 'vitest'
import { PREP_REASON, rowActions } from '@/features/cost/rules'
import type { CostRow } from '@/features/cost/types'

const row = (o: Partial<CostRow> = {}): CostRow => ({
  cost_log_id: 'r1', crop_cycle_id: 'C1', cost_category: 'ETC', cost_detail_code_id: 'd', cost_detail_code: 'OTHER_COST', cost_detail_name: '기타비용', cost_origin: 'DIRECT',
  recognition_basis: 'MANAGEMENT', allocation_basis: null, allocation_group_id: null, amount: 100000, subsidy_type_code: null, subsidy_name: null, source_table: null,
  equipment_code_id: null, incurred_date: '2027-05-10', is_manual: true, editable: true, is_cancelled: false, cancel_reason: null, updated_at: 'u', ...o,
})
const base = { canEdit: true, lockedMonths: new Set<string>() }

describe('rowActions on a preparation account', () => {
  it('a manual row: edit and cancel are visible, disabled, with the reason', () => {
    const a = rowActions(row(), { ...base, prep: true })
    expect(a.edit).toEqual({ visible: true, enabled: false, reason: PREP_REASON })
    expect(a.cancel).toEqual({ visible: true, enabled: false, reason: PREP_REASON })
  })
  it('an allocated row: the group actions are disabled with the reason', () => {
    const a = rowActions(row({ cost_origin: 'ALLOCATED', allocation_group_id: 'g1', is_manual: false, editable: false }), { ...base, prep: true })
    expect(a.group).toEqual({ visible: true, enabled: false, reason: PREP_REASON })
  })
  it('no permission still hides everything; a formal account is unchanged', () => {
    expect(rowActions(row(), { ...base, canEdit: false, prep: true }).edit.visible).toBe(false)
    expect(rowActions(row(), { ...base, prep: false }).edit.enabled).toBe(true)
    expect(rowActions(row(), base).edit.enabled).toBe(true)
  })
  it('the reason names the preparation account and the way out', () => {
    expect(PREP_REASON).toContain('준비 계정에서는 비용을 변경할 수 없습니다')
  })
})
