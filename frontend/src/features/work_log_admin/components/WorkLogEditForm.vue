<script setup lang="ts">
// @trace FR-WORK-06 FR-WORK-07 FR-WORK-08
// 정정 (SCR-WORK-01 상세 패널 Primary Action): PATCH /work-logs/{id} with details/category (the screen's field table) + the mandatory
// change reason. A diff preview ("변경 미리보기") shows what the history will record (before -> after). Only changed fields are sent.
// A field held by an open sync conflict cannot be corrected until the conflict is resolved (the server answers 409 otherwise).
import { computed, reactive, ref } from 'vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { MAX_CATEGORY, MAX_DETAILS, buildPatch, changedFields, editFormOf, validateEdit } from '../rules'
import type { WorkLog } from '../types'

const props = defineProps<{ log: WorkLog; conflictFields: string[]; busy?: boolean; error?: string; fieldErrors?: Record<string, string> }>()
const emit = defineEmits<{ submit: [body: Record<string, unknown>]; back: [] }>()

const form = reactive(editFormOf(props.log))
const touched = ref(false)
const local = computed(() => (touched.value ? validateEdit(form, props.log, props.conflictFields) : {}))
const err = (k: string): string => local.value[k] || props.fieldErrors?.[k] || ''
const changes = computed(() => changedFields(form, props.log))
const held = (k: string) => props.conflictFields.includes(k)

function submit() {
  touched.value = true
  if (Object.keys(validateEdit(form, props.log, props.conflictFields)).length > 0) return
  emit('submit', buildPatch(form, props.log))
}
const shownValue = (v: string) => (v === '' ? '(없음)' : v)
</script>

<template>
  <form class="wl-inline" aria-label="작업일지 정정" novalidate @submit.prevent="submit">
    <p class="wl-hint">정정 사유는 정정 이력에 남습니다. 마감 전 기록만 정정할 수 있고, 작업량·작업일·작성자는 이 화면에서 바꾸지 않습니다.</p>
    <div class="form-field">
      <label class="form-label" for="wl-e-details">작업내용</label>
      <textarea
        id="wl-e-details"
        v-model="form.details"
        class="form-control"
        :class="{ 'is-error': !!err('details') }"
        rows="3"
        :maxlength="MAX_DETAILS + 200"
        :aria-invalid="err('details') ? 'true' : undefined"
        :aria-describedby="err('details') ? 'wl-e-details-error' : undefined"
      />
      <p v-if="held('details')" class="wl-hint">동기화 충돌이 남아 있는 항목입니다. 충돌을 먼저 해결해 주세요.</p>
      <p v-if="err('details')" id="wl-e-details-error" class="form-error-msg">{{ err('details') }}</p>
    </div>
    <div class="form-field">
      <label class="form-label" for="wl-e-category">분류</label>
      <input
        id="wl-e-category"
        v-model="form.category"
        class="form-control"
        :class="{ 'is-error': !!err('category') }"
        type="text"
        :maxlength="MAX_CATEGORY + 20"
        :aria-invalid="err('category') ? 'true' : undefined"
        :aria-describedby="err('category') ? 'wl-e-category-error' : undefined"
      />
      <p v-if="held('category')" class="wl-hint">동기화 충돌이 남아 있는 항목입니다. 충돌을 먼저 해결해 주세요.</p>
      <p v-if="err('category')" id="wl-e-category-error" class="form-error-msg">{{ err('category') }}</p>
    </div>

    <section class="wl-preview" aria-label="변경 미리보기">
      <h3>변경 미리보기</h3>
      <p v-if="changes.length === 0" class="wl-hint">아직 고친 항목이 없습니다.</p>
      <table role="table" v-else class="wl-table wl-table--compact">
        <thead>
          <tr role="row">
            <th role="columnheader" scope="col">항목</th>
            <th role="columnheader" scope="col">변경 전</th>
            <th role="columnheader" scope="col">변경 후</th>
          </tr>
        </thead>
        <tbody>
          <tr role="row" v-for="c in changes" :key="c.field">
            <td role="cell" data-label="항목">{{ c.label }}</td>
            <td role="cell" data-label="변경 전">{{ shownValue(c.before) }}</td>
            <td role="cell" data-label="변경 후">{{ c.after }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <div class="form-field">
      <label class="form-label form-label--required" for="wl-e-reason">정정 사유</label>
      <textarea
        id="wl-e-reason"
        v-model="form.reason"
        class="form-control"
        :class="{ 'is-error': !!err('reason') }"
        rows="3"
        aria-required="true"
        :aria-invalid="err('reason') ? 'true' : undefined"
        :aria-describedby="err('reason') ? 'wl-e-reason-error' : undefined"
      />
      <p v-if="err('reason')" id="wl-e-reason-error" class="form-error-msg">{{ err('reason') }}</p>
    </div>
    <p v-if="local._form" class="form-error-msg" role="alert">{{ local._form }}</p>
    <ClosedAwareBanner v-if="error" :text="error" />
    <div class="wl-actions wl-actions--end">
      <button type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('back')">돌아가기</button>
      <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="busy" :aria-busy="busy ? 'true' : undefined">정정 저장</button>
    </div>
  </form>
</template>
