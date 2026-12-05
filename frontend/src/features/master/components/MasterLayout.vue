<script setup lang="ts">
// @trace FR-MASTER-01 FR-MASTER-02 FR-MASTER-03
// Frame of SCR-MASTER-01..04 (PC admin, no farm context header: ADR-0062 exclusion): title, the link bar that joins the four
// master screens, and the shared styles of the master feature. nav_menu has one entry for the screen group (SCR-MASTER), so the
// other three screens are reached through this bar; a link a user may not open is not shown (ADR-0031/0041, API enforces too).
import { computed } from 'vue'
import { useAccessStore } from '@/shell/access'

defineProps<{ title: string; lead?: string }>()
const access = useAccessStore()

const LINKS = [
  { to: '/master/codes', label: '코드 관리', permission: 'CODE_MASTER_VIEW' },
  { to: '/master/crops', label: '작물·품종', permission: 'CODE_MASTER_VIEW' },
  { to: '/master/work-codes', label: '작업코드', permission: 'CODE_MASTER_VIEW' },
  { to: '/master/data-sources', label: '외부데이터 소스', permission: 'DATA_SOURCE_VIEW' },
]
const links = computed(() => LINKS.filter((l) => access.can(l.permission)))
</script>

<template>
  <div class="master-page">
    <h1>{{ title }}</h1>
    <p v-if="lead" class="master-lead">{{ lead }}</p>
    <nav class="master-subnav" aria-label="기준정보 화면">
      <RouterLink v-for="l in links" :key="l.to" :to="l.to" class="master-subnav__link">{{ l.label }}</RouterLink>
    </nav>
    <slot />
  </div>
</template>

<style>
.master-page {
  display: grid;
  gap: var(--space-4);
}
.master-lead,
.master-note {
  margin: 0;
  color: var(--color-neutral-700); /* text-muted is 4.4:1 on bg-app, below AA */
}
.master-subnav {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.master-subnav__link {
  display: inline-flex;
  align-items: center;
  min-height: 36px;
  padding: 0 var(--space-3);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text-strong);
  text-decoration: none;
}
.master-subnav__link[aria-current='page'] {
  border-color: var(--color-primary);
  background: var(--color-primary-subtle);
  font-weight: 700;
}
.master-status {
  margin: 0;
  padding: var(--space-3);
  border: 1px solid var(--color-success-border);
  background: var(--color-success-bg);
  border-radius: var(--radius-md);
  color: var(--color-text-strong);
}
.master-tabs {
  display: flex;
  gap: var(--space-1);
  border-bottom: 1px solid var(--color-border-default);
}
.master-tabs__tab {
  min-height: 44px;
  padding: 0 var(--space-4);
  border: 0;
  border-bottom: 3px solid transparent;
  background: transparent;
  color: var(--color-text-default);
  font: inherit;
  cursor: pointer;
}
.master-tabs__tab[aria-selected='true'] {
  border-bottom-color: var(--color-primary);
  color: var(--color-text-strong);
  font-weight: 700;
}
/* List (left) and detail panel (right) scroll independently on PC (ADR-0115); stacked on narrow screens. */
.master-split {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(300px, 2fr);
  gap: var(--space-5);
  align-items: start;
}
.master-split:has(> .master-list:only-child) {
  grid-template-columns: minmax(0, 1fr);
}
.master-list,
.master-detail {
  max-height: calc(100vh - 260px);
  min-height: 160px;
  overflow: auto;
}
.master-detail {
  padding: var(--space-4);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
}
.master-detail h2 {
  margin-bottom: var(--space-3);
  font-size: var(--font-section-title-size);
}
.master-detail h3 {
  margin: var(--space-4) 0 var(--space-2);
  font-size: 14px;
}
.master-detail h2:focus {
  outline: none;
}
.master-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-3);
}
.master-toolbar__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}
.master-check {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 36px;
}
.master-empty {
  padding: var(--space-5);
  color: var(--color-neutral-700);
  text-align: center;
}
.master-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--font-table-size);
}
.master-table th,
.master-table td {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--color-border-subtle);
  text-align: left;
  vertical-align: middle;
}
.master-table th {
  background: var(--color-surface-sunken);
  color: var(--color-text-strong);
  font-weight: 700;
}
.master-table tr.is-selected td {
  background: var(--color-primary-subtle);
}
.master-table tr.is-inactive td {
  color: var(--color-neutral-700);
}
.master-indent {
  display: inline-block;
}
.master-link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--color-info);
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}
.master-form {
  display: grid;
  gap: var(--space-3);
}
.master-form__actions,
.master-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-top: var(--space-3);
}
.master-dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--space-2) var(--space-4);
  margin: 0;
}
.master-dl dt {
  color: var(--color-neutral-700);
}
.master-dl dd {
  margin: 0;
  overflow-wrap: anywhere;
}
.master-radios {
  display: flex;
  gap: var(--space-4);
  margin: 0;
  padding: 0;
  border: 0;
}
.master-radios legend {
  padding: 0;
  margin-bottom: var(--space-1);
  font-size: 14px;
  font-weight: 600;
  color: var(--color-text-strong);
}
.master-radios label {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 36px;
}
.master-textarea {
  height: auto;
  min-height: 72px;
  padding: var(--space-2) var(--space-3);
  font: inherit;
  resize: vertical;
}
select.form-control {
  width: 100%;
}
.master-reason {
  color: var(--color-neutral-700);
  font-size: 13px;
}
.master-history {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: var(--space-2);
}
.master-history li {
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-border-subtle);
  border-radius: var(--radius-md);
}
.master-history__meta {
  color: var(--color-neutral-700);
  font-size: 13px;
}
.master-badge {
  display: inline-block;
  padding: 1px var(--space-2);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text-strong);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}
