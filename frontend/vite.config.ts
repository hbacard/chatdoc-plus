import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Every browser supported here reads woff2: leave the older font formats out of the package.
const onlyWoff2 = {
  name: "only-woff2",
  enforce: "pre" as const,
  transform: (code: string, id: string) =>
    id.includes("katex.min.css")
      ? code.replace(/,url\([^)]+\.(?:woff|ttf)\) format\("[^"]+"\)/g, "")
      : undefined,
};

export default defineConfig({
  plugins: [onlyWoff2, react(), tailwindcss()],
  // The build is committed and shipped in the Python package, so users don't need Node.
  build: { outDir: "../src/chatdoc_plus/web", emptyOutDir: true, chunkSizeWarningLimit: 1200 },
  server: { proxy: { "/api": "http://127.0.0.1:8501" } },
});
