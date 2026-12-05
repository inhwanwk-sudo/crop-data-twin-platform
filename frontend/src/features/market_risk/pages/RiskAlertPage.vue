<script setup lang="ts">
// @trace FR-RISK-04 FR-DATASRC-02 FR-AUTH-04
// SCR-RISK-M-01 시장위험 알림 상세 (mobile, /m/market-risks/:riskId[?notification_id=]). Spec: screen design Extended v1.15 + API Extended v1.10 section 8 (GET /market-risks/{id}).
// Read only: the push notification (ADR-0052) opens this screen; one column of cards - risk summary (type, level, date), price (market, internal cost, target, reference gap), the SOURCE BADGE
// (always shown), the recorded sales decision - and the standing note "PC에서 의사결정을 기록하세요". There is NO input here. Roles: MARKET_RISK_VIEW (FARM_OWNER, FARM_MANAGER, SALES_MANAGER);
// a FIELD_WORKER never gets here (route guard: nothing is requested, no price is fetched). Online only: a failed load says so and offers a retry. After the record is shown, the alert of this
// record is marked read (PATCH /me/notifications/{id}/read, W2 client): the one named by the push, or the user's unread alerts of this record.
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { listNotifications, markRead } from '@/features/notification/api'
import { TYPE_MARKET_RISK } from '@/features/notification/rules'
import { useAccessStore } from '@/shell/access'
import { getRisk, loadCrops } from '../api'
import SourceBadge from '../components/SourceBadge.vue'
import { DECISION_LABEL, RISK_LEVEL_LABEL, RISK_TYPE_LABEL, fmtPct, fmtWon } from '../rules'
import { useOnline } from '../online'
import type { MarketRisk } from '../types'
import '../market_risk.css'

const access = useAccessStore()
const route = useRoute()
const online = useOnline()
const riskId = computed(() => String(route.params.riskId ?? ''))
const risk = ref<MarketRisk | null>(null)
const cropName = ref('')
const loading = ref(true)
const error = ref('')
const showMoney = computed(() => access.activeRoles.some((r) => r !== 'FIELD_WORKER') || access.hasGlobalAccess)
const gap = computed(() => risk.value?.reference_gap ?? null)

/** Best effort: the alert of this record is read now. A failure never hides the record. */
async function markAlertsRead(id: string) {
  try {
    const named = typeof route.query.notification_id === 'string' ? route.query.notification_id : ''
    const ids = named
      ? [named]
      : (await listNotifications()).filter((n) => n.notification_type === TYPE_MARKET_RISK && n.related_entity_id === id && !n.is_read).map((n) => n.notification_id)
    for (const nid of ids) await markRead(nid)
  } catch {
    /* the alert stays unread; the next visit tries again */
  }
}
async function load() {
  loading.value = true
  error.value = ''
  try {
    risk.value = await getRisk(riskId.value, access.activeFarmId, showMoney.value)
  } catch {
    risk.value = null
    error.value = '시장위험 기록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
  if (!risk.value) return
  void markAlertsRead(risk.value.risk_id)
  try {
    cropName.value = (await loadCrops()).find((c) => c.crop_id === risk.value?.crop_id)?.name ?? ''
  } catch {
    cropName.value = ''
  }
}
onMounted(load)
</script>

<template>
  <div class="rk-mobile">
    <h1>시장위험 알림</h1>
    <p v-if="loading" class="rk-empty" aria-busy="true">불러오는 중입니다.</p>
    <template v-else-if="error">
      <BaseBanner tone="danger">{{ error }}</BaseBanner>
      <p class="rk-hint">{{ online ? '온라인에서만 확인할 수 있습니다.' : '지금은 연결이 없습니다. 온라인에서만 확인할 수 있습니다.' }}</p>
      <BaseButton size="lg" @click="load">다시 시도</BaseButton>
    </template>
    <template v-else-if="risk">
      <BaseBanner v-if="risk.cancelled_at" tone="warning">
        취소된 기록입니다.
        <span v-if="risk.cancel_reason">취소 사유: {{ risk.cancel_reason }}</span>
      </BaseBanner>
      <section class="rk-card" aria-label="위험 요약">
        <h2>위험 요약</h2>
        <dl class="rk-dl">
          <dt v-if="cropName">작물</dt>
          <dd v-if="cropName">{{ cropName }}</dd>
          <dt>위험유형</dt>
          <dd>{{ risk.risk_type ? RISK_TYPE_LABEL[risk.risk_type] : '-' }}</dd>
          <dt>위험등급</dt>
          <dd>
            <span v-if="risk.risk_level" class="rk-level" :class="`rk-level--${risk.risk_level.toLowerCase()}`">{{ RISK_LEVEL_LABEL[risk.risk_level] }}</span>
            <template v-else>-</template>
          </dd>
          <dt>관찰일</dt>
          <dd>{{ risk.observed_date }}</dd>
        </dl>
      </section>
      <section v-if="showMoney" class="rk-card" aria-label="가격">
        <h2>가격</h2>
        <dl class="rk-dl">
          <dt>시장가격</dt>
          <dd>{{ fmtWon(risk.market_price) }}</dd>
          <dt>내부원가(kg당)</dt>
          <dd>{{ fmtWon(risk.internal_cost_per_kg) }}</dd>
          <dt>목표가</dt>
          <dd>{{ fmtWon(risk.target_price) }}</dd>
          <dt>시장가 대비 원가 차이</dt>
          <dd>{{ gap ? fmtPct(gap.cost_gap_pct) : '-' }}</dd>
          <dt>시장가 대비 목표가 차이</dt>
          <dd>{{ gap ? fmtPct(gap.target_gap_pct) : '-' }}</dd>
        </dl>
      </section>
      <section class="rk-card" aria-label="가격 출처">
        <h2>가격 출처</h2>
        <SourceBadge :source="risk.source" />
        <p v-if="risk.price_source" class="rk-hint">{{ risk.price_source }}</p>
      </section>
      <section class="rk-card" aria-label="기록된 의사결정">
        <h2>기록된 의사결정</h2>
        <p>{{ risk.decision_action ? DECISION_LABEL[risk.decision_action] : '아직 기록한 판매 결정이 없습니다.' }}</p>
        <p v-if="risk.note" class="rk-hint">{{ risk.note }}</p>
      </section>
      <p class="rk-m-notice">PC에서 의사결정을 기록하세요.</p>
    </template>
  </div>
</template>
