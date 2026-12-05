<script setup lang="ts">
// @trace FR-AUTH-11 FR-AUTH-24
// SCR-ACCOUNT-03 사용자 초대 관리 (PC, DOM-19). Spec: screen design Core v1.33 + API Core v1.26 section 14, ADR-0115 pattern:
// 좌(보낸 초대 목록)·우(상세 패널), no row buttons (every action lives in the panel). Two-step send (ADR-0117): the list header's
// '초대 생성' only opens a blank form; '초대 보내기' in the panel saves and sends. '초대 취소' (회수): 대기 상태만, 사유 필수.
// Roles: ACCOUNT_INVITE enters (route guard); the role choices are capped by the inviter's own reach (ADR-0169 #3) and the
// server decides again. A resource the user may not act on stays visible but disabled with its reason (ADR-0061).
// No price/payment/profit data exists on this screen.
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { useAccessStore } from '@/shell/access'
import ReasonBox from '../components/ReasonBox.vue'
import SelectField from '../components/SelectField.vue'
import { cancelInvitation, listInvitations, sendInvitation } from '../api'
import { PASSWORD_CHANGE_PATH, describeCancelError, describeSendError } from '../errors'
import { STATUS_LABEL, buildSendBody, canCancel, formatDateTime, invitableRoles, roleLabel, validatePhone } from '../rules'
import type { Invitation } from '../types'
import '../invitation.css'

const access = useAccessStore()
const router = useRouter()
const items = ref<Invitation[]>([])
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const selectedId = ref<string | null>(null)
const panel = ref<'none' | 'view' | 'create'>('none')
const cancelOpen = ref(false)
const busy = ref(false)
const form = reactive({ phone: '', role: '' })
const touched = ref(false)
const fieldErrors = ref<Record<string, string>>({})
const banner = ref('')
const cancelBanner = ref('')
const cancelReasonError = ref('')
const panelRef = ref<HTMLElement | null>(null)

const farmId = computed(() => access.activeFarmId)
const farmName = computed(() => access.activeFarm?.farm_name ?? '')
const myId = computed(() => access.me?.user.app_user_id ?? null)
const roleChoices = computed(() => invitableRoles(access.activeRoles).map((value) => ({ value, label: roleLabel(value) })))
const selected = computed(() => items.value.find((i) => i.invitation_id === selectedId.value) ?? null)
const cancelState = computed(() => (selected.value ? canCancel(selected.value, myId.value) : { allowed: false, reason: '' }))
const formComplete = computed(() => form.phone.trim() !== '' && form.role !== '')
const phoneError = computed(() => (touched.value ? validatePhone(form.phone) : '') || fieldErrors.value.invited_phone_number || '')
const roleError = computed(() => (touched.value && form.role === '' ? '부여 역할을 선택해 주세요.' : '') || fieldErrors.value.invited_role_code || '')
/** The link the invitee opens (no received-invitation list exists, PD-106 #3). */
const linkOf = (i: Invitation) => `${window.location.origin}/invitations/${i.invitation_id}`

let loadToken = 0
async function load() {
  const farm = farmId.value
  if (!farm) return
  const mine = ++loadToken
  loading.value = true
  loadError.value = ''
  try {
    const list = await listInvitations(farm)
    if (mine !== loadToken) return
    items.value = list
    if (selectedId.value && !list.some((i) => i.invitation_id === selectedId.value) && panel.value === 'view') {
      selectedId.value = null
      panel.value = 'none'
    }
  } catch (e) {
    if (mine === loadToken) {
      const v = describeSendError(e)
      if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
      else loadError.value = v.banner || '초대 목록을 불러오지 못했습니다.'
    }
  } finally {
    if (mine === loadToken) loading.value = false
  }
}
watch(
  farmId,
  () => {
    selectedId.value = null
    panel.value = 'none'
    void load()
  },
  { immediate: true },
)

