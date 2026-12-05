// @trace FR-MASTER-10 FR-MASTER-02 (PD-15: provisional values always carry the 잠정 badge, never look confirmed)
import { createSSRApp, h } from 'vue'
import { renderToString } from '@vue/server-renderer'
import ReviewBadge from '@/features/master/components/ReviewBadge.vue'

const render = (props: Record<string, unknown>) => renderToString(createSSRApp({ render: () => h(ReviewBadge, props) }))

describe('ReviewBadge', () => {
  it('DRAFT renders the 잠정 badge with an explanation, not a confirmed look', async () => {
    const html = await render({ status: 'DRAFT' })
    expect(html).toContain('잠정')
    expect(html).toContain('badge--provisional')
    expect(html).not.toContain('badge--confirmed')
    expect(html).toContain('현장 검증 전')
  })
  it('APPROVED / REVIEWED / DEPRECATED show their own label and no provisional marker', async () => {
    expect(await render({ status: 'APPROVED' })).toContain('승인')
    expect(await render({ status: 'REVIEWED' })).toContain('검토됨')
    const dep = await render({ status: 'DEPRECATED' })
    expect(dep).toContain('사용 종료')
    for (const s of ['APPROVED', 'REVIEWED', 'DEPRECATED']) expect(await render({ status: s })).not.toContain('badge--provisional')
  })
})
