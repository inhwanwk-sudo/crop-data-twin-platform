<script setup lang="ts">
// @trace FR-PLAN-06 FR-RISK-04 FR-AUTH-04
// SCR-NOTIF-01 알림함 (PC split panel + mobile one column, route /notifications). Spec: screen design Core v1.33 + API Core v1.26 s15.
// List left (읽지 않음 = bold + "새 알림" text), detail panel right (알림 열기 Primary, 모두 읽음 Secondary), filters 읽음 여부/유형/기간.
// Own notifications only, no permission code. Selecting a row marks it read (PATCH .../read once); a read mark made while the
// network is down is kept on screen and sent once when the connection returns (nothing is lost, never sent twice).
// Notification bodies carry no amount (server guarantee); nothing money-related is requested or shown (FR-AUTH-04).
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import BaseBanner from '@/components/BaseBanner.vue'
import { isApiError } from '@/api'
import { useAccessStore } from '@/shell/access'
import { listNotifications, markRead } from '../api'
import { readCache, writeCache } from '../cache'
import { EMPTY_FILTER, filterNotifications, relativeTime, targetFor, typeLabel, unreadCount, TYPE_MARKET_RISK, TYPE_WORK_PLAN_OVERDUE, type NotificationFilter } from '../rules'
import type { NotificationRecord } from '../types'
import '../notification.css'

const access = useAccessStore()
const router = useRouter()

const list = ref<NotificationRecord[]>([])
const loading = ref(false)
const loaded = ref(false)
const offline = ref(false)
const errorText = ref('')
const selectedId = ref<string | null>(null)
const draft = ref<NotificationFilter>({ ...EMPTY_FILTER })
const applied = ref<NotificationFilter>({ ...EMPTY_FILTER })
const pending = ref<string[]>([]) // ids marked read on screen whose PATCH has not arrived yet
const inflight = new Set<string>()
const panelEl = ref<HTMLElement | null>(null)

const userId = computed(() => access.me?.user.app_user_id ?? '')
const visible = computed(() => filterNotifications(list.value, applied.value))
const unread = computed(() => unreadCount(list.value))
const selected = computed(() => list.value.find((n) => n.notification_id === selectedId.value) ?? null)
const target = computed(() => (selected.value ? targetFor(selected.value, (c) => access.can(c)) : null))
const filtered = computed(() => applied.value.read !== 'all' || applied.value.type !== 'all' || applied.value.from !== '' || applied.value.to !== '')
const now = ref(new Date())

const isServerAnswer = (e: unknown): boolean => isApiError(e) && e.status !== 0

function setLocalRead(id: string) {
  const n = list.value.find((x) => x.notification_id === id)
  if (n && !n.is_read) {
    n.is_read = true
    n.read_at = n.read_at ?? new Date().toISOString()
    n.delivery_status = 'READ'
  }
}

/** Sends the waiting read marks (one request per id at a time). A dead network keeps them; a server answer drops them. */
async function flushPending(): Promise<void> {
  for (const id of [...pending.value]) {
    if (inflight.has(id)) continue
    inflight.add(id)
    try {
      await markRead(id)
      pending.value = pending.value.filter((p) => p !== id)
    } catch (e) {
      if (isServerAnswer(e)) pending.value = pending.value.filter((p) => p !== id) // 404 etc.: retrying cannot help
      else offline.value = true
    } finally {
      inflight.delete(id)
    }
  }
}

async function readOne(id: string): Promise<void> {
  const n = list.value.find((x) => x.notification_id === id)
  if (!n || n.is_read) return
  setLocalRead(id)
  if (!pending.value.includes(id)) pending.value = [...pending.value, id]
  await flushPending()
  writeCache(userId.value, list.value)
}

let token = 0
async function load(): Promise<void> {
  const mine = ++token
  loading.value = true
  errorText.value = ''
  try {
    await flushPending()
    const items = await listNotifications()
    if (mine !== token) return
    for (const n of items) if (pending.value.includes(n.notification_id)) n.is_read = true // a mark still on its way stays marked
    list.value = items
    offline.value = false
    loaded.value = true
    writeCache(userId.value, items)
    now.value = new Date()
  } catch (e) {
    if (mine !== token) return
    if (isServerAnswer(e)) {
      offline.value = false
      errorText.value = '알림을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
    } else {
      offline.value = true // keep what is on screen (the spec: 오프라인은 마지막으로 받은 목록)
    }
  } finally {
    if (mine === token) loading.value = false
  }
}

async function search() {
  applied.value = { ...draft.value }
  await load()
}
function reset() {
  draft.value = { ...EMPTY_FILTER }
  applied.value = { ...EMPTY_FILTER }
}

async function select(n: NotificationRecord) {
  selectedId.value = n.notification_id
  if (window.matchMedia('(max-width: 899px)').matches) {
    queueMicrotask(() => panelEl.value?.scrollIntoView?.({ block: 'nearest' }))
  }
  await readOne(n.notification_id)
}

async function openSelected() {
  const n = selected.value
  const t = target.value
  if (!n || !t || t.kind !== 'path') return
  await readOne(n.notification_id)
  await router.push(t.path)
}

