<script setup lang="ts">
// @trace FR-AUTH-17 FR-AUTH-08 FR-AUTH-10
// 승인 대기 (SYS_ADMIN, SCR-ACCOUNT-01 above the account list): the platform administrator's queue of non-corporate self declarations
// (BMD-0016) from GET /verifications?status=PENDING (ADR-0170 #2). Approve; reject with a required reason. The requester cannot decide
// his own request (AF-03: disabled with the reason, the server answers 403 too). Shown only to the platform administrator
// (/auth/me primary_role_code); the API judges again. No identifier of any kind is shown: a self declaration stores none.
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { decideVerification, listPendingVerifications } from '../api'
import { PASSWORD_CHANGE_PATH, decideState, describeError, verificationTypeLabel } from '../rules'
import type { VerificationItem } from '../types'
import ReasonBox from './ReasonBox.vue'

const props = defineProps<{ myAppUserId: string }>()
const emit = defineEmits<{ changed: []; status: [message: string] }>()
const router = useRouter()

const rows = ref<VerificationItem[]>([])
const loading = ref(true)
const loadError = ref('')
const rowBanner = ref('')
const busy = ref(false)
const rejecting = ref<string | null>(null)
const rejectBanner = ref('')
const rejectReasonError = ref('')

function failed(e: unknown, known: string[], set: (s: string) => void, setFields?: (f: Record<string, string>) => void) {
  const v = describeError(e, known)
  if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
  setFields?.(v.fields)
  set(v.banner)
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    rows.value = await listPendingVerifications()
  } catch (e) {
    failed(e, [], (s) => (loadError.value = s || '승인 대기 목록을 불러오지 못했습니다.'))
  } finally {
    loading.value = false
  }
}
onMounted(load)

const stateOf = (r: VerificationItem) =>
  decideState({ type: r.verification_type, status: r.verification_status, requestedByMe: r.requested_by !== null && r.requested_by === props.myAppUserId, canVerify: false, platformAdmin: true })

async function approve(r: VerificationItem) {
  rowBanner.value = ''
  busy.value = true
  try {
    await decideVerification(r.verification_id, true)
    emit('changed')
    emit('status', '자기신고를 승인했습니다.')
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
    emit('status', '자기신고를 반려했습니다.')
    await load()
  } catch (e) {
    failed(e, ['reason'], (s) => (rejectBanner.value = s), (f) => (rejectReasonError.value = f.reason ?? ''))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="fb-section" aria-labelledby="fb-queue-title">
    <h2 id="fb-queue-title">승인 대기(시스템 관리자)</h2>
    <p class="fb-hint">비법인 공동영농조직의 대표자 자기신고입니다. 시스템 관리자가 수동으로 승인하거나 반려합니다. 요청자 본인은 처리할 수 없습니다.</p>
    <BaseBanner v-if="loadError" tone="danger">
      <p>{{ loadError }}</p>
      <BaseButton weight="outline" size="sm" @click="load">다시 시도</BaseButton>
    </BaseBanner>
    <p v-else-if="loading" class="fb-hint" aria-busy="true">불러오는 중입니다.</p>
    <p v-else-if="rows.length === 0" class="fb-hint">승인 대기 중인 자기신고가 없습니다.</p>
    <BaseBanner v-if="rowBanner" tone="danger">{{ rowBanner }}</BaseBanner>
    <table v-if="rows.length > 0" class="fb-table" aria-label="승인 대기 목록">
      <thead>
        <tr>
          <th scope="col">영농경영체명</th>
          <th scope="col">검증 유형</th>
          <th scope="col">요청자</th>
          <th scope="col">요청일</th>
          <th scope="col">처리</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in rows" :key="r.verification_id">
          <td data-label="영농경영체명">{{ r.business_name ?? '-' }}</td>
          <td data-label="검증 유형">{{ verificationTypeLabel(r.verification_type) }}</td>
          <td data-label="요청자">{{ r.requested_by_user_id ?? '-' }}</td>
          <td data-label="요청일">{{ r.requested_at ? r.requested_at.slice(0, 10) : '-' }}</td>
          <td data-label="처리">
            <div class="fb-actions">
              <BaseButton
                size="sm"
                :disabled="!stateOf(r).allowed || busy"
                :title="stateOf(r).reason || undefined"
                :aria-describedby="!stateOf(r).allowed ? `fb-q-why-${r.verification_id}` : undefined"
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
                :aria-describedby="!stateOf(r).allowed ? `fb-q-why-${r.verification_id}` : undefined"
                @click="rejecting = r.verification_id"
              >
                반려
              </BaseButton>
            </div>
            <p v-if="!stateOf(r).allowed" :id="`fb-q-why-${r.verification_id}`" class="fb-hint">{{ stateOf(r).reason }}</p>
          </td>
        </tr>
      </tbody>
    </table>
    <ReasonBox
      v-if="rejecting"
      :key="rejecting"
      id="fb-queue-reject"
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
</template>
