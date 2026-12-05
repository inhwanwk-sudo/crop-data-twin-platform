// @trace FR-HARV-01 FR-HARV-03 FR-HARV-04 FR-HARV-05
// Pure rules of SCR-HARV-01 / SCR-HARV-M-01: the client check of a harvest form (quantity > 0, moisture 0..100, stage chain), the request bodies
// (create = every field, correction = changed fields + reason), the response parser and the unsent-input draft. Same rules as the server
// (RESULT-WO-303 A-2); the server stays the judge.
import { blankForm, clearDraft, formFromRecord, loadDraft, parseQty, saveDraft, toCreateBody, toPatchBody, validateForm, type FormValues } from '@/features/harvest/rules'
import { parseHarvestList } from '@/features/harvest/types'

const ok = (p: Partial<FormValues> = {}): FormValues => ({ ...blankForm('2027-10-20'), raw_harvest_qty: '5000', moisture_percent: '21.5', ...p })

describe('raw quantity must be > 0 (client side, immediate)', () => {
  for (const bad of ['0', '-1', '-0.5', '', ' ', 'abc', '1e999']) {
    it(`"${bad}" is refused next to the field`, () => {
      const e = validateForm(ok({ raw_harvest_qty: bad }))
      expect(e.raw_harvest_qty).toBeTruthy()
    })
  }
  for (const good of ['0.001', '1', '5000', '5,000']) {
    it(`"${good}" passes`, () => expect(validateForm(ok({ raw_harvest_qty: good })).raw_harvest_qty).toBeUndefined())
  }
})

describe('date and moisture', () => {
  it('a valid form has no error', () => expect(validateForm(ok())).toEqual({}))
  it('the date is required', () => expect(validateForm(ok({ harvest_date: '' })).harvest_date).toBeTruthy())
  it('moisture is required and 0..100 inclusive', () => {
    expect(validateForm(ok({ moisture_percent: '' })).moisture_percent).toBeTruthy()
    expect(validateForm(ok({ moisture_percent: '-0.1' })).moisture_percent).toBeTruthy()
    expect(validateForm(ok({ moisture_percent: '100.1' })).moisture_percent).toBeTruthy()
    expect(validateForm(ok({ moisture_percent: '0' })).moisture_percent).toBeUndefined()
    expect(validateForm(ok({ moisture_percent: '100' })).moisture_percent).toBeUndefined()
  })
})

describe('stage chain (raw >= dried >= processed >= marketable + non-marketable)', () => {
  it('a consistent chain passes, stages stay optional', () => {
    expect(validateForm(ok({ dried_qty: '4200', processed_qty: '4000', marketable_qty: '3800', non_marketable_qty: '200' }))).toEqual({})
    expect(validateForm(ok({ marketable_qty: '3800' }))).toEqual({})
  })
  it('a negative stage and a stage above its predecessor are refused at the right field', () => {
    expect(validateForm(ok({ dried_qty: '-1' })).dried_qty).toBeTruthy()
    expect(validateForm(ok({ dried_qty: '5001' })).dried_qty).toBeTruthy()
    expect(validateForm(ok({ dried_qty: '4000', processed_qty: '4001' })).processed_qty).toBeTruthy()
  })
  it('marketable + non-marketable above the processed quantity marks both fields', () => {
    const e = validateForm(ok({ processed_qty: '4000', marketable_qty: '3900', non_marketable_qty: '200' }))
    expect(e.marketable_qty).toBeTruthy()
    expect(e.non_marketable_qty).toBeTruthy()
  })
})

