// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: true },
  modules: ['@nuxt/eslint', '@nuxt/test-utils/module', '@nuxt/ui'],
  css: ['~/assets/css/main.css'],
  // Components are named by file name; folders only group them (components/ticket/…).
  components: [{ path: '~/components', pathPrefix: false }],
  // Nuxt UI (ADR 0012). The workspace makes no third-party requests: no web-font downloads, and
  // icons come from the locally installed lucide collection, bundled into the client.
  // Light mode only until a dark theme is designed and checked for contrast.
  ui: {
    fonts: false,
    colorMode: false,
    // The standard semantic colours plus four category families (app.config.ts).
    theme: {
      colors: [
        'primary',
        'secondary',
        'info',
        'success',
        'warning',
        'error',
        'booking',
        'money',
        'onsite',
        'incident',
      ],
    },
  },
  icon: {
    clientBundle: { scan: true },
    fallbackToApi: false,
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
