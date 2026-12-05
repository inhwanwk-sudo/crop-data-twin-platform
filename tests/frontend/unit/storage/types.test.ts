// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04 FR-AUTH-04
// Response parsers of the storage API (API spec Extended v1.10 section 5; backend WO-407 / WO-408). Parsed strictly at the boundary. Amounts and quantities arrive as a number
// OR as JSON text (the real backend sends Decimal sums as text, probe of WO-423); a viewer without the money right never gets a money field out of the parser even if a
// misbehaving server sent one (FR-AUTH-04, ADR-0176 #2: defense in depth, the API is the real judge).
import { describe, expect, it } from 'vitest'
import { parseCycles, parseDecision, parseLoss, parseLot, parseLots, parsePending, parsePhoto, parseTxn, parseTxnList } from '@/features/storage/types'

const lot = (p: Record<string, unknown> = {}) => ({
  storage_lot_id: 'l1', crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', lot_code: 'LOT-A', location: '창고 A', initial_qty: 1000, unit: 'kg', stored_at: '2027-09-01', balance_qty: 710,
  pending_disposal_qty: 112, created_at: '2027-09-01T01:00:00+00:00', created_by: 'u1', updated_at: '2027-09-01T01:00:00+00:00', cancelled_at: null, cancelled_by: null, cancel_reason: null, ...p,
})
const txn = (p: Record<string, unknown> = {}) => ({
  inventory_txn_id: 't1', storage_lot_id: 'l1', txn_type: 'DISPOSAL', txn_qty: 100, txn_date: '2027-10-19', reason: '병해로 폐기', approval_status: 'PENDING', approved_by: null,
  counterpart_storage_lot_id: null, related_sales_log_id: null, created_at: '2027-10-19T01:00:00+00:00', created_by: 'u2',
  evidence_photos: [{ file_id: 'p1', upload_channel: 'MOBILE', created_at: '2027-10-19T01:00:00+00:00', created_by: 'u2' }], ...p,
})

describe('lots', () => {
  it('parses a lot with numbers or numeric text', () => {
    const l = parseLot(lot())
    expect(l).toMatchObject({ storage_lot_id: 'l1', lot_code: 'LOT-A', initial_qty: 1000, balance_qty: 710, pending_disposal_qty: 112, cancelled: false, unit: 'kg' })
    expect(parseLot(lot({ balance_qty: '710.5', pending_disposal_qty: '0', initial_qty: '1000' }))).toMatchObject({ balance_qty: 710.5, pending_disposal_qty: 0, initial_qty: 1000 })
  })
  it('keeps the server balance and the pending quantity apart (never added)', () => {
    const l = parseLot(lot({ balance_qty: 520, pending_disposal_qty: 600 }))
    expect(l.balance_qty).toBe(520)
    expect(l.pending_disposal_qty).toBe(600)
  })
  it('marks a cancelled lot and tolerates a missing location', () => {
    expect(parseLot(lot({ cancelled_at: '2027-10-20T00:00:00+00:00' })).cancelled).toBe(true)
    expect(parseLot(lot({ location: null })).location).toBeNull()
  })
  it('rejects a body without a lot id or with a non numeric quantity', () => {
    expect(() => parseLot(lot({ storage_lot_id: '' }))).toThrow()
    expect(() => parseLot(lot({ balance_qty: 'abc' }))).toThrow()
    expect(() => parseLot(null)).toThrow()
  })
  it('parses the list with its total', () => {
    expect(parseLots({ items: [lot(), lot({ storage_lot_id: 'l2' })], total: 2, limit: 100, offset: 0 })).toMatchObject({ total: 2, items: [{ storage_lot_id: 'l1' }, { storage_lot_id: 'l2' }] })
    expect(() => parseLots({})).toThrow()
  })
})

describe('events', () => {
  it('parses an event with its evidence photos (disposal only) and the approval state', () => {
    const t = parseTxn(txn())
    expect(t).toMatchObject({ txn_type: 'DISPOSAL', txn_qty: 100, approval_status: 'PENDING', created_by: 'u2' })
    expect(t.evidence_photos).toEqual([{ file_id: 'p1', upload_channel: 'MOBILE', created_at: '2027-10-19T01:00:00+00:00' }])
  })
  it('a non disposal event has no approval state and no photos', () => {
    const t = parseTxn(txn({ txn_type: 'LOSS', approval_status: null, evidence_photos: undefined }))
    expect(t.approval_status).toBeNull()
    expect(t.evidence_photos).toEqual([])
  })
  it('knows exactly the six types and the three approval states', () => {
    for (const k of ['INBOUND', 'OUTBOUND', 'LOSS', 'DISPOSAL', 'TRANSFER', 'ADJUSTMENT']) expect(parseTxn(txn({ txn_type: k, approval_status: k === 'DISPOSAL' ? 'APPROVED' : null })).txn_type).toBe(k)
    expect(() => parseTxn(txn({ txn_type: 'DELETE' }))).toThrow()
    expect(() => parseTxn(txn({ approval_status: 'MAYBE' }))).toThrow()
  })
  it('keeps the sign of a transfer or adjustment as stored', () => {
    expect(parseTxn(txn({ txn_type: 'TRANSFER', txn_qty: -20, approval_status: null, counterpart_storage_lot_id: 'l2' })).txn_qty).toBe(-20)
  })
  it('parses the history with the lot balance and the pending disposal quantity of the same answer', () => {
    const h = parseTxnList({ items: [txn()], total: 1, limit: 100, offset: 0, balance_qty: 710, pending_disposal_qty: '112' })
    expect(h).toMatchObject({ total: 1, balance_qty: 710, pending_disposal_qty: 112 })
    expect(h.items).toHaveLength(1)
  })
  it('a decision answer is an event plus the lot figures', () => {
    expect(parseDecision(txn({ approval_status: 'APPROVED', balance_qty: 610, pending_disposal_qty: 12 }))).toMatchObject({ approval_status: 'APPROVED', balance_qty: 610, pending_disposal_qty: 12 })
  })
})

