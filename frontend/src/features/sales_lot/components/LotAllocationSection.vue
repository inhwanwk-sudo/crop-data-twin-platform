<script setup lang="ts">
// @trace FR-SALE-03 FR-SALE-08
// Lot-allocation area of SCR-SALE-01 (register) and of the SCR-SALE-02 correction form (ADR-0055, ADR-0068, ADR-0054). A cycle that has storage lots is sold
// by allocations: rows of (lot, quantity), the sum must equal the sale quantity and no row may exceed its lot's stock (told early, the server judges at
// save). The FIFO suggestion ("오래된 입고분부터 제안") only FILLS the input rows from a read-only call: nothing is registered and no stock moves until the
// user saves. A cycle without lots (or lots that cannot be known) keeps the W3 disabled placeholder, so the Core direct-deduction mode is unchanged.
// The host page owns the request (one Idempotency-Key per intent); this component reports its state through `state`.
import { computed, reactive, ref, watch } from 'vue'
import { isApiError } from '@/api'
import BaseButton from '@/components/BaseButton.vue'
import { discoverLots, getSuggestion } from '../api'
import { MSG, NO_LOT, choicesFor, evaluate, formatQty, lotLabel, mergeLots, ownOf, parseQty, rowsFromAllocations, rowsFromSuggestion, suggestionNote, type LotRow, type LotState } from '../rules'
import type { AllocationRow, LotOption } from '../types'

const props = defineProps<{
  mode: 'register' | 'edit'
  cycle: string
  farm: string
  soldQty: string
  /** Inputs and the suggestion are closed (prep account: money actions are not allowed). */
  disabled: boolean
  disabledReason?: string
  /** The server's answer about the allocations (422 sum / invalid lot, 409 stock) under the area. */
  serverError?: string
  /** Changes when the server said the stock moved: the lots are read again. */
  reloadKey?: number
  /** Edit: the allocations the sale holds now. */
  own?: AllocationRow[]
}>()
const emit = defineEmits<{ state: [LotState]; touch: [] }>()

let seq = 0
const nextKey = () => ++seq
const found = ref<LotOption[] | null>(null)
const loading = ref(false)
const rows = reactive<LotRow[]>([])
const initial = ref<LotRow[]>([])
const suggesting = ref(false)
const note = ref('')
const noteError = ref('')

const lots = computed<LotOption[]>(() => (props.mode === 'edit' ? mergeLots(found.value ?? [], props.own ?? []) : (found.value ?? [])))
/** Register: lot mode only when the cycle really has lots. Edit: the sale is an allocation sale (the host mounts this only then). */
const active = computed(() => (props.mode === 'edit' ? true : lots.value.length > 0))
const own = computed(() => ownOf(props.own ?? []))
const ev = computed(() => evaluate(rows, props.soldQty, lots.value, { own: own.value, initial: initial.value }))

function reset() {
  const start = props.mode === 'edit' ? rowsFromAllocations(props.own ?? [], nextKey) : []
  if (start.length === 0) start.push({ key: nextKey(), storage_lot_id: '', qty: '' })
  rows.splice(0, rows.length, ...start)
  initial.value = start.map((r) => ({ ...r }))
  note.value = ''
  noteError.value = ''
}

let token = 0
async function load(keepRows: boolean) {
  const mine = ++token
  if (!props.cycle) {
    found.value = null
    loading.value = false
    return
  }
  loading.value = true
  const lots = await discoverLots(props.cycle, props.farm)
  if (mine !== token) return
  found.value = lots
  loading.value = false
  if (!keepRows) reset()
}

watch(() => [props.cycle, props.farm] as const, () => void load(false), { immediate: true })
watch(() => props.reloadKey, () => void load(true))
watch(
  () => props.own,
  () => {
    if (props.mode === 'edit') reset()
  },
)
watch(
  [ev, active],
  () => emit('state', active.value ? ev.value.state : NO_LOT),
  { immediate: true },
)

watch(rows, () => emit('touch'), { deep: true })

function addRow() {
  rows.push({ key: nextKey(), storage_lot_id: '', qty: '' })
}
function dropRow(key: number) {
  const i = rows.findIndex((r) => r.key === key)
  if (i >= 0) rows.splice(i, 1)
  if (rows.length === 0) addRow()
}

const soldNumber = computed(() => parseQty(props.soldQty))
async function suggest() {
  if (suggesting.value || props.disabled) return
  note.value = ''
  noteError.value = ''
  if (!(soldNumber.value > 0)) {
    noteError.value = MSG.needQty
    return
  }
  suggesting.value = true
  const mine = token
  try {
    const s = await getSuggestion(props.cycle, soldNumber.value, props.farm)
    if (mine !== token) return
    const filled = rowsFromSuggestion(s, nextKey)
    if (filled.length > 0) {
      rows.splice(0, rows.length, ...filled)
    }
    note.value = suggestionNote(s)
  } catch (e) {
    noteError.value = isApiError(e) && e.status === 403 ? '제안을 조회할 권한이 없거나 이 계정에서는 조회할 수 없습니다.' : '제안을 불러오지 못했습니다. 입력한 내용은 그대로 남아 있습니다.'
  } finally {
    suggesting.value = false
  }
}

