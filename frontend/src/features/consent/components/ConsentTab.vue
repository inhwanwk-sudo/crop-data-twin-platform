<script setup lang="ts">
// @trace FR-CONSENT-01 FR-CONSENT-02 FR-CONSENT-03 FR-CONSENT-04
// "데이터 이용 동의" tab of SCR-ACCOUNT-01 (screen spec Core v1.33; added through the tab extension point, account-tabs.ts).
// Sections: (1) 데이터 이용 범위 (FARM_ONLY default / ANONYMOUS_STATISTICS_OPT_IN, save with reason), (2) 익명통계 활용 동의,
// (3) AI 학습 활용 동의 (separate items), (4) 동의 이력 (read only table, newest first). CONSENT_VIEW sees all; only CONSENT_MANAGE
// (FARM_OWNER) changes anything. The permission is read in the SELECTED account (/auth/me). Never requests price/payment/profit data.
import { computed, onMounted, reactive, ref, watch } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import SelectField from '@/features/farm_business/components/SelectField.vue'
import type { FarmBusiness } from '@/features/farm_business/types'
import { getPolicy, grantConsent, listConsents, patchPolicy, revokeConsent } from '../api'
import {
  CONSENT_SECTIONS,
  READ_ONLY_NOTE,
  SCOPE_OPTIONS,
  actionLabel,
  consentTypeLabel,
  describeConsentError,
  formatKst,
  historyNewestFirst,
  scopeLabel,
  statusOf,
  validateReason,
} from '../rules'
import type { ConsentAction, ConsentList, ConsentType, DataPolicy, DataUseScope } from '../types'
import ConsentSection from './ConsentSection.vue'

const props = defineProps<{ farm: FarmBusiness }>()
const access = useAccessStore()

const canIn = (code: string): boolean =>
  access.status === 'ready' && (access.me?.memberships ?? []).some((m) => m.farm_business_id === props.farm.farm_business_id && m.permissions.includes(code))
const canManage = computed(() => canIn('CONSENT_MANAGE'))

const loading = ref(true)
const loadError = ref('')
const policy = ref<DataPolicy | null>(null)
const consents = ref<ConsentList>({ items: [], current: [] })
const status = ref('')
const busy = ref(false)
let seq = 0 // a late answer of a previously selected account is ignored

const scopeForm = reactive({ scope: 'FARM_ONLY' as DataUseScope, reason: '' })
const scopeTouched = ref(false)
const scopeError = ref('')
const scopeBanner = ref('')
const scopeReasonServer = ref('')

const pending = reactive<Record<ConsentType, ConsentAction | null>>({ ANONYMOUS_STATISTICS: null, AI_TRAINING: null })
const errors = reactive<Record<ConsentType, { banner: string; reason: string }>>({
  ANONYMOUS_STATISTICS: { banner: '', reason: '' },
  AI_TRAINING: { banner: '', reason: '' },
})

async function load(keepStatus = false) {
  const mine = ++seq
  loading.value = true
  loadError.value = ''
  if (!keepStatus) status.value = ''
  try {
    const [p, c] = await Promise.all([getPolicy(props.farm.farm_business_id), listConsents(props.farm.farm_business_id)])
    if (mine !== seq) return
    policy.value = p
    consents.value = c
    scopeForm.scope = p.data_use_scope
  } catch (e) {
    if (mine !== seq) return
    loadError.value = describeConsentError(e, 'POLICY').banner || '동의 정보를 불러오지 못했습니다.'
  } finally {
    if (mine === seq) loading.value = false
  }
}
function resetForms() {
  scopeForm.reason = ''
  scopeTouched.value = false
  scopeError.value = ''
  scopeBanner.value = ''
  scopeReasonServer.value = ''
  for (const t of CONSENT_SECTIONS) {
    pending[t.type] = null
    errors[t.type] = { banner: '', reason: '' }
  }
}
onMounted(() => void load())
watch(
  () => props.farm.farm_business_id,
  () => {
    resetForms()
    policy.value = null
    consents.value = { items: [], current: [] }
    void load()
  },
)

const unchanged = computed(() => policy.value !== null && scopeForm.scope === policy.value.data_use_scope)
const reasonError = computed(() => (scopeTouched.value && !unchanged.value ? validateReason(scopeForm.reason, '변경 사유') : '') || scopeReasonServer.value)

async function savePolicy() {
  scopeTouched.value = true
  scopeBanner.value = ''
  scopeReasonServer.value = ''
  scopeError.value = ''
  if (unchanged.value) {
    scopeError.value = '현재 설정과 같습니다. 다른 이용 범위를 선택해 주세요.'
    return
  }
  if (validateReason(scopeForm.reason, '변경 사유') !== '') return
  busy.value = true
  try {
    policy.value = await patchPolicy(props.farm.farm_business_id, { data_use_scope: scopeForm.scope, reason: scopeForm.reason.trim() })
    scopeForm.scope = policy.value.data_use_scope
    scopeForm.reason = ''
    scopeTouched.value = false
    status.value = '데이터 이용 범위를 저장했습니다. 변경 전후 값과 사유가 감사 기록에 남습니다.'
  } catch (e) {
    const v = describeConsentError(e, 'POLICY')
    scopeBanner.value = v.banner
    scopeReasonServer.value = v.reason
    if (v.reload) await load(true)
  } finally {
    busy.value = false
  }
}

