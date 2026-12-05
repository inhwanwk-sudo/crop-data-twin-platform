// @trace FR-DISASTER-01 FR-DISASTER-04 FR-DISASTER-05
// Pure rules of SCR-DISASTER-M-01 / SCR-DISASTER-01 (WO-423): the client check of a registration (required fields, period, 1..5 photos), the multipart body (channel, no money
// key, optional fields left out), the correction body (changed fields + reason, money only for a money role), the photo limits (5 in total, PC 3) and the cause / symptom
// choices built from the DISASTER_TYPE codes. The server stays the judge (RESULT-WO-404).
import {
  MAX_PC_PHOTOS,
  MAX_PHOTOS,
  blankCreateForm,
  fixFormFromLog,
  optionsOf,
  parseAmount,
  photoLimits,
  toCreateFormData,
  toPatchBody,
  todayKst,
  validateAmount,
  validateCreate,
  validatePhotoFile,
  type CreateForm,
} from '@/features/disaster/rules'
import type { DisasterLog, Photo } from '@/features/disaster/types'

const TODAY = '2027-10-20'
const ok = (p: Partial<CreateForm> = {}): CreateForm => ({ ...blankCreateForm(TODAY), crop_cycle_id: '2027-A01-RICE-KOS-TG-0001', disaster_detail_id: 'd-typhoon', damaged_area_m2: '1200', ...p })

describe('limits are the spec numbers', () => {
  it('5 photos in total, 3 of them from the PC', () => {
    expect(MAX_PHOTOS).toBe(5)
    expect(MAX_PC_PHOTOS).toBe(3)
  })
})

describe('todayKst', () => {
  it('is the Korean calendar day (UTC+9), not the UTC day', () => {
    expect(todayKst(new Date('2027-10-19T16:30:00Z'))).toBe('2027-10-20')
    expect(todayKst(new Date('2027-10-20T14:59:00Z'))).toBe('2027-10-20')
    expect(todayKst(new Date('2027-10-20T15:00:00Z'))).toBe('2027-10-21')
  })
})

describe('registration check (client side, the server judges again)', () => {
  it('a complete form with one photo has no error; the start date defaults to today', () => {
    expect(blankCreateForm(TODAY).start_date).toBe(TODAY)
    expect(validateCreate(ok(), 1, TODAY)).toEqual({})
  })
  it('required: cycle, cause, area, 1+ photo', () => {
    const e = validateCreate(blankCreateForm(TODAY), 0, TODAY)
    expect(Object.keys(e).sort()).toEqual(['crop_cycle_id', 'damaged_area_m2', 'disaster_detail_id', 'evidence_photos'])
    expect(e.evidence_photos).toBe('증빙사진을 1장 이상 첨부해 주세요.')
  })
  it('photos: 0 is refused, 1..5 pass, 6 is refused', () => {
    expect(validateCreate(ok(), 0, TODAY).evidence_photos).toBeTruthy()
    for (const n of [1, 2, 3, 4, 5]) expect(validateCreate(ok(), n, TODAY).evidence_photos).toBeUndefined()
    expect(validateCreate(ok(), 6, TODAY).evidence_photos).toBe('증빙사진은 최대 5장까지 첨부할 수 있습니다.')
  })
  for (const bad of ['', ' ', 'abc', '1e999', '-1', '-0.5']) {
    it(`area "${bad}" is refused`, () => expect(validateCreate(ok({ damaged_area_m2: bad }), 1, TODAY).damaged_area_m2).toBeTruthy())
  }
  for (const good of ['0', '0.5', '1200', '1,200']) {
    it(`area "${good}" passes (0 is allowed: ADR-0104 asks for >= 0)`, () => expect(validateCreate(ok({ damaged_area_m2: good }), 1, TODAY).damaged_area_m2).toBeUndefined())
  }
  it('the start date is required, a date, and not after today', () => {
    expect(validateCreate(ok({ start_date: '' }), 1, TODAY).start_date).toBe('시작일을 입력해 주세요.')
    expect(validateCreate(ok({ start_date: '2027-13-01' }), 1, TODAY).start_date).toBeTruthy()
    expect(validateCreate(ok({ start_date: '2027-10-21' }), 1, TODAY).start_date).toBe('시작일은 오늘 이후일 수 없습니다.')
    expect(validateCreate(ok({ start_date: TODAY }), 1, TODAY).start_date).toBeUndefined()
  })
  it('the end date is optional (in progress); when given it is not before the start (the same day is fine)', () => {
    expect(validateCreate(ok({ end_date: '' }), 1, TODAY).end_date).toBeUndefined()
    expect(validateCreate(ok({ start_date: '2027-10-10', end_date: '2027-10-09' }), 1, TODAY).end_date).toBe('종료일은 시작일 이후여야 합니다.')
    expect(validateCreate(ok({ start_date: '2027-10-10', end_date: '2027-10-10' }), 1, TODAY).end_date).toBeUndefined()
    expect(validateCreate(ok({ start_date: '2027-10-10', end_date: '2027-10-11' }), 1, TODAY).end_date).toBeUndefined()
  })
})

