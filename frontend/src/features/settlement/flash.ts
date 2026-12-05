// @trace FR-SETTLE-01 FR-SETTLE-02
// One-shot message that survives a route change between the two settlement screens.
import { ref } from 'vue'

export const flash = ref('')
export function takeFlash(): string {
  const v = flash.value
  flash.value = ''
  return v
}
