<script setup lang="ts">
// CMP-BTN-001 Button (+ link variant for navigation actions, e.g. 회원가입 -> SCR-ACCOUNT-05).
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

const props = withDefaults(
  defineProps<{
    weight?: 'filled' | 'outline'
    intent?: 'neutral' | 'danger'
    size?: 'sm' | 'md' | 'lg'
    type?: 'button' | 'submit'
    disabled?: boolean
    loading?: boolean
    /** When set, renders a router link styled as a button. */
    to?: string
  }>(),
  { weight: 'filled', intent: 'neutral', size: 'md', type: 'button', disabled: false, loading: false, to: undefined },
)

const classes = computed(() => ['btn', `btn--${props.weight}`, `btn--${props.intent}`, `btn--${props.size}`])
</script>

<template>
  <RouterLink v-if="to" :to="to" :class="classes"><slot /></RouterLink>
  <button v-else :type="type" :class="classes" :disabled="disabled || loading" :aria-busy="loading ? 'true' : undefined">
    <span v-if="loading" class="btn__spinner" aria-hidden="true" />
    <slot />
  </button>
</template>
