import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default defineConfig({
  plugins: [react(), tailwind()],
  server: {
    allowedHosts: [".ngrok-free.app", ".ngrok-free.dev"],
    proxy: {
      "/api": "http://localhost:8000",
      "/llm-websocket": { target: "ws://localhost:8000", ws: true },
    },
  },
});
