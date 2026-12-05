<script setup lang="ts">
// @trace FR-AUTH-08 FR-AUTH-10 FR-AUTH-14 FR-AUTH-17
// 자격 검증 tab of SCR-ACCOUNT-01. Submit (ACCOUNT_VERIFY): the identifier is sent once and never shown again, only its masked form
// (ADR-0020; the API stores it masked and returns no raw value). Approve / reject:
// not the requester (AF-03), the account's own verifications only; a non-legal joint organisation's self declaration only by the platform administrator (BMD-0016);
// reject needs a reason. WO-112c (ADR-0170 #2): the list is GET /farm-businesses/{id}/verifications, loaded when the tab opens (masked value,
// requester, processor; no raw identifier, no access record); the old external-id lookup button is gone. The platform administrator
// decides self declarations in the pending queue above the account list (PendingQueue.vue), not here.
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { decideVerification, listVerifications, submitVerification } from '../api'
import { PASSWORD_CHANGE_PATH, decideState, describeError, validateExternalId, verificationOptions, verificationStatusLabel, verificationTypeLabel } from '../rules'
import type { FarmBusiness, VerificationItem } from '../types'
import ReasonBox from './ReasonBox.vue'
import SelectField from './SelectField.vue'

const props = defineProps<{ farm: FarmBusiness; canVerify: boolean; platformAdmin: boolean; myAppUserId: string }>()
const emit = defineEmits<{ changed: []; status: [message: string] }>()
const router = useRouter()

const options = computed(() => verificationOptions(props.farm.business_type))
const form = reactive({ type: options.value[0]?.value ?? '', external: '' })
const touched = ref(false)
const fieldErrors = ref<Record<string, string>>({})
const banner = ref('')
const rowBanner = ref('')
const busy = ref(false)
const rows = ref<VerificationItem[]>([])
const loading = ref(false)
const loadError = ref('')
const rejecting = ref<string | null>(null)
const rejectBanner = ref('')
const rejectReasonError = ref('')

watch(
  () => props.farm.farm_business_id,
  () => {
    form.type = options.value[0]?.value ?? ''
    form.external = ''
    touched.value = false
    fieldErrors.value = {}
    banner.value = ''
    rowBanner.value = ''
    rows.value = []
    rejecting.value = null
    void load()
  },
)

let token = 0
/** The list of THIS account (ACCOUNT_VERIFY); no permission = no request. Reloaded after every write: the server is the truth. */
async function load() {
  if (!props.canVerify) return
  const mineToken = ++token
  loading.value = true
  loadError.value = ''
  try {
    const list = await listVerifications(props.farm.farm_business_id)
    if (mineToken === token) rows.value = list
  } catch (e) {
    if (mineToken === token) failed(e, [], (s) => (loadError.value = s || '검증 내역을 불러오지 못했습니다.'))
  } finally {
    if (mineToken === token) loading.value = false
  }
}
onMounted(load)

const isSelf = computed(() => form.type === 'SELF_DECLARATION')
const extError = computed(() => (touched.value ? validateExternalId(form.external) : '') || fieldErrors.value.external_id_value || '')
const typeError = computed(() => fieldErrors.value.verification_type || '')

function failed(e: unknown, known: string[], set: (s: string) => void, setFields?: (f: Record<string, string>) => void) {
  const v = describeError(e, known)
  if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
  setFields?.(v.fields)
  set(v.banner)
}

async function submit() {
  touched.value = true
  banner.value = ''
  fieldErrors.value = {}
  if (validateExternalId(form.external) !== '') return
  busy.value = true
  try {
    await submitVerification(props.farm.farm_business_id, { verification_type: form.type, external_id_value: form.external.trim() })
    form.external = '' // the raw identifier leaves the screen at once
    touched.value = false
    emit('changed')
    emit('status', '검증을 제출했습니다. 승인 권한자의 승인을 기다립니다.')
    await load()
  } catch (e) {
    form.external = ''
    failed(e, ['verification_type', 'external_id_value'], (s) => (banner.value = s), (f) => (fieldErrors.value = f))
  } finally {
    busy.value = false
  }
}

const stateOf = (r: VerificationItem) =>
  decideState({ type: r.verification_type, status: r.verification_status, requestedByMe: r.requested_by !== null && r.requested_by === props.myAppUserId, canVerify: props.canVerify, platformAdmin: props.platformAdmin })

