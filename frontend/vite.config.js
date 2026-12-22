import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: { port: 5178, strictPort: true },
  // Used by public.bat: one address serves the pages and forwards /api to the backend (no CORS needed).
  preview: { allowedHosts: true, proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, "") } } },
});
