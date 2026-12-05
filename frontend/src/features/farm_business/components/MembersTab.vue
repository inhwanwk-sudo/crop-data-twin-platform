<script setup lang="ts">
// @trace FR-AUTH-01 FR-AUTH-09 FR-AUTH-28
// 구성원·역할 tab of SCR-ACCOUNT-01 (role grant / revoke of SCR-AUTHROLE-01; AUTH_ROLE_GRANT = FARM_OWNER, SYS_ADMIN). WO-112c: the list is
// GET /farm-businesses/{id}/members (ADR-0170 #1): one line per ROLE ROW (a user with two roles has two lines, never a union), phone
// masked by the server, revoke by `user_farm_role_id`. The grant target is picked from the ACTIVE members (no UUID typing). Revoke needs a
// reason; the representative's FARM_OWNER role and the last owner are refused (409), the text says to hand over first. SYS_ADMIN is
// offered only to a platform administrator. The API judges every call; this tab only guides.
// QA-D-031 / FR-AUTH-28: the farm representative issues a temporary password to an ordinary member of THIS farm (one button per member, on the first
// line of the member). Other owners are disabled with the reason (ADR-0172 #1). The password is shown once in a dialog, kept in this component's
// memory only (cleared on close / farm change / unmount), with NO clipboard copy (ADR-0172 #3, QA-D-039).
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import { issueTemporaryPassword } from '../../account/api'
import AccountDialog from '../../account/components/AccountDialog.vue'
import '../../account/account.css'
import { grantRole, listMembers, revokeRole, roleDataScopes } from '../api'
import { PASSWORD_CHANGE_PATH, TEMP_PASSWORD_CONFIRM, describeError, describeRevokeError, grantableRoles, memberStatusLabel, revokeState, roleLabel, tempPasswordError, tempPasswordState } from '../rules'
import type { FarmBusiness, Member, MemberRole } from '../types'
import ReasonBox from './ReasonBox.vue'
import SelectField from './SelectField.vue'

const props = defineProps<{ farm: FarmBusiness; platformAdmin: boolean; readOnly?: boolean; canIssue?: boolean }>()
const emit = defineEmits<{ status: [message: string] }>()
const router = useRouter()

const form = reactive({ user: '', role: '' })
const touched = ref(false)
const fieldErrors = ref<Record<string, string>>({})
const banner = ref('')
const busy = ref(false)
const members = ref<Member[]>([])
const loading = ref(true)
const loadError = ref('')
const scopes = ref<Record<string, string[]>>({})
const revoking = ref<string | null>(null)
const revokeBanner = ref('')
const revokeReasonError = ref('')
const issueFor = ref<Member | null>(null) // member whose temporary-password confirmation is open
const issueBusy = ref(false)
const issueError = ref('')
const secret = ref('') // the temporary password: memory only, never stored / logged / copied
const secretFor = ref('')

const roleOptions = computed(() => grantableRoles(props.platformAdmin).map((value) => ({ value, label: roleLabel(value) })))
const memberOptions = computed(() => members.value.filter((m) => m.status === 'ACTIVE').map((m) => ({ value: m.app_user_id, label: `${m.display_name} (${m.user_id})` })))
const scopeOf = computed(() => (form.role ? (scopes.value[form.role] ?? []) : []))
const userError = computed(() => (touched.value && form.user === '' ? '역할을 부여할 구성원을 선택해 주세요.' : '') || fieldErrors.value.app_user_id || '')
const roleError = computed(() => (touched.value && form.role === '' ? '부여할 역할을 선택해 주세요.' : '') || fieldErrors.value.role_code || fieldErrors.value.data_scope_code || '')

/** The whole list again after every write: the server is the truth (a role may be refused, merged or already revoked elsewhere). */
let token = 0
async function loadMembers() {
  const mine = ++token
  loading.value = true
  loadError.value = ''
  try {
    const list = await listMembers(props.farm.farm_business_id)
    if (mine === token) members.value = list
  } catch (e) {
    if (mine === token) {
      const v = describeError(e, [])
      if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
      else loadError.value = v.banner || '구성원 목록을 불러오지 못했습니다.'
    }
  } finally {
    if (mine === token) loading.value = false
  }
}
async function loadScopes() {
  try {
    scopes.value = await roleDataScopes(props.farm.farm_business_id)
  } catch {
    scopes.value = {} // the scope text is a convenience; the server fixes the scope of a role anyway
  }
}
onMounted(() => {
  void loadMembers()
  void loadScopes()
})
watch(
  () => props.farm.farm_business_id,
  () => {
    members.value = []
    form.user = ''
    form.role = ''
    touched.value = false
    fieldErrors.value = {}
    banner.value = ''
    revoking.value = null
    closeIssue()
    closeSecret()
    void loadMembers()
    void loadScopes()
  },
)
onBeforeUnmount(() => {
  secret.value = ''
})

function failed(e: unknown, known: string[], setBanner: (s: string) => void, setFields: (f: Record<string, string>) => void, revoke = false) {
  const v = revoke ? describeRevokeError(e) : describeError(e, known)
  if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
  setFields(v.fields)
  setBanner(v.banner)
}