async function focusHeading() {
  await nextTick()
  panelRef.value?.querySelector<HTMLElement>('[data-panel-heading]')?.focus()
}
function resetForm() {
  form.phone = ''
  form.role = ''
  touched.value = false
  fieldErrors.value = {}
  banner.value = ''
}
function resetCancel() {
  cancelOpen.value = false
  cancelBanner.value = ''
  cancelReasonError.value = ''
}
/** '초대 생성': only opens the blank form (no API call, ADR-0117). */
function startCreate() {
  status.value = ''
  resetCancel()
  resetForm()
  panel.value = 'create'
  void focusHeading()
}
function closeForm() {
  panel.value = selected.value ? 'view' : 'none'
  resetForm()
}
function select(i: Invitation) {
  status.value = ''
  resetCancel()
  selectedId.value = i.invitation_id
  panel.value = 'view'
  void focusHeading()
}

/** '초대 보내기': the real save and send. */
async function submit() {
  const farm = farmId.value
  if (!farm) return
  touched.value = true
  fieldErrors.value = {}
  banner.value = ''
  if (validatePhone(form.phone) !== '' || form.role === '') return
  busy.value = true
  try {
    const created = await sendInvitation(farm, buildSendBody(form.phone, form.role))
    status.value = '초대를 보냈습니다. 초대 링크를 받는 분께 전달해 주세요.'
    resetForm()
    await load()
    selectedId.value = created.invitation_id
    panel.value = 'view'
    void focusHeading()
  } catch (e) {
    const v = describeSendError(e)
    if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
    fieldErrors.value = v.fields
    banner.value = v.banner
  } finally {
    busy.value = false
  }
}

