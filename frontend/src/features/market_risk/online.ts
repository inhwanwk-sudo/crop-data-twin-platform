// @trace FR-RISK-01 FR-DATASRC-01
// Connection state of the screen: a market-risk record and a registry change are ONLINE ONLY (no outbox). Offline the save button is disabled with the reason and everything typed stays.
import { onBeforeUnmount, onMounted, ref } from 'vue'

export function useOnline() {
  const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine)
  const on = () => (online.value = true)
  const off = () => (online.value = false)
  onMounted(() => {
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    online.value = navigator.onLine
  })
  onBeforeUnmount(() => {
    window.removeEventListener('online', on)
    window.removeEventListener('offline', off)
  })
  return online
}
