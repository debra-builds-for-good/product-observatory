import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// In dev, /api calls are proxied to the FastAPI backend on :8001.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5174,
    proxy: { "/api": process.env.VITE_API_TARGET || "http://localhost:8001" },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.ts",
  },
});
