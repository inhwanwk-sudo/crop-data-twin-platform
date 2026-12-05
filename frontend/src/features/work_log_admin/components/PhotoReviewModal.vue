<script setup lang="ts">
// @trace FR-WORK-10
// PhotoReviewModal (CMP-CPX-009, ADR-0150; the only modal of the project, ADR-0134). PC only: a thumbnail grid of the live photos of one work
// log, each with its upload channel badge (모바일/PC), a PC upload (channel 'PC': max 3 per log, 5 together with mobile) and a cancel with a
// mandatory reason (only the log's author or the uploader may cancel; others see it disabled with the reason; no physical delete, ADR-0087).
// Role="dialog" aria-modal; focus goes to the close button when it opens, Esc closes, Tab stays inside. Images are requested by file_id only
// (GET /files/{file_id}, ADR-0084/0157) and shown from a Blob URL (the token cannot ride on <img src>).
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { cancelPhoto, listPhotos, photoBlob, uploadPcPhoto } from '../api'
import { describeError, loadMessage } from '../errors'
import { MAX_PC_PHOTOS, MAX_PHOTOS, formatDateTime, photoCancelAction, photoLimits, validatePhotoFile } from '../rules'
import type { Photo } from '../types'
import ReasonForm from './ReasonForm.vue'

const props = defineProps<{
  workLogId: string
  farmId: string | null
  logUserId: string | null
  meId: string | null
  logCancelled: boolean
  closed: boolean
  /** WORK_LOG_CREATE: may add and cancel photos. Without it the modal is a read-only viewer. */
  canEdit: boolean
  /** Display name of a user id (uploader). */
  names: (userId: string | null) => string
}>()
const emit = defineEmits<{ close: []; changed: [count: number]; closedPeriod: [] }>()

const photos = ref<Photo[]>([])
const urls = reactive<Record<string, string>>({})
const broken = reactive<Record<string, boolean>>({})
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const banner = ref('')
const file = ref<File | null>(null)
const fileKey = ref(0)
const description = ref('')
const fileError = ref('')
const busy = ref(false)
const cancelling = ref<string | null>(null)
const cancelBanner = ref('')
const cancelReasonError = ref('')
const dialogRef = ref<HTMLElement | null>(null)
const closeRef = ref<HTMLButtonElement | null>(null)
let alive = true

const limits = computed(() => photoLimits(photos.value))
const cancelTarget = computed(() => photos.value.find((p) => p.file_id === cancelling.value) ?? null)
const indexOf = (p: Photo) => photos.value.indexOf(p) + 1
const actionOf = (p: Photo) => photoCancelAction(p, { meId: props.meId, logUserId: props.logUserId, closed: props.closed, logCancelled: props.logCancelled })
const addReason = computed(() => (props.logCancelled ? '취소된 작업일지에는 사진을 추가할 수 없습니다.' : props.closed ? '마감된 기간의 기록이라 사진을 추가할 수 없습니다. 재오픈을 요청한 뒤 다시 시도해 주세요.' : limits.value.reason))
const canAdd = computed(() => limits.value.canAdd && !props.logCancelled && !props.closed)

async function loadImage(p: Photo) {
  try {
    const blob = await photoBlob(p.file_id)
    if (!alive) return
    urls[p.file_id] = URL.createObjectURL(blob)
  } catch {
    if (alive) broken[p.file_id] = true
  }
}
async function load() {
  loadError.value = ''
  try {
    const list = await listPhotos(props.workLogId, props.farmId)
    photos.value = list
    emit('changed', list.length)
    await Promise.all(list.filter((p) => !(p.file_id in urls)).map(loadImage))
  } catch (e) {
    loadError.value = loadMessage(e, '사진 목록')
  } finally {
    loading.value = false
  }
}

