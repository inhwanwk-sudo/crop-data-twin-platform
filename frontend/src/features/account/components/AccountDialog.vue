<script setup lang="ts">
// @trace FR-AUTH-28
// Native <dialog> (focus trap, Esc, focus return come from the platform). The content slot is rendered only while open, so a
// one-time secret placed in it leaves the DOM when the dialog closes.
import { nextTick, ref, watch } from 'vue'

const props = defineProps<{ open: boolean; title: string; titleId: string }>()
const emit = defineEmits<{ close: [] }>()
const dlg = ref<HTMLDialogElement | null>(null)

watch(
  () => props.open,
  async (o) => {
    await nextTick()
    const d = dlg.value
    if (!d) return
    if (o && !d.open) d.showModal()
    else if (!o && d.open) d.close()
  },
  { immediate: true, flush: 'post' },
)
</script>

<template>
  <dialog ref="dlg" class="acc-dialog" :aria-labelledby="titleId" @cancel.prevent="emit('close')">
    <div v-if="open" class="acc-dialog__body">
      <h2 :id="titleId">{{ title }}</h2>
      <slot />
    </div>
  </dialog>
</template>
