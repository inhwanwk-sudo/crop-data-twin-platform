<script setup lang="ts">
// @trace FR-STORE-04
// 증빙 사진 modal (PhotoReviewModal pattern, CMP-CPX-009, ADR-0150), PC only: a thumbnail grid of the evidence photos of ONE disposal with the upload channel (모바일/PC) in text and,
// when `canEdit` (STORAGE_CREATE, PENDING disposal), the PC upload (channel PC: at most 3 per disposal, 5 together with the mobile ones; the server answers 409 finally, ADR-0150). Adding
// is disabled with the reason when a limit is reached or the disposal is not the user's to change; without STORAGE_CREATE the modal is a read-only viewer. The description is optional
// (the server requires one, so a short default is sent). One user action = one Idempotency-Key, reused by every retry of that action (ADR-0177 #1). Images are requested by file_id
// (GET /files/{file_id}) and shown from a Blob URL. role="dialog" aria-modal; focus goes to the close button, Esc closes, Tab stays inside.
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import BaseBanner from '@/components/BaseBanner.vue'
import ClosedAwareBanner from '@/features/close_period/components/ClosedAwareBanner.vue'
import { newIdempotencyKey } from '@/api'
import { addPhoto, listTransactions, photoBlob } from '../api'
import { describeError } from '../errors'
import { MAX_PC_PHOTOS, MAX_PHOTOS, DEFAULT_PHOTO_DESCRIPTION, photoLimits, validatePhotoFile } from '../rules'
import type { Photo } from '../types'

const props = defineProps<{
  lotId: string
  txnId: string
  /** STORAGE_CREATE: the add form exists at all (without it the modal is a read-only viewer). */
  canEdit: boolean
  /** Why adding is not possible although the user may edit (someone else's disposal, decided disposal); empty = possible. */
  blockedReason: string
  /** YYYY-MM of the disposal date (the reopen link of a closed month). */
  month: string
}>()
const emit = defineEmits<{ close: []; changed: [count: number] }>()

const photos = ref<Photo[]>([])
const urls = reactive<Record<string, string>>({})
const broken = reactive<Record<string, boolean>>({})
const loading = ref(true)
const loadError = ref('')
const status = ref('')
const banner = ref('')
const closed = ref(false)
const file = ref<File | null>(null)
const fileKey = ref(0)
const description = ref('')
const fileError = ref('')
const busy = ref(false)
const dialogRef = ref<HTMLElement | null>(null)
const closeRef = ref<HTMLButtonElement | null>(null)
let attempt: { file: File; desc: string; key: string } | null = null
let alive = true

const limits = computed(() => photoLimits(photos.value))
const disabledReason = computed(() => props.blockedReason || limits.value.reason)
const canAdd = computed(() => !props.blockedReason && limits.value.canAdd)
const indexOf = (p: Photo) => photos.value.indexOf(p) + 1

async function loadImage(p: Photo) {
  try {
    const blob = await photoBlob(p.file_id)
    if (alive) urls[p.file_id] = URL.createObjectURL(blob)
  } catch {
    if (alive) broken[p.file_id] = true
  }
}
async function load() {
  loadError.value = ''
  try {
    const h = await listTransactions(props.lotId)
    const mine = h.items.find((t) => t.inventory_txn_id === props.txnId)
    photos.value = mine ? mine.evidence_photos : []
    emit('changed', photos.value.length)
    await Promise.all(photos.value.filter((p) => !(p.file_id in urls)).map(loadImage))
  } catch {
    loadError.value = '사진 목록을 불러오지 못했습니다. 연결을 확인한 뒤 다시 열어 주세요.'
  } finally {
    loading.value = false
  }
}

function onPick(ev: Event) {
  file.value = (ev.target as HTMLInputElement).files?.[0] ?? null
  fileError.value = ''
  banner.value = ''
}
async function add() {
  status.value = ''
  banner.value = ''
  closed.value = false
  fileError.value = ''
  if (!file.value) {
    fileError.value = '사진 파일을 선택해 주세요.'
    return
  }
  fileError.value = validatePhotoFile(file.value)
  if (fileError.value || busy.value) return
  const desc = description.value.trim() !== '' ? description.value.trim() : DEFAULT_PHOTO_DESCRIPTION
  if (!attempt || attempt.file !== file.value || attempt.desc !== desc) attempt = { file: file.value, desc, key: newIdempotencyKey() }
  busy.value = true
  try {
    await addPhoto(props.txnId, file.value, desc, attempt.key)
    attempt = null
    status.value = '사진을 추가했습니다.'
    file.value = null
    description.value = ''
    fileKey.value += 1
    await load()
  } catch (e) {
    const v = describeError(e, ['file', 'channel', 'description'], '저장')
    banner.value = v.banner || Object.values(v.fields).join(' ')
    closed.value = v.closed
    if (!v.network) attempt = null // a refused request is a new action when sent again; only an unanswered one is retried with its key
  } finally {
    busy.value = false
  }
}

