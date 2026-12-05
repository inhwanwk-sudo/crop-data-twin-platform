// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-03
import { asCategory, asCrop, asDetail, asSource, asVariety, asWorkCode } from '@/features/master/api'
import routes from '@/features/master/routes'

describe('row parsers (API boundary)', () => {
  it('map API rows and default missing optionals', () => {
    expect(asDetail({ category_id: 'c', detail_id: 'd', detail_code: 'A', detail_name: 'n', review_status: 'DRAFT', confidence_level: 'Z' })).toMatchObject({ parent_detail_id: null, confidence_level: null, is_active: true })
    expect(asCategory({ category_id: 'c', category_group: 'G', category_code: 'G', category_name: 'n', is_active: false }).is_active).toBe(false)
    expect(asCrop({ crop_id: 'k', crop_code: 'RICE', name: '벼', cancelled_at: '2026-11-19' }).cancelled_at).toBe('2026-11-19')
    expect(asVariety({ variety_id: 'v', crop_id: 'k', variety_code: 'V', variety_name: 'n', review_status: 'REVIEWED', confidence_level: 'B' }).confidence_level).toBe('B')
    expect(asWorkCode({ work_code_id: 'w', work_code: 'W', work_name: 'n' }).growth_stage_detail_id).toBeNull()
    expect(asSource({ source_id: 's', source_org: 'o', source_name: 'n', review_status: 'PROHIBITED' }).source_url).toBeNull()
  })
  it('throw on an unexpected shape instead of rendering half-filled rows', () => {
    expect(() => asDetail({ detail_id: 'd' })).toThrow()
    expect(() => asDetail({ category_id: 'c', detail_id: 'd', detail_code: 'A', detail_name: 'n', review_status: 'WEIRD' })).toThrow()
    expect(() => asSource({ source_id: 's', source_org: 'o', source_name: 'n', review_status: 'X' })).toThrow()
  })
})

describe('routes (permission-driven, inside the shell)', () => {
  const children = routes.flatMap((r) => r.children ?? [])
  it('four screens, each with a screen prefix and a view permission; data sources use DATA_SOURCE_VIEW', () => {
    const by = Object.fromEntries(children.map((c) => [c.path, c.meta]))
    expect(by['/master/codes']).toEqual({ screenPrefix: 'SCR-MASTER', permission: 'CODE_MASTER_VIEW' })
    expect(by['/master/crops']).toEqual({ screenPrefix: 'SCR-MASTER-02', permission: 'CODE_MASTER_VIEW' })
    expect(by['/master/work-codes']).toEqual({ screenPrefix: 'SCR-MASTER-03', permission: 'CODE_MASTER_VIEW' })
    expect(by['/master/data-sources']).toEqual({ screenPrefix: 'SCR-MASTER-04', permission: 'DATA_SOURCE_VIEW' })
    for (const c of children) expect(c.beforeEnter).toBeTruthy()
  })
})