async function grant() {
  touched.value = true
  banner.value = ''
  fieldErrors.value = {}
  if (form.user === '' || form.role === '') return
  busy.value = true
  try {
    const only = scopeOf.value.length === 1 ? { data_scope_code: scopeOf.value[0] } : {}
    await grantRole(form.user, { role_code: form.role, farm_business_id: props.farm.farm_business_id, ...only })
    touched.value = false
    emit('status', '역할을 부여했습니다.')
    await loadMembers()
  } catch (e) {
    failed(e, ['app_user_id', 'role_code', 'data_scope_code'], (s) => (banner.value = s), (f) => (fieldErrors.value = f))
  } finally {
    busy.value = false
  }
}

interface Line {
  member: Member
  role: MemberRole
}
const lines = computed<Line[]>(() => members.value.flatMap((member) => member.roles.map((role) => ({ member, role }))))
const roleless = computed(() => members.value.filter((m) => m.roles.length === 0))
const target = computed(() => lines.value.find((l) => l.role.user_farm_role_id === revoking.value) ?? null)
const when = (iso: string | null) => (iso ? iso.slice(0, 10) : '')

async function revoke(line: Line, reason: string) {
  revokeBanner.value = ''
  revokeReasonError.value = ''
  busy.value = true
  try {
    await revokeRole(line.member.app_user_id, line.role.user_farm_role_id, reason)
    revoking.value = null
    emit('status', '역할을 회수했습니다. 회수 사유와 시각이 감사 기록에 남습니다.')
    await loadMembers()
  } catch (e) {
    failed(e, ['reason'], (s) => (revokeBanner.value = s), (f) => (revokeReasonError.value = f.reason ?? ''), true)
  } finally {
    busy.value = false
  }
}

const issueState = (m: Member) => tempPasswordState({ canIssue: props.canIssue === true, member: m })
/** One button per member: on the member's first role line (members without any role get it on their own line). */
const isFirstLine = (l: Line) => l.member.roles[0]?.user_farm_role_id === l.role.user_farm_role_id
function openIssue(m: Member) {
  issueError.value = ''
  issueFor.value = m
}
function closeIssue() {
  issueFor.value = null
  issueError.value = ''
}
function closeSecret() {
  secret.value = ''
  secretFor.value = ''
}
async function issue() {
  const m = issueFor.value
  if (!m) return
  issueBusy.value = true
  issueError.value = ''
  try {
    secret.value = await issueTemporaryPassword(m.app_user_id)
    secretFor.value = m.user_id
    issueFor.value = null
  } catch (e) {
    const v = tempPasswordError(e)
    if (v.passwordChange) void router.push(PASSWORD_CHANGE_PATH)
    issueFor.value = null
    issueError.value = v.banner
  } finally {
    issueBusy.value = false
  }
}
</script>

