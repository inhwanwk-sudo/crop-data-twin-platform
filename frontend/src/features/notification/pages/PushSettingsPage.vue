<script setup lang="ts">
// @trace FR-PLAN-06 FR-AUTH-05 ADR-0052 ADR-0086
// SCR-NOTIF-M-02 푸시 알림 설정 (mobile, route /m/notifications/settings). Spec: screen design Core v1.33 + API Core v1.26 s15.
// State of this device (허용·구독 중 / 거부 / 미지원 / 미구독, plus "server not configured"), 알림 받기 켜기 (Primary) and 끄기
// (Secondary, not a business cancel), the other subscribed devices with per-device release. The browser prompt is asked inside the
// user's tap only. The subscription (endpoint, keys) goes straight from the PushManager to POST /me/push-subscriptions: it is
// never shown, logged or put into an error text. Offline: the wanted change waits and runs once when the network returns.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import { isApiError } from '@/api'
import { useAccessStore } from '@/shell/access'
import { getPushConfig, listDevices, registerDevice, releaseDevice } from '../api'
import { askPermission, currentBrowserSubscription, dropBrowserSubscription, ensureBrowserSubscription, PushError, pushSupport, readEnv, resolvePushState, toServerBody, type PushEnv } from '../push'
import type { PushDevice } from '../types'
import '../notification.css'

const access = useAccessStore()
const userId = computed(() => access.me?.user.app_user_id ?? '')

const env = ref<PushEnv>(readEnv())
const vapid = ref<string | null | undefined>(undefined) // undefined = not loaded yet
const devices = ref<PushDevice[]>([])
const browserHasSub = ref(false)
const hereId = ref<string | null>(null)
const loadError = ref('')
const errorText = ref('')
const busy = ref(false)
const wanted = ref<'subscribe' | 'release' | null>(null) // a change that waits for the network

// Only the id of this device's server row is remembered (not a secret); the endpoint and keys are never stored by the app.
const storageKey = () => `notif.push.device.${userId.value}`
function readHere(): string | null {
  try {
    return window.localStorage.getItem(storageKey())
  } catch {
    return null
  }
}
function writeHere(id: string | null) {
  hereId.value = id
  try {
    if (id) window.localStorage.setItem(storageKey(), id)
    else window.localStorage.removeItem(storageKey())
  } catch {
    // storage unavailable: the id is kept in memory for this visit only
  }
}

const isNetwork = (e: unknown): boolean => isApiError(e) && e.status === 0
const support = computed(() => pushSupport(env.value))
const subscribedHere = computed(() => browserHasSub.value && hereId.value !== null && devices.value.some((d) => d.subscription_id === hereId.value))
const state = computed(() =>
  resolvePushState({ support: support.value, permission: env.value.permission, vapidKey: vapid.value ?? null, subscribedHere: subscribedHere.value }),
)
const STATE_LABEL: Record<string, string> = { subscribed: '구독 중', unsubscribed: '미구독', denied: '거부됨', unsupported: '미지원', unavailable: '사용 불가' }
const reason = computed(() => {
  if (state.value === 'denied') return '브라우저 설정에서 알림을 허용해 주세요. 이 사이트의 알림이 차단되어 있어 켤 수 없습니다.'
  if (state.value === 'unavailable') return '서버에 푸시 알림이 설정되지 않았습니다. 관리자에게 문의해 주세요.'
  if (state.value === 'unsupported') {
    const s = support.value
    if (s.kind === 'unsupported' && s.reason === 'ios-install')
      return '이 브라우저에서는 푸시 알림을 사용할 수 없습니다. iPhone·iPad는 Safari 공유 메뉴의 "홈 화면에 추가"로 앱을 설치한 뒤, 설치된 앱에서 설정해 주세요.'
    if (s.kind === 'unsupported' && s.reason === 'insecure') return '보안 연결(HTTPS)에서만 푸시 알림을 사용할 수 있습니다.'
    return '이 브라우저는 푸시 알림을 지원하지 않습니다.'
  }
  return ''
})
const canToggle = computed(() => !busy.value && vapid.value !== undefined && (state.value === 'subscribed' || state.value === 'unsubscribed'))
const sortedDevices = computed(() => [...devices.value])

async function refresh(): Promise<void> {
  loadError.value = ''
  env.value = readEnv()
  hereId.value = readHere()
  const [cfg, list, sub] = await Promise.allSettled([getPushConfig(), listDevices(), currentBrowserSubscription()])
  if (cfg.status === 'fulfilled') vapid.value = cfg.value.vapid_public_key
  if (list.status === 'fulfilled') devices.value = list.value.filter((d) => d.is_active)
  browserHasSub.value = sub.status === 'fulfilled' && sub.value !== null
  const failed = [cfg, list].find((r) => r.status === 'rejected')
  if (failed) loadError.value = isNetwork((failed as PromiseRejectedResult).reason) ? '네트워크에 연결되지 않아 설정을 불러오지 못했습니다.' : '설정을 불러오지 못했습니다.'
}

async function reloadDevices() {
  try {
    devices.value = (await listDevices()).filter((d) => d.is_active)
  } catch {
    // the action itself succeeded; the list refreshes with the next visit or retry
  }
  browserHasSub.value = (await currentBrowserSubscription()) !== null
}

