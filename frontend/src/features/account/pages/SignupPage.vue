<script setup lang="ts">
// @trace FR-AUTH-26 FR-AUTH-27
// SCR-ACCOUNT-05 사용자 회원가입 (PC card / mobile one column, not logged in, no header). Spec: screen design Core v1.33.
// Flow (ADR-0093/0169): POST /auth/otp/send -> POST /auth/otp/verify (one-time signup_token, 30 minutes, kept in this component's
// memory only: never a store, web storage or URL) -> POST /auth/signup with the token. Sign-up creates no membership or role.
// The OTP code is never rendered or logged. No pre-check API for user_id/phone: a duplicate is announced by the 409 at submit.
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError } from '@/api/errors'
import BaseBanner from '@/components/BaseBanner.vue'
import BaseButton from '@/components/BaseButton.vue'
import BaseInput from '@/components/BaseInput.vue'
import PasswordInput from '@/components/PasswordInput.vue'
import BrandLogo from '@/features/auth/components/BrandLogo.vue'
import { fetchProviderNotice, sendOtp, signup, verifyOtp, type ProviderNotice } from '../api'
import {
  canSubmitSignup,
  formatMmSs,
  mapSendOtpError,
  mapSignupError,
  mapVerifyOtpError,
  normalizePhone,
  secondsLeft,
  signupBody,
  validateCode,
  validateEmail,
  validatePhone,
  validateSignupPassword,
  validateUserId,
  validateUsername,
} from '../signupRules'
import '../account.css'

const router = useRouter()

const userId = ref('')
const username = ref('')
const phone = ref('')
const code = ref('')
const password = ref('')
const email = ref('')
const terms = ref(false)
const privacy = ref(false)
const marketing = ref(false)
const touched = reactive({ userId: false, username: false, phone: false, password: false, email: false })

// OTP state. Times are epoch ms; `now` ticks once a second (and after every action) so timers need no per-second request.
const now = ref(Date.now())
const sentAt = ref(0)
const codeDeadline = ref(0)
const resendAt = ref(0)
const verified = ref(false)
const verifiedUntil = ref(0)
let signupToken = '' // memory only
const failures = ref(0)
const voided = ref(false)
const sending = ref(false)
const verifying = ref(false)
const otpBanner = ref('')
const codeServerError = ref('')
const windowExpired = ref(false)

const submitting = ref(false)
const formBanner = ref('')
const userIdServerError = ref('')
const phoneServerError = ref('')

const notice = ref<ProviderNotice | null>(null)
let timer: ReturnType<typeof setInterval> | undefined

onMounted(async () => {
  timer = setInterval(tick, 1000)
  notice.value = await fetchProviderNotice() // 404 / failure: the notice area stays hidden
})
onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
  signupToken = ''
})

function tick() {
  now.value = Date.now()
  if (verified.value && now.value >= verifiedUntil.value) {
    // The confirmation (30 minutes) ran out: confirm the number again.
    verified.value = false
    signupToken = ''
    sentAt.value = 0
    codeDeadline.value = 0
    resendAt.value = 0
    windowExpired.value = true
  }
}

const codeSeconds = computed(() => secondsLeft(codeDeadline.value, now.value))
const resendSeconds = computed(() => secondsLeft(resendAt.value, now.value))
const codeSent = computed(() => sentAt.value > 0)
const codeExpired = computed(() => codeSent.value && !verified.value && codeSeconds.value === 0)

const userIdError = computed(() => userIdServerError.value || (touched.userId ? validateUserId(userId.value) : null))
const usernameError = computed(() => (touched.username ? validateUsername(username.value) : null))
const phoneError = computed(() => phoneServerError.value || (touched.phone ? validatePhone(phone.value) : null))
const passwordError = computed(() => (touched.password ? validateSignupPassword(password.value) : null))
const emailError = computed(() => (touched.email ? validateEmail(email.value) : null))
const codeError = computed(() => codeServerError.value || null)

const canSend = computed(() => validatePhone(phone.value) === null && !sending.value && !verified.value && resendSeconds.value === 0)
const canVerify = computed(() => codeSent.value && !codeExpired.value && !voided.value && !verifying.value && validateCode(code.value) === null)
const sendLabel = computed(() => {
  if (!codeSent.value) return '인증번호 받기'
  return resendSeconds.value > 0 ? `인증번호 다시 받기 (${resendSeconds.value}초 후)` : '인증번호 다시 받기'
})

