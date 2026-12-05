<script setup lang="ts">
// @trace FR-AUTH-06 FR-AUTH-07 FR-AUTH-09 FR-AUTH-15 FR-AUTH-23
// 계정 정보 tab of SCR-ACCOUNT-01: the account (type, representative, verification status), my roles in it (one row per role, never
// merged), the information edit (ACCOUNT_MANAGE, reason required, optimistic lock), the owner hand-over (current representative only,
// ADR-0094) and the prep -> formal conversion (ACCOUNT_CONVERT, irreversible). A role without a permission does not see the action;
// an action that is only unavailable in this state stays visible but disabled with its reason (ADR-0057/0061).
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import type { Membership } from '@/shell/me'
import { convertFarm, patchFarm } from '../api'
import {
  FORMAL_TYPES,
  PASSWORD_CHANGE_PATH,
  PREP_TYPE,
  buildPatchBody,
  buildTransferBody,
  businessTypeLabel,
  convertState,
  describeError,
  roleLabel,
  transferState,
  validateBusinessName,
  validateLoginId,
  validateReason,
  verificationStatusLabel,
} from '../rules'
import type { FarmBusiness } from '../types'
import SelectField from './SelectField.vue'

const props = defineProps<{
  farm: FarmBusiness
  canManage: boolean
  canConvert: boolean
  myLoginId: string
  myRoles: Membership[]
  /** ACCOUNT_MANAGE without AUTH_ROLE_GRANT (ACCOUNT_MANAGER): the member list is not available to this role (ADR-0170 #1, PD). */
  membersHidden?: boolean
}>()
const emit = defineEmits<{ updated: [farm: FarmBusiness]; status: [message: string] }>()
const router = useRouter()

const busy = ref(false)
const edit = reactive({ name: props.farm.business_name, reason: '' })
const editTouched = ref(false)
const editBanner = ref('')
const editFieldErrors = ref<Record<string, string>>({})
const transfer = reactive({ login: '', reason: '' })
const transferTouched = ref(false)
const transferBanner = ref('')
const transferFieldErrors = ref<Record<string, string>>({})
const convertType = ref('')
const convertOpen = ref(false)
const convertBanner = ref('')

watch(
  () => [props.farm.farm_business_id, props.farm.updated_at] as const,
  (now, before) => {
    edit.name = props.farm.business_name
    if (!before || now[0] !== before[0]) {
      edit.reason = ''
      editTouched.value = false
      editBanner.value = ''
      editFieldErrors.value = {}
      transfer.login = ''
      transfer.reason = ''
      transferTouched.value = false
      transferBanner.value = ''
      transferFieldErrors.value = {}
      convertType.value = ''
      convertOpen.value = false
      convertBanner.value = ''
    }
  },
)

const isRepresentative = computed(() => props.farm.representative.user_id !== null && props.farm.representative.user_id === props.myLoginId)
const tState = computed(() => transferState({ canManage: props.canManage, isRepresentative: isRepresentative.value }))
const cState = computed(() => convertState(props.farm.business_type, props.canConvert))
const isPrep = computed(() => props.farm.business_type === PREP_TYPE)
const formalOptions = FORMAL_TYPES.map((t) => ({ value: t.value, label: t.label }))

const nameError = computed(() => (editTouched.value ? validateBusinessName(edit.name) : '') || editFieldErrors.value.business_name || '')
const unchanged = computed(() => edit.name.trim() === props.farm.business_name)
const reasonErr = computed(() => (editTouched.value && !unchanged.value ? validateReason(edit.reason, '변경 사유') : '') || editFieldErrors.value.reason || '')
const tLoginErr = computed(() => (transferTouched.value ? validateLoginId(transfer.login) : '') || transferFieldErrors.value.representative_user_id || '')
const tReasonErr = computed(() => (transferTouched.value ? validateReason(transfer.reason, '이양 사유') : '') || transferFieldErrors.value.reason || '')

function failed(e: unknown, known: string[], setBanner: (s: string) => void, setFields: (f: Record<string, string>) => void) {
  const v = describeError(e, known)
  if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
  setFields(v.fields)
  setBanner(v.banner)
}

async function save() {
  editTouched.value = true
  editBanner.value = ''
  editFieldErrors.value = {}
  if (validateBusinessName(edit.name) !== '') return
  if (unchanged.value) {
    editBanner.value = '변경된 내용이 없습니다.'
    return
  }
  if (validateReason(edit.reason, '변경 사유') !== '') return
  const body = buildPatchBody(props.farm, { business_name: edit.name, reason: edit.reason })
  if (!body) return
  busy.value = true
  try {
    const next = await patchFarm(props.farm.farm_business_id, body)
    edit.reason = ''
    editTouched.value = false
    emit('updated', next)
    emit('status', '계정 정보를 저장했습니다.')
  } catch (e) {
    failed(e, ['business_name', 'reason'], (s) => (editBanner.value = s), (f) => (editFieldErrors.value = f))
  } finally {
    busy.value = false
  }
}

