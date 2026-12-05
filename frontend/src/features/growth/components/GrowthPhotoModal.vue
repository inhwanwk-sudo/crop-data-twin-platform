<script setup lang="ts">
// @trace FR-GROW-01
// PhotoReviewModal of the growth survey (CMP-CPX-009, ADR-0150), PC only: thumbnails of the live photos with their channel badge, and a PC upload (channel 'PC': 3 at most,
// 5 with the mobile ones; the limits are said up front, the server's 409 stays the judge). One Idempotency-Key per photo, the same key when that photo is sent again
// after a failure (ADR-0177 #1). Without GROWTH_CREATE it is a viewer. Images come from GET /files/{file_id} as Blob (the token cannot ride on <img src>).
// role="dialog" aria-modal, focus on the close button, Esc closes, Tab stays inside.
import { nextTick, onBeforeUnmount, onMounted, reactive, ref, computed } from 'vue'
import { newIdempotencyKey } from '@/api'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { describeError } from '../errors'
import { postPhoto, photoBlob } from '../api'
import { MAX_PC_PHOTOS, MAX_PHOTOS, photoLimits, validatePhotoFile } from '../rules'
import type { GrowthPhoto } from '../types'

const props = defineProps<{ observationId: string; photos: GrowthPhoto[]; canEdit: boolean; blocked: string }>()
const emit = defineEmits<{ close: []; added: [photo: GrowthPhoto] }>()

const urls = reactive<Record<string, string>>({})
const broken = reactive<Record<string, boolean>>({})
const file = ref<File | null>(null)
const fileKey = ref(0)
const description = ref('')
const fileError = ref('')
const status = ref('')
const banner = ref('')
const busy = ref(false)
const dialogRef = ref<HTMLElement | null>(null)
const closeRef = ref<HTMLButtonElement | null>(null)
let attemptKey = ''
let alive = true

const limits = computed(() => photoLimits(props.photos, 'PC'))
const canAdd = computed(() => limits.value.canAdd && props.blocked === '')
const why = computed(() => props.blocked || limits.value.reason)
const indexOf = (p: GrowthPhoto) => props.photos.indexOf(p) + 1

async function loadImage(p: GrowthPhoto) {
  if (p.file_id in urls || broken[p.file_id]) return
  try {
    const blob = await photoBlob(p.file_id)
    if (alive) urls[p.file_id] = URL.createObjectURL(blob)
  } catch {
    if (alive) broken[p.file_id] = true
  }
}
function loadAll() {
  props.photos.forEach((p) => void loadImage(p))
}
function onPick(ev: Event) {
  file.value = (ev.target as HTMLInputElement).files?.[0] ?? null
  attemptKey = ''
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
  if (fileError.value || busy.value) return
  busy.value = true
  if (attemptKey === '') attemptKey = newIdempotencyKey()
  try {
    const p = await postPhoto(props.observationId, file.value, 'PC', description.value, attemptKey)
    emit('added', p)
    status.value = '사진을 추가했습니다.'
    file.value = null
    description.value = ''
    attemptKey = ''
    fileKey.value += 1
    await nextTick()
    loadAll()
  } catch (e) {
    const v = describeError(e, ['file', 'channel', 'description'], '사진 추가')
    banner.value = v.banner || Object.values(v.fields).join(' ')
    if (v.kind !== 'network') attemptKey = ''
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
  loadAll()
})
onBeforeUnmount(() => {
  alive = false
  document.removeEventListener('keydown', onKey)
  for (const u of Object.values(urls)) URL.revokeObjectURL(u)
})
</script>

<template>
  <div class="growth-overlay" @click.self="emit('close')">
    <div ref="dialogRef" class="growth-modal" role="dialog" aria-modal="true" aria-label="생육조사 사진">
      <header class="growth-modal__head">
        <h2>생육조사 사진</h2>
        <button ref="closeRef" type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('close')">닫기</button>
      </header>
      <p class="growth-hint">PC 등록 {{ limits.pc }}/{{ MAX_PC_PHOTOS }}장 · 전체 {{ limits.total }}/{{ MAX_PHOTOS }}장</p>
      <p v-if="status" class="growth-status" role="status">{{ status }}</p>
      <p v-if="photos.length === 0" class="growth-empty">첨부된 사진이 없습니다.</p>
      <ul v-else class="growth-grid" aria-label="사진 목록">
        <li v-for="p in photos" :key="p.file_id" class="growth-thumb">
          <img v-if="urls[p.file_id]" :src="urls[p.file_id]" :alt="`생육조사 사진 ${indexOf(p)}${p.description ? `: ${p.description}` : ''}`" />
          <div v-else class="growth-thumb__ph">{{ broken[p.file_id] ? '사진을 불러오지 못했습니다' : '불러오는 중' }}</div>
          <p class="growth-hint"><span class="growth-chip">{{ p.upload_channel === 'PC' ? 'PC' : '모바일' }}</span> {{ p.created_at ? p.created_at.slice(0, 10) : '' }}</p>
          <p v-if="p.description" class="growth-hint">{{ p.description }}</p>
        </li>
      </ul>
      <section v-if="canEdit" class="growth-upload" aria-label="사진 추가">
        <h3>사진 추가 (PC)</h3>
        <div class="form-field">
          <label class="form-label" for="growth-pm-file">사진 파일 선택</label>
          <input :key="fileKey" id="growth-pm-file" class="form-control" type="file" accept=".jpg,.jpeg,.png,.heic,.heif,image/jpeg,image/png,image/heic,image/heif" @change="onPick" />
          <p v-if="fileError" class="form-error-msg">{{ fileError }}</p>
        </div>
        <div class="form-field">
          <label class="form-label" for="growth-pm-desc">사진 설명(선택)</label>
          <input id="growth-pm-desc" v-model="description" class="form-control" type="text" maxlength="500" />
        </div>
        <p class="growth-hint">허용 형식은 jpg, png, heic이고 장당 10MB 이하입니다. PC에서는 기록당 {{ MAX_PC_PHOTOS }}장, 모바일과 합쳐 {{ MAX_PHOTOS }}장까지 등록할 수 있습니다.</p>
        <ClosedAwareBanner v-if="banner" :text="banner" />
        <p v-if="!canAdd" class="growth-hint growth-hint--strong">{{ why }}</p>
        <div class="growth-actions growth-actions--end">
          <button type="button" class="btn btn--filled btn--neutral btn--md" :disabled="!canAdd || busy" :title="!canAdd ? why : undefined" :aria-busy="busy ? 'true' : undefined" @click="add">사진 추가</button>
        </div>
      </section>
    </div>
  </div>
</template>
