import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import pages from './src/legal.json'

export default defineConfig({
  plugins: [
    react(), tailwindcss(),
    {
      name: 'legal-page-entries',
      enforce: 'post',
      generateBundle(_, bundle) {
        const index = bundle['index.html']
        if (index?.type !== 'asset') this.error('Missing storefront entry')
        for (const slug of Object.keys(pages)) {
          this.emitFile({ type: 'asset', fileName: slug + '/index.html', source: index.source })
        }
      },
    },
  ],
})
