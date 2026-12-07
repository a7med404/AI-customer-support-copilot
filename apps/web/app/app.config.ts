// Nuxt UI theme (ADR 0012). Components use these semantic names, never raw palette classes.
export default defineAppConfig({
  ui: {
    colors: {
      primary: 'indigo', // main actions, focus
      secondary: 'violet', // AI-generated content
      info: 'sky', // retrieved policies
      success: 'emerald', // verified business data, healthy status
      warning: 'amber', // warnings, replay mode, rules
      error: 'red', // errors and validation
      neutral: 'slate', // text, borders, surfaces
    },
  },
})
