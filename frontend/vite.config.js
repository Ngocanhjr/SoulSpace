import path from "path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

const repositoryName = process.env.GITHUB_REPOSITORY?.split("/")[1] || "";
const isUserOrOrgPagesRepo = repositoryName.toLowerCase().endsWith(".github.io");
const base = process.env.GITHUB_ACTIONS
  ? (isUserOrOrgPagesRepo ? "/" : `/${repositoryName}/`)
  : "/";
const backend = process.env.SOULSPACE_BACKEND_URL || "http://127.0.0.1:8080";

export default defineConfig({
  base,
  preview: {
    proxy: {
      "/api": { target: backend, changeOrigin: true },
    },
  },
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/api": backend,
      "/login": backend,
      "/logout": backend,
    },
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
})
