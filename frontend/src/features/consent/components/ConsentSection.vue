<script setup lang="ts">
// @trace FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// One consent type of the consent tab (anonymous statistics OR AI training: two separate items, FR-CONSENT-04). Shows the current state
// and, for CONSENT_MANAGE only, 동의 부여 / 동의 철회. Both need a reason; the action then adds a NEW history row (ADR-0074).
// Unavailable in the current state = visible, disabled, with the reason (ADR-0057/0061); no permission = no buttons at all.
import { computed } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import ReasonBox from '@/features/farm_business/components/ReasonBox.vue'
import { grantState, revokeState, statusLabel } from '../rules'
import type { ConsentAction, ConsentStatus } from '../types'

const props = defineProps<{
  id: string
  title: string
  description: string
  status: ConsentStatus
  canManage: boolean
  busy: boolean
  pending: ConsentAction | null
  error: string
  reasonError: string
}>()
const emit = defineEmits<{ 'update:pending': [value: ConsentAction | null]; submit: [action: ConsentAction, reason: string] }>()

const grant = computed(() => grantState(props.status, props.canManage))
const revoke = computed(() => revokeState(props.status, props.canManage))
/** The reason box shows the error itself; without an open box (e.g. after a 409 reload) the section shows it. */
const boxOpen = computed(() => (props.pending === 'GRANT' && grant.value.enabled) || (props.pending === 'REVOKE' && revoke.value.enabled))
</script>

<template>
  <section class="fb-section" :aria-labelledby="`${id}-h`">
    <h3 :id="`${id}-h`">{{ title }}</h3>
    <p class="fb-hint">{{ description }}</p>
    <p>
      현재 상태: <strong>{{ statusLabel(status) }}</strong>
    </p>
    <div v-if="grant.visible || revoke.visible" class="fb-actions">
      <BaseButton
        :id="`${id}-grant`"
        :disabled="!grant.enabled || busy"
        :aria-describedby="grant.enabled ? undefined : `${id}-grant-why`"
        @click="emit('update:pending', 'GRANT')"
      >
        동의 부여
      </BaseButton>
      <BaseButton
        :id="`${id}-revoke`"
        weight="outline"
        intent="danger"
        :disabled="!revoke.enabled || busy"
        :aria-describedby="revoke.enabled ? undefined : `${id}-revoke-why`"
        @click="emit('update:pending', 'REVOKE')"
      >
        동의 철회
      </BaseButton>
    </div>
    <p v-if="grant.visible && !grant.enabled" :id="`${id}-grant-why`" class="fb-hint">{{ grant.reason }}</p>
    <p v-if="revoke.visible && !revoke.enabled" :id="`${id}-revoke-why`" class="fb-hint">{{ revoke.reason }}</p>

    <BaseBanner v-if="error && !boxOpen" tone="danger">{{ error }}</BaseBanner>

    <ReasonBox
      v-if="pending === 'GRANT' && grant.enabled"
      :id="`${id}-reason-grant`"
      label="동의 사유"
      confirm-label="부여 확정"
      intent="neutral"
      :busy="busy"
      :error="error"
      :reason-error="reasonError"
      @confirm="(r) => emit('submit', 'GRANT', r)"
      @back="emit('update:pending', null)"
    />
    <ReasonBox
      v-else-if="pending === 'REVOKE' && revoke.enabled"
      :id="`${id}-reason-revoke`"
      label="철회 사유"
      confirm-label="철회 확정"
      note="철회해도 이전 부여 기록은 지워지지 않고, 철회가 새 이력 행으로 추가됩니다."
      :busy="busy"
      :error="error"
      :reason-error="reasonError"
      @confirm="(r) => emit('submit', 'REVOKE', r)"
      @back="emit('update:pending', null)"
    />
  </section>
</template>