const formOk = computed(() =>
  canSubmitSignup({
    userIdOk: validateUserId(userId.value) === null,
    usernameOk: validateUsername(username.value) === null,
    phoneVerified: verified.value,
    passwordOk: validateSignupPassword(password.value) === null,
    emailOk: validateEmail(email.value) === null,
    termsAgreed: terms.value,
    privacyAgreed: privacy.value,
    submitting: submitting.value,
  }),
)
const showReason = computed(() => !formOk.value && !submitting.value)

async function send() {
  touched.phone = true
  if (!canSend.value) return
  sending.value = true
  otpBanner.value = ''
  codeServerError.value = ''
  windowExpired.value = false
  try {
    const r = await sendOtp(normalizePhone(phone.value))
    now.value = Date.now()
    sentAt.value = now.value
    codeDeadline.value = now.value + r.expires_in_seconds * 1000
    resendAt.value = now.value + r.resend_interval_seconds * 1000
    failures.value = 0
    voided.value = false
    code.value = ''
  } catch (e) {
    otpBanner.value = mapSendOtpError(e).message
  } finally {
    sending.value = false
  }
}

async function verify() {
  if (!canVerify.value) return
  verifying.value = true
  otpBanner.value = ''
  codeServerError.value = ''
  try {
    const r = await verifyOtp(normalizePhone(phone.value), code.value.trim())
    signupToken = r.signup_token
    now.value = Date.now()
    verifiedUntil.value = now.value + r.signup_window_seconds * 1000
    verified.value = true
    windowExpired.value = false
    code.value = ''
  } catch (e) {
    if (e instanceof ApiError && e.status === 400) failures.value += 1 // a wrong/expired code; network errors do not count
    const f = mapVerifyOtpError(e, failures.value)
    if (f.kind === 'wrong') codeServerError.value = f.message
    else otpBanner.value = f.message
    if (f.voided) voided.value = true
  } finally {
    verifying.value = false
  }
}

function resetVerification() {
  verified.value = false
  signupToken = ''
  sentAt.value = 0
  codeDeadline.value = 0
  resendAt.value = 0
  code.value = ''
}

