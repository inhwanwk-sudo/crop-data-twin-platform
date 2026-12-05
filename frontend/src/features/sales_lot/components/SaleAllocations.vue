<script setup lang="ts">
// @trace FR-SALE-03
// SCR-SALE-02 detail panel: the "배분 내역" button and the allocation list of one sale (lot, allocated quantity; read only, SALES_VIEW). It sits in the
// action row of SaleDetail (two root nodes: the button, then a full-width block). An allocation sale gets an enabled button; a sale without allocations (or a
// read that cannot be answered) keeps the W3 disabled button with its reason, so the Core direct-deduction sale looks as before. No unit price or amount
// is read or shown here. The loaded rows are reported to the host (`loaded`) for the cancel notice and the correction form.
import { ref, watch } from 'vue'
import BaseButton from '@/components/BaseButton.vue'
import { getAllocations } from '../api'
import { formatQty } from '../rules'
import type { AllocationRow } from '../types'

const props = defineProps<{ saleId: string; farm: string; legacyReason: string; reloadKey?: string | number }>()
const emit = defineEmits<{ loaded: [items: AllocationRow[]] }>()

type Load = { kind: 'loading' } | { kind: 'unknown' } | { kind: 'none' } | { kind: 'list'; items: AllocationRow[]; total: number }
const state = ref<Load>({ kind: 'loading' })
const open = ref(false)

let token = 0
async function load() {
  const mine = ++token
  state.value = { kind: 'loading' }
  try {
    const r = await getAllocations(props.saleId, props.farm)
    if (mine !== token) return
    const live = r.items
    state.value = live.length > 0 ? { kind: 'list', items: live, total: r.total_allocated_qty } : { kind: 'none' }
    emit('loaded', live)
  } catch {
    if (mine !== token) return
    state.value = { kind: 'unknown' }
    emit('loaded', [])
  }
}
watch(() => [props.saleId, props.farm, props.reloadKey] as const, () => {
  open.value = false
  void load()
}, { immediate: true })
</script>

<template>
  <BaseButton
    v-if="state.kind === 'list'"
    weight="outline"
    :aria-expanded="open ? 'true' : 'false'"
    @click="open = !open"
  >배분 내역</BaseButton>
  <BaseButton v-else weight="outline" :disabled="true">배분 내역</BaseButton>
  <div class="sl-lot-detail" style="flex: 1 0 100%">
    <section v-if="state.kind === 'list' && open" class="sl-lot-list" aria-label="배분 내역 목록">
      <table class="sl-lot-table" aria-label="로트별 배분 수량">
        <thead>
          <tr><th scope="col">로트</th><th scope="col">입고일</th><th scope="col">배분 수량</th><th scope="col">로트 잔량</th></tr>
        </thead>
        <tbody>
          <tr v-for="a in state.items" :key="a.allocation_id">
            <td>{{ a.lot_code }}<span v-if="a.lot_cancelled"> (로트 취소됨)</span></td>
            <td>{{ a.stored_at ? a.stored_at.slice(0, 10) : '-' }}</td>
            <td>{{ formatQty(a.allocated_qty) }}</td>
            <td>{{ formatQty(a.balance_qty) }}</td>
          </tr>
        </tbody>
      </table>
      <p class="sl-hint">배분 합계 {{ formatQty(state.total) }}. 읽기 전용입니다. 정정과 취소는 이 화면의 수정·판매 취소에서 합니다.</p>
    </section>
    <p v-if="state.kind === 'none'" class="sl-reason">배분 내역: 이 판매는 로트 배분 판매가 아닙니다(작형의 판매가능 수량에서 바로 차감).</p>
    <p v-else-if="state.kind === 'unknown'" class="sl-reason">배분 내역(MVP-Extended 기능): {{ legacyReason }}</p>
  </div>
</template>
