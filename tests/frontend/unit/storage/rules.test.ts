// @trace FR-STORE-01 FR-STORE-02 FR-STORE-03 FR-STORE-04
// Pure rules of SCR-STORE-01 / 02 / 03 / M-01 (frontend/src/features/storage/rules.ts): the client checks of a lot entry, a correction (lot_code / location only), a stock event,
// a transfer and a disposal request (1..5 photos), the request bodies (no money key, nothing the server does not take), the photo limits, the offset ("상쇄") of an event and
// the approve / reject blocks (requester, preparation account, shortage). The server stays the judge of every rule.
import { describe, expect, it } from 'vitest'
import {
  DEFAULT_PHOTO_DESCRIPTION, MAX_PC_PHOTOS, MAX_PHOTOS, approveBlock, blankEventForm, blankLotForm, effectOf, eventBody, formatMoney, formatQty, lotCreateBody, lotPatchBody, offsetBlock,
  offsetOf, parseQty, parseTitle, photoLimits, rejectBlock, shortageOf, todayKst, toDisposalFormData, transferBody, validateDisposal, validateEvent, validateLotForm, validateReason,
  validateTransfer, type EventForm, type LotForm,
} from '@/features/storage/rules'
import type { Lot, Photo, Txn } from '@/features/storage/types'

const TODAY = '2027-10-20'
const lotForm = (p: Partial<LotForm> = {}): LotForm => ({ ...blankLotForm(TODAY), initial_qty: '300', ...p })
const evForm = (p: Partial<EventForm> = {}): EventForm => ({ ...blankEventForm(TODAY), txn_type: 'LOSS', txn_qty: '20', reason: '건조 감모', ...p })
const txn = (p: Partial<Txn> = {}): Txn => ({
  inventory_txn_id: 't1', storage_lot_id: 'l1', txn_type: 'LOSS', txn_qty: 50, txn_date: '2027-09-25', reason: '건조 감모', approval_status: null, counterpart_storage_lot_id: null,
  related_sales_log_id: null, created_at: '2027-09-25T01:00:00+00:00', created_by: 'u1', evidence_photos: [], ...p,
})
const photo = (channel: 'MOBILE' | 'PC'): Photo => ({ file_id: Math.random().toString(36), upload_channel: channel, created_at: null })

describe('quantities and dates', () => {
  it('todayKst is the Korean calendar day (UTC+9)', () => {
    expect(todayKst(new Date('2027-10-19T15:30:00Z'))).toBe('2027-10-20')
    expect(todayKst(new Date('2027-10-19T14:59:00Z'))).toBe('2027-10-19')
  })
  it('parseQty reads plain decimals (thousands separators, sign) and nothing else', () => {
    expect(parseQty('300')).toBe(300)
    expect(parseQty(' 1,250.5 ')).toBe(1250.5)
    expect(parseQty('-5')).toBe(-5)
    for (const bad of ['', 'abc', '12ab', '1e3', '--1', '1.2.3', '0x10', 'Infinity']) expect(parseQty(bad)).toBeNull()
  })
  it('formatQty drops trailing zeros and groups thousands; formatMoney keeps at most two decimals', () => {
    expect(formatQty(1000)).toBe('1,000')
    expect(formatQty(0.5)).toBe('0.5')
    expect(formatQty(710)).toBe('710')
    expect(formatMoney(154800)).toBe('154,800')
    expect(formatMoney(860.25)).toBe('860.25')
  })
})

