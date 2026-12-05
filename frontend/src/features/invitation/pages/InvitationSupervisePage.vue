<script setup lang="ts">
// @trace FR-AUTH-11
// SCR-ACCOUNT-04 (PC) 초대 현황 감독 (DOM-19, ADR-0117): SYS_ADMIN reads the invitations of every account, read only (no
// send, cancel, accept or decline; 수락·거절 belong to the invitee's own card). Left list, right detail panel (ADR-0115).
// Filter: 영농경영계정명, 휴대폰번호 (client side over the loaded rows). The role gate is in routes.ts (no permission code
// exists for it). The spec says GET /farm-businesses/{id}/invitations is "extended to all accounts"; the backend still answers
// 403 to SYS_ADMIN (ACCOUNT_INVITE is not seeded for the role, PD-106 #2), so this screen then explains it. MOCK-tested only.
import { computed, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import { isApiError } from '@/api'
import { listAccounts, listInvitations } from '../api'
import { STATUS_LABEL, filterSupervision, formatDateTime, roleLabel, type SupervisedRow } from '../rules'
import '../invitation.css'

const rows = ref<SupervisedRow[]>([])
const loading = ref(true)
const loadError = ref('')
const partial = ref('')
const filter = ref({ name: '', phone: '' })
const applied = ref({ name: '', phone: '' })
const selectedId = ref<string | null>(null)

const NO_PERMISSION = '초대 현황을 조회할 권한이 없습니다. 서버가 시스템관리자의 전체 초대 조회를 아직 허용하지 않습니다.'
const visible = computed(() => filterSupervision(rows.value, applied.value))
const selected = computed(() => rows.value.find((r) => r.invitation_id === selectedId.value) ?? null)

async function load() {
  loading.value = true
  loadError.value = ''
  partial.value = ''
  try {
    const accounts = await listAccounts()
    const settled = await Promise.allSettled(accounts.map((a) => listInvitations(a.farm_business_id)))
    const out: SupervisedRow[] = []
    let denied = 0
    let failed = 0
    settled.forEach((s, idx) => {
      if (s.status === 'fulfilled') out.push(...s.value.map((i) => ({ ...i, business_name: accounts[idx].business_name })))
      else if (isApiError(s.reason) && s.reason.status === 403) denied += 1
      else failed += 1
    })
    rows.value = out.sort((a, b) => b.invited_at.localeCompare(a.invited_at))
    if (accounts.length > 0 && denied === accounts.length) loadError.value = NO_PERMISSION
    else if (denied + failed > 0) partial.value = `일부 계정(${denied + failed}곳)의 초대를 조회하지 못했습니다.`
  } catch (e) {
    loadError.value = isApiError(e) && e.status === 403 ? NO_PERMISSION : '초대 현황을 불러오지 못했습니다. 네트워크 상태를 확인한 뒤 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}
void load()

function applyFilter() {
  applied.value = { ...filter.value }
}
function resetFilter() {
  filter.value = { name: '', phone: '' }
  applyFilter()
}
</script>

<template>
  <div class="inv-page">
    <h1>초대 현황 감독</h1>
    <p class="inv-lead">시스템관리자용 읽기 전용 화면입니다. 초대의 수락·거절·취소는 하지 않습니다.</p>
    <BaseBanner v-if="loadError" tone="danger">
      <p>{{ loadError }}</p>
      <BaseButton weight="outline" size="sm" @click="load">다시 시도</BaseButton>
    </BaseBanner>
    <BaseBanner v-if="partial" tone="warning">{{ partial }}</BaseBanner>

    <form class="inv-filter" aria-label="초대 조회 조건" @submit.prevent="applyFilter">
      <BaseInput id="sup-name" v-model="filter.name" label="영농경영계정명" autocomplete="off" />
      <BaseInput id="sup-phone" v-model="filter.phone" label="휴대폰번호" autocomplete="off" inputmode="numeric" />
      <div class="inv-actions">
        <BaseButton type="submit">조회</BaseButton>
        <BaseButton weight="outline" @click="resetFilter">초기화</BaseButton>
      </div>
    </form>

    <div class="inv-split">
      <section class="inv-list" aria-label="초대 목록">
        <p v-if="loading" class="inv-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="visible.length === 0 && !loadError" class="inv-empty">조건에 맞는 초대가 없습니다.</p>
        <table v-else-if="visible.length > 0" class="inv-table">
          <thead>
            <tr>
              <th scope="col">영농경영계정명</th>
              <th scope="col">휴대폰번호</th>
              <th scope="col">부여 역할</th>
              <th scope="col">상태</th>
              <th scope="col">초대일자</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in visible" :key="r.invitation_id" :class="{ 'is-selected': r.invitation_id === selectedId }">
              <td data-label="영농경영계정명">{{ r.business_name }}</td>
              <td data-label="휴대폰번호">
                <button type="button" class="inv-link" :aria-current="r.invitation_id === selectedId ? 'true' : undefined" @click="selectedId = r.invitation_id">{{ r.invited_phone_number }}</button>
              </td>
              <td data-label="부여 역할">{{ roleLabel(r.invited_role_code) }}</td>
              <td data-label="상태">
                <span class="inv-badge" :class="{ 'inv-badge--pending': r.status === 'PENDING' }">{{ STATUS_LABEL[r.status] }}</span>
              </td>
              <td data-label="초대일자">{{ formatDateTime(r.invited_at) }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="selected" class="inv-panel" aria-label="초대 상세 보기">
        <h2>{{ selected.invited_phone_number }}</h2>
        <dl class="inv-dl">
          <dt>영농경영계정명</dt>
          <dd>{{ selected.business_name }}</dd>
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
        </dl>
      </section>
    </div>
  </div>
</template>
