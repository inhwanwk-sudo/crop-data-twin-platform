// @trace FR-GROW-01 FR-GROW-02 FR-GROW-03 FR-GROW-04
// Pure rules of SCR-GROW-M-01 / SCR-GROW-01 / SCR-GROW-02 (WO-421): the client check of a growth-survey form (key fields, one measured value, formats; the stage table
// and the ranges stay with the server, ADR-0078 PROVISIONAL), the request bodies (create = typed values only, correction = changed fields + reason + version read),
// the photo limits (5 in all, 3 from the PC; ADR-0150), the unsent-input draft, the correction access rule and the response parsers (strict at the boundary, no money key).
import {
  DEFAULT_PHOTO_DESCRIPTION,
  MAX_PC_PHOTOS,
  MAX_PHOTOS,
  MEASURE_FIELDS,
  MEASUREMENT_NEEDED_TEXT,
  blankForm,
  chartPoints,
  clearDraft,
  correctionAccess,
  formFromRecord,
  hasMeasurement,
  loadDraft,
  parseNumber,
  photoLimits,
  requiredFieldsOf,
  saveDraft,
  toCreateBody,
  toPatchBody,
  validateForm,
  validatePhotoFile,
  type FormValues,
} from '@/features/growth/rules'
import { parseObservation, parseObservationList, parseStages, parseSummary } from '@/features/growth/types'

const STAGE = 'b0000000-0000-4000-8000-000000000008'
const ok = (p: Partial<FormValues> = {}): FormValues => ({ ...blankForm('2027-10-20'), growth_stage_detail_id: STAGE, plant_height_cm: '50', ...p })

describe('key fields and the one measured value (ADR-0056)', () => {
  it('a valid form has no error', () => expect(validateForm(ok(), '2027-10-20')).toEqual({}))
  it('the stage and the date are required', () => {
    const e = validateForm({ ...blankForm('2027-10-20'), observed_date: '', plant_height_cm: '5' }, '2027-10-20')
    expect(Object.keys(e).sort()).toEqual(['growth_stage_detail_id', 'observed_date'])
  })
  it('the observation date cannot be in the future and must be a real date', () => {
    expect(validateForm(ok({ observed_date: '2027-10-21' }), '2027-10-20').observed_date).toBeTruthy()
    expect(validateForm(ok({ observed_date: '2027-02-30' }), '2027-10-20').observed_date).toBeTruthy()
    expect(validateForm(ok({ observed_date: '2027-10-20' }), '2027-10-20').observed_date).toBeUndefined()
  })
  it('at least one of the seven measured values is needed; zero and false count', () => {
    expect(hasMeasurement(blankForm('2027-10-20'))).toBe(false)
    for (const f of MEASURE_FIELDS) expect(f).toBeTruthy()
    expect(hasMeasurement({ ...blankForm('2027-10-20'), plant_height_cm: '0' })).toBe(true)
    expect(hasMeasurement({ ...blankForm('2027-10-20'), lodging_yn: 'N' })).toBe(true)
    expect(hasMeasurement({ ...blankForm('2027-10-20'), leaf_color: '   ' })).toBe(false)
    expect(hasMeasurement({ ...blankForm('2027-10-20'), measure_method: '육안' })).toBe(false) // the measuring method is no measurement
    expect(MEASUREMENT_NEEDED_TEXT).toBe('측정값을 1개 이상 입력하세요')
  })
  it('numbers: height and heading rate are numbers >= 0, the tiller count is a whole number', () => {
    expect(validateForm(ok({ plant_height_cm: '-1' }), '2027-10-20').plant_height_cm).toBeTruthy()
    expect(validateForm(ok({ plant_height_cm: 'abc' }), '2027-10-20').plant_height_cm).toBeTruthy()
    expect(validateForm(ok({ tiller_count: '12.5' }), '2027-10-20').tiller_count).toBeTruthy()
    expect(validateForm(ok({ tiller_count: '12' }), '2027-10-20').tiller_count).toBeUndefined()
    expect(validateForm(ok({ heading_rate_pct: 'x' }), '2027-10-20').heading_rate_pct).toBeTruthy()
  })
  it('the 0~100 heading-rate range and the stage table are the server rules: a value of 120 passes the client check (the 422 is shown beside the field)', () => {
    expect(validateForm(ok({ heading_rate_pct: '120' }), '2027-10-20').heading_rate_pct).toBeUndefined()
  })
  it('the heading date is a real date not after the observation date', () => {
    expect(validateForm(ok({ heading_date: '2027-10-21' }), '2027-10-20').heading_date).toBeTruthy()
    expect(validateForm(ok({ heading_date: 'x' }), '2027-10-20').heading_date).toBeTruthy()
    expect(validateForm(ok({ heading_date: '2027-10-20' }), '2027-10-20').heading_date).toBeUndefined()
  })
  it('parseNumber: blank is null, junk is NaN, thousands commas are ignored', () => {
    expect(parseNumber('')).toBeNull()
    expect(parseNumber(' 1,200.5 ')).toBe(1200.5)
    expect(Number.isNaN(parseNumber('1e'))).toBe(true)
  })
})