describe('lot entry (SCR-STORE-01)', () => {
  it('a blank form defaults the date to today and the unit to kg', () => {
    const f = blankLotForm(TODAY)
    expect(f).toMatchObject({ stored_at: TODAY, unit: 'kg', lot_code: '', location: '', initial_qty: '' })
  })
  it('requires a positive number for the quantity and a real date that is not in the future', () => {
    expect(validateLotForm(lotForm(), TODAY)).toEqual({})
    expect(validateLotForm(lotForm({ initial_qty: '' }), TODAY).initial_qty).toBe('입고량을 입력해 주세요.')
    expect(validateLotForm(lotForm({ initial_qty: 'x' }), TODAY).initial_qty).toBe('입고량은 숫자로 입력해 주세요.')
    expect(validateLotForm(lotForm({ initial_qty: '0' }), TODAY).initial_qty).toBe('입고량은 0보다 커야 합니다.')
    expect(validateLotForm(lotForm({ initial_qty: '-1' }), TODAY).initial_qty).toBe('입고량은 0보다 커야 합니다.')
    expect(validateLotForm(lotForm({ stored_at: '' }), TODAY).stored_at).toBe('입고일을 입력해 주세요.')
    expect(validateLotForm(lotForm({ stored_at: '2027-02-31' }), TODAY).stored_at).toBe('입고일은 YYYY-MM-DD 날짜여야 합니다.')
    expect(validateLotForm(lotForm({ stored_at: '2027-10-21' }), TODAY).stored_at).toBe('입고일은 오늘 이후일 수 없습니다.')
    expect(validateLotForm(lotForm({ unit: '' }), TODAY).unit).toBe('단위를 선택해 주세요.')
  })
  it('the body names the cycle and leaves out a blank lot code and a blank location (the server assigns the code)', () => {
    expect(lotCreateBody('C1', lotForm())).toEqual({ crop_cycle_id: 'C1', initial_qty: 300, unit: 'kg', stored_at: TODAY })
    expect(lotCreateBody('C1', lotForm({ lot_code: ' L-9 ', location: ' 창고 G ' }))).toEqual({ crop_cycle_id: 'C1', initial_qty: 300, unit: 'kg', stored_at: TODAY, lot_code: 'L-9', location: '창고 G' })
  })
  it('no money key can ever be in a lot body', () => {
    const body = lotCreateBody('C1', lotForm({ lot_code: 'x' }))
    for (const k of ['storage_loss_amount', 'unit_cost_per_kg', 'estimated_loss_amount']) expect(k in body).toBe(false)
  })
})

describe('lot correction (lot_code and location only, ADR-0054)', () => {
  const lot = { lot_code: 'LOT-B', location: '창고 B', initial_qty: 500 } as Lot
  it('sends only what changed plus the reason and never a quantity', () => {
    expect(lotPatchBody(lot, { lot_code: 'LOT-B', location: '냉장 창고 2' }, ' 위치 변경 ')).toEqual({ location: '냉장 창고 2', reason: '위치 변경' })
    expect(lotPatchBody(lot, { lot_code: 'LOT-X', location: '창고 B' }, 'r')).toEqual({ lot_code: 'LOT-X', reason: 'r' })
    const both = lotPatchBody(lot, { lot_code: 'LOT-X', location: '창고 Z' }, 'r')!
    expect('initial_qty' in both).toBe(false)
  })
  it('null when nothing changed', () => {
    expect(lotPatchBody(lot, { lot_code: 'LOT-B', location: '창고 B' }, 'r')).toBeNull()
  })
})

describe('reasons', () => {
  it('a blank reason is refused with the wording of the action', () => {
    expect(validateReason('', '정정 사유')).toBe('정정 사유를 입력해 주세요.')
    expect(validateReason('   ', '취소 사유')).toBe('취소 사유를 입력해 주세요.')
    expect(validateReason('x', '취소 사유')).toBe('')
    expect(validateReason('가'.repeat(501), '취소 사유')).toBe('취소 사유는 500자 이하여야 합니다.')
  })
})