/** Subscription part after the permission is granted: browser subscription -> POST. Re-runnable (same device = same row). */
async function finishSubscribe(): Promise<void> {
  const key = vapid.value
  if (!key) return
  busy.value = true
  errorText.value = ''
  try {
    const sub = await ensureBrowserSubscription(key)
    const row = await registerDevice(toServerBody(sub.toJSON() as { endpoint?: string; keys?: { p256dh?: string; auth?: string } }))
    writeHere(row.subscription_id)
    wanted.value = null
    await reloadDevices()
  } catch (e) {
    if (isNetwork(e) || (e instanceof PushError && e.code === 'SUBSCRIBE_FAILED' && !navigator.onLine)) wanted.value = 'subscribe'
    else {
      wanted.value = null
      errorText.value = '알림을 등록하지 못했습니다. 잠시 후 다시 시도해 주세요.' // never the input (ADR-0176)
    }
    browserHasSub.value = (await currentBrowserSubscription()) !== null
  } finally {
    busy.value = false
  }
}

/** Primary Action. The permission prompt must be the first thing the tap does (user gesture). */
async function turnOn() {
  if (!canToggle.value) return
  errorText.value = ''
  if (env.value.permission === 'default') {
    const answer = await askPermission() // first await of the handler: still inside the gesture
    env.value = readEnv()
    if (answer !== 'granted') return // denied/dismissed: the state view explains
  }
  await finishSubscribe()
}

async function release(id: string | null): Promise<void> {
  busy.value = true
  errorText.value = ''
  try {
    if (id) {
      try {
        await releaseDevice(id)
      } catch (e) {
        if (!(isApiError(e) && e.status === 404)) throw e // already gone = released
      }
    }
    if (id === null || id === hereId.value) {
      await dropBrowserSubscription()
      writeHere(null)
    }
    wanted.value = null
    await reloadDevices()
  } catch (e) {
    if (isNetwork(e)) wanted.value = 'release'
    else errorText.value = '알림 설정을 바꾸지 못했습니다. 잠시 후 다시 시도해 주세요.'
  } finally {
    busy.value = false
  }
}
const turnOff = () => release(hereId.value)
const releaseOther = (d: PushDevice) => release(d.subscription_id)
const deviceLabel = (d: PushDevice) => `${d.push_service} (등록 ${d.created_at.slice(0, 10)})`

function onOnline() {
  if (busy.value) return
  if (wanted.value === 'subscribe') void finishSubscribe()
  else if (wanted.value === 'release') void release(hereId.value)
  else void refresh()
}
onMounted(() => {
  window.addEventListener('online', onOnline)
  void refresh()
})
onBeforeUnmount(() => window.removeEventListener('online', onOnline))
</script>

<template>
  <div class="np-page">
    <header class="nt-head">
      <h1>푸시 알림 설정</h1>
      <RouterLink class="nt-btn nt-btn--outline" to="/notifications">알림함</RouterLink>
    </header>
    <p v-if="access.displayName" class="np-sub">{{ access.displayName }}</p>

    <BaseBanner v-if="loadError" tone="warning">
      {{ loadError }}
      <button type="button" class="nt-btn nt-btn--text" @click="refresh()">다시 불러오기</button>
    </BaseBanner>
    <BaseBanner v-if="errorText" tone="danger">{{ errorText }}</BaseBanner>
    <BaseBanner v-if="wanted" tone="info">
      네트워크가 복구되면 자동으로 {{ wanted === 'subscribe' ? '등록' : '해제' }}합니다.
      <button type="button" class="nt-btn nt-btn--text" @click="wanted = null">대기 취소</button>
    </BaseBanner>

    <section class="np-card" aria-label="이 기기">
      <h2>이 기기</h2>
      <p class="np-state" :data-state="state">{{ STATE_LABEL[state] }}</p>
      <p v-if="reason" class="np-reason">{{ reason }}</p>
      <p v-else class="np-hint">미진행 작업 알림을 이 기기로 받습니다. 알림에는 업무 요약만 표시되고 금액은 포함되지 않습니다.</p>
      <button v-if="state === 'subscribed'" type="button" class="nt-btn nt-btn--outline np-toggle" :disabled="!canToggle" @click="turnOff">알림 받기 끄기</button>
      <button v-else type="button" class="nt-btn nt-btn--primary np-toggle" :disabled="!canToggle" @click="turnOn">알림 받기 켜기</button>
    </section>

    <section class="np-card" aria-label="구독 기기">
      <h2>구독된 기기</h2>
      <p v-if="sortedDevices.length === 0" class="np-hint">구독된 기기가 없습니다.</p>
      <ul v-else class="np-devices" aria-label="구독된 기기">
        <li v-for="d in sortedDevices" :key="d.subscription_id" class="np-device">
          <span class="np-device__name">
            {{ deviceLabel(d) }}
            <span v-if="d.subscription_id === hereId" class="nt-badge">이 기기</span>
          </span>
          <button type="button" class="nt-btn nt-btn--outline" :disabled="busy" :aria-label="`${deviceLabel(d)} 기기 해제`" @click="releaseOther(d)">기기 해제</button>
        </li>
      </ul>
    </section>
  </div>
</template>
