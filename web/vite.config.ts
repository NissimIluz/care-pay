import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server on 5173; API calls under /api are proxied to the Flask backend on 5000.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:5000",
    },
  },
});