.master-badge--provisional {
  border-color: var(--color-warning-border);
  background: var(--color-warning-bg);
  color: #7c2d12;
}
.master-badge--approved,
.master-badge--reviewed {
  border-color: var(--color-success-border);
  background: var(--color-success-bg);
  color: #115e59;
}
.master-badge--deprecated,
.master-badge--prohibited {
  border-color: var(--color-danger-border, var(--color-danger));
  background: var(--color-danger-bg);
  color: #991b1b;
}
.master-badge--low {
  border-color: var(--color-warning-border);
  background: var(--color-warning-bg);
  color: #7c2d12;
}
.master-ext {
  display: grid;
  gap: var(--space-3);
  margin: 0;
  padding: var(--space-3);
  border: 1px dashed var(--color-border-strong);
  border-radius: var(--radius-md);
}
.master-ext legend {
  padding: 0 var(--space-2);
  font-weight: 600;
  color: var(--color-text-strong);
}
@media (max-width: 767px) {
  .master-split,
  .master-split:has(> .master-list:only-child) {
    grid-template-columns: minmax(0, 1fr);
  }
  .master-list,
  .master-detail {
    max-height: none;
    overflow: visible;
  }
  /* Rows become cards on narrow screens (no horizontal scrolling table). */
  .master-table thead {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
  }
  .master-table,
  .master-table tbody,
  .master-table tr,
  .master-table td {
    display: block;
  }
  .master-table tr {
    margin-bottom: var(--space-3);
    padding: var(--space-2);
    border: 1px solid var(--color-border-default);
    border-radius: var(--radius-md);
  }
  .master-table td {
    border: 0;
    padding: var(--space-1) var(--space-2);
  }
  .master-table td[data-label]::before {
    content: attr(data-label) ': ';
    color: var(--color-neutral-700);
  }
  .master-link,
  .master-subnav__link,
  .master-check {
    min-height: 44px;
  }
  .master-form__actions .btn,
  .master-actions .btn {
    min-height: 44px;
    flex: 1;
  }
}
</style>
