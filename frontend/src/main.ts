import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createWebHistory } from 'vue-router'
import App from './app/App.vue'
import { collectRoutes, createAppRouter } from './app/router'
import { buildClient } from './api'
import { useAuthStore } from './stores/auth'
import { useAccessStore } from './shell/access'
import { registerServiceWorker } from './sw/register'
import './styles/tokens.css'
import './styles/base.css'
import './styles/components.css'

async function bootstrap() {
  const app = createApp(App)
  const pinia = createPinia()
  app.use(pinia)

  const auth = useAuthStore(pinia)
  const router = createAppRouter(createWebHistory(), collectRoutes(), auth)
  const client = await buildClient(auth.session, () => {
    auth.clear()
    void router.push({ name: 'login', query: { redirect: router.currentRoute.value.fullPath } })
  })
  auth.bindClient(client)
  useAccessStore(pinia) // starts loading GET /auth/me as soon as a login happens (and drops it on logout)

  app.use(router)
  await router.isReady()
  app.mount('#app')
  registerServiceWorker()
}

void bootstrap()