const rowId = (key: number, part: string) => `sl-lot-${props.mode}-${part}-${key}`
</script>

<template>
  <section v-if="active" class="sl-ext sl-lot" aria-label="로트 배분 판매">
    <h3>로트 배분 판매</h3>
    <p class="sl-hint">
      {{ mode === 'edit' ? MSG.editNote : '이 작형에는 저장 로트가 있어 로트별 배분으로 판매합니다. 배분 수량의 합계가 판매수량과 같아야 합니다.' }}
    </p>
    <div v-if="mode === 'register'" class="sl-actions">
      <BaseButton weight="outline" type="button" :disabled="disabled || suggesting" :aria-busy="suggesting ? 'true' : undefined" @click="suggest">오래된 입고분부터 제안</BaseButton>
    </div>
    <p v-if="mode === 'register'" class="sl-hint">{{ MSG.suggestNote }}</p>
    <p v-if="mode === 'register' && disabled && disabledReason" class="sl-reason">{{ disabledReason }}</p>
    <p v-if="note" class="sl-hint" role="status">{{ note }}</p>
    <p v-if="noteError" class="form-error-msg" role="alert">{{ noteError }}</p>

    <table class="sl-lot-table" aria-label="로트 배분 입력">
      <thead>
        <tr><th scope="col">로트</th><th scope="col">배분 수량</th><th scope="col"><span class="sl-lot-sr">행</span></th></tr>
      </thead>
      <tbody>
        <tr v-for="(r, i) in rows" :key="r.key">
          <td>
            <select :id="rowId(r.key, 'lot')" v-model="r.storage_lot_id" class="form-control" :aria-label="`배분 로트 ${i + 1}`" :disabled="disabled" :aria-invalid="ev.rowErrors[r.key] ? 'true' : undefined" :aria-describedby="ev.rowErrors[r.key] ? rowId(r.key, 'err') : undefined">
              <option value="">로트 선택</option>
              <option v-for="l in choicesFor(lots, rows, r)" :key="l.storage_lot_id" :value="l.storage_lot_id">{{ lotLabel(l) }}</option>
            </select>
          </td>
          <td>
            <input :id="rowId(r.key, 'qty')" v-model="r.qty" class="form-control" inputmode="decimal" autocomplete="off" :aria-label="`배분 수량 ${i + 1}`" :disabled="disabled" :class="{ 'is-error': !!ev.rowErrors[r.key] }" :aria-invalid="ev.rowErrors[r.key] ? 'true' : undefined" :aria-describedby="ev.rowErrors[r.key] ? rowId(r.key, 'err') : undefined" />
          </td>
          <td>
            <button type="button" class="btn btn--outline btn--neutral btn--md" :aria-label="`행 빼기 ${i + 1}`" :disabled="disabled" @click="dropRow(r.key)">행 빼기</button>
          </td>
        </tr>
        <tr v-for="r in rows.filter((x) => ev.rowErrors[x.key])" :key="`e${r.key}`" class="sl-lot-err">
          <td colspan="3"><p :id="rowId(r.key, 'err')" class="form-error-msg">{{ ev.rowErrors[r.key] }}</p></td>
        </tr>
      </tbody>
    </table>
    <div class="sl-actions">
      <BaseButton weight="outline" type="button" :disabled="disabled" @click="addRow">배분 행 추가</BaseButton>
    </div>
    <p class="sl-hint" role="status" aria-live="polite">{{ ev.summary }}</p>
    <p v-if="ev.state.reason" class="sl-reason">{{ mode === 'edit' ? '수정 저장' : '판매 등록' }}을 할 수 없는 이유: {{ ev.state.reason }}</p>
    <p v-if="serverError" class="form-error-msg" role="alert">{{ serverError }}</p>
    <p v-if="mode === 'register' && lots.every((l) => l.balance_qty <= 0)" class="sl-hint">{{ MSG.noLots }} 저장 로트의 재고를 확인해 주세요.</p>
  </section>

  <section v-else class="sl-ext" aria-label="로트 배분 판매 (MVP-Extended 기능)">
    <h3>로트 배분 판매 (MVP-Extended 기능)</h3>
    <p class="sl-hint">저장 로트가 있는 작형의 로트별 배분 판매와 추천 배분은 확장 단계에서 활성화됩니다.</p>
    <div class="sl-check">
      <input id="sl-n-lot" type="checkbox" disabled />
      <label for="sl-n-lot">로트 배분 모드</label>
    </div>
  </section>
</template>

<style>
section.sl-lot { border-style: solid; }
.sl-lot-table { width: 100%; border-collapse: collapse; margin: 8px 0; }
.sl-lot-table th, .sl-lot-table td { padding: 6px 8px; text-align: left; vertical-align: top; }
.sl-lot-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 720px) { .sl-lot-table th, .sl-lot-table td { padding: 4px; } }
</style>