async function submitConsent(type: ConsentType, action: ConsentAction, reason: string) {
  errors[type] = { banner: '', reason: '' }
  busy.value = true
  try {
    const body = { consent_type: type, reason }
    await (action === 'GRANT' ? grantConsent : revokeConsent)(props.farm.farm_business_id, body)
    pending[type] = null
    await load(true)
    status.value = `${consentTypeLabel(type)}: ${action === 'GRANT' ? '동의를 기록했습니다' : '철회를 기록했습니다'}. 이력에 새 행으로 추가되었습니다.`
  } catch (e) {
    const v = describeConsentError(e, action)
    errors[type] = { banner: v.banner, reason: v.reason }
    if (v.reload) {
      pending[type] = null
      await load(true)
    }
  } finally {
    busy.value = false
  }
}

const history = computed(() => historyNewestFirst(consents.value.items))
</script>

<template>
  <div class="fb-tabpanel">
    <p v-if="status" class="fb-status" role="status">{{ status }}</p>
    <p v-if="loading" class="fb-hint" role="status">동의 정보를 불러오는 중입니다.</p>
    <template v-else-if="loadError">
      <BaseBanner tone="danger">{{ loadError }}</BaseBanner>
      <div class="fb-actions"><BaseButton weight="outline" @click="load()">다시 불러오기</BaseButton></div>
    </template>
    <template v-else-if="policy">
      <p v-if="!canManage" class="fb-hint">{{ READ_ONLY_NOTE }}</p>

      <section class="fb-section" aria-labelledby="cs-scope-h">
        <h3 id="cs-scope-h">데이터 이용 범위</h3>
        <p class="fb-hint">기본값은 자가 전용입니다. 익명통계 참여는 농가가 직접 선택한 경우에만 적용됩니다.</p>
        <p>
          현재 설정: {{ scopeLabel(policy.data_use_scope) }}
          <span v-if="policy.updated_at" class="fb-hint">· 최종 변경 {{ formatKst(policy.updated_at) }} · {{ policy.updated_by ?? '-' }}</span>
        </p>
        <form v-if="canManage" class="fb-form" novalidate @submit.prevent="savePolicy">
          <SelectField id="cs-scope" v-model="scopeForm.scope" label="데이터 이용 범위" required :options="SCOPE_OPTIONS" :error-message="scopeError" />
          <div class="form-field">
            <label class="form-label form-label--required" for="cs-scope-reason">변경 사유</label>
            <textarea
              id="cs-scope-reason"
              v-model="scopeForm.reason"
              class="form-control"
              :class="{ 'is-error': !!reasonError }"
              rows="3"
              aria-required="true"
              :aria-invalid="reasonError ? 'true' : undefined"
              :aria-describedby="reasonError ? 'cs-scope-reason-error' : undefined"
            />
            <p v-if="reasonError" id="cs-scope-reason-error" class="form-error-msg">{{ reasonError }}</p>
          </div>
          <BaseBanner v-if="scopeBanner" tone="danger">{{ scopeBanner }}</BaseBanner>
          <div class="fb-actions fb-actions--end"><BaseButton type="submit" :loading="busy">이용 범위 저장</BaseButton></div>
        </form>
      </section>

      <ConsentSection
        v-for="s in CONSENT_SECTIONS"
        :id="`cs-${s.type === 'AI_TRAINING' ? 'ai' : 'anon'}`"
        :key="s.type"
        v-model:pending="pending[s.type]"
        :title="s.title"
        :description="s.description"
        :status="statusOf(consents.current, s.type)"
        :can-manage="canManage"
        :busy="busy"
        :error="errors[s.type].banner"
        :reason-error="errors[s.type].reason"
        @submit="(action, reason) => submitConsent(s.type, action, reason)"
      />
      <p class="fb-hint">익명통계 집계 제외와 AI 학습 실행 기능은 이 화면에 없습니다(후속 단계).</p>

      <section class="fb-section" aria-labelledby="cs-history-h">
        <h3 id="cs-history-h">동의 이력</h3>
        <p class="fb-hint">이력은 수정·삭제할 수 없으며 부여와 철회는 새 행으로 추가됩니다.</p>
        <p v-if="history.length === 0" class="fb-hint">동의 이력이 없습니다.</p>
        <table v-else class="fb-table" aria-label="동의 이력">
          <thead>
            <tr>
              <th scope="col">일시</th>
              <th scope="col">동의 유형</th>
              <th scope="col">구분</th>
              <th scope="col">처리자</th>
              <th scope="col">사유</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in history" :key="r.consent_id">
              <td data-label="일시">{{ formatKst(r.processed_at) }}</td>
              <td data-label="동의 유형">{{ consentTypeLabel(r.consent_type) }}</td>
              <td data-label="구분">{{ actionLabel(r.action) }}</td>
              <td data-label="처리자">{{ r.processed_by ?? '-' }}</td>
              <td data-label="사유">{{ r.reason ?? '' }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>
