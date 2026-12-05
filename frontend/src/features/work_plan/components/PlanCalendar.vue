<script setup lang="ts">
// @trace FR-PLAN-04
// Calendar Pattern of SCR-PLAN-01 (ADR-0138): month grid built with CSS grid (no calendar library), status colour from the
// StatusBadge buckets plus the status text (colour is never the only signal). A chip opens the same detail panel as a list row.
import { computed } from 'vue'
import { groupByDate, isOverdue, monthGrid, statusLabel } from '../rules'
import type { PlanRecord } from '../types'

const props = defineProps<{ year: number; month: number; plans: PlanRecord[]; today: string; selectedId: string | null; loading?: boolean }>()
const emit = defineEmits<{ select: [id: string]; shift: [delta: number]; today: [] }>()

const weeks = computed(() => monthGrid(props.year, props.month))
const byDate = computed(() => groupByDate(props.plans))
const WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토']
const dayNumber = (date: string) => Number(date.slice(8, 10))
const chipClass = (p: PlanRecord) => ({
  'is-delayed': p.status === 'DELAYED' || isOverdue(p, props.today),
  'is-done': p.status === 'COMPLETED',
  'is-cancelled': p.status === 'CANCELLED',
  'is-selected': p.work_plan_id === props.selectedId,
})
const chipStatus = (p: PlanRecord) => (isOverdue(p, props.today) && p.status === 'PLANNED' ? '기한 경과' : statusLabel(p.status))
</script>

<template>
  <section class="wp-cal" aria-label="작업계획 캘린더">
    <div class="wp-cal__bar">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('shift', -1)">이전 달</button>
      <h3>{{ year }}년 {{ month }}월</h3>
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('shift', 1)">다음 달</button>
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('today')">오늘</button>
    </div>
    <p v-if="loading" class="wp-hint" aria-busy="true">불러오는 중입니다.</p>
    <div class="wp-cal__grid" role="grid" :aria-label="`${year}년 ${month}월 작업계획`">
      <div class="wp-cal__row wp-cal__row--head" role="row">
        <div v-for="w in WEEKDAYS" :key="w" role="columnheader" class="wp-cal__dow">{{ w }}</div>
      </div>
      <div v-for="(week, wi) in weeks" :key="wi" class="wp-cal__row" role="row">
        <div
          v-for="d in week"
          :key="d.date"
          role="gridcell"
          class="wp-cal__cell"
          :class="{ 'is-outside': !d.inMonth, 'is-today': d.date === today }"
        >
          <span class="wp-cal__day">{{ dayNumber(d.date) }}</span>
          <button
            v-for="p in byDate.get(d.date) ?? []"
            :key="p.work_plan_id"
            type="button"
            class="wp-chip"
            :class="chipClass(p)"
            :aria-current="p.work_plan_id === selectedId ? 'true' : undefined"
            @click="emit('select', p.work_plan_id)"
          >
            {{ p.work_name ?? p.work_code }}
            <span class="wp-chip__status">{{ chipStatus(p) }}</span>
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