describe('stock events (SCR-STORE-02)', () => {
  it('a blank form is an empty LOSS choice with today as the date', () => {
    expect(blankEventForm(TODAY)).toMatchObject({ txn_type: '', txn_date: TODAY, txn_qty: '', reason: '' })
  })
  it('type, quantity, date and a reason are required (the API takes no event without a reason)', () => {
    expect(validateEvent(evForm(), TODAY)).toEqual({})
    expect(validateEvent(evForm({ txn_type: '' }), TODAY).txn_type).toBe('사건 유형을 선택해 주세요.')
    expect(validateEvent(evForm({ txn_qty: '' }), TODAY).txn_qty).toBe('수량을 입력해 주세요.')
    expect(validateEvent(evForm({ txn_qty: 'q' }), TODAY).txn_qty).toBe('수량은 숫자로 입력해 주세요.')
    expect(validateEvent(evForm({ txn_date: '' }), TODAY).txn_date).toBe('일자를 입력해 주세요.')
    expect(validateEvent(evForm({ txn_date: '2027-10-21' }), TODAY).txn_date).toBe('일자는 오늘 이후일 수 없습니다.')
    expect(validateEvent(evForm({ reason: ' ' }), TODAY).reason).toBe('사유를 입력해 주세요.')
  })
  it('INBOUND and LOSS take a positive quantity; an ADJUSTMENT is signed and never zero', () => {
    expect(validateEvent(evForm({ txn_qty: '-3' }), TODAY).txn_qty).toBe('수량은 0보다 커야 합니다.')
    expect(validateEvent(evForm({ txn_type: 'INBOUND', txn_qty: '0' }), TODAY).txn_qty).toBe('수량은 0보다 커야 합니다.')
    expect(validateEvent(evForm({ txn_type: 'ADJUSTMENT', txn_qty: '-3' }), TODAY)).toEqual({})
    expect(validateEvent(evForm({ txn_type: 'ADJUSTMENT', txn_qty: '0' }), TODAY).txn_qty).toBe('조정 수량은 0이 아닌 수여야 합니다.')
  })
  it('the body is exactly the four fields of POST /storage-lots/{id}/transactions', () => {
    expect(eventBody(evForm({ reason: ' 건조 감모 ' }))).toEqual({ txn_type: 'LOSS', txn_qty: 20, txn_date: TODAY, reason: '건조 감모' })
    expect(eventBody(evForm({ txn_type: 'ADJUSTMENT', txn_qty: '-5' }))).toMatchObject({ txn_type: 'ADJUSTMENT', txn_qty: -5 })
  })
})

describe('transfer (SCR-STORE-02)', () => {
  const t = { target_storage_lot_id: 'l2', txn_qty: '10', txn_date: TODAY, reason: '창고 정리' }
  it('needs a target lot, a positive quantity, a date and a reason', () => {
    expect(validateTransfer(t, TODAY)).toEqual({})
    expect(validateTransfer({ ...t, target_storage_lot_id: '' }, TODAY).target_storage_lot_id).toBe('도착 로트를 선택해 주세요.')
    expect(validateTransfer({ ...t, txn_qty: '' }, TODAY).txn_qty).toBe('이동 수량을 입력해 주세요.')
    expect(validateTransfer({ ...t, txn_qty: '0' }, TODAY).txn_qty).toBe('이동 수량은 0보다 커야 합니다.')
    expect(validateTransfer({ ...t, txn_date: '' }, TODAY).txn_date).toBe('이동일을 입력해 주세요.')
    expect(validateTransfer({ ...t, reason: '' }, TODAY).reason).toBe('이동 사유를 입력해 주세요.')
  })
  it('the body has the four fields of POST /storage-lots/{id}/transfers', () => {
    expect(transferBody(t)).toEqual({ target_storage_lot_id: 'l2', txn_qty: 10, txn_date: TODAY, reason: '창고 정리' })
  })
})