describe('required items of the stage come from the server list', () => {
  const stages = parseStages({
    items: [
      { growth_stage_detail_id: STAGE, code: 'RICE-STAGE-HEADING', name: '출수기', review_status: 'APPROVED', required_fields: ['heading_date', 'heading_rate_pct'] },
      { growth_stage_detail_id: 's2', code: 'RICE-STAGE-ROOTING', name: '활착기', review_status: 'APPROVED', required_fields: [] },
    ],
    is_provisional: true,
    note: '잠정',
  })
  it('lists the required fields of the chosen stage, none for a free stage or for no stage', () => {
    expect(requiredFieldsOf(stages.items, STAGE)).toEqual(['heading_date', 'heading_rate_pct'])
    expect(requiredFieldsOf(stages.items, 's2')).toEqual([])
    expect(requiredFieldsOf(stages.items, '')).toEqual([])
  })
  it('keeps the provisional flag the server sends', () => {
    expect(stages.is_provisional).toBe(true)
    expect(parseStages({ items: [] }).is_provisional).toBe(true) // anything unmarked is shown as provisional (ADR-0078 section 4)
  })
  it('refuses a stage list without items', () => expect(() => parseStages({})).toThrow())
})

describe('request bodies', () => {
  it('create: only what was typed, numbers as numbers, text trimmed, the method under extra_data', () => {
    const f = ok({ plant_height_cm: '88.5', leaf_color: '  연녹색 ', heading_date: '2027-10-10', heading_rate_pct: '55.5', lodging_yn: 'Y', measure_method: ' 육안 ' })
    expect(toCreateBody('C1', f)).toEqual({
      crop_cycle_id: 'C1',
      growth_stage_detail_id: STAGE,
      observed_date: '2027-10-20',
      plant_height_cm: 88.5,
      leaf_color: '연녹색',
      heading_date: '2027-10-10',
      heading_rate_pct: 55.5,
      lodging_yn: true,
      extra_data: { measure_method: '육안' },
    })
  })
  it('create: blank fields are left out (no null, no empty string)', () => {
    const b = toCreateBody('C1', ok())
    expect(Object.keys(b).sort()).toEqual(['crop_cycle_id', 'growth_stage_detail_id', 'observed_date', 'plant_height_cm'])
  })
  const rec = parseObservation({
    observation_id: 'o1',
    crop_cycle_id: 'C1',
    growth_stage_detail_id: STAGE,
    growth_stage_code: 'RICE-STAGE-HEADING',
    growth_stage_name: '출수기',
    observed_date: '2027-09-02',
    plant_height_cm: 70,
    tiller_count: null,
    leaf_color: null,
    heading_date: '2027-08-30',
    heading_rate_pct: 60,
    ripening_status: null,
    lodging_yn: false,
    extra_data: { measure_method: '10포기', other: 1 },
    photos: [],
    photo_count: 0,
    created_by: 'u1',
    updated_at: '2027-09-02T01:00:00+00:00',
    cancelled_at: null,
  })
  it('correction: the changed fields + reason + the version read; null when nothing changed', () => {
    const f = formFromRecord(rec)
    expect(toPatchBody(rec, f, '사유')).toBeNull()
    expect(toPatchBody(rec, { ...f, heading_rate_pct: '65' }, ' 재측정 ')).toEqual({ heading_rate_pct: 65, reason: '재측정', expected_updated_at: '2027-09-02T01:00:00+00:00' })
  })
  it('correction: a cleared measured value is sent as null; the method keeps the other extra_data keys', () => {
    const f = formFromRecord(rec)
    expect(toPatchBody(rec, { ...f, plant_height_cm: '' }, 'x')).toMatchObject({ plant_height_cm: null })
    expect(toPatchBody(rec, { ...f, measure_method: '20포기' }, 'x')).toMatchObject({ extra_data: { measure_method: '20포기', other: 1 } })
    expect(toPatchBody(rec, { ...f, measure_method: '' }, 'x')).toMatchObject({ extra_data: { other: 1 } })
  })
  it('correction: the form of a record reads back to its own values (no false change)', () => {
    const f = formFromRecord(rec)
    expect(f).toMatchObject({ growth_stage_detail_id: STAGE, plant_height_cm: '70', heading_rate_pct: '60', lodging_yn: 'N', tiller_count: '', measure_method: '10포기' })
  })
})

