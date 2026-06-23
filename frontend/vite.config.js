import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
function toLocalPath(relativePath) {
    const pathname = decodeURIComponent(new URL(relativePath, import.meta.url).pathname);
    return /^\/[A-Za-z]:\//.test(pathname) ? pathname.slice(1) : pathname;
}
const rootDir = toLocalPath(".");
const setupFile = toLocalPath("./src/test-setup.ts");
export default defineConfig({
    root: rootDir,
    plugins: [react()],
    test: {
        environment: "jsdom",
        setupFiles: setupFile
    }
});
