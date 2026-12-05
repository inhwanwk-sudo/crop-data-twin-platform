<script setup lang="ts">
// @trace FR-DATASRC-02 NFR-DATASRC-01
// 출처 배지 (screen design Extended v1.15 section 0.13): the source name, its license type and its review status, ALWAYS shown wherever external data is used - never folded, never hidden.
// The status is TEXT (검토 대기 / 제한 사용 / 사용 가능 / 사용 금지); the icon (시계 / 주의 / 체크 / 금지) and the colour are second cues only. A record without a linked source (old data) says so.
import { computed } from 'vue'
import { SOURCE_STATUS_ICON, SOURCE_STATUS_LABEL } from '../rules'
import type { ReviewStatus } from '../types'

const props = defineProps<{ source: { source_name: string; license_type?: string | null; review_status: ReviewStatus } | null | undefined }>()
const text = computed(() => (props.source ? `${props.source.source_name} · ${props.source.license_type || '라이선스 미기재'} · ${SOURCE_STATUS_LABEL[props.source.review_status]}` : '출처 미연결'))
const icon = computed(() => (props.source ? SOURCE_STATUS_ICON[props.source.review_status] : '?'))
const kind = computed(() => (props.source ? props.source.review_status.toLowerCase() : 'none'))
</script>

<template>
  <span class="src-badge" :class="`src-badge--${kind}`" :data-icon="icon">{{ text }}</span>
</template>
