import { copyFile, mkdir } from "node:fs/promises";
import * as esbuild from "esbuild";

await mkdir("dist/assets", { recursive: true });
await copyFile("index.html", "dist/index.html");
await esbuild.build({
  entryPoints: { app: "src/main.jsx" },
  bundle: true,
  minify: true,
  jsx: "automatic",
  outdir: "dist/assets",
  define: { "process.env.NODE_ENV": '"production"' },
});
