// Nuxt UI theme (ADR 0012). Components use these semantic names, never raw palette classes.
// Information-source colours (the sign plates) are separate tokens in assets/css/main.css.
export default defineAppConfig({
  ui: {
    colors: {
      primary: 'zinc', // main actions: graphite, like the sign plates
      secondary: 'yellow',
      info: 'blue',
      success: 'emerald',
      warning: 'orange', // kept clearly apart from the AI plate's yellow
      error: 'red',
      neutral: 'zinc',
    },
  },
})
