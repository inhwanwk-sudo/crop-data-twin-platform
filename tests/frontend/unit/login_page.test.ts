import { createSSRApp } from 'vue'
import { renderToString } from '@vue/server-renderer'
import { createMemoryHistory } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import LoginPage from '@/features/auth/pages/LoginPage.vue'
import { collectRoutes, createAppRouter } from '@/app/router'
import { useAuthStore } from '@/stores/auth'

async function render() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createAppRouter(createMemoryHistory(), collectRoutes(), useAuthStore())
  await router.push('/login')
  await router.isReady()
  const app = createSSRApp(LoginPage)
  app.use(pinia).use(router)
  return renderToString(app)
}

describe('LoginPage markup (SSR render; jsdom is not an approved package)', () => {
  it('has labelled user_id and password inputs wired by for/id', async () => {
    const html = await render()
    expect(html).toMatch(/<label[^>]*for="login-user-id"/)
    expect(html).toMatch(/<input[^>]*id="login-user-id"/)
    expect(html).toMatch(/<label[^>]*for="login-password"/)
    expect(html).toMatch(/<input[^>]*id="login-password"/)
    expect(html).toMatch(/type="password"/)
  })
  it('login button starts disabled (state matrix) with a visible reason', async () => {
    const html = await render()
    expect(html).toMatch(/<button[^>]*disabled[^>]*>[\s\S]*?로그인/)
    expect(html).toContain('사용자 ID와 비밀번호를 입력하면 로그인할 수 있습니다')
  })
  it('shows the sign-up secondary action and the platform wordmark', async () => {
    const html = await render()
    expect(html).toContain('회원가입')
    expect(html).toContain('무안지역 영농경영플랫폼')
    expect(html).toContain('Crop Data Twin Platform')
  })
  it('password toggle is an accessible button', async () => {
    const html = await render()
    expect(html).toMatch(/aria-label="비밀번호 표시"/)
    expect(html).toMatch(/aria-pressed="false"/)
  })
  it('renders no header/menu (pre-auth screen has no context header, ADR-0062)', async () => {
    const html = await render()
    expect(html).not.toMatch(/<nav|<header/)
  })
})
