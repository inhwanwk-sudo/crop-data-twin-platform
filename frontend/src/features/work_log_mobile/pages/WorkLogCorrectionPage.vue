<script setup lang="ts">
// @trace FR-WORK-07 FR-WORK-09 FR-AUTH-04
// SCR-WORK-M-01 정정 모드, step 2: correct one of my own logs (/m/work/:workLogId/edit, WO-231 assumption; QA-D-058, ADR-0177 item 4).
// What can change: the memo (details) + a required reason. Quantity, materials, labor, equipment and every money field are NOT here.
// Online only (API 0.5.5): offline the button is disabled with the reason and what was typed stays. A closed month (409 CLOSED_PERIOD) says
// "ask the farm manager" (the worker has no reopen right). Optimistic lock: expected_updated_at; a concurrent change reloads the log.
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { outbox } from '@/offline/service'
import type { WorkLog } from '@/features/work_log_admin/types'
import { useAccessStore } from '@/shell/access'
import { NOT_EDITABLE_FIELDS, OFFLINE_REASON, blockReason, checkCorrection, correctionError, readError } from '../correction'
import { correctLog, getLog } from '../correctionApi'
import '../work_log_mobile.css'

const route = useRoute()
const access = useAccessStore()
const me = computed(() => access.me?.user.app_user_id ?? '')
const farmId = computed(() => access.activeFarmId ?? '')
const workLogId = computed(() => String(route.params.workLogId ?? ''))

const log = ref<WorkLog | null>(null)
const loading = ref(true)
const loadFailure = ref('')
const form = reactive({ details: '', reason: '' })
const errors = ref<Record<string, string>>({})
const banner = ref('')
const saving = ref(false)
const done = ref(false)

const blocked = computed(() => (log.value ? blockReason(log.value, me.value) : null))
const online = computed(() => outbox.online)

async function load(keepInput = false): Promise<void> {
  loading.value = true
  loadFailure.value = ''
  try {
    const l = await getLog(workLogId.value, farmId.value)
    log.value = l
    if (!keepInput) form.details = l.details ?? ''
  } catch (e) {
    loadFailure.value = readError(e)
  } finally {
    loading.value = false
  }
}
onMounted(() => void load())

async function submit(): Promise<void> {
  if (saving.value || !log.value || !online.value) return
  banner.value = ''
  const check = checkCorrection(log.value.details, form)
  errors.value = check.errors
  if (!check.body) {
    setTimeout(() => document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus(), 0)
    return
  }
  saving.value = true
  try {
    log.value = await correctLog(log.value.work_log_id, farmId.value, check.body, log.value.updated_at)
    done.value = true
  } catch (e) {
    const v = correctionError(e)
    errors.value = v.fields
    banner.value = v.banner
    if (v.kind === 'concurrent') await load(true)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="wm-page">
    <header class="wm-head">
      <div>
        <h1>작업일지 정정</h1>
        <p v-if="access.activeFarm" class="wm-sub">{{ access.activeFarm.farm_name }}</p>
      </div>
      <RouterLink class="wm-sync-link" to="/m/work/mine">내 작업일지</RouterLink>
    </header>

    <p v-if="loading && !log" class="wm-hint" role="status">불러오는 중입니다.</p>
    <div v-else-if="loadFailure" class="wm-note wm-note--danger" role="alert">
      <p>{{ loadFailure }}</p>
      <button type="button" class="wm-btn wm-btn--outline" @click="load()">다시 시도</button>
    </div>

    <template v-else-if="log">
      <section v-if="done" class="wm-result" aria-label="정정 결과">
        <div role="status">
          <h2>정정되었습니다</h2>
          <p>{{ log.work_name || '작업' }} {{ log.log_date }} 일지를 정정하고 사유를 기록했습니다.</p>
        </div>
        <div class="wm-result__actions">
          <RouterLink class="wm-btn wm-btn--primary" to="/m/work/mine">내 작업일지</RouterLink>
          <RouterLink class="wm-btn wm-btn--outline" to="/m/home">홈으로</RouterLink>
        </div>
      </section>

      <p v-else-if="blocked" class="wm-note wm-note--danger" role="alert">{{ blocked }}</p>

      <form v-else class="wm-form" aria-label="작업일지 정정" novalidate @submit.prevent="submit()">
        <p v-if="banner" class="wm-note wm-note--danger" role="alert">{{ banner }}</p>
        <div class="wm-ctx" aria-label="정정할 일지">
          <strong>{{ log.work_name || '작업' }}</strong>
          <span>작업일 {{ log.log_date }}</span>
          <span>작형 {{ log.crop_cycle_id }}</span>
          <span v-if="log.actual_qty !== null">작업량 {{ log.actual_qty }} {{ log.actual_unit ?? '' }}</span>
        </div>
        <p class="wm-hint">{{ NOT_EDITABLE_FIELDS }}</p>

        <div :class="{ 'wm-field': true, 'wm-field--bad': !!errors.details }">
          <label for="wc-details">작업 내용(메모)</label>
          <textarea id="wc-details" v-model="form.details" class="wm-textarea" :aria-invalid="errors.details ? 'true' : undefined" :aria-describedby="errors.details ? 'err-wc-details' : undefined"></textarea>
          <p v-if="errors.details" id="err-wc-details" class="wm-error">{{ errors.details }}</p>
        </div>
        <div :class="{ 'wm-field': true, 'wm-field--bad': !!errors.reason }">
          <label for="wc-reason" class="wm-req">정정 사유</label>
          <input id="wc-reason" v-model="form.reason" type="text" class="wm-input" autocomplete="off" :aria-invalid="errors.reason ? 'true' : undefined" :aria-describedby="errors.reason ? 'err-wc-reason' : undefined" />
          <p v-if="errors.reason" id="err-wc-reason" class="wm-error">{{ errors.reason }}</p>
        </div>

        <p v-if="!online" id="wc-offline" class="wm-note wm-note--info" role="status">{{ OFFLINE_REASON }}</p>
        <button type="submit" class="wm-btn wm-btn--primary wm-btn--wide" :disabled="saving || !online" :aria-busy="saving ? 'true' : undefined" :aria-describedby="!online ? 'wc-offline' : undefined">정정 저장</button>
      </form>
    </template>
  </div>
</template>
