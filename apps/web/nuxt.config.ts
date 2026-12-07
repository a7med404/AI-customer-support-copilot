import tailwindcss from '@tailwindcss/vite'

// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: true },
  modules: ['@nuxt/eslint', '@nuxt/test-utils/module'],
  css: ['~/assets/css/main.css'],
  // Components are named by file name; folders only group them (components/ticket/…).
  components: [{ path: '~/components', pathPrefix: false }],
  vite: {
    plugins: [tailwindcss()],
  },
  app: {
    head: {
      title: 'SupportPilot',
      htmlAttrs: { lang: 'en' },
    },
  },
  runtimeConfig: {
    // Server-only: never exposed to the browser. Override with NUXT_API_BASE_URL.
    apiBaseUrl: 'http://127.0.0.1:8000',
  },
})