async function confirmCancel(reason: string) {
  if (!selected.value) return
  busy.value = true
  cancelBanner.value = ''
  cancelReasonError.value = ''
  try {
    await cancelInvitation(selected.value.invitation_id, reason)
    status.value = '초대를 취소했습니다.'
    resetCancel()
    await load()
  } catch (e) {
    const v = describeCancelError(e)
    if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
    cancelReasonError.value = v.fields.reason ?? ''
    cancelBanner.value = v.banner
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="inv-page">
    <h1>사용자 초대</h1>
    <p class="inv-lead">휴대폰번호와 역할로 새 사용자를 초대하고, 보낸 초대의 상태를 관리합니다. 초대는 보낸 날부터 6일 안에 수락해야 합니다.</p>
    <p v-if="status" class="inv-status" role="status">{{ status }}</p>
    <BaseBanner v-if="loadError" tone="danger">
      <p>{{ loadError }}</p>
      <BaseButton weight="outline" size="sm" @click="load">다시 시도</BaseButton>
    </BaseBanner>

    <div class="inv-split">
      <section class="inv-list" aria-label="보낸 초대 목록">
        <div class="inv-list__bar">
          <span class="inv-hint">{{ items.length }}건</span>
          <div class="inv-actions">
            <BaseButton @click="startCreate">초대 생성</BaseButton>
          </div>
        </div>

        <p v-if="loading" class="inv-empty" aria-busy="true">불러오는 중입니다.</p>
        <div v-else-if="items.length === 0 && !loadError" class="inv-empty">
          <p>보낸 초대가 없습니다.</p>
          <BaseButton v-if="panel !== 'create'" weight="outline" @click="startCreate">초대 보내기</BaseButton>
        </div>
        <table v-else-if="items.length > 0" class="inv-table">
          <thead>
            <tr>
              <th scope="col">초대일자</th>
              <th scope="col">휴대폰번호</th>
              <th scope="col">부여 역할</th>
              <th scope="col">상태</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="i in items" :key="i.invitation_id" :class="{ 'is-selected': i.invitation_id === selectedId }">
              <td data-label="초대일자">{{ formatDateTime(i.invited_at) }}</td>
              <td data-label="휴대폰번호">
                <button type="button" class="inv-link" :aria-current="i.invitation_id === selectedId ? 'true' : undefined" @click="select(i)">{{ i.invited_phone_number }}</button>
              </td>
              <td data-label="부여 역할">{{ roleLabel(i.invited_role_code) }}</td>
              <td data-label="상태">
                <span class="inv-badge" :class="{ 'inv-badge--pending': i.status === 'PENDING' }">{{ STATUS_LABEL[i.status] }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="panel !== 'none'" ref="panelRef" class="inv-panel" :aria-label="panel === 'create' ? '초대 작성' : '초대 상세'">
        <form v-if="panel === 'create'" class="inv-form" novalidate @submit.prevent="submit">
          <h2 tabindex="-1" data-panel-heading>초대 작성</h2>
          <BaseInput id="inv-business" :model-value="farmName" label="영농경영체명" state="readonly" />
          <BaseInput
            id="inv-phone"
            v-model="form.phone"
            label="초대 휴대폰번호"
            required
            :state="phoneError ? 'error' : 'default'"
            :error-message="phoneError"
            helper-text="010-XXXX-XXXX 형식. 초대받는 분이 이 번호를 인증한 계정으로 로그인해야 수락할 수 있습니다."
            autocomplete="off"
            inputmode="numeric"
            :maxlength="13"
          />
          <SelectField id="inv-role" v-model="form.role" label="부여 역할" required placeholder="역할 선택" :options="roleChoices" :error-message="roleError" />
          <BaseInput id="inv-at" model-value="" label="초대일자" state="readonly" helper-text="'초대 보내기'를 누르면 서버가 발송 시각을 기록합니다." />
          <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
          <p v-if="!formComplete" id="inv-send-hint" class="inv-hint">휴대폰번호와 부여 역할을 모두 입력하면 보낼 수 있습니다.</p>
          <div class="inv-actions inv-actions--end">
            <BaseButton weight="outline" @click="closeForm">돌아가기</BaseButton>
            <BaseButton type="submit" :disabled="!formComplete" :loading="busy" :aria-describedby="!formComplete ? 'inv-send-hint' : undefined">초대 보내기</BaseButton>
          </div>
        </form>

        <template v-else-if="selected">
          <h2 tabindex="-1" data-panel-heading>{{ selected.invited_phone_number }}</h2>
          <dl class="inv-dl">
            <dt>영농경영체명</dt>
            <dd>{{ farmName }}</dd>
            <dt>휴대폰번호</dt>
            <dd>{{ selected.invited_phone_number }}</dd>
            <dt>부여 역할</dt>
            <dd>{{ roleLabel(selected.invited_role_code) }}</dd>
            <dt>상태</dt>
            <dd>{{ STATUS_LABEL[selected.status] }}</dd>
            <dt>초대일자</dt>
            <dd>{{ formatDateTime(selected.invited_at) }}</dd>
            <dt>만료일</dt>
            <dd>{{ formatDateTime(selected.expires_at) }}</dd>
            <template v-if="selected.responded_at">
              <dt>처리일시</dt>
              <dd>{{ formatDateTime(selected.responded_at) }}</dd>
            </template>
            <template v-if="selected.status === 'PENDING'">
              <dt>초대 링크</dt>
              <dd>
                <code>{{ linkOf(selected) }}</code>
              </dd>
            </template>
          </dl>
          <p v-if="selected.status === 'PENDING'" class="inv-hint">이 링크를 초대받는 분께 전달해 주세요. 받는 분은 로그인 후 링크에서 수락 또는 거절합니다.</p>

          <div class="inv-actions">
            <BaseButton
              weight="outline"
              intent="danger"
              :disabled="!cancelState.allowed"
              :title="!cancelState.allowed ? cancelState.reason : undefined"
              :aria-describedby="!cancelState.allowed ? 'inv-cancel-hint' : undefined"
              :aria-expanded="cancelState.allowed ? (cancelOpen ? 'true' : 'false') : undefined"
              @click="cancelOpen = !cancelOpen"
            >
              초대 취소
            </BaseButton>
          </div>
          <p v-if="!cancelState.allowed" id="inv-cancel-hint" class="inv-hint">{{ cancelState.reason }}</p>

          <ReasonBox
            v-if="cancelOpen && cancelState.allowed"
            :key="`cancel-${selected.invitation_id}`"
            id="inv-cancel-reason"
            label="취소 사유"
            confirm-label="초대 취소 확정"
            required
            note="초대 취소는 삭제가 아닙니다. 사유가 기록되고, 받는 분은 더 이상 수락할 수 없습니다."
            :busy="busy"
            :error="cancelBanner"
            :reason-error="cancelReasonError"
            @confirm="confirmCancel"
            @back="resetCancel"
          />
        </template>
      </section>
    </div>
  </div>
</template>
