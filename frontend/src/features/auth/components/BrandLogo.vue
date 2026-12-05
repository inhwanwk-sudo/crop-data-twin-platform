<script setup lang="ts">
// Platform CI (screen spec v1.29, ADR-0145): geometric sprout (2 leaves + stem, data-node circles on the
// leaf tips) + wordmark. Colors reuse existing Primary tokens only.
</script>

<template>
  <div class="brand">
    <svg class="brand__mark" viewBox="0 0 48 48" width="48" height="48" role="img" aria-label="영농경영플랫폼 로고">
      <path d="M24 42V22" stroke="var(--color-primary)" stroke-width="3" stroke-linecap="round" fill="none" />
      <path d="M24 28C14 28 10 20 11 12c9 0 13 6 13 16Z" fill="var(--color-primary)" />
      <path d="M24 24c0-9 4-15 13-15 1 8-3 15-13 15Z" fill="var(--color-primary-border)" />
      <circle cx="11" cy="12" r="3" fill="var(--color-surface)" stroke="var(--color-primary)" stroke-width="2" />
      <circle cx="37" cy="9" r="3" fill="var(--color-surface)" stroke="var(--color-primary-border)" stroke-width="2" />
    </svg>
    <div class="brand__text">
      <span class="brand__name">무안지역 영농경영플랫폼</span>
      <span class="brand__en">Crop Data Twin Platform</span>
    </div>
  </div>
</template>

<style scoped>
.brand {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-3);
}
.brand__text {
  display: flex;
  flex-direction: column;
}
.brand__name {
  color: var(--color-primary);
  font-size: 18px;
  font-weight: 700;
}
.brand__en {
  color: var(--color-neutral-700);
  font-size: 13px;
}
</style>