describe('offset of an event (상쇄 조정)', () => {
  it('the effect on the balance has the sign the server gives each type', () => {
    expect(effectOf(txn({ txn_type: 'INBOUND', txn_qty: 1000 }))).toBe(1000)
    expect(effectOf(txn({ txn_type: 'OUTBOUND', txn_qty: 200 }))).toBe(-200)
    expect(effectOf(txn({ txn_type: 'LOSS', txn_qty: 50 }))).toBe(-50)
    expect(effectOf(txn({ txn_type: 'DISPOSAL', txn_qty: 30, approval_status: 'APPROVED' }))).toBe(-30)
    expect(effectOf(txn({ txn_type: 'DISPOSAL', txn_qty: 100, approval_status: 'PENDING' }))).toBe(0)
    expect(effectOf(txn({ txn_type: 'DISPOSAL', txn_qty: 3, approval_status: 'REJECTED' }))).toBe(0)
    expect(effectOf(txn({ txn_type: 'TRANSFER', txn_qty: -20, counterpart_storage_lot_id: 'l2' }))).toBe(-20)
    expect(effectOf(txn({ txn_type: 'ADJUSTMENT', txn_qty: 10 }))).toBe(10)
  })
  it('INBOUND, LOSS and ADJUSTMENT can be offset by an ADJUSTMENT of the opposite quantity; the rest say where to correct them', () => {
    expect(offsetOf(txn({ txn_type: 'LOSS', txn_qty: 50 }))).toEqual({ kind: 'ADJUSTMENT', qty: 50 })
    expect(offsetOf(txn({ txn_type: 'INBOUND', txn_qty: 1000 }))).toEqual({ kind: 'ADJUSTMENT', qty: -1000 })
    expect(offsetOf(txn({ txn_type: 'ADJUSTMENT', txn_qty: 10 }))).toEqual({ kind: 'ADJUSTMENT', qty: -10 })
    expect(offsetBlock(txn({ txn_type: 'LOSS' }))).toBe('')
    expect(offsetBlock(txn({ txn_type: 'OUTBOUND' }))).toMatch(/판매/)
    expect(offsetBlock(txn({ txn_type: 'DISPOSAL', approval_status: 'APPROVED' }))).toMatch(/폐기/)
    expect(offsetBlock(txn({ txn_type: 'TRANSFER' }))).toMatch(/이동/)
    expect(offsetOf(txn({ txn_type: 'OUTBOUND' }))).toBeNull()
  })
})

describe('disposal request (SCR-STORE-M-01)', () => {
  const d = { storage_lot_id: 'l1', txn_qty: '40', txn_date: TODAY, reason: '곰팡이' }
  it('lot, quantity (> 0 and not above the balance), date, reason and 1..5 photos are required', () => {
    expect(validateDisposal(d, 710, 1, TODAY)).toEqual({})
    expect(validateDisposal({ ...d, storage_lot_id: '' }, null, 1, TODAY).storage_lot_id).toBe('로트를 선택해 주세요.')
    expect(validateDisposal({ ...d, txn_qty: '' }, 710, 1, TODAY).txn_qty).toBe('폐기수량을 입력해 주세요.')
    expect(validateDisposal({ ...d, txn_qty: 'x' }, 710, 1, TODAY).txn_qty).toBe('폐기수량은 숫자로 입력해 주세요.')
    expect(validateDisposal({ ...d, txn_qty: '0' }, 710, 1, TODAY).txn_qty).toBe('폐기수량은 0보다 커야 합니다.')
    expect(validateDisposal({ ...d, txn_qty: '711' }, 710, 1, TODAY).txn_qty).toBe('폐기수량은 잔량(710kg) 이하여야 합니다.')
    expect(validateDisposal({ ...d, txn_qty: '710' }, 710, 1, TODAY)).toEqual({})
    expect(validateDisposal({ ...d, txn_date: '' }, 710, 1, TODAY).txn_date).toBe('폐기일을 입력해 주세요.')
    expect(validateDisposal({ ...d, reason: ' ' }, 710, 1, TODAY).reason).toBe('폐기사유를 입력해 주세요.')
    expect(validateDisposal(d, 710, 0, TODAY).evidence_photos).toBe('증빙사진을 1장 이상 첨부해 주세요.')
    expect(validateDisposal(d, 710, 6, TODAY).evidence_photos).toBe('증빙사진은 최대 5장까지 첨부할 수 있습니다.')
  })
  it('with an unknown balance only the server can refuse a quantity', () => {
    expect(validateDisposal({ ...d, txn_qty: '99999' }, null, 1, TODAY)).toEqual({})
  })
  it('the multipart body has the texts, the channel and one evidence_photos part per file, and no money key', () => {
    const files = [new File(['a'], 'a.png', { type: 'image/png' }), new File(['b'], 'b.png', { type: 'image/png' })]
    const fd = toDisposalFormData(d, files, 'MOBILE')
    expect(fd.get('txn_qty')).toBe('40')
    expect(fd.get('txn_date')).toBe(TODAY)
    expect(fd.get('reason')).toBe('곰팡이')
    expect(fd.get('channel')).toBe('MOBILE')
    expect(fd.getAll('evidence_photos')).toHaveLength(2)
    expect([...fd.keys()].filter((k) => /amount|cost|price/.test(k))).toEqual([])
  })
})

