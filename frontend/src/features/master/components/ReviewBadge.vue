<script setup lang="ts">
// @trace FR-MASTER-10 FR-MASTER-02 (PD-15): a DRAFT value is provisional (field check pending) and always carries this badge,
// so it never reads as a confirmed value. The text is the label; colour is only a second cue.
import { computed } from 'vue'
import { isProvisional, reviewLabel } from '../rules'
import type { ReviewStatus } from '../types'

const props = defineProps<{ status: ReviewStatus }>()
const provisional = computed(() => isProvisional(props.status))
</script>

<template>
  <span class="master-badge" :class="provisional ? 'master-badge--provisional' : `master-badge--${status.toLowerCase()}`">
    {{ reviewLabel(status) }}<span v-if="provisional" class="sr-only"> (현장 검증 전 잠정값)</span>
  </span>
</template>