async function submit() {
  touched.userId = touched.username = touched.phone = touched.password = touched.email = true
  if (!formOk.value) return
  submitting.value = true
  formBanner.value = ''
  userIdServerError.value = ''
  phoneServerError.value = ''
  try {
    await signup(
      signupBody({
        userId: userId.value,
        username: username.value,
        phone: phone.value,
        token: signupToken,
        password: password.value,
        email: email.value,
        terms: terms.value,
        privacy: privacy.value,
        marketing: marketing.value,
      }),
    )
    signupToken = ''
    password.value = ''
    await router.replace({ name: 'login', query: { notice: 'signup-complete' } })
  } catch (e) {
    const f = mapSignupError(e)
    if (f.field === 'user_id') {
      userIdServerError.value = f.message
      document.getElementById('su-user-id')?.focus()
    } else if (f.field === 'phone_number') {
      phoneServerError.value = f.message
      resetVerification()
    } else {
      formBanner.value = f.message
    }
    if (f.resetVerification) resetVerification()
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="su">
    <section class="su__card" aria-labelledby="su-title">
      <BrandLogo />
      <h1 id="su-title" class="su__title">회원가입</h1>

      <form class="su__form" novalidate @submit.prevent="submit">
        <BaseBanner v-if="formBanner" tone="danger">{{ formBanner }}</BaseBanner>

        <BaseInput
          id="su-user-id"
          v-model="userId"
          label="사용자 ID"
          required
          autocomplete="username"
          :maxlength="20"
          :state="userIdError ? 'error' : 'default'"
          :error-message="userIdError ?? undefined"
          helper-text="영문 소문자·숫자 4~20자. 가입 후에는 바꿀 수 없습니다."
          @update:model-value="userIdServerError = ''"
          @blur="touched.userId = true"
        />
        <BaseInput
          id="su-username"
          v-model="username"
          label="사용자 이름"
          required
          autocomplete="name"
          :maxlength="20"
          :state="usernameError ? 'error' : 'default'"
          :error-message="usernameError ?? undefined"
          @blur="touched.username = true"
        />

        <div class="su__row">
          <BaseInput
            id="su-phone"
            v-model="phone"
            label="휴대폰번호"
            required
            autocomplete="tel"
            inputmode="numeric"
            :maxlength="13"
            :state="verified ? 'locked' : phoneError ? 'error' : 'default'"
            :error-message="phoneError ?? undefined"
            :locked-message="verified ? '인증이 완료되어 번호를 바꿀 수 없습니다' : undefined"
            helper-text="예: 010-1234-5678"
            @update:model-value="phoneServerError = ''"
            @blur="touched.phone = true"
          />
          <BaseButton v-if="!verified" :disabled="!canSend" :loading="sending" @click="send">{{ sendLabel }}</BaseButton>
        </div>
        <BaseBanner v-if="otpBanner" tone="danger">{{ otpBanner }}</BaseBanner>
        <BaseBanner v-if="windowExpired && !verified" tone="warning">휴대폰 인증 유효시간이 지났습니다. 다시 인증해 주세요</BaseBanner>

        <template v-if="codeSent && !verified">
          <p class="su__ok" role="status">인증번호를 발송했습니다. 3분 안에 입력해 주세요.</p>
          <p v-if="!codeExpired && !voided" class="su__timer">남은 시간 <span>{{ formatMmSs(codeSeconds) }}</span></p>
          <p v-else-if="codeExpired" class="form-error-msg">인증번호가 만료되었습니다. 인증번호를 다시 받아 주세요</p>
        </template>
        <div class="su__row">
          <BaseInput
            id="su-code"
            v-model="code"
            label="휴대폰 인증번호"
            required
            autocomplete="one-time-code"
            inputmode="numeric"
            :maxlength="6"
            :state="!codeSent || verified ? 'disabled' : codeError ? 'error' : 'default'"
            :error-message="codeError ?? undefined"
            :helper-text="!codeSent && !verified ? '인증번호 받기를 누르면 입력할 수 있습니다' : undefined"
            @update:model-value="codeServerError = ''"
          />
          <BaseButton v-if="!verified" :disabled="!canVerify" :loading="verifying" @click="verify">인증 확인</BaseButton>
        </div>
        <p v-if="verified" class="su__ok" role="status">휴대폰 인증이 완료되었습니다.</p>

        <PasswordInput
          id="su-password"
          v-model="password"
          label="비밀번호"
          required
          autocomplete="new-password"
          :state="passwordError ? 'error' : 'default'"
          :error-message="passwordError ?? undefined"
          @blur="touched.password = true"
        />
        <BaseInput
          id="su-email"
          v-model="email"
          label="이메일"
          autocomplete="email"
          :state="emailError ? 'error' : 'default'"
          :error-message="emailError ?? undefined"
          helper-text="선택 입력. 부가 안내문 발송에만 사용합니다."
          @blur="touched.email = true"
        />

        <fieldset class="su__consents">
          <legend>약관 동의</legend>
          <label class="acc-check"><input v-model="terms" type="checkbox" />이용약관에 동의합니다(필수)</label>
          <label class="acc-check"><input v-model="privacy" type="checkbox" />개인정보 수집·이용에 동의합니다(필수)</label>
          <label class="acc-check"><input v-model="marketing" type="checkbox" />마케팅 정보 수신에 동의합니다(선택)</label>
        </fieldset>

        <p v-if="showReason" id="su-reason" class="form-reason">필수 항목과 휴대폰 인증을 모두 완료하면 가입할 수 있습니다</p>
        <div class="su__actions">
          <BaseButton type="submit" size="lg" :disabled="!formOk" :loading="submitting" :aria-describedby="showReason ? 'su-reason' : undefined">가입하기</BaseButton>
          <BaseButton to="/login" weight="outline" size="lg">로그인 화면으로 돌아가기</BaseButton>
        </div>
      </form>

      <section v-if="notice" class="su__notice" aria-labelledby="su-notice-title">
        <h2 id="su-notice-title">개인정보 처리 위탁 고지</h2>
        <dl>
          <dt>위탁 사업자</dt>
          <dd>{{ notice.provider_name }}</dd>
          <template v-if="notice.entrusted_task">
            <dt>위탁 업무</dt>
            <dd>{{ notice.entrusted_task }}</dd>
          </template>
          <dt>고지 문구</dt>
          <dd class="acc-pre">{{ notice.entrustment_notice }}</dd>
          <dt>고지 버전</dt>
          <dd>{{ notice.notice_version }}</dd>
        </dl>
      </section>
    </section>
  </main>
</template>