describe('photos', () => {
  it('5 in total and 3 from the PC (ADR-0150); the reason says which limit holds', () => {
    expect(MAX_PHOTOS).toBe(5)
    expect(MAX_PC_PHOTOS).toBe(3)
    expect(photoLimits([photo('MOBILE'), photo('MOBILE')])).toMatchObject({ total: 2, pc: 0, canAdd: true, reason: '' })
    const pc3 = photoLimits([photo('PC'), photo('PC'), photo('PC')])
    expect(pc3.canAdd).toBe(false)
    expect(pc3.reason).toContain('PC에서는 기록당 3장')
    const full = photoLimits([photo('MOBILE'), photo('MOBILE'), photo('PC'), photo('PC'), photo('MOBILE')])
    expect(full.canAdd).toBe(false)
    expect(full.reason).toContain('5장이라 더 추가할 수 없습니다')
  })
  it('the description default is a short fixed text so the PC upload stays quick', () => {
    expect(DEFAULT_PHOTO_DESCRIPTION).toBe('폐기 증빙 사진')
  })
})

describe('approve / reject blocks (ADR-0056)', () => {
  const base = { requestedBy: 'u-other', meId: 'u-me', prep: false, balance: 710, qty: 100 }
  it('an own request is blocked for approval and rejection with the wording of the spec', () => {
    expect(approveBlock({ ...base, requestedBy: 'u-me' })).toBe('본인 등록 건은 승인할 수 없습니다.')
    expect(rejectBlock({ ...base, requestedBy: 'u-me' })).toBe('본인 등록 건은 승인할 수 없습니다.')
  })
  it('a preparation account cannot approve or reject (FR-AUTH-06)', () => {
    expect(approveBlock({ ...base, prep: true })).toContain('준비 계정(FARM_STARTUP_PREP)')
    expect(rejectBlock({ ...base, prep: true })).toContain('준비 계정(FARM_STARTUP_PREP)')
  })
  it('a quantity above the balance blocks the approval (with the missing quantity) but never the rejection', () => {
    expect(approveBlock({ ...base, balance: 520, qty: 600 })).toBe('잔량 520kg이 폐기 수량 600kg보다 적어 승인할 수 없습니다(부족 80kg). 반려해 주세요.')
    expect(rejectBlock({ ...base, balance: 520, qty: 600 })).toBe('')
  })
  it('an unknown balance or quantity does not block (the server decides)', () => {
    expect(approveBlock({ ...base, balance: null })).toBe('')
    expect(approveBlock({ ...base, qty: null })).toBe('')
    expect(approveBlock(base)).toBe('')
  })
  it('an unknown requester is not treated as the caller', () => {
    expect(approveBlock({ ...base, requestedBy: null })).toBe('')
    expect(approveBlock({ ...base, meId: null, requestedBy: null })).toBe('')
  })
})

describe('server messages', () => {
  it('shortageOf reads the missing quantity out of the 409 message', () => {
    expect(shortageOf('재고 잔량이 부족합니다. 현재 잔량 10, 요청 100, 부족 수량 90')).toBe(90)
    expect(shortageOf('재고 잔량이 부족합니다. 현재 잔량 520, 요청 600, 부족 수량 80.5')).toBe(80.5)
    expect(shortageOf('다른 메시지')).toBeNull()
  })
  it('parseTitle reads the lot code and the quantity of a pending approval item title', () => {
    expect(parseTitle('재고 폐기 승인 대기 - LOT-A 100kg')).toEqual({ lotCode: 'LOT-A', qty: 100 })
    expect(parseTitle('재고 폐기 승인 대기 - LOT-B 600.5kg')).toEqual({ lotCode: 'LOT-B', qty: 600.5 })
    expect(parseTitle('재고 폐기 승인 대기 - 로트 3kg')).toEqual({ lotCode: '로트', qty: 3 })
    expect(parseTitle('something else')).toEqual({ lotCode: '', qty: null })
  })
})
