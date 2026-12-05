<script setup lang="ts">
// @trace FR-AUTH-22 FR-WORK-09
// A danger banner for PC screens whose write can be refused with 409 CLOSED_PERIOD (ADR-0043): it shows the screen's own wording and, when that text is the
// closed-period guidance and the user may request a reopening (CLOSE_PERIOD_REOPEN_REQUEST: FARM_MANAGER, FARM_OWNER), adds the link to the reopen request
// of SCR-CLOSE-02 (WO-326 `reopenRequestPath`). Other roles see the text only (the link is hidden, not disabled, ADR-0057/0061). Any other text is an ordinary
// danger banner. Mobile screens keep their text (their users are field workers who hold no reopen permission).
import { computed } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import { isClosedGuideText, reopenRequestPath } from '../guidance'

const props = defineProps<{ text: string; month?: string; cropCycleId?: string }>()
const access = useAccessStore()
const showLink = computed(() => isClosedGuideText(props.text) && access.can('CLOSE_PERIOD_REOPEN_REQUEST'))
const path = computed(() => reopenRequestPath({ month: props.month, cropCycleId: props.cropCycleId }))
</script>

<template>
  <BaseBanner tone="danger">
    {{ text }}
    <BaseButton v-if="showLink" weight="outline" :to="path">재오픈 요청 작성</BaseButton>
    <slot />
  </BaseBanner>
</template>
