// @trace FR-PEST-02 FR-PEST-03
// NFR-PEST-01 at component level: every AI surface renders the fixed '참고용' banner, the confidence badge, the disclaimer and the review-status badge, in
// that order and before the advice text, whatever the state of the advice. Unreviewed agrochemical values are marked '미검토' inside the text; only a REVIEWED
// advice shows '검토 완료(출처: …)'. Checked by server-side rendering (no DOM library is approved).
import { renderToString } from '@vue/server-renderer'
import { createSSRApp } from 'vue'
import AiAdviceCard from '@/features/pest/components/AiAdviceCard.vue'
import type { AiView } from '@/features/pest/types'

const base: AiView = {
  response_id: 'r1',
  summary: '수화제를 1000배로 희석하세요. 도열병이 의심됩니다.',
  causes: ['이슬이 오래 마르지 않음'],
  checks: ['잎집 병반 확인'],
  confidence_level: 'B',
  review_status: 'OFFICIAL_SOURCE_REQUIRED',
  tags: [
    { code: 'UNREVIEWED_AGROCHEMICAL_VALUE', path: 'summary', kind: 'FORMULATION', text: '수화제', is_confirmed_value: false, label: '미검토' },
    { code: 'UNREVIEWED_AGROCHEMICAL_VALUE', path: 'summary', kind: 'DOSE', text: '1000배', is_confirmed_value: false, label: '미검토' },
  ],
  review_source: null,
  disclaimer: '이 내용은 AI가 만든 참고용 조언이며 확정 진단이나 방제 지시가 아닙니다.',
  is_reference_only: true,
  has_unreviewed_values: true,
  requested_by: 'u',
  created_at: '2027-10-10T00:00:00+00:00',
  updated_at: '2027-10-10T00:00:00+00:00',
  reused: false,
}
const render = (advice: AiView) => renderToString(createSSRApp(AiAdviceCard, { advice }))

describe('AiAdviceCard always carries the NFR-PEST-01 marks', () => {
  for (const status of ['DRAFT', 'OFFICIAL_SOURCE_REQUIRED', 'LOCAL_CENTER_REVIEW_REQUIRED', 'REVIEWED'] as const) {
    for (const conf of ['A', 'B', 'C'] as const) {
      it(`${status} / confidence ${conf}`, async () => {
        const html = await render({ ...base, review_status: status, confidence_level: conf, review_source: status === 'REVIEWED' ? { institution: '무안 농업기술센터', document_name: '방제 지침', confirmed_date: '2027-10-01' } : null })
        expect(html).toContain('참고용 — 확정 진단·처방이 아닙니다')
        expect(html).toContain(`신뢰도 ${conf}`)
        expect(html).toContain(base.disclaimer)
        expect(html).toMatch(/초안|공식 근거 필요|농업기술센터 검토 필요|검토 완료/)
        // the marks come before the advice text: nothing hidden below or folded away
        const textAt = html.indexOf('이슬이 오래')
        for (const mark of ['참고용 — 확정 진단·처방이 아닙니다', `신뢰도 ${conf}`, base.disclaimer]) expect(html.indexOf(mark)).toBeLessThan(textAt)
        expect(html).not.toContain('<details')
        expect(html).not.toMatch(/display:\s*none|\shidden(\s|>|=)/)
      })
    }
  }
  it('a missing server disclaimer falls back to the fixed text instead of showing none', async () => {
    const html = await render({ ...base, disclaimer: '' })
    expect(html).toContain('확정 진단이나 방제 지시가 아닙니다')
  })
  it('a missing confidence is said so, never left out', async () => expect(await render({ ...base, confidence_level: null })).toContain('신뢰도 확인 불가'))
})

describe('unreviewed values', () => {
  it('are marked 미검토 and called not confirmed while the review is open', async () => {
    const html = await render(base)
    expect(html).toContain('<mark')
    expect(html).toContain('미검토')
    expect(html).toContain('확정값 아님')
    expect(html).not.toContain('검토 완료(출처')
  })
  it('show 검토 완료(출처: …) only after REVIEWED', async () => {
    const html = await render({
      ...base,
      review_status: 'REVIEWED',
      tags: base.tags.map((t) => ({ ...t, is_confirmed_value: true, label: '검토 완료' })),
      review_source: { institution: '무안 농업기술센터', document_name: '병해충 방제 지침', confirmed_date: '2027-10-01' },
    })
    expect(html).toContain('검토 완료(출처: 무안 농업기술센터 · 병해충 방제 지침 · 2027-10-01)')
    expect(html).not.toContain('확정값 아님')
  })
  it('a summary-only view (pest-log detail) with unreviewed values still says so', async () => {
    const html = await render({ ...base, causes: [], checks: [], tags: [], has_unreviewed_values: true })
    expect(html).toContain('미검토')
    expect(html).toContain('확정값 아님')
  })
})