function onKey(ev: KeyboardEvent) {
  if (ev.key === 'Escape') {
    ev.stopPropagation()
    emit('close')
    return
  }
  if (ev.key !== 'Tab' || !dialogRef.value) return
  const items = Array.from(dialogRef.value.querySelectorAll<HTMLElement>('button, input, textarea, select, a[href]')).filter((el) => !el.hasAttribute('disabled'))
  if (items.length === 0) return
  const first = items[0]
  const last = items[items.length - 1]
  if (ev.shiftKey && document.activeElement === first) {
    ev.preventDefault()
    last.focus()
  } else if (!ev.shiftKey && document.activeElement === last) {
    ev.preventDefault()
    first.focus()
  }
}

onMounted(async () => {
  document.addEventListener('keydown', onKey)
  await load()
  await nextTick()
  closeRef.value?.focus()
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  alive = false
  for (const u of Object.values(urls)) URL.revokeObjectURL(u)
})
</script>

<template>
  <div class="st-overlay">
    <div ref="dialogRef" class="st-dialog st-dialog--wide" role="dialog" aria-modal="true" aria-label="증빙 사진">
      <h2>증빙 사진</h2>
      <p class="st-hint">증빙사진은 전체 {{ MAX_PHOTOS }}장까지, PC에서는 {{ MAX_PC_PHOTOS }}장까지 추가할 수 있습니다.</p>
      <p v-if="loading" class="st-empty" aria-busy="true">불러오는 중입니다.</p>
      <BaseBanner v-else-if="loadError" tone="danger">{{ loadError }}</BaseBanner>
      <template v-else>
        <p class="st-hint">사진 {{ limits.total }}/{{ MAX_PHOTOS }}장 (PC {{ limits.pc }}/{{ MAX_PC_PHOTOS }}장)</p>
        <ul class="st-photos" aria-label="증빙사진 목록">
          <li v-for="p in photos" :key="p.file_id">
            <img v-if="urls[p.file_id]" :src="urls[p.file_id]" :alt="`증빙사진 ${indexOf(p)}`" />
            <span v-else class="st-thumb" role="img" :aria-label="`증빙사진 ${indexOf(p)}${broken[p.file_id] ? ' (불러오지 못함)' : ' (불러오는 중)'}`" />
            <span class="st-badge">{{ p.upload_channel === 'PC' ? 'PC' : '모바일' }}</span>
          </li>
        </ul>
      </template>

      <p v-if="status" class="st-status" role="status">{{ status }}</p>
      <ClosedAwareBanner v-if="banner" :text="banner" :month="closed ? month : undefined" />

      <form v-if="canEdit" class="st-form" aria-label="증빙 사진 추가" novalidate @submit.prevent="add">
        <div class="form-field">
          <label class="form-label form-label--required" for="st-pm-file">사진 파일</label>
          <input :key="fileKey" id="st-pm-file" class="form-control" type="file" accept=".jpg,.jpeg,.png,.heic,.heif,image/jpeg,image/png,image/heic,image/heif" :disabled="!canAdd" :aria-invalid="fileError ? 'true' : undefined" :aria-describedby="fileError ? 'st-pm-file-error' : undefined" @change="onPick" />
          <p v-if="fileError" id="st-pm-file-error" class="form-error-msg">{{ fileError }}</p>
        </div>
        <div class="form-field">
          <label class="form-label" for="st-pm-desc">사진 설명</label>
          <input id="st-pm-desc" v-model="description" class="form-control" type="text" maxlength="500" :placeholder="`미입력 시 '${DEFAULT_PHOTO_DESCRIPTION}'으로 저장됩니다`" :disabled="!canAdd" />
        </div>
        <p v-if="!canAdd" id="st-pm-reason" class="st-hint">{{ disabledReason }}</p>
        <div class="st-actions st-actions--end">
          <button type="submit" class="btn btn--filled btn--neutral btn--md" :disabled="!canAdd || busy" :aria-describedby="!canAdd ? 'st-pm-reason' : undefined">사진 추가</button>
        </div>
      </form>

      <div class="st-actions st-actions--end">
        <button ref="closeRef" type="button" class="btn btn--outline btn--neutral btn--md" @click="emit('close')">닫기</button>
      </div>
    </div>
  </div>
</template>
