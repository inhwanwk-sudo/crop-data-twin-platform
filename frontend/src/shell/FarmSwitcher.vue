<script setup lang="ts">
// @trace FR-AUTH-13
// Active farm: a name for one farm, a select for several (permissions are per farm, ADR-0162). Memory only.
import { useAccessStore } from './access'

const access = useAccessStore()
function onChange(e: Event) {
  access.setActiveFarm((e.target as HTMLSelectElement).value)
}
</script>

<template>
  <label v-if="access.farms.length > 1" class="farm-switcher">
    <span class="farm-switcher__label">농가 선택</span>
    <select class="farm-switcher__select" :value="access.activeFarmId ?? ''" @change="onChange">
      <option v-for="f in access.farms" :key="f.farm_business_id" :value="f.farm_business_id">{{ f.farm_name }}</option>
    </select>
  </label>
  <span v-else-if="access.activeFarm" class="farm-switcher__name">{{ access.activeFarm.farm_name }}</span>
</template>

<style>
.farm-switcher {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
}
.farm-switcher__label {
  color: var(--color-text-strong);
  font-weight: 700;
}
.farm-switcher__select {
  min-height: 44px;
  padding: 0 var(--space-3);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text-strong);
  font: inherit;
}
.farm-switcher__name {
  color: var(--color-text-strong);
  font-weight: 700;
}
@media (max-width: 767px) {
  .farm-switcher__label {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
  }
}
</style>
