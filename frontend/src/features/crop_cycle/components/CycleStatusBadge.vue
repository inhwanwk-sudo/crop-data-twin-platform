<script setup lang="ts">
// @trace FR-CYCLE-03
// Status badge of a crop cycle: the Korean state name is always the text (colour is only a secondary cue).
import { computed } from 'vue'
import { STATUS_LABEL, type CycleStatus } from '../types'

const props = defineProps<{ status: CycleStatus }>()
const label = computed(() => STATUS_LABEL[props.status])
</script>

<template>
  <span class="cyc-badge" :class="`cyc-badge--${props.status.toLowerCase()}`" :data-status="props.status">{{ label }}</span>
</template>