describe('storage loss (FR-STORE-03)', () => {
  const loss = (p: Record<string, unknown> = {}) => ({
    crop_cycle_id: 'C1', storage_loss_qty: '180', loss_qty_by_type: { LOSS: '150', DISPOSAL: '30' }, pending_disposal_qty: '725', marketable_qty_total: '5000', lot_count: 5,
    unit_cost_per_kg: '860.00', storage_loss_amount: '154800.00', ...p,
  })
  it('a money viewer gets the quantities, the loss amount and the unit cost (text or number)', () => {
    const l = parseLoss(loss(), true)
    expect(l).toMatchObject({ storage_loss_qty: 180, loss_qty: 150, disposal_qty: 30, pending_disposal_qty: 725, marketable_qty_total: 5000, lot_count: 5, unit_cost_per_kg: 860, storage_loss_amount: 154800 })
    expect(parseLoss(loss({ unit_cost_per_kg: 860, storage_loss_amount: 154800 }), true)).toMatchObject({ unit_cost_per_kg: 860, storage_loss_amount: 154800 })
  })
  it('null amounts stay null (no marketable quantity yet)', () => {
    expect(parseLoss(loss({ unit_cost_per_kg: null, storage_loss_amount: null }), true)).toMatchObject({ unit_cost_per_kg: null, storage_loss_amount: null })
  })
  it('a viewer without the money right never gets an amount out of the parser, even if the server sent one', () => {
    const l = parseLoss(loss(), false)
    expect('storage_loss_amount' in l).toBe(false)
    expect('unit_cost_per_kg' in l).toBe(false)
    expect(l.storage_loss_qty).toBe(180)
  })
  it('a body without the amount keys is fine for a field worker', () => {
    const { unit_cost_per_kg: _u, storage_loss_amount: _a, ...rest } = loss()
    expect(parseLoss(rest, false).loss_qty).toBe(150)
  })
  it('rejects a body that is not an object or has no loss quantity', () => {
    expect(() => parseLoss(null, true)).toThrow()
    expect(() => parseLoss(loss({ storage_loss_qty: 'abc' }), true)).toThrow()
  })
})

describe('pending approvals (GET /approvals/pending)', () => {
  const item = (p: Record<string, unknown> = {}) => ({ type: 'STORAGE_DISPOSAL', target_id: 't1', title: '재고 폐기 승인 대기 - LOT-A 100kg', crop_cycle_id: 'C1', requested_at: '2027-10-19T01:00:00+00:00', requested_by: 'u2', ...p })
  it('keeps the storage disposal items (the response type is STORAGE_DISPOSAL, the older STORAGE_APPROVE is read too) and drops other types', () => {
    const out = parsePending({ items: [item(), item({ target_id: 't2', type: 'STORAGE_APPROVE' }), item({ target_id: 't3', type: 'QUALITY_APPROVE' }), item({ target_id: 't4', type: 'SALES_CONFIRM' })], total: 4 })
    expect(out.map((i) => i.target_id)).toEqual(['t1', 't2'])
    expect(out[0]).toMatchObject({ lot_code: 'LOT-A', qty: 100, crop_cycle_id: 'C1', requested_by: 'u2' })
  })
  it('an item without a requester keeps null (never read as the caller)', () => {
    expect(parsePending({ items: [item({ requested_by: null })] })[0].requested_by).toBeNull()
  })
  it('rejects a body without items', () => {
    expect(() => parsePending({})).toThrow()
  })
})

describe('photos and cycles', () => {
  it('a photo has a file id and a channel', () => {
    expect(parsePhoto({ file_id: 'f', upload_channel: 'PC', created_at: null })).toMatchObject({ file_id: 'f', upload_channel: 'PC' })
    expect(() => parsePhoto({ file_id: 'f', upload_channel: 'FAX' })).toThrow()
  })
  it('cycles keep the id and the status', () => {
    expect(parseCycles({ items: [{ crop_cycle_id: 'C1', status: 'IN_PROGRESS' }] })).toEqual([{ crop_cycle_id: 'C1', status: 'IN_PROGRESS' }])
  })
})
