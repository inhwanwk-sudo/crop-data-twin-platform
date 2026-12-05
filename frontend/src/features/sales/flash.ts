// @trace FR-SALE-01
// One-shot message that survives the route change from 판매 등록 (SCR-SALE-01) to the list (SCR-SALE-02).
import { ref } from 'vue'

export const flash = ref('')
export function takeFlash(): string {
  const v = flash.value
  flash.value = ''
  return v
}