describe('multipart body of POST /disaster-logs', () => {
  const file = (n: string) => new File([new Uint8Array([1, 2, 3])], n, { type: 'image/png' })
  it('carries the fields, channel and every photo as evidence_photos; empty optional fields are left out; no money key', () => {
    const fd = toCreateFormData(ok({ symptom_detail_id: 'd-lodging', end_date: '' }), [file('a.png'), file('b.png')], 'MOBILE')
    expect(fd.get('crop_cycle_id')).toBe('2027-A01-RICE-KOS-TG-0001')
    expect(fd.get('disaster_detail_id')).toBe('d-typhoon')
    expect(fd.get('symptom_detail_id')).toBe('d-lodging')
    expect(fd.get('start_date')).toBe(TODAY)
    expect(fd.get('damaged_area_m2')).toBe('1200')
    expect(fd.get('channel')).toBe('MOBILE')
    expect(fd.has('end_date')).toBe(false)
    expect(fd.getAll('evidence_photos')).toHaveLength(2)
    expect([...fd.keys()].filter((k) => /amount|loss|price|cost/.test(k))).toEqual([])
  })
  it('a symptom that was not chosen is not sent; an end date that was chosen is', () => {
    const fd = toCreateFormData(ok({ symptom_detail_id: '', end_date: '2027-10-25' }), [file('a.png')], 'MOBILE')
    expect(fd.has('symptom_detail_id')).toBe(false)
    expect(fd.get('end_date')).toBe('2027-10-25')
  })
  it('the area is sent as a plain number text (thousands separators removed)', () => {
    expect(toCreateFormData(ok({ damaged_area_m2: '1,200.5' }), [file('a.png')], 'MOBILE').get('damaged_area_m2')).toBe('1200.5')
  })
})

describe('amount input (money roles only)', () => {
  it('parses thousands separators', () => {
    expect(parseAmount('2,500,000')).toBe(2500000)
    expect(parseAmount(' 0 ')).toBe(0)
    expect(parseAmount('')).toBeNull()
    expect(parseAmount('abc')).toBeNull()
  })
  it('is required, a number, 0 or more', () => {
    expect(validateAmount('')).toBe('손실추정액을 입력해 주세요.')
    expect(validateAmount('abc')).toBe('손실추정액은 숫자로 입력해 주세요.')
    expect(validateAmount('-5')).toBe('손실추정액은 0 이상이어야 합니다.')
    expect(validateAmount('0')).toBe('')
    expect(validateAmount('2,500,000')).toBe('')
  })
})

const log = (p: Partial<DisasterLog> = {}): DisasterLog => ({
  disaster_log_id: 'l1',
  crop_cycle_id: '2027-A01-RICE-KOS-TG-0001',
  field_id: 'f1',
  disaster_detail_id: 'd-flood',
  disaster_detail_name: '침수',
  symptom_detail_id: null,
  symptom_detail_name: null,
  start_date: '2027-08-01',
  end_date: '2027-08-03',
  is_ongoing: false,
  damaged_area_m2: 500,
  estimated_loss_amount: 3_000_000,
  evidence_photo_count: 3,
  created_by: 'u1',
  updated_at: '2027-10-01T01:00:00+00:00',
  cancelled: false,
  cancel_reason: null,
  evidence_photos: [],
  ...p,
})

