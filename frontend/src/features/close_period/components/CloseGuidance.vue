<script setup lang="ts">
// @trace FR-AUTH-22 FR-WORK-09
// Closed-period guidance (ADR-0043, FR-WORK-09), reusable by every screen whose write can be refused with 409 CLOSED_PERIOD:
//   <CloseGuidance :month="'2027-04'" />            (a month close)      <CloseGuidance :crop-cycle-id="id" />  (a season close)
// It says that the period is closed (not "save failed", not a permission error) and, for a user who may request a reopening
// (CLOSE_PERIOD_REOPEN_REQUEST: FARM_MANAGER, FARM_OWNER), links to the reopen request of SCR-CLOSE-02 with the period filled in. Everyone else is told
// to ask a manager. The link is hidden, not disabled, for roles without the permission (ADR-0057/0061).
import { computed } from 'vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { closedPeriodMessage, reopenRequestPath } from '../guidance'
import '../close_period.css'

const props = defineProps<{ month?: string; cropCycleId?: string; closePeriodId?: string }>()
const access = useAccessStore()
const canRequest = computed(() => access.can('CLOSE_PERIOD_REOPEN_REQUEST'))
const path = computed(() => reopenRequestPath({ month: props.month, cropCycleId: props.cropCycleId, closePeriodId: props.closePeriodId }))
</script>

<template>
  <div class="cl-guide" role="alert">
    <p>
      <strong>마감된 기간입니다.</strong>
      {{ closedPeriodMessage(canRequest) }}
    </p>
    <BaseButton v-if="canRequest" weight="outline" :to="path">재오픈 요청 작성</BaseButton>
  </div>
</template>
