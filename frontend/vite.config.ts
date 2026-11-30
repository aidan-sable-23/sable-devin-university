import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The build goes into app/static, which the API serves under /static/.
export default defineConfig({
  base: "/static/",
  plugins: [react()],
  build: { outDir: "../app/static", emptyOutDir: true },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
