import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Dev only: proxy /api ke backend FastAPI lokal (127.0.0.1:8000) supaya
// frontend tidak perlu tahu alamat backend saat development.
// Production (Cloudflare Pages): set VITE_API_BASE_URL ke alamat backend.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
  // Phase 9: `npm run preview` menyajikan hasil build (dist/) dengan
  // proxy /api yang sama — cara menjalankan frontend di laptop tanpa
  // dev server. Jalankan: `npm run preview -- --port 5173 --strictPort`
  // (tambah `--host <IP-Tailscale>` untuk akses dari HP via Tailscale).
  preview: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    pool: "threads",
    fileParallelism: false,
    testTimeout: 20000,
  },
});