describe('request bodies', () => {
  it('create sends numbers, the cycle and only the filled stages; no money key', () => {
    const b = toCreateBody('C1', ok({ dried_qty: '4,200', marketable_qty: '' }))
    expect(b).toEqual({ crop_cycle_id: 'C1', harvest_date: '2027-10-20', raw_harvest_qty: 5000, moisture_percent: 21.5, dried_qty: 4200 })
    expect(Object.keys(b).join(' ')).not.toMatch(/price|amount|cost|paid|profit/)
  })
  it('a correction sends only the changed fields plus the trimmed reason', () => {
    const rec = { harvest_log_id: 'h', crop_cycle_id: 'C1', harvest_date: '2027-10-15', raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: null, marketable_qty: 3800, non_marketable_qty: null, moisture_percent: 21.5 }
    const f = { ...formFromRecord(rec), raw_harvest_qty: '4800' }
    expect(toPatchBody(rec, f, '  계근 오기입 ')).toEqual({ raw_harvest_qty: 4800, reason: '계근 오기입' })
  })
  it('clearing a stage sends null, an unchanged form is detected', () => {
    const rec = { harvest_log_id: 'h', crop_cycle_id: 'C1', harvest_date: '2027-10-15', raw_harvest_qty: 5000, dried_qty: 4200, processed_qty: null, marketable_qty: null, non_marketable_qty: null, moisture_percent: 21.5 }
    expect(toPatchBody(rec, { ...formFromRecord(rec), dried_qty: '' }, 'x')).toEqual({ dried_qty: null, reason: 'x' })
    expect(toPatchBody(rec, formFromRecord(rec), 'x')).toBeNull()
  })
})

describe('parseQty', () => {
  it('reads plain and grouped numbers, rejects the rest', () => {
    expect(parseQty('1,234.5')).toBe(1234.5)
    expect(parseQty('')).toBeNull()
    expect(Number.isNaN(parseQty('x') as number)).toBe(true)
  })
})

describe('parseHarvestList', () => {
  const row = { harvest_log_id: 'h1', crop_cycle_id: 'C1', harvest_date: '2027-10-15', raw_harvest_qty: 5000, dried_qty: null, processed_qty: null, marketable_qty: 3800, non_marketable_qty: null, moisture_percent: 21.5, weighing_slip_photo_url: null, cancelled_at: null }
  it('reads items, period and totals', () => {
    const r = parseHarvestList({ items: [row], harvest_period: { start: '2027-10-15', end: '2027-10-15' }, totals: { count: 1, raw_harvest_qty: 5000, dried_qty: 0, processed_qty: 0, marketable_qty: 3800, non_marketable_qty: 0 } })
    expect(r.items).toHaveLength(1)
    expect(r.items[0].marketable_qty).toBe(3800)
    expect(r.period).toEqual({ start: '2027-10-15', end: '2027-10-15' })
    expect(r.totals.count).toBe(1)
  })
  it('an empty list has no period; a malformed body throws', () => {
    expect(parseHarvestList({ items: [], harvest_period: null, totals: { count: 0, raw_harvest_qty: 0, dried_qty: 0, processed_qty: 0, marketable_qty: 0, non_marketable_qty: 0 } }).period).toBeNull()
    expect(() => parseHarvestList({ items: 'x' })).toThrow()
    expect(() => parseHarvestList({ items: [{ ...row, raw_harvest_qty: 'many' }], totals: {} })).toThrow()
  })
})

describe('the unsent input is kept (draft)', () => {
  const mem = () => {
    const m = new Map<string, string>()
    return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) }
  }
  it('saves, restores and clears; garbage is ignored', () => {
    const s = mem()
    expect(loadDraft(s, 'u1')).toBeNull()
    saveDraft(s, 'u1', { crop_cycle_id: 'C1', form: ok({ dried_qty: '4200' }) })
    expect(loadDraft(s, 'u1')?.form.dried_qty).toBe('4200')
    expect(loadDraft(s, 'u2')).toBeNull() // another user never sees it
    clearDraft(s, 'u1')
    expect(loadDraft(s, 'u1')).toBeNull()
    s.setItem('harvest-draft:u1', '{not json')
    expect(loadDraft(s, 'u1')).toBeNull()
  })
  it('works without a storage (SSR / blocked)', () => {
    expect(loadDraft(null, 'u1')).toBeNull()
    expect(() => saveDraft(null, 'u1', { crop_cycle_id: 'C1', form: ok() })).not.toThrow()
  })
})
