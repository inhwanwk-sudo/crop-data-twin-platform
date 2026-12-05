// @trace FR-DISASTER-01 FR-DISASTER-02 FR-AUTH-04
// Response parsers of the disaster API (API spec Extended v1.10 section 3; backend WO-404). Parsed strictly at the boundary; a viewer without the money right never gets a
// money field out of the parser, even if a (misbehaving) server sent one (FR-AUTH-04, ADR-0176 #2: defense in depth, the API is the real judge).
import { parseList, parseLog, parseLoss, parsePhoto } from '@/features/disaster/types'

const body = (p: Record<string, unknown> = {}) => ({
  disaster_log_id: 'l1',
  crop_cycle_id: '2027-A01-RICE-KOS-TG-0001',
  field_id: 'f1',
  disaster_detail_id: 'd1',
  disaster_detail_code: 'TYPHOON',
  disaster_detail_name: '태풍',
  symptom_detail_id: 'd2',
  symptom_detail_code: 'LODGING',
  symptom_detail_name: '도복',
  start_date: '2027-09-10',
  end_date: null,
  is_ongoing: true,
  damaged_area_m2: 1200,
  estimated_loss_amount: 2_500_000,
  is_estimate: true,
  evidence_photo_count: 2,
  created_at: '2027-09-10T01:00:00+00:00',
  created_by: 'u1',
  updated_at: '2027-09-10T01:00:00+00:00',
  cancelled_at: null,
  cancelled_by: null,
  cancel_reason: null,
  ...p,
})

describe('parseLog', () => {
  it('reads a log; in progress = no end date; a money viewer gets the estimate', () => {
    const l = parseLog(body(), true)
    expect(l).toMatchObject({ disaster_log_id: 'l1', disaster_detail_name: '태풍', symptom_detail_name: '도복', is_ongoing: true, end_date: null, damaged_area_m2: 1200, estimated_loss_amount: 2500000, cancelled: false, evidence_photo_count: 2 })
  })
  it('the estimate may arrive as numeric text and is read as a number', () => {
    expect(parseLog(body({ estimated_loss_amount: '1000' }), true).estimated_loss_amount).toBe(1000)
  })
  it('the estimate may be null (not entered yet)', () => {
    expect(parseLog(body({ estimated_loss_amount: null }), true).estimated_loss_amount).toBeNull()
  })
  it('a viewer without the money right never gets the estimate, even when the server sent it', () => {
    const l = parseLog(body(), false)
    expect('estimated_loss_amount' in l).toBe(false)
    expect(JSON.stringify(l)).not.toContain('2500000')
  })
  it('the absent key of a field worker answer is fine', () => {
    const { estimated_loss_amount: _drop, ...rest } = body()
    expect(parseLog(rest, false).disaster_log_id).toBe('l1')
  })
  it('a cancelled log carries the mark and the reason', () => {
    expect(parseLog(body({ cancelled_at: '2027-10-01T00:00:00+00:00', cancel_reason: '중복' }), true)).toMatchObject({ cancelled: true, cancel_reason: '중복' })
  })
  it('the evidence photos of a detail answer are listed by file_id with the upload channel', () => {
    const l = parseLog(body({ evidence_photos: [{ file_id: 'p1', upload_channel: 'PC', created_at: '2027-09-11T00:00:00+00:00' }, { file_id: 'p2', upload_channel: 'MOBILE', created_at: null }] }), true)
    expect(l.evidence_photos.map((p) => [p.file_id, p.upload_channel])).toEqual([['p1', 'PC'], ['p2', 'MOBILE']])
  })
  it('a missing id or a wrong type throws instead of rendering half a record', () => {
    expect(() => parseLog({ ...body(), disaster_log_id: undefined }, true)).toThrow()
    expect(() => parseLog({ ...body(), damaged_area_m2: 'x' }, true)).toThrow()
    expect(() => parseLog('nope', true)).toThrow()
  })
})

describe('parsePhoto', () => {
  it('needs a file_id and a known channel', () => {
    expect(parsePhoto({ file_id: 'p1', upload_channel: 'PC' })).toMatchObject({ file_id: 'p1', upload_channel: 'PC' })
    expect(() => parsePhoto({ upload_channel: 'PC' })).toThrow()
    expect(() => parsePhoto({ file_id: 'p1', upload_channel: 'FAX' })).toThrow()
  })
})

describe('parseList', () => {
  it('items + total', () => {
    const l = parseList({ items: [body(), body({ disaster_log_id: 'l2' })], total: 2, limit: 100, offset: 0 }, true)
    expect(l.items.map((i) => i.disaster_log_id)).toEqual(['l1', 'l2'])
    expect(l.total).toBe(2)
  })
  it('strips the estimate of every item for a viewer without the money right', () => {
    const l = parseList({ items: [body(), body()], total: 2, limit: 100, offset: 0 }, false)
    for (const i of l.items) expect('estimated_loss_amount' in i).toBe(false)
  })
  it('a body without items throws', () => {
    expect(() => parseList({ total: 0 }, true)).toThrow()
  })
})

describe('parseLoss (GET /crop-cycles/{id}/disaster-loss)', () => {
  const loss = {
    crop_cycle_id: '2027-A01-RICE-KOS-TG-0001',
    total_estimated_loss_amount: 3_100_000,
    is_estimate: true,
    record_count: 5,
    unestimated_count: 3,
    by_disaster_type: [{ disaster_detail_id: 'd1', disaster_code: 'FLOOD', disaster_name: '침수', category_code: 'WEATHER', record_count: 2, estimated_loss_amount: 3_000_000 }],
  }
  it('keeps the server totals as they are and the estimate flag', () => {
    const l = parseLoss(loss)
    expect(l).toMatchObject({ total: 3100000, is_estimate: true, record_count: 5, unestimated_count: 3 })
    expect(l.by_type).toEqual([{ disaster_detail_id: 'd1', name: '침수', record_count: 2, amount: 3000000 }])
  })
  it('the estimate flag is read from the server, never assumed to be false', () => {
    expect(parseLoss({ ...loss, is_estimate: false }).is_estimate).toBe(false)
  })
  it('the real backend sends the Decimal sums as numeric text: read as numbers', () => {
    const l = parseLoss({ ...loss, total_estimated_loss_amount: '3100000', by_disaster_type: [{ ...loss.by_disaster_type[0], estimated_loss_amount: '3000000.50' }] })
    expect(l.total).toBe(3100000)
    expect(l.by_type[0].amount).toBe(3000000.5)
  })
  it('a wrong body throws', () => {
    expect(() => parseLoss({ ...loss, total_estimated_loss_amount: 'x' })).toThrow()
    expect(() => parseLoss(null)).toThrow()
  })
})
