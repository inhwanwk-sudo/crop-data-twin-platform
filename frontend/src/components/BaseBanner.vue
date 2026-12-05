<script setup lang="ts">
// CMP-FDB-003 Banner: persistent (not a toast). danger -> role="alert", others -> role="status".
withDefaults(defineProps<{ tone?: 'danger' | 'warning' | 'info' }>(), { tone: 'danger' })
</script>

<template>
  <div class="banner" :class="`banner--${tone}`" :role="tone === 'danger' ? 'alert' : 'status'">
    <slot />
  </div>
</template>
