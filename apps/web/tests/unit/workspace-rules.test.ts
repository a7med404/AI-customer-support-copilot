import { readdirSync, readFileSync } from 'node:fs'
import { join, relative } from 'node:path'
import { describe, expect, it } from 'vitest'

const APP_DIR = join(__dirname, '..', '..', 'app')

function sourceFiles(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = join(directory, entry.name)
    if (entry.isDirectory()) return sourceFiles(path)
    return /\.(vue|ts)$/.test(entry.name) ? [path] : []
  })
}

function findings(pattern: RegExp): string[] {
  return sourceFiles(APP_DIR).flatMap(path =>
    readFileSync(path, 'utf8')
      .split('\n')
      .flatMap((line, index) => (pattern.test(line) ? [`${relative(APP_DIR, path)}:${index + 1}`] : [])),
  )
}

const PALETTE = 'slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose'

describe('workspace rules', () => {
  it('uses Nuxt UI semantic colours, never raw palette classes (ADR 0012)', () => {
    // e.g. text-slate-500, bg-red-50, ring-indigo-600/40; app.config.ts names palettes as strings.
    const rawColour = new RegExp(`\\b[a-z-]+-(${PALETTE})-\\d{2,3}\\b`)
    expect(findings(rawColour)).toEqual([])
  })

  it('respects reduced motion for every animation and transition', () => {
    const css = readFileSync(join(APP_DIR, 'assets', 'css', 'main.css'), 'utf8')
    const block = css.slice(css.indexOf('@media (prefers-reduced-motion: reduce)'))
    expect(block).toContain('animation-duration: 0.01ms !important')
    expect(block).toContain('transition-duration: 0.01ms !important')
  })

  it('never renders HTML from data (docs/security.md, T10)', () => {
    expect(findings(/v-html|innerHTML/)).toEqual([])
  })
})
