import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
if (process.env.VERCEL && !/^https:\/\/[^/\s?#]+\/?$/.test(process.env.VITE_BACKEND_ORIGIN || "")) {
  throw new Error("Set VITE_BACKEND_ORIGIN to the HTTPS origin of the workshop backend in Vercel.");
}
export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