async function readAll() {
  for (const n of [...list.value]) if (!n.is_read) await readOne(n.notification_id)
}

function onOnline() {
  offline.value = false
  void load()
}
function onOffline() {
  if (loaded.value) offline.value = true
}
onMounted(() => {
  window.addEventListener('online', onOnline)
  window.addEventListener('offline', onOffline)
  const cached = readCache(userId.value)
  if (cached) {
    list.value = cached
    loaded.value = true
  }
  void load()
})
onBeforeUnmount(() => {
  window.removeEventListener('online', onOnline)
  window.removeEventListener('offline', onOffline)
})
</script>

<template>
  <div class="nt-page">
    <header class="nt-head">
      <h1>알림함</h1>
      <div class="nt-head__actions">
        <RouterLink class="nt-btn nt-btn--outline" to="/m/notifications/settings">알림 설정</RouterLink>
        <button type="button" class="nt-btn nt-btn--outline" :disabled="loading" :aria-busy="loading ? 'true' : undefined" @click="load()">다시 불러오기</button>
      </div>
    </header>

    <BaseBanner v-if="offline" tone="warning">
      네트워크에 연결되지 않아 마지막으로 받은 알림을 보여 줍니다. 연결되면 다시 불러옵니다.
      <template v-if="pending.length > 0"> 읽음 표시 {{ pending.length }}건은 연결되면 자동으로 전송됩니다.</template>
    </BaseBanner>
    <BaseBanner v-if="errorText" tone="danger">
      {{ errorText }}
      <button type="button" class="nt-btn nt-btn--text" @click="load()">다시 시도</button>
    </BaseBanner>

    <form class="nt-filter" aria-label="알림 조회 조건" @submit.prevent="search" @reset.prevent="reset">
      <label class="nt-field">
        <span>읽음 여부</span>
        <select v-model="draft.read">
          <option value="all">전체</option>
          <option value="unread">읽지 않음</option>
          <option value="read">읽음</option>
        </select>
      </label>
      <label class="nt-field">
        <span>유형</span>
        <select v-model="draft.type">
          <option value="all">전체</option>
          <option :value="TYPE_WORK_PLAN_OVERDUE">미진행 작업</option>
          <option :value="TYPE_MARKET_RISK">시장위험</option>
        </select>
      </label>
      <label class="nt-field">
        <span>기간 시작</span>
        <input v-model="draft.from" type="date" />
      </label>
      <label class="nt-field">
        <span>기간 끝</span>
        <input v-model="draft.to" type="date" />
      </label>
      <div class="nt-filter__actions">
        <button type="submit" class="nt-btn nt-btn--primary">조회</button>
        <button type="reset" class="nt-btn nt-btn--outline">초기화</button>
      </div>
    </form>

    <div class="nt-layout">
      <section class="nt-listwrap" aria-label="알림 목록 영역">
        <p v-if="loading && !loaded" class="nt-empty" aria-busy="true">불러오는 중입니다.</p>
        <p v-else-if="loaded && list.length === 0" class="nt-empty">새 알림이 없습니다.</p>
        <p v-else-if="loaded && visible.length === 0" class="nt-empty">조건에 맞는 알림이 없습니다.</p>
        <ul v-if="visible.length > 0" class="nt-list" aria-label="알림 목록">
          <li v-for="n in visible" :key="n.notification_id" class="nt-item" :class="{ 'is-unread': !n.is_read, 'is-selected': n.notification_id === selectedId }">
            <button type="button" class="nt-row" :aria-current="n.notification_id === selectedId ? 'true' : undefined" @click="select(n)">
              <span class="nt-row__top">
                <span class="nt-badge">{{ typeLabel(n.notification_type) }}</span>
                <span v-if="!n.is_read" class="nt-badge nt-badge--new"><span aria-hidden="true" class="nt-dot" />새 알림</span>
                <span class="nt-time">{{ relativeTime(n.occurred_at, now) }}</span>
              </span>
              <span class="nt-row__msg">{{ n.message }}</span>
            </button>
          </li>
        </ul>
      </section>

      <section ref="panelEl" class="nt-panel" aria-label="알림 상세">
        <template v-if="selected">
          <h2>{{ typeLabel(selected.notification_type) }}</h2>
          <p class="nt-panel__msg">{{ selected.message }}</p>
          <dl class="nt-dl">
            <dt>시각</dt>
            <dd>{{ relativeTime(selected.occurred_at, now) }}</dd>
            <dt>읽음 여부</dt>
            <dd>{{ selected.is_read ? '읽음' : '읽지 않음' }}</dd>
          </dl>
          <button type="button" class="nt-btn nt-btn--primary" :disabled="target?.kind !== 'path'" :aria-describedby="target?.kind === 'blocked' ? 'nt-reason' : undefined" @click="openSelected">알림 열기</button>
          <p v-if="target?.kind === 'blocked'" id="nt-reason" class="nt-reason">{{ target.reason }}</p>
        </template>
        <p v-else class="nt-hint">알림을 선택하면 내용이 여기에 표시됩니다.</p>
        <button v-if="unread > 0" type="button" class="nt-btn nt-btn--outline" @click="readAll">모두 읽음</button>
      </section>
    </div>
  </div>
</template>
