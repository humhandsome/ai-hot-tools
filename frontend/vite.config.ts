import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
// @ts-expect-error Node is available at config runtime; this project does not ship Node types.
import { fileURLToPath } from "node:url";

const rootDir = fileURLToPath(new URL(".", import.meta.url));
const setupFile = fileURLToPath(new URL("./src/test-setup.ts", import.meta.url));

export default defineConfig({
  root: rootDir,
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: setupFile
  }
});
