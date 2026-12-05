<script setup lang="ts">
// @trace FR-CYCLE-08
// 작형 맥락 헤더 (screen spec 0.5, ADR-0062 A group): 계정 · 필지 · 작형 표시명 · 상태 배지. Before registration it says 신규 작형.
// The technical id is not part of it (ADR-0050): it is shown in the identifier box only.
import type { CycleStatus } from '../types'
import CycleStatusBadge from './CycleStatusBadge.vue'

defineProps<{ farm: string; field?: string | null; title?: string; status?: CycleStatus }>()
</script>

<template>
  <div class="cyc-context" role="region" aria-label="작형 맥락">
    <span>{{ farm }}</span>
    <template v-if="title">
      <span class="cyc-context__sep" aria-hidden="true">·</span>
      <span v-if="field">{{ field }}</span>
      <span v-if="field" class="cyc-context__sep" aria-hidden="true">·</span>
      <strong>{{ title }}</strong>
      <CycleStatusBadge v-if="status" :status="status" />
    </template>
    <template v-else>
      <span class="cyc-context__sep" aria-hidden="true">·</span>
      <strong>신규 작형</strong>
    </template>
  </div>
</template>
