<script setup lang="ts">
// @trace FR-AUTH-16 FR-AUTH-18
// SCR-AUTHROLE-01 역할/권한 관리 (PC) — read-only part of the screen (WO-111): the 7 roles with their Data Scope, the permission
// codes of the selected role ({도메인}_{동작}, ADR-0031/0040) and the 5 Data Scope kinds (ADR-0041). PC standard shell: list (left)
// + detail panel (right). Access: AUTH_ROLE_GRANT (FARM_OWNER, SYS_ADMIN) by the route guard; the API checks again.
// Role grant/revoke on this screen is built by WO-112 (PD-32). Nothing financial is fetched or computed here: only code names.
import { computed, nextTick, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import { useAccessStore } from '@/shell/access'
import '@/features/account/account.css'
import { fetchRolePermissions, fetchRoleScopes, type RolePermission, type RoleScope } from '../api'
import { ROLE_ORDER, SCOPE_ORDER, roleLabel, scopeDescription } from '../labels'

const access = useAccessStore()
const perms = ref<RolePermission[]>([])
const scopes = ref<RoleScope[]>([])
const loading = ref(true)
const loadError = ref('')
const selectedRole = ref<string | null>(null)
const headingRef = ref<HTMLElement | null>(null)

const isSysAdmin = computed(() => access.isPlatformAdmin)
const scopeOf = (role: string) => scopes.value.find((s) => s.role_code === role)?.data_scope_code ?? '-'
const codesOf = (role: string) => perms.value.filter((p) => p.role_code === role).map((p) => p.permission_code).sort()
const rolesOfScope = (scope: string) => ROLE_ORDER.filter((r) => scopeOf(r) === scope).map(roleLabel)

const roles = computed(() => ROLE_ORDER.map((code) => ({ code, label: roleLabel(code), scope: scopeOf(code), count: codesOf(code).length })))
const selected = computed(() => roles.value.find((r) => r.code === selectedRole.value) ?? null)

onMounted(async () => {
  try {
    const farmId = access.activeFarmId
    ;[perms.value, scopes.value] = await Promise.all([fetchRolePermissions(farmId), fetchRoleScopes(farmId)])
  } catch {
    loadError.value = '역할·권한 정보를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
})

async function select(code: string) {
  selectedRole.value = code
  await nextTick()
  headingRef.value?.focus()
}
</script>

<template>
  <div class="acc-page">
    <h1>역할/권한 관리</h1>
    <p class="acc-lead">역할별 권한 코드와 데이터 범위를 확인합니다. 이 화면의 권한·데이터 범위 표는 읽기 전용입니다.</p>
    <p v-if="isSysAdmin" class="acc-lead"><RouterLink to="/admin/users">사용자 계정 조회</RouterLink></p>
    <BaseBanner v-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
    <p v-else-if="loading" class="acc-empty" aria-busy="true">불러오는 중입니다.</p>

    <template v-if="!loadError && !loading">
      <div class="acc-split">
        <section class="acc-list" aria-label="역할 목록">
          <table class="acc-table">
            <thead>
              <tr>
                <th scope="col">역할</th>
                <th scope="col">역할 코드</th>
                <th scope="col">데이터 범위</th>
                <th scope="col">권한 수</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in roles" :key="r.code" :class="{ 'is-selected': r.code === selectedRole }">
                <td data-label="역할">
                  <button type="button" class="acc-link" :aria-current="r.code === selectedRole ? 'true' : undefined" @click="select(r.code)">{{ r.label }}</button>
                </td>
                <td data-label="역할 코드">{{ r.code }}</td>
                <td data-label="데이터 범위">{{ r.scope }}</td>
                <td data-label="권한 수">{{ r.count }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section v-if="selected" class="acc-panel" aria-label="역할 상세">
          <h2 ref="headingRef" tabindex="-1">{{ selected.label }}</h2>
          <dl class="acc-view">
            <dt>역할 코드</dt>
            <dd>{{ selected.code }}</dd>
            <dt>데이터 범위</dt>
            <dd>{{ selected.scope }} ({{ scopeDescription(selected.scope) }})</dd>
          </dl>
          <div class="acc-scroll" tabindex="0" role="region" aria-label="권한 코드 목록">
            <table class="acc-table" aria-label="권한 코드">
              <thead>
                <tr>
                  <th scope="col">권한 코드</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="c in codesOf(selected.code)" :key="c">
                  <td data-label="권한 코드">{{ c }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section class="acc-list" aria-label="데이터 범위 종류">
        <h2>데이터 범위 종류</h2>
        <table class="acc-table">
          <thead>
            <tr>
              <th scope="col">데이터 범위</th>
              <th scope="col">설명</th>
              <th scope="col">적용 역할</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="s in SCOPE_ORDER" :key="s">
              <td data-label="데이터 범위">{{ s }}</td>
              <td data-label="설명">{{ scopeDescription(s) }}</td>
              <td data-label="적용 역할">{{ rolesOfScope(s).join(', ') || '-' }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>
