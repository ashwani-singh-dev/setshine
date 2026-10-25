import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { viteSingleFile } from 'vite-plugin-singlefile';

// The app loads one self-contained HTML document into WKWebView with
// pywebview's `html=` option, so no local HTTP server is needed. Fonts,
// styles and scripts are all inlined.
export default defineConfig({
  plugins: [react(), viteSingleFile({ removeViteModuleLoader: true })],
  base: './',
  build: {
    outDir: '../src/setshine/ui/static',
    emptyOutDir: true,
    assetsInlineLimit: 100_000_000,
    cssCodeSplit: false,
    target: 'safari16',
    reportCompressedSize: false,
  },
});
