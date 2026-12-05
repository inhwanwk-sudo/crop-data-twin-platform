<script setup lang="ts">
// SCR-COMMON-01 로그인 (PC+모바일). Fields: user_id (CMP-INP-001), password (CMP-INP-010).
// Primary: 로그인 (POST /auth/login). Secondary: 회원가입 (-> SCR-ACCOUNT-05).
// @trace FR-AUTH-13 FR-AUTH-26 FR-AUTH-28
// WO-111: completion notices after sign-up / password change (?notice=), and a temporary-password login (must_change_password)
// goes to the password change screen instead of the requested page (ADR-0165).
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { safeRedirect } from '@/app/router'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import PasswordInput from '@/components/PasswordInput.vue'
import BaseBanner from '@/components/BaseBanner.vue'
import BrandLogo from '../components/BrandLogo.vue'
import { loginFailure, validatePassword, validateUserId, type LoginFailure } from '../loginRules'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const userId = ref('')
const password = ref('')
const touched = ref({ userId: false, password: false })
const submitting = ref(false)
const failure = ref<LoginFailure | null>(null)
const NOTICES: Record<string, string> = {
  'signup-complete': '가입이 완료되었습니다. 로그인해 주세요.',
  'password-changed': '비밀번호가 변경되었습니다. 새 비밀번호로 다시 로그인해 주세요.',
}
const notice = computed(() => {
  const n = route.query.notice
  return typeof n === 'string' ? (NOTICES[n] ?? '') : ''
})

const locked = computed(() => failure.value?.lockInputs === true)
const userIdError = computed(() => (touched.value.userId ? validateUserId(userId.value) : null))
const passwordError = computed(() => (touched.value.password ? validatePassword(password.value) : null))
const formValid = computed(() => validateUserId(userId.value) === null && validatePassword(password.value) === null)
const canSubmit = computed(() => formValid.value && !submitting.value && !locked.value)
const showReason = computed(() => !formValid.value && !locked.value)

function fieldState(error: string | null) {
  if (locked.value) return 'locked' as const
  return error ? ('error' as const) : ('default' as const)
}

async function submit() {
  touched.value = { userId: true, password: true }
  if (!canSubmit.value) return
  submitting.value = true
  failure.value = null
  try {
    await auth.login(userId.value, password.value)
    if (auth.mustChangePassword) await router.replace({ name: 'password-change' })
    else await router.replace(safeRedirect(route.query.redirect))
  } catch (e) {
    failure.value = loginFailure(e)
    password.value = ''
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="login">
    <section class="login__card" aria-labelledby="login-title">
      <BrandLogo />
      <h1 id="login-title" class="login__title">로그인</h1>

      <form class="login__form" novalidate @submit.prevent="submit">
        <BaseBanner v-if="notice && !failure" tone="info">{{ notice }}</BaseBanner>
        <BaseBanner v-if="failure" tone="danger">{{ failure.message }}</BaseBanner>

        <BaseInput
          id="login-user-id"
          v-model="userId"
          label="사용자 ID"
          required
          autocomplete="username"
          :maxlength="20"
          :state="fieldState(userIdError)"
          :error-message="userIdError ?? undefined"
          @blur="touched.userId = true"
        />
        <PasswordInput
          id="login-password"
          v-model="password"
          label="비밀번호"
          required
          :state="fieldState(passwordError)"
          :error-message="passwordError ?? undefined"
          @blur="touched.password = true"
        />

        <p v-if="showReason" id="login-reason" class="form-reason">사용자 ID와 비밀번호를 입력하면 로그인할 수 있습니다</p>

        <div class="login__actions">
          <BaseButton type="submit" size="lg" :disabled="!canSubmit" :loading="submitting" :aria-describedby="showReason ? 'login-reason' : undefined">
            로그인
          </BaseButton>
          <BaseButton to="/signup" weight="outline" size="lg">회원가입</BaseButton>
        </div>
      </form>
    </section>
  </main>
</template>

<style scoped>
.login {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: var(--space-4);
}
.login__card {
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
  width: 100%;
  max-width: 420px;
  padding: var(--space-7);
  background: var(--color-surface);
  border: 1px solid var(--color-border-default);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-md);
}
.login__title {
  text-align: center;
}
.login__form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.login__actions {
  display: flex;
  justify-content: center;
  gap: var(--space-3);
}
@media (max-width: 767px) {
  .login {
    align-items: flex-start;
    padding: var(--space-4);
  }
  .login__card {
    padding: var(--space-5);
    border: 0;
    box-shadow: none;
    background: transparent;
  }
  .login__actions {
    flex-direction: column;
  }
  .login__actions > :deep(*) {
    width: 100%;
  }
}
</style>
