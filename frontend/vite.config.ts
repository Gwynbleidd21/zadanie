import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      // The backend serves its versioned API under /api/v1, so paths are forwarded unchanged.
      "/api": "http://localhost:8000",
    },
  },
});