describe('correction body: changed fields + reason', () => {
  it('nothing changed -> null (no request)', () => {
    const l = log()
    expect(toPatchBody(l, fixFormFromLog(l, true), '사유', true)).toBeNull()
  })
  it('only the changed fields go out, with the trimmed reason', () => {
    const l = log()
    const f = fixFormFromLog(l, true)
    f.damaged_area_m2 = '650'
    f.symptom_detail_id = 'd-lodging'
    expect(toPatchBody(l, f, '  재측량  ', true)).toEqual({ damaged_area_m2: 650, symptom_detail_id: 'd-lodging', reason: '재측량' })
  })
  it('the first loss estimate carries no reason when none is given (ADR-0056)', () => {
    const l = log({ estimated_loss_amount: null })
    const f = fixFormFromLog(l, true)
    f.estimated_loss_amount = '2,500,000'
    expect(toPatchBody(l, f, '', true)).toEqual({ estimated_loss_amount: 2500000 })
  })
  it('a symptom set back to "선택 안 함" is sent as null', () => {
    const l = log({ symptom_detail_id: 'd-lodging', symptom_detail_name: '도복' })
    const f = fixFormFromLog(l, true)
    f.symptom_detail_id = ''
    expect(toPatchBody(l, f, '정정', true)).toEqual({ symptom_detail_id: null, reason: '정정' })
  })
  it('a role without the money right never sends the amount, even if the form value was changed', () => {
    const l = log()
    const f = fixFormFromLog(l, false)
    f.estimated_loss_amount = '9,999,999'
    f.damaged_area_m2 = '510'
    const body = toPatchBody(l, f, '정정', false)
    expect(body).toEqual({ damaged_area_m2: 510, reason: '정정' })
    expect(JSON.stringify(body)).not.toContain('estimated_loss_amount')
    expect(toPatchBody(l, { ...fixFormFromLog(l, false), estimated_loss_amount: '1' }, '정정', false)).toBeNull()
  })
})

const photo = (ch: 'MOBILE' | 'PC', i: number): Photo => ({ file_id: `p${i}`, upload_channel: ch, created_at: null })

describe('photo limits (5 in total, PC 3; the server decides finally)', () => {
  it('counts and allows while there is room', () => {
    const l = photoLimits([photo('MOBILE', 1), photo('PC', 2)])
    expect(l).toMatchObject({ total: 2, pc: 1, canAdd: true, reason: '' })
  })
  it('5 photos: no more, with the reason', () => {
    const l = photoLimits(Array.from({ length: 5 }, (_, i) => photo('MOBILE', i)))
    expect(l.canAdd).toBe(false)
    expect(l.reason).toBe('이 기록의 증빙사진은 5장이라 더 추가할 수 없습니다.')
  })
  it('3 PC photos: no more from the PC even though the total has room', () => {
    const l = photoLimits([photo('PC', 1), photo('PC', 2), photo('PC', 3)])
    expect(l.canAdd).toBe(false)
    expect(l.pc).toBe(3)
    expect(l.reason).toBe('PC에서는 기록당 3장까지 추가할 수 있습니다.')
  })
})

describe('photo file check', () => {
  const f = (name: string, type: string, size = 10) => new File([new Uint8Array(size)], name, { type })
  it('accepts jpeg, png and heic/heif', () => {
    for (const [n, t] of [['a.jpg', 'image/jpeg'], ['a.png', 'image/png'], ['a.heic', 'image/heic'], ['a.heif', 'image/heif']] as const) expect(validatePhotoFile(f(n, t))).toBe('')
  })
  it('refuses other types and empty files', () => {
    expect(validatePhotoFile(f('a.gif', 'image/gif'))).toBeTruthy()
    expect(validatePhotoFile(f('a.pdf', 'application/pdf'))).toBeTruthy()
    expect(validatePhotoFile(f('a.png', 'image/png', 0))).toBeTruthy()
  })
})

describe('cause and symptom choices from the DISASTER_TYPE codes', () => {
  const d = (id: string, parent: string | null, code: string, name: string) => ({ detail_id: id, parent_detail_id: parent, detail_code: code, detail_name: name })
  const codes = [d('g1', null, 'WEATHER', '기상재해'), d('g2', null, 'GROWTH_DAMAGE', '생육장해'), d('a', 'g1', 'FLOOD', '침수'), d('b', 'g1', 'TYPHOON', '태풍'), d('c', 'g2', 'LODGING', '도복')]
  it('causes = the details under a group (never a group), kept with their group', () => {
    const o = optionsOf(codes)
    expect(o.causes.map((c) => c.name)).toEqual(['침수', '태풍', '도복'])
    expect(o.groups.map((g) => [g.name, g.causes.map((c) => c.name)])).toEqual([['기상재해', ['침수', '태풍']], ['생육장해', ['도복']]])
  })
  it('symptoms = only the details under GROWTH_DAMAGE', () => {
    expect(optionsOf(codes).symptoms.map((c) => c.name)).toEqual(['도복'])
  })
  it('a list without GROWTH_DAMAGE offers no symptom; an empty list offers nothing', () => {
    expect(optionsOf(codes.filter((c) => c.detail_code !== 'LODGING' && c.detail_code !== 'GROWTH_DAMAGE')).symptoms).toEqual([])
    expect(optionsOf([])).toEqual({ causes: [], symptoms: [], groups: [] })
  })
})