<template>
  <div class="fb-tabpanel">
    <section v-if="!readOnly" class="fb-section" aria-labelledby="fb-mem-grant">
      <h3 id="fb-mem-grant">역할 부여</h3>
      <form class="fb-form" novalidate @submit.prevent="grant">
        <SelectField
          id="fb-mem-user"
          v-model="form.user"
          label="대상 구성원"
          required
          placeholder="구성원 선택"
          :options="memberOptions"
          :error-message="userError"
          helper-text="이 계정의 활동 중인 구성원만 선택할 수 있습니다."
        />
        <SelectField id="fb-mem-role" v-model="form.role" label="부여할 역할" required placeholder="역할 선택" :options="roleOptions" :error-message="roleError" />
        <p v-if="scopeOf.length > 0" class="fb-hint">데이터 범위: {{ scopeOf.join(', ') }}</p>
        <BaseBanner v-if="banner" tone="danger">{{ banner }}</BaseBanner>
        <div class="fb-actions fb-actions--end"><BaseButton type="submit" :loading="busy">역할 부여</BaseButton></div>
      </form>
    </section>

    <section class="fb-section" aria-labelledby="fb-mem-list">
      <h3 id="fb-mem-list">구성원·역할 목록</h3>
      <p v-if="readOnly" class="fb-notice">시스템 관리자는 소속되지 않은 계정의 구성원·역할을 읽기 전용으로 봅니다. 역할 부여·회수는 그 계정의 농장주가 합니다.</p>
      <p class="fb-hint">한 사용자의 여러 역할은 역할별로 따로 표시됩니다. 전화번호는 일부가 가려져 표시됩니다.</p>
      <BaseBanner v-if="loadError" tone="danger">
        <p>{{ loadError }}</p>
        <BaseButton weight="outline" size="sm" @click="loadMembers">다시 시도</BaseButton>
      </BaseBanner>
      <p v-else-if="loading" class="fb-hint" aria-busy="true">불러오는 중입니다.</p>
      <p v-else-if="members.length === 0" class="fb-hint">이 계정에 구성원이 없습니다.</p>
      <template v-else>
        <ul v-if="lines.length > 0" class="fb-list" aria-label="구성원·역할 목록">
          <li v-for="l in lines" :key="l.role.user_farm_role_id">
            <span>
              {{ l.member.display_name }}
              <span class="fb-hint">({{ l.member.user_id }}{{ l.member.phone_number ? ` · ${l.member.phone_number}` : '' }})</span>
              · {{ roleLabel(l.role.role_code) }}
              <span class="fb-hint"
                >· {{ l.role.status === 'REVOKED' ? '회수됨' : '부여됨' }}{{ when(l.role.granted_at) ? ` · ${when(l.role.granted_at)}` : '' }}{{ l.member.status !== 'ACTIVE' ? ` · ${memberStatusLabel(l.member.status)}` : '' }}</span
              >
            </span>
            <BaseButton
              v-if="isFirstLine(l) && issueState(l.member).visible"
              size="sm"
              weight="outline"
              :disabled="!issueState(l.member).enabled || issueBusy"
              :aria-label="`${l.member.display_name}(${l.member.user_id}) 임시 비밀번호 발급`"
              :aria-describedby="issueState(l.member).enabled ? undefined : `fb-issue-reason-${l.member.app_user_id}`"
              @click="openIssue(l.member)"
            >
              임시 비밀번호 발급
            </BaseButton>
            <BaseButton
              size="sm"
              weight="outline"
              intent="danger"
              :disabled="!revokeState({ revoked: l.role.status === 'REVOKED', canGrant: true }).enabled || readOnly"
              :title="readOnly ? '이 계정의 농장주만 역할을 회수할 수 있습니다.' : revokeState({ revoked: l.role.status === 'REVOKED', canGrant: true }).reason || undefined"
              @click="revoking = l.role.user_farm_role_id"
            >
              역할 회수
            </BaseButton>
            <span v-if="isFirstLine(l) && issueState(l.member).visible && !issueState(l.member).enabled" :id="`fb-issue-reason-${l.member.app_user_id}`" class="fb-hint">{{ issueState(l.member).reason }}</span>
          </li>
        </ul>
        <ul v-if="roleless.length > 0" class="fb-list" aria-label="역할이 없는 구성원">
          <li v-for="m in roleless" :key="m.app_user_id">
            <span>{{ m.display_name }} <span class="fb-hint">({{ m.user_id }}) · 부여된 역할 없음 · {{ memberStatusLabel(m.status) }}</span></span>
            <BaseButton
              v-if="issueState(m).visible"
              size="sm"
              weight="outline"
              :disabled="!issueState(m).enabled || issueBusy"
              :aria-label="`${m.display_name}(${m.user_id}) 임시 비밀번호 발급`"
              :aria-describedby="issueState(m).enabled ? undefined : `fb-issue-reason-${m.app_user_id}`"
              @click="openIssue(m)"
            >
              임시 비밀번호 발급
            </BaseButton>
            <span v-if="issueState(m).visible && !issueState(m).enabled" :id="`fb-issue-reason-${m.app_user_id}`" class="fb-hint">{{ issueState(m).reason }}</span>
          </li>
        </ul>
      </template>
      <BaseBanner v-if="issueError" tone="danger">{{ issueError }}</BaseBanner>
      <ReasonBox
        v-if="target"
        :key="target.role.user_farm_role_id"
        id="fb-mem-revoke"
        label="회수 사유"
        confirm-label="회수 확정"
        :note="`${target.member.display_name}의 ${roleLabel(target.role.role_code)} 역할을 회수합니다. 삭제가 아니라 회수 처리이며, 사유가 감사 기록에 남습니다.`"
        :busy="busy"
        :error="revokeBanner"
        :reason-error="revokeReasonError"
        @confirm="(reason) => revoke(target!, reason)"
        @back="revoking = null"
      />
    </section>

    <AccountDialog :open="issueFor !== null" title="임시 비밀번호 발급" title-id="fb-issue-title" @close="closeIssue">
      <p>{{ issueFor?.display_name }}({{ issueFor?.user_id }})에게 임시 비밀번호를 발급합니다.</p>
      <p>{{ TEMP_PASSWORD_CONFIRM }}</p>
      <div class="acc-dialog__actions">
        <BaseButton weight="outline" @click="closeIssue">취소</BaseButton>
        <BaseButton :loading="issueBusy" @click="issue">발급</BaseButton>
      </div>
    </AccountDialog>

    <AccountDialog :open="secret !== ''" title="임시 비밀번호가 발급되었습니다" title-id="fb-secret-title" @close="closeSecret">
      <p>{{ secretFor }} 구성원에게 안전한 방법으로 전달하세요. 이 창을 닫으면 다시 볼 수 없습니다.</p>
      <p class="acc-secret">{{ secret }}</p>
      <p class="acc-hint">복사 기능은 제공하지 않습니다. 화면을 보고 직접 전달하세요.</p>
      <div class="acc-dialog__actions">
        <BaseButton @click="closeSecret">닫기</BaseButton>
      </div>
    </AccountDialog>
  </div>
</template>