function onPick(ev: Event) {
  const f = (ev.target as HTMLInputElement).files?.[0] ?? null
  file.value = f
  fileError.value = ''
  banner.value = ''
}
async function add() {
  status.value = ''
  banner.value = ''
  if (!file.value) {
    fileError.value = '사진 파일을 선택해 주세요.'
    return
  }
  fileError.value = validatePhotoFile(file.value)
  if (fileError.value) return
  busy.value = true
  try {
    await uploadPcPhoto(props.workLogId, file.value, description.value, props.farmId)
    status.value = '사진을 추가했습니다.'
    file.value = null
    description.value = ''
    fileKey.value += 1
    await load()
  } catch (e) {
    const v = describeError(e, ['file', 'channel', 'description'])
    banner.value = v.banner || Object.values(v.fields).join(' ')
    if (v.kind === 'closed') emit('closedPeriod')
    if (v.fields.file) await load() // a limit reached elsewhere: show the real count
  } finally {
    busy.value = false
  }
}

function startCancel(p: Photo) {
  status.value = ''
  cancelBanner.value = ''
  cancelReasonError.value = ''
  cancelling.value = p.file_id
}
async function confirmCancel(reason: string) {
  const p = cancelTarget.value
  if (!p) return
  busy.value = true
  cancelBanner.value = ''
  cancelReasonError.value = ''
  try {
    await cancelPhoto(props.workLogId, p.file_id, reason, props.farmId)
    status.value = '사진을 취소했습니다.'
    cancelling.value = null
    if (urls[p.file_id]) URL.revokeObjectURL(urls[p.file_id])
    delete urls[p.file_id]
    await load()
  } catch (e) {
    const v = describeError(e, ['reason'])
    cancelReasonError.value = v.fields.reason ?? ''
    cancelBanner.value = v.banner
    if (v.kind === 'closed') emit('closedPeriod')
  } finally {
    busy.value = false
  }
}

function focusables(): HTMLElement[] {
  const root = dialogRef.value
  if (!root) return []
  return [...root.querySelectorAll<HTMLElement>('button, [href], input, textarea, select, [tabindex]:not([tabindex="-1"])')].filter((e) => !(e as HTMLButtonElement).disabled && e.offsetParent !== null)
}
function onKey(ev: KeyboardEvent) {
  if (ev.key === 'Escape') {
    ev.preventDefault()
    emit('close')
    return
  }
  if (ev.key !== 'Tab') return
  const items = focusables()
  if (items.length === 0) return
  const first = items[0]
  const last = items[items.length - 1]
  const active = document.activeElement
  if (ev.shiftKey && (active === first || !dialogRef.value?.contains(active))) {
    ev.preventDefault()
    last.focus()
  } else if (!ev.shiftKey && (active === last || !dialogRef.value?.contains(active))) {
    ev.preventDefault()
    first.focus()
  }
}
onMounted(async () => {
  document.addEventListener('keydown', onKey)
  await nextTick()
  closeRef.value?.focus()
  void load()
})
onBeforeUnmount(() => {
  alive = false
  document.removeEventListener('keydown', onKey)
  for (const u of Object.values(urls)) URL.revokeObjectURL(u)
})
</script>

