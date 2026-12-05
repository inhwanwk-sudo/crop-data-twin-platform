/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "1" = use the in-repo mock fetch adapter instead of the backend (dev/E2E only). */
  readonly VITE_API_MOCK?: string
}

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<object, object, unknown>
  export default component
}
