/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url))

// Tests live outside the Vite root (tests/frontend, PD-19), so bare imports from
// those files cannot walk up to frontend/node_modules. Alias the few packages they use.
const testPackageAliases = ['vue', 'pinia', 'vue-router', '@vue/test-utils', '@vue/server-renderer'].map((name) => ({
  find: new RegExp(`^${name.replace('/', '\\/')}$`),
  replacement: here(`./node_modules/${name}`),
}))

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: [{ find: /^@\//, replacement: here('./src/') }, ...testPackageAliases],
  },
  server: {
    port: 5173,
    // Dev server proxies the API to the backend (WO-002: python -m uvicorn app.main:create_app --factory).
    proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false } },
  },
  build: { sourcemap: true },
  test: {
    root: here('../'),
    include: ['tests/frontend/unit/**/*.test.ts'],
    environment: 'node',
    globals: true,
    reporters: ['default', ['junit', { outputFile: here('../reports/junit-fe-unit.xml') }]],
  },
})