async function handOver() {
  transferTouched.value = true
  transferBanner.value = ''
  transferFieldErrors.value = {}
  if (validateLoginId(transfer.login) !== '' || validateReason(transfer.reason, '이양 사유') !== '') return
  busy.value = true
  try {
    const next = await patchFarm(props.farm.farm_business_id, buildTransferBody(transfer.login, transfer.reason, props.farm.updated_at))
    transfer.login = ''
    transfer.reason = ''
    transferTouched.value = false
    emit('updated', next)
    emit('status', '대표자를 이양했습니다.')
  } catch (e) {
    failed(e, ['representative_user_id', 'reason'], (s) => (transferBanner.value = s), (f) => (transferFieldErrors.value = f))
  } finally {
    busy.value = false
  }
}

async function convert() {
  if (!convertType.value) return
  busy.value = true
  convertBanner.value = ''
  try {
    const next = await convertFarm(props.farm.farm_business_id, { business_type: convertType.value })
    convertOpen.value = false
    convertType.value = ''
    emit('updated', next)
    emit('status', '정식 계정으로 전환했습니다. 이제 판매·정산 등 운영 기능을 사용할 수 있습니다.')
  } catch (e) {
    failed(e, [], (s) => (convertBanner.value = s), () => undefined)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="fb-tabpanel">
    <dl class="fb-dl">
      <dt>경영체 유형</dt>
      <dd>{{ businessTypeLabel(farm.business_type) }}</dd>
      <dt>대표자</dt>
      <dd>
        {{ farm.representative.username ?? '-' }}
        <span v-if="farm.representative.user_id" class="fb-hint">({{ farm.representative.user_id }})</span>
      </dd>
      <dt>검증 상태</dt>
      <dd>{{ verificationStatusLabel(farm.verification_status) }}</dd>
    </dl>

    <p v-if="isPrep" class="fb-notice">귀농·창농 준비 계정입니다. 판매·정산·회계확정 등 운영 기능은 정식 계정으로 전환한 뒤에 사용할 수 있고, 계획·시뮬레이션 기능은 지금도 사용할 수 있습니다.</p>
    <p v-if="farm.verification_status === 'PENDING'" class="fb-notice">검증 승인 대기 중입니다. 승인 결과를 확인한 뒤 계정 정보를 수정하는 것을 권장합니다.</p>

    <section class="fb-section" aria-labelledby="fb-myroles">
      <h3 id="fb-myroles">내 소속 역할</h3>
      <ul v-if="myRoles.length > 0" class="fb-list" aria-label="내 소속 역할">
        <li v-for="m in myRoles" :key="m.role_code">
          <span>{{ roleLabel(m.role_code) }}</span>
          <span class="fb-hint">{{ m.data_scope }}</span>
        </li>
      </ul>
      <p v-else class="fb-hint">이 계정에 소속된 역할이 없습니다(시스템 관리자 전역 조회).</p>
      <p v-if="membersHidden" class="fb-hint">구성원·역할 목록은 역할 부여 권한(농장주)이 있는 사용자만 볼 수 있습니다. 목록이 필요하면 농장주에게 요청해 주세요.</p>
    </section>

    <section class="fb-section" aria-labelledby="fb-edit">
      <h3 id="fb-edit">계정 정보</h3>
      <form v-if="canManage" class="fb-form" novalidate @submit.prevent="save">
        <BaseInput id="fb-edit-name" v-model="edit.name" label="영농경영체명" required :state="nameError ? 'error' : 'default'" :error-message="nameError" autocomplete="off" :maxlength="200" />
        <div class="form-field">
          <label class="form-label form-label--required" for="fb-edit-reason">변경 사유</label>
          <textarea
            id="fb-edit-reason"
            v-model="edit.reason"
            class="form-control"
            :class="{ 'is-error': !!reasonErr }"
            rows="2"
            aria-required="true"
            :aria-invalid="reasonErr ? 'true' : undefined"
            :aria-describedby="reasonErr ? 'fb-edit-reason-error' : undefined"
          />
          <p v-if="reasonErr" id="fb-edit-reason-error" class="form-error-msg">{{ reasonErr }}</p>
        </div>
        <BaseBanner v-if="editBanner" tone="danger">{{ editBanner }}</BaseBanner>
        <div class="fb-actions fb-actions--end"><BaseButton type="submit" :loading="busy">계정 정보 저장</BaseButton></div>
      </form>
      <p v-else class="fb-notice">읽기 전용입니다. 계정 정보를 수정하려면 ACCOUNT_MANAGE 권한(농장주·회계담당자)이 필요합니다.</p>
    </section>

    <section v-if="tState.visible" class="fb-section" aria-labelledby="fb-transfer">
      <h3 id="fb-transfer">대표자 이양</h3>
      <form class="fb-form" novalidate @submit.prevent="handOver">
        <BaseInput
          id="fb-transfer-login"
          v-model="transfer.login"
          label="새 대표자 ID"
          required
          :state="!tState.enabled ? 'disabled' : tLoginErr ? 'error' : 'default'"
          :error-message="tLoginErr"
          helper-text="이 계정의 활성 FARM_OWNER 구성원의 사용자 ID(로그인 ID)입니다."
          autocomplete="off"
          :maxlength="20"
        />
        <div class="form-field">
          <label class="form-label form-label--required" for="fb-transfer-reason">이양 사유</label>
          <textarea
            id="fb-transfer-reason"
            v-model="transfer.reason"
            class="form-control"
            :class="{ 'is-error': !!tReasonErr }"
            rows="2"
            aria-required="true"
            :disabled="!tState.enabled"
            :aria-invalid="tReasonErr ? 'true' : undefined"
            :aria-describedby="tReasonErr ? 'fb-transfer-reason-error' : undefined"
          />
          <p v-if="tReasonErr" id="fb-transfer-reason-error" class="form-error-msg">{{ tReasonErr }}</p>
        </div>
        <BaseBanner v-if="transferBanner" tone="danger">{{ transferBanner }}</BaseBanner>
        <p v-if="!tState.enabled" id="fb-transfer-hint" class="fb-hint">{{ tState.reason }}</p>
        <div class="fb-actions fb-actions--end">
          <BaseButton
            type="submit"
            weight="outline"
            :disabled="!tState.enabled"
            :loading="busy"
            :title="!tState.enabled ? tState.reason : undefined"
            :aria-describedby="!tState.enabled ? 'fb-transfer-hint' : undefined"
          >
            대표자 이양
          </BaseButton>
        </div>
      </form>
    </section>

    <section v-if="cState.visible" class="fb-section" aria-labelledby="fb-convert">
      <h3 id="fb-convert">정식 계정 전환</h3>
      <SelectField
        id="fb-convert-type"
        v-model="convertType"
        label="전환할 경영체 유형"
        placeholder="유형 선택"
        :options="formalOptions"
        :helper-text="isPrep ? '준비 계정은 정식 유형 중 하나로 한 번만 전환할 수 있고, 전환 후에는 되돌릴 수 없습니다.' : undefined"
        @update:model-value="convertOpen = false"
      />
      <p v-if="isPrep && farm.verification_status !== 'APPROVED'" class="fb-hint">자격 검증이 아직 승인되지 않았습니다. 전환하기 전에 농업경영체 등록 완료를 확인해 주세요.</p>
      <p v-if="!cState.enabled" id="fb-convert-hint" class="fb-hint">{{ cState.reason }}</p>
      <div class="fb-actions">
        <BaseButton
          weight="outline"
          :disabled="!cState.enabled || convertType === ''"
          :title="!cState.enabled ? cState.reason : undefined"
          :aria-describedby="!cState.enabled ? 'fb-convert-hint' : undefined"
          :aria-expanded="cState.enabled ? (convertOpen ? 'true' : 'false') : undefined"
          @click="convertOpen = true"
        >
          정식 계정 전환
        </BaseButton>
      </div>
      <div v-if="convertOpen && cState.enabled" class="fb-inline">
        <p class="fb-hint">선택한 유형({{ businessTypeLabel(convertType) }})으로 전환합니다. 전환은 한 번뿐이며 되돌릴 수 없습니다.</p>
        <BaseBanner v-if="convertBanner" tone="danger">{{ convertBanner }}</BaseBanner>
        <div class="fb-actions fb-actions--end">
          <button type="button" class="btn btn--outline btn--neutral btn--lg" @click="convertOpen = false">돌아가기</button>
          <button type="button" class="btn btn--filled btn--lg" :disabled="busy" @click="convert">전환 확정</button>
        </div>
      </div>
    </section>
  </div>
</template>

<style>
.fb-tabpanel,
.fb-form {
  display: grid;
  gap: var(--space-3);
}
</style>
