import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
 base:'./',
 define:{__STATIC_DEMO__:true},
 plugins:[react(),tailwindcss()],
 build:{
  outDir:'dist-static',
  emptyOutDir:true,
  assetsInlineLimit:100_000_000,
  cssCodeSplit:false,
  rollupOptions:{
   output:{
    format:'iife',
    inlineDynamicImports:true,
    entryFileNames:'assets/app.js',
    assetFileNames:'assets/[name][extname]',
   },
  },
 },
});
