import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig({
  define: {
    "import.meta.env.VITE_BROWSER_SPEECH": JSON.stringify(
      process.env.VERCEL === "1" || process.env.VITE_BROWSER_SPEECH === "true"
    ),
  },
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
