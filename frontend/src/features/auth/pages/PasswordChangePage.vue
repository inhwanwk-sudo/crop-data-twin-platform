<script setup lang="ts">
// @trace FR-AUTH-28
// Forced password change (ADR-0165): reached after a temporary-password login, outside the application shell. No screen ID is
// defined for it in the screen spec (reported in RESULT-WO-111); layout follows the login card. Fields: current_password,
// new_password (8+, different from the current one, no confirm field). 204 -> every refresh token is revoked server-side, so
// the client ends its session and the user logs in again with the new password.
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import PasswordInput from '@/components/PasswordInput.vue'
import BrandLogo from '../components/BrandLogo.vue'
import { mapChangeError, validateCurrentPassword, validateNewPassword } from '../passwordRules'

const auth = useAuthStore()
const router = useRouter()

const current = ref('')
const next = ref('')
const touched = ref({ current: false, next: false })
const submitting = ref(false)
const failure = ref('')
const serverErrors = ref<{ current_password?: string; new_password?: string }>({})

const currentError = computed(() => serverErrors.value.current_password ?? (touched.value.current ? validateCurrentPassword(current.value) : null))
const nextError = computed(() => serverErrors.value.new_password ?? (touched.value.next ? validateNewPassword(next.value, current.value) : null))
const valid = computed(() => validateCurrentPassword(current.value) === null && validateNewPassword(next.value, current.value) === null)
const canSubmit = computed(() => valid.value && !submitting.value)

async function submit() {
  touched.value = { current: true, next: true }
  if (!canSubmit.value) return
  submitting.value = true
  failure.value = ''
  serverErrors.value = {}
  try {
    await auth.api().post('/auth/password/change', { current_password: current.value, new_password: next.value })
    current.value = ''
    next.value = ''
    auth.clear() // refresh tokens are revoked by the server; sign in again with the new password
    await router.replace({ name: 'login', query: { notice: 'password-changed' } })
  } catch (e) {
    const f = mapChangeError(e)
    if (f.field) serverErrors.value = { [f.field]: f.message }
    else failure.value = f.message
  } finally {
    submitting.value = false
  }
}

async function logout() {
  await auth.logout()
  await router.replace({ name: 'login' })
}
</script>

<template>
  <main class="pwc">
    <section class="pwc__card" aria-labelledby="pwc-title">
      <BrandLogo />
      <h1 id="pwc-title" class="pwc__title">비밀번호 변경</h1>
      <BaseBanner v-if="auth.mustChangePassword" tone="info">임시 비밀번호로 로그인했습니다. 비밀번호를 변경해야 다른 화면을 사용할 수 있습니다.</BaseBanner>

      <form class="pwc__form" novalidate @submit.prevent="submit">
        <BaseBanner v-if="failure" tone="danger">{{ failure }}</BaseBanner>
        <PasswordInput
          id="pwc-current"
          v-model="current"
          label="현재 비밀번호"
          required
          autocomplete="current-password"
          :state="currentError ? 'error' : 'default'"
          :error-message="currentError ?? undefined"
          @blur="touched.current = true"
        />
        <PasswordInput
          id="pwc-new"
          v-model="next"
          label="새 비밀번호"
          required
          autocomplete="new-password"
          :state="nextError ? 'error' : 'default'"
          :error-message="nextError ?? undefined"
          @blur="touched.next = true"
        />
        <p v-if="!valid" id="pwc-reason" class="form-reason">현재 비밀번호와 8자 이상의 새 비밀번호를 입력하면 변경할 수 있습니다</p>
        <div class="pwc__actions">
          <BaseButton type="submit" size="lg" :disabled="!canSubmit" :loading="submitting" :aria-describedby="!valid ? 'pwc-reason' : undefined">비밀번호 변경</BaseButton>
          <BaseButton weight="outline" size="lg" @click="logout">로그아웃</BaseButton>
        </div>
      </form>
    </section>
  </main>
</template>

<style scoped>
.pwc {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: var(--space-4);
}
.pwc__card {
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
.pwc__title {
  text-align: center;
}
.pwc__form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.pwc__actions {
  display: flex;
  justify-content: center;
  gap: var(--space-3);
}
@media (max-width: 767px) {
  .pwc {
    align-items: flex-start;
  }
  .pwc__card {
    padding: var(--space-5);
    border: 0;
    box-shadow: none;
    background: transparent;
  }
  .pwc__actions {
    flex-direction: column;
  }
  .pwc__actions > :deep(*) {
    width: 100%;
  }
}
</style>