describe('photos (ADR-0150: 5 in all, 3 from the PC)', () => {
  const p = (c: 'PC' | 'MOBILE') => ({ upload_channel: c })
  it('limits', () => {
    expect([MAX_PHOTOS, MAX_PC_PHOTOS]).toEqual([5, 3])
    expect(photoLimits([], 'PC').canAdd).toBe(true)
    expect(photoLimits([p('PC'), p('PC'), p('PC')], 'PC')).toMatchObject({ canAdd: false, pc: 3 })
    expect(photoLimits([p('PC'), p('PC'), p('PC')], 'MOBILE').canAdd).toBe(true)
    expect(photoLimits([p('MOBILE'), p('MOBILE'), p('MOBILE'), p('MOBILE'), p('PC')], 'MOBILE').canAdd).toBe(false)
  })
  it('file check and the default description (the server requires one)', () => {
    expect(validatePhotoFile({ name: 'a.png', size: 10, type: 'image/png' })).toBe('')
    expect(validatePhotoFile({ name: 'a.gif', size: 10, type: 'image/gif' })).toBeTruthy()
    expect(validatePhotoFile({ name: 'a.png', size: 0, type: 'image/png' })).toBeTruthy()
    expect(validatePhotoFile({ name: 'a.png', size: 11 * 1024 * 1024, type: 'image/png' })).toBeTruthy()
    expect(DEFAULT_PHOTO_DESCRIPTION).toBe('생육조사 현장 사진')
  })
})

describe('unsent-input draft (mobile)', () => {
  const mem = () => {
    const m = new Map<string, string>()
    return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) }
  }
  it('round-trips and is cleared after the save', () => {
    const s = mem()
    saveDraft(s, 'u:f', { crop_cycle_id: 'C1', form: ok({ tiller_count: '9' }) })
    expect(loadDraft(s, 'u:f')).toEqual({ crop_cycle_id: 'C1', form: ok({ tiller_count: '9' }) })
    clearDraft(s, 'u:f')
    expect(loadDraft(s, 'u:f')).toBeNull()
  })
  it('ignores a broken or foreign draft', () => {
    const s = mem()
    s.setItem('growth-draft:k', '{not json')
    expect(loadDraft(s, 'k')).toBeNull()
    s.setItem('growth-draft:k', JSON.stringify({ crop_cycle_id: 1, form: {} }))
    expect(loadDraft(s, 'k')).toBeNull()
    expect(loadDraft(null, 'k')).toBeNull()
  })
})