<template>
  <div class="wl-overlay" @click.self="emit('close')">
    <div ref="dialogRef" class="wl-modal" role="dialog" aria-modal="true" aria-labelledby="wl-pm-title">
      <header class="wl-modal__head">
        <h2 id="wl-pm-title">작업일지 사진 검토</h2>
        <button ref="closeRef" type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('close')">닫기</button>
      </header>
      <p class="wl-hint">PC 등록 {{ limits.pc }}/{{ MAX_PC_PHOTOS }}장 · 전체 {{ limits.total }}/{{ MAX_PHOTOS }}장</p>
      <p v-if="status" class="wl-status" role="status">{{ status }}</p>
      <BaseBanner v-if="loadError" tone="danger">
        {{ loadError }}
        <button type="button" class="btn btn--outline btn--neutral btn--sm" @click="load">다시 시도</button>
      </BaseBanner>
      <p v-if="loading" class="wl-empty" aria-busy="true">사진을 불러오는 중입니다.</p>
      <p v-else-if="photos.length === 0 && !loadError" class="wl-empty">첨부된 사진이 없습니다.</p>
      <ul v-if="photos.length > 0" class="wl-grid" aria-label="사진 목록">
        <li v-for="p in photos" :key="p.file_id" class="wl-thumb">
          <img v-if="urls[p.file_id]" :src="urls[p.file_id]" :alt="`사진 ${indexOf(p)}${p.description ? `: ${p.description}` : ''}`" />
          <div v-else class="wl-thumb__ph">{{ broken[p.file_id] ? '사진을 불러오지 못했습니다' : '불러오는 중' }}</div>
          <p class="wl-thumb__meta">
            <span class="wl-badge" :class="{ 'wl-badge--pc': p.upload_channel === 'PC' }">{{ p.upload_channel === 'PC' ? 'PC' : '모바일' }}</span>
            <span>{{ formatDateTime(p.created_at) }}</span>
          </p>
          <p v-if="p.description" class="wl-thumb__desc">{{ p.description }}</p>
          <p class="wl-thumb__meta">{{ names(p.created_by) }}</p>
          <button
            v-if="canEdit"
            type="button"
            class="btn btn--outline btn--danger btn--sm"
            :aria-label="`사진 ${indexOf(p)} 취소`"
            :disabled="!actionOf(p).enabled"
            :title="actionOf(p).reason || undefined"
            @click="startCancel(p)"
          >
            취소
          </button>
        </li>
      </ul>
      <template v-if="canEdit && photos.some((p) => !actionOf(p).enabled)">
        <p v-for="r in [...new Set(photos.map((p) => actionOf(p)).filter((a) => !a.enabled && a.reason).map((a) => a.reason))]" :key="r" class="wl-hint">{{ r }}</p>
      </template>

      <ReasonForm
        v-if="cancelTarget"
        id="wl-pm-cancel-reason"
        form-label="사진 취소"
        label="사진 취소 사유"
        confirm-label="사진 취소 확정"
        note="사진 취소는 삭제가 아닙니다. 사유와 함께 기록되고 목록에서 빠집니다."
        :busy="busy"
        :error="cancelBanner"
        :reason-error="cancelReasonError"
        @confirm="confirmCancel"
        @back="cancelling = null"
      />

      <section v-if="canEdit" class="wl-upload" aria-label="사진 추가">
        <h3>사진 추가 (PC)</h3>
        <div class="form-field">
          <label class="form-label" for="wl-pm-file">사진 파일 선택</label>
          <input :key="fileKey" id="wl-pm-file" class="form-control" type="file" accept=".jpg,.jpeg,.png,.heic,.heif,image/jpeg,image/png,image/heic,image/heif" @change="onPick" />
          <p v-if="file" class="wl-hint">선택한 파일: {{ file.name }}</p>
          <p v-if="fileError" class="form-error-msg">{{ fileError }}</p>
        </div>
        <div class="form-field">
          <label class="form-label" for="wl-pm-desc">사진 설명(선택)</label>
          <input id="wl-pm-desc" v-model="description" class="form-control" type="text" maxlength="500" />
        </div>
        <p class="wl-hint">허용 형식은 jpg, png, heic이고 장당 10MB 이하입니다. PC에서는 일지당 3장, 모바일과 합쳐 5장까지 등록할 수 있습니다.</p>
        <ClosedAwareBanner v-if="banner" :text="banner" />
        <p v-if="!canAdd" class="wl-hint wl-hint--strong">{{ addReason }}</p>
        <div class="wl-actions wl-actions--end">
          <button type="button" class="btn btn--filled btn--neutral btn--md" :disabled="!canAdd || busy" :title="!canAdd ? addReason : undefined" :aria-busy="busy ? 'true' : undefined" @click="add">사진 추가</button>
        </div>
      </section>
    </div>
  </div>
</template>
