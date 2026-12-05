<script setup lang="ts">
// @trace FR-PEST-02 FR-PEST-03
// The ONE component of every AI surface (mobile result, PC detail summary, SCR-PEST-02): NFR-PEST-01. It always shows, in this order and before the advice text,
// the fixed '참고용 — 확정 진단·처방이 아닙니다' banner, the confidence badge (A/B/C), the review-status badge (icon + text) and the disclaimer; nothing is folded
// away or placed below the text. Agrochemical values that are not REVIEWED are marked '미검토' inside the text and called not confirmed; only a REVIEWED advice
// shows '검토 완료(출처: …)'. A missing disclaimer or confidence is replaced by the fixed text, never left out.
import { computed } from 'vue'
import { DISCLAIMER_FALLBACK, REFERENCE_ONLY_BANNER, reviewBadge, segmentAdvice } from '../rules'
import type { AiView } from '../types'

const props = defineProps<{ advice: AiView }>()

const badge = computed(() => reviewBadge(props.advice.review_status))
const confidence = computed(() => (props.advice.confidence_level ? `신뢰도 ${props.advice.confidence_level}` : '신뢰도 확인 불가'))
const disclaimer = computed(() => (props.advice.disclaimer.trim() !== '' ? props.advice.disclaimer : DISCLAIMER_FALLBACK))
const openTags = computed(() => props.advice.tags.filter((t) => !t.is_confirmed_value && props.advice.review_status !== 'REVIEWED'))
const seg = (text: string) => segmentAdvice(text, openTags.value)
const showUnreviewed = computed(() => props.advice.review_status !== 'REVIEWED' && (openTags.value.length > 0 || props.advice.has_unreviewed_values))
const source = computed(() => {
  const s = props.advice.review_source
  return props.advice.review_status === 'REVIEWED' && s ? `검토 완료(출처: ${s.institution} · ${s.document_name} · ${s.confirmed_date})` : ''
})
</script>

<template>
  <section class="ai-card" aria-label="AI 조언(참고용)">
    <p class="ai-banner" role="note"><span aria-hidden="true">ⓘ</span> <strong>{{ REFERENCE_ONLY_BANNER }}</strong></p>
    <p class="ai-badges">
      <span class="ai-badge ai-badge--conf">{{ confidence }}</span>
      <span class="ai-badge" :class="badge.confirmed ? 'ai-badge--ok' : 'ai-badge--open'"><span aria-hidden="true">{{ badge.icon }}</span> <span>{{ badge.label }}</span></span>
    </p>
    <p class="ai-disclaimer">{{ disclaimer }}</p>
    <div class="ai-advice-text">
      <p v-if="advice.summary" class="ai-summary">
        <template v-for="(s, i) in seg(advice.summary)" :key="i"><mark v-if="s.flagged" class="ai-mark">{{ s.text }}<small>(미검토)</small></mark><template v-else>{{ s.text }}</template></template>
      </p>
      <template v-if="advice.causes.length > 0">
        <h4>가능한 원인</h4>
        <ul>
          <li v-for="(c, i) in advice.causes" :key="i">
            <template v-for="(s, j) in seg(c)" :key="j"><mark v-if="s.flagged" class="ai-mark">{{ s.text }}<small>(미검토)</small></mark><template v-else>{{ s.text }}</template></template>
          </li>
        </ul>
      </template>
      <template v-if="advice.checks.length > 0">
        <h4>확인할 사항</h4>
        <ul>
          <li v-for="(c, i) in advice.checks" :key="i">
            <template v-for="(s, j) in seg(c)" :key="j"><mark v-if="s.flagged" class="ai-mark">{{ s.text }}<small>(미검토)</small></mark><template v-else>{{ s.text }}</template></template>
          </li>
        </ul>
      </template>
    </div>
    <div v-if="showUnreviewed" class="ai-unreviewed" role="note">
      <p><strong>미검토</strong> 농약·비료 수치가 들어 있을 수 있습니다. 확정값 아님 — 공식 자료나 농업기술센터 확인 후에 사용하세요.</p>
      <ul v-if="openTags.length > 0">
        <li v-for="(t, i) in openTags" :key="i"><code>{{ t.text }}</code> {{ t.label }}</li>
      </ul>
    </div>
    <p v-if="source" class="ai-source">{{ source }}</p>
    <slot />
  </section>
</template>
