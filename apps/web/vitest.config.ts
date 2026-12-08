import { defineVitestConfig } from '@nuxt/test-utils/config'

export default defineVitestConfig({
  test: {
    environment: 'nuxt',
    include: ['tests/**/*.test.ts'],
    // Fixed time zone so date-time conversion tests are deterministic.
    env: { TZ: 'Europe/Amsterdam' },
  },
})
