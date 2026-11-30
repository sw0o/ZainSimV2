import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import type { Plugin } from 'vite'

/** Emits dist/sw.js with the exact list of files of this build, so every page,
 *  font and chunk is cached on first visit and the shell opens without the server. */
export function serviceWorker(): Plugin {
  return {
    name: 'zainsim-sw',
    apply: 'build',
    generateBundle(_, bundle) {
      const files = ['/', '/theme.js', '/favicon.svg', '/manifest.webmanifest', '/icon-192.png', '/icon-512.png', '/icon-maskable.png', '/apple-touch-icon.png', ...Object.keys(bundle).filter((f) => f !== 'index.html').map((f) => '/' + f)]
      const version = createHash('sha256').update(files.join('\n')).digest('hex').slice(0, 12)
      const src = readFileSync(join(__dirname, 'sw.template.js'), 'utf8').replace('__VERSION__', version).replace('__FILES__', JSON.stringify(files))
      this.emitFile({ type: 'asset', fileName: 'sw.js', source: src })
    },
  }
}