describe('who may correct (spec: FIELD_WORKER only own records; closed or cancelled = disabled with the reason)', () => {
  const base = { canCreate: true, roles: ['FARM_MANAGER'], createdBy: 'a', meId: 'b', cancelled: false, closed: false }
  it('visible only with GROWTH_CREATE', () => expect(correctionAccess({ ...base, canCreate: false })).toEqual({ visible: false, enabled: false, reason: '' }))
  it('enabled for a manager on another one\'s record', () => expect(correctionAccess(base)).toEqual({ visible: true, enabled: true, reason: '' }))
  it('disabled with a reason for a cancelled or closed record', () => {
    expect(correctionAccess({ ...base, cancelled: true })).toMatchObject({ visible: true, enabled: false, reason: expect.stringContaining('취소') })
    expect(correctionAccess({ ...base, closed: true })).toMatchObject({ visible: true, enabled: false, reason: expect.stringContaining('마감') })
  })
  it('a field worker without a manager role: own records only', () => {
    expect(correctionAccess({ ...base, roles: ['FIELD_WORKER'] })).toMatchObject({ visible: true, enabled: false, reason: expect.stringContaining('본인') })
    expect(correctionAccess({ ...base, roles: ['FIELD_WORKER'], createdBy: 'b' })).toMatchObject({ enabled: true })
    expect(correctionAccess({ ...base, roles: ['FIELD_WORKER', 'FARM_OWNER'] })).toMatchObject({ enabled: true })
  })
})

describe('response parsers are strict at the boundary and carry no money key', () => {
  const row = { observation_id: 'o1', crop_cycle_id: 'C1', growth_stage_detail_id: STAGE, growth_stage_code: 'RICE-STAGE-HEADING', growth_stage_name: '출수기', observed_date: '2027-09-02', created_by: 'u1', updated_at: 'x', cancelled_at: null }
  it('a list keeps the order and the paging', () => {
    const l = parseObservationList({ items: [row, { ...row, observation_id: 'o2' }], total: 5, limit: 2, offset: 0 })
    expect(l.items.map((i) => i.observation_id)).toEqual(['o1', 'o2'])
    expect([l.total, l.limit, l.offset]).toEqual([5, 2, 0])
  })
  it('refuses a body without items or a record without its key fields', () => {
    expect(() => parseObservationList({})).toThrow()
    expect(() => parseObservation({ ...row, observed_date: undefined })).toThrow()
    expect(() => parseObservation({ ...row, observation_id: '' })).toThrow()
  })
  it('a cancelled record is marked, a bad ripening status is dropped to none', () => {
    expect(parseObservation({ ...row, cancelled_at: '2027-10-01T00:00:00Z' }).cancelled).toBe(true)
    expect(parseObservation({ ...row, ripening_status: 'WEIRD' }).ripening_status).toBeNull()
    expect(parseObservation({ ...row, ripening_status: 'RIPE' }).ripening_status).toBe('RIPE')
  })
  it('the summary is NULL-safe: harvest and quality may be null, quality fields may be null', () => {
    const s = parseSummary({ crop_cycle_id: 'C1', observation_count: 0, observations: [], latest_by_stage: [], harvest: null, quality: null, note: '참고', is_reference_only: true })
    expect(s.harvest).toBeNull()
    expect(s.quality).toBeNull()
    const q = parseSummary({ crop_cycle_id: 'C1', observations: [], latest_by_stage: [], harvest: null, quality: { test_count: 1, latest: { test_date: '2027-10-19', moisture_percent: 15.2, defect_rate: null, official_grade: null } } })
    expect(q.quality?.latest).toMatchObject({ test_date: '2027-10-19', moisture_percent: 15.2, defect_rate: null, official_grade: null, buyer_grade: null })
    expect(JSON.stringify(s)).not.toMatch(/price|cost|amount|profit|revenue/i)
  })
  it('chart points: only dated, non-null numbers, oldest first, nothing computed', () => {
    const obs = [
      { ...row, observed_date: '2027-08-05', plant_height_cm: 78, tiller_count: null },
      { ...row, observed_date: '2027-07-10', plant_height_cm: 45, tiller_count: 18 },
    ].map(parseObservation)
    expect(chartPoints(obs, 'plant_height_cm')).toEqual([
      { date: '2027-07-10', value: 45 },
      { date: '2027-08-05', value: 78 },
    ])
    expect(chartPoints(obs, 'tiller_count')).toEqual([{ date: '2027-07-10', value: 18 }])
  })
})
