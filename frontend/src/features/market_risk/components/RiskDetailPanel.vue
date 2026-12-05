<script setup lang="ts">
// @trace FR-RISK-01 FR-RISK-02 FR-DATASRC-02
// SCR-RISK-01 right-hand detail panel (ADR-0115): the record, the reference gap AS THE SERVER computed it (시장가 대비 원가·목표가 차이율), the source badge (always shown) and the buttons:
// 판매 결정 남기기 (Primary, records only), 정정 and 기록 취소 (Secondary, reason mandatory). Roles without MARKET_RISK_CREATE do not get the buttons at all (hidden, not greyed: ADR-0057/0061).
import { computed } from 'vue'
import BaseButton from '@/components/BaseButton.vue'
import { DECISION_LABEL, RISK_LEVEL_LABEL, RISK_TYPE_LABEL, fmtPct, fmtWon } from '../rules'
import type { MarketRisk } from '../types'
import SourceBadge from './SourceBadge.vue'

const props = defineProps<{ risk: MarketRisk; cropName: string; canCreate: boolean }>()
const emit = defineEmits<{ decide: []; fix: []; cancel: [] }>()
const gap = computed(() => props.risk.reference_gap)
</script>

<template>
  <section class="rk-detail" aria-label="시장위험 기록 상세" tabindex="0">
    <h2>{{ risk.observed_date }} · {{ cropName }}</h2>
    <dl class="rk-dl">
      <dt>작형</dt>
      <dd>{{ risk.crop_cycle_id ?? '작물 단위(작형 없음)' }}</dd>
      <dt>시장가격</dt>
      <dd>{{ fmtWon(risk.market_price) }}</dd>
      <dt>내부원가(kg당)</dt>
      <dd>{{ fmtWon(risk.internal_cost_per_kg) }}</dd>
      <dt>목표가</dt>
      <dd>{{ fmtWon(risk.target_price) }}</dd>
      <dt>위험유형</dt>
      <dd>{{ risk.risk_type ? RISK_TYPE_LABEL[risk.risk_type] : '-' }}</dd>
      <dt>위험등급</dt>
      <dd>
        <span v-if="risk.risk_level" class="rk-level" :class="`rk-level--${risk.risk_level.toLowerCase()}`">{{ RISK_LEVEL_LABEL[risk.risk_level] }}</span>
        <template v-else>-</template>
      </dd>
      <dt>판매 결정</dt>
      <dd>{{ risk.decision_action ? DECISION_LABEL[risk.decision_action] : '아직 기록한 판매 결정이 없습니다.' }}</dd>
      <dt>가격 출처</dt>
      <dd><SourceBadge :source="risk.source" /></dd>
      <dt>가격 출처 메모</dt>
      <dd>{{ risk.price_source ?? '-' }}</dd>
      <dt>메모</dt>
      <dd>{{ risk.note ?? '-' }}</dd>
    </dl>
    <div v-if="gap" class="rk-section">
      <h3>참고 차이율</h3>
      <p v-if="gap.cost_gap_pct !== null" class="rk-gap">시장가 대비 원가 {{ fmtPct(gap.cost_gap_pct) }}</p>
      <p v-else class="rk-hint">내부원가가 없어 원가 차이율을 계산하지 못했습니다.</p>
      <p v-if="gap.target_gap_pct !== null" class="rk-gap">시장가 대비 목표가 {{ fmtPct(gap.target_gap_pct) }}</p>
      <p v-else class="rk-hint">목표가를 입력하지 않아 목표가 차이율은 없습니다.</p>
      <p v-if="gap.market_below_cost" class="rk-warn">시장가가 내부원가보다 낮습니다.</p>
      <p v-if="gap.market_below_target" class="rk-warn">시장가가 목표가에 못 미칩니다.</p>
      <p class="rk-hint">차이율은 참고용입니다. 위험등급과 판매 결정은 직접 정합니다.</p>
    </div>
    <div v-if="canCreate" class="rk-actions">
      <BaseButton @click="emit('decide')">판매 결정 남기기</BaseButton>
      <BaseButton weight="outline" @click="emit('fix')">정정</BaseButton>
      <BaseButton weight="outline" intent="danger" @click="emit('cancel')">기록 취소</BaseButton>
    </div>
  </section>
</template>