async function approve(r: VerificationItem) {
  rowBanner.value = ''
  busy.value = true
  try {
    await decideVerification(r.verification_id, true)
    emit('changed')
    emit('status', '검증을 승인했습니다.')
    await load()
  } catch (e) {
    failed(e, [], (s) => (rowBanner.value = s))
  } finally {
    busy.value = false
  }
}
async function reject(id: string, reason: string) {
  rejectBanner.value = ''
  rejectReasonError.value = ''
  busy.value = true
  try {
    await decideVerification(id, false, reason)
    rejecting.value = null
    emit('changed')
    emit('status', '검증을 반려했습니다.')
    await load()
  } catch (e) {
    failed(e, ['reason'], (s) => (rejectBanner.value = s), (f) => (rejectReasonError.value = f.reason ?? ''))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="fb-tabpanel">
    <p class="fb-hint">현재 검증 상태: {{ verificationStatusLabel(farm.verification_status) }}</p>

    <section v-if="canVerify" class="fb-section" aria-labelledby="fb-vf-submit">
      <h3 id="fb-vf-submit">검증 제출</h3>
      <form class="fb-form" novalidate @submit.prevent="submit">
        <SelectField id="fb-vf-type" v-model="form.type" label="검증 유형" required :options="options" :error-message="typeError" />
        <p v-if="isSelf" class="fb-notice">비법인 공동영농조직은 대표자 자기신고를 제출하면 시스템 관리자가 수동으로 승인하거나 반려합니다. 승인 전에는 대기 상태로 남습니다.</p>
        <BaseInput
          id="fb-vf-ext"
          v-model="form.external"
          label="외부식별번호"
          required
          :state="extError ? 'error' : 'default'"
          :error-message="extError"
          helper-text="제출 즉시 마스킹되어 저장되며, 이후 화면에는 마스킹된 값만 표시됩니다."
          autocomplete="off"
          :maxlength="30"
        />
        <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
        <div class="fb-actions fb-actions--end"><BaseButton type="submit" :loading="busy">검증 제출</BaseButton></div>
      </form>
    </section>
    <p v-else class="fb-notice">검증 제출·승인 권한이 없어 현재 상태만 볼 수 있습니다.</p>

    <section class="fb-section" aria-labelledby="fb-vf-list">
      <h3 id="fb-vf-list">검증 내역</h3>
      <template v-if="canVerify">
        <p class="fb-hint">식별정보는 마스킹된 값만 표시됩니다. 원문은 저장도 표시도 하지 않습니다.</p>
        <BaseBanner v-if="loadError" tone="danger">
          <p>{{ loadError }}</p>
          <BaseButton weight="outline" size="sm" @click="load">다시 시도</BaseButton>
        </BaseBanner>
        <p v-else-if="loading" class="fb-hint" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="rows.length === 0" class="fb-hint">이 계정의 검증 내역이 없습니다.</p>
      </template>
      <p v-else class="fb-hint">검증 내역은 검증 권한(농장주·회계담당자)이 있는 역할만 볼 수 있습니다. 비법인 자기신고의 승인·반려는 시스템 관리자의 승인 대기 목록에서 처리합니다.</p>
      <BaseBanner v-if="rowBanner" tone="danger">{{ rowBanner }}</BaseBanner>
      <table v-if="rows.length > 0" class="fb-table">
        <thead>
          <tr>
            <th scope="col">검증 유형</th>
            <th scope="col">외부식별번호(마스킹)</th>
            <th scope="col">상태</th>
            <th scope="col">요청</th>
            <th scope="col">처리</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.verification_id">
            <td data-label="검증 유형">{{ verificationTypeLabel(r.verification_type) }}</td>
            <td data-label="외부식별번호(마스킹)">{{ r.external_id_value_masked ?? '(자기신고: 저장하지 않음)' }}</td>
            <td data-label="상태">{{ verificationStatusLabel(r.verification_status) }}</td>
            <td data-label="요청">{{ r.requested_by_user_id ?? '-' }}<span v-if="r.requested_at" class="fb-hint"> · {{ r.requested_at.slice(0, 10) }}</span></td>
            <td data-label="처리">
              <span v-if="r.verification_status !== 'PENDING'" class="fb-hint">{{ r.processed_by_user_id ?? '-' }}<template v-if="r.processed_at"> · {{ r.processed_at.slice(0, 10) }}</template></span>
              <template v-if="stateOf(r).visible && r.verification_status === 'PENDING'">
                <div class="fb-actions">
                  <BaseButton
                    size="sm"
                    :disabled="!stateOf(r).allowed || busy"
                    :title="stateOf(r).reason || undefined"
                    :aria-describedby="!stateOf(r).allowed ? `fb-vf-why-${r.verification_id}` : undefined"
                    @click="approve(r)"
                  >
                    승인
                  </BaseButton>
                  <BaseButton
                    size="sm"
                    weight="outline"
                    intent="danger"
                    :disabled="!stateOf(r).allowed || busy"
                    :title="stateOf(r).reason || undefined"
                    :aria-describedby="!stateOf(r).allowed ? `fb-vf-why-${r.verification_id}` : undefined"
                    @click="rejecting = r.verification_id"
                  >
                    반려
                  </BaseButton>
                </div>
                <p v-if="!stateOf(r).allowed" :id="`fb-vf-why-${r.verification_id}`" class="fb-hint">{{ stateOf(r).reason }}</p>
              </template>
            </td>
          </tr>
        </tbody>
      </table>
      <ReasonBox
        v-if="rejecting"
        :key="rejecting"
        id="fb-vf-reject"
        label="반려 사유"
        confirm-label="반려 확정"
        note="반려는 되돌릴 수 없습니다. 사유가 기록됩니다."
        :busy="busy"
        :error="rejectBanner"
        :reason-error="rejectReasonError"
        @confirm="(reason) => reject(rejecting!, reason)"
        @back="rejecting = null"
      />
    </section>
  </div>
</template>
