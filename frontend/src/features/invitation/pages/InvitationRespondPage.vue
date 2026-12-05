<script setup lang="ts">
// @trace FR-AUTH-11
// SCR-ACCOUNT-04 초대 수락·거절 (모바일 레이아웃 겸용, DOM-19). Spec: screen design Core v1.33 + API Core v1.26 section 14,
// ADR-0071 (decline, reason optional) / ADR-0072 (6-day lazy expiry) / ADR-0117. A centered card without header; 44px targets.
// Entry: the invitation link /invitations/:invitationId (+ login). There is no "received invitations" API and no GET
// /invitations/{id} (PD-106 #3), so the card cannot show the account name or role BEFORE the answer; the accept answer does
// name them. Only the invited person can act (verified phone number, server 403 otherwise). SCR-ACCOUNT-04-M is not built (PD-10).
// After accepting, /auth/me is re-read so the new affiliation is usable at once.
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { useAccessStore } from '@/shell/access'
import ReasonBox from '../components/ReasonBox.vue'
import { acceptInvitation, declineInvitation } from '../api'
import { PASSWORD_CHANGE_PATH, describeRespondError, type RespondErrorView } from '../errors'
import { buildDeclineBody, roleLabel } from '../rules'
import '../invitation.css'

const route = useRoute()
const router = useRouter()
const access = useAccessStore()
const invitationId = computed(() => String(route.params.invitationId ?? ''))

type Phase = 'idle' | 'declining' | 'accepted' | 'declined'
const phase = ref<Phase>('idle')
const busy = ref(false)
const problem = ref<RespondErrorView | null>(null)
const acceptedText = ref('')
const reloadFailed = ref(false)

const finished = computed(() => phase.value === 'accepted' || phase.value === 'declined' || problem.value?.terminal === true)

function fail(e: unknown) {
  const v = describeRespondError(e)
  if (v.kind === 'password_change') {
    void router.push(PASSWORD_CHANGE_PATH)
    return
  }
  problem.value = v
}

async function accept() {
  busy.value = true
  problem.value = null
  try {
    const r = await acceptInvitation(invitationId.value)
    await access.reload()
    reloadFailed.value = access.status !== 'ready'
    access.setActiveFarm(r.farm_business_id)
    const farm = access.farms.find((f) => f.farm_business_id === r.farm_business_id)?.farm_name
    acceptedText.value = `초대를 수락했습니다. ${farm ? `${farm} 계정에 ` : ''}${roleLabel(r.role_code)} 역할로 참여했습니다.`
    phase.value = 'accepted'
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}

async function decline(reason: string) {
  busy.value = true
  problem.value = null
  try {
    await declineInvitation(invitationId.value, buildDeclineBody(reason))
    phase.value = 'declined'
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="inv-respond" id="main-content">
    <section class="inv-card" aria-labelledby="inv-respond-title">
      <h1 id="inv-respond-title">초대 확인</h1>

      <template v-if="phase === 'accepted'">
        <p class="inv-status" role="status">{{ acceptedText }}</p>
        <BaseBanner v-if="reloadFailed" tone="warning">새 소속 정보를 바로 불러오지 못했습니다. 홈으로 이동한 뒤 다시 시도해 주세요.</BaseBanner>
      </template>
      <p v-else-if="phase === 'declined'" class="inv-status" role="status">초대를 거절했습니다. 소속과 역할은 만들어지지 않았습니다.</p>
      <template v-else>
        <p>초대를 받으셨습니다. 수락하면 초대한 영농경영계정에 지정된 역할로 참여합니다.</p>
        <p class="inv-hint">초대받은 분 본인(인증된 휴대폰번호로 가입한 계정)으로 로그인한 경우에만 수락하거나 거절할 수 있습니다. 초대는 보낸 날부터 6일 안에 처리해야 합니다.</p>
      </template>

      <BaseBanner v-if="problem && problem.message" tone="danger">{{ problem.message }}</BaseBanner>

      <template v-if="!finished">
        <div v-if="phase === 'idle'" class="inv-actions">
          <BaseButton :loading="busy" @click="accept">수락</BaseButton>
          <BaseButton weight="outline" :disabled="busy" @click="phase = 'declining'">거절</BaseButton>
        </div>
        <ReasonBox
          v-else-if="phase === 'declining'"
          id="inv-decline-reason"
          label="거절 사유(선택)"
          confirm-label="거절 확정"
          :required="false"
          intent="neutral"
          :busy="busy"
          @confirm="decline"
          @back="phase = 'idle'"
        />
      </template>
      <div v-else class="inv-actions">
        <BaseButton to="/">홈으로 이동</BaseButton>
      </div>
    </section>
  </main>
</template>
