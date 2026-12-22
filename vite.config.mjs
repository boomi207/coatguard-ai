
import { fileURLToPath, URL } from "node:url"
import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"

const backendUrl =
  process.env.COATGUARD_API_URL || "http://127.0.0.1:8000"

const apiProxy = {
  "/api/backend": {
    target: backendUrl,
    changeOrigin: true,
    rewrite: (path) => path.replace(/^\/api\/backend/, ""),
  },
}

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL(".", import.meta.url)),
    },
  },
  server: {
    host: "0.0.0.0",
    proxy: apiProxy,
  },
  preview: {
    host: "0.0.0.0",
    proxy: apiProxy,
  },
})
