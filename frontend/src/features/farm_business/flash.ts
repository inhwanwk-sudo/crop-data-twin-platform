// @trace FR-AUTH-23
// One-shot message that survives a route change: after the first account is created on the page outside the shell, the account
// screen opens and says that FARM_OWNER was granted automatically.
import { ref } from 'vue'

export const flash = ref('')
export function takeFlash(): string {
  const v = flash.value
  flash.value = ''
  return v
}
