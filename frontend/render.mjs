import { bundle } from "@remotion/bundler";
import { selectComposition, renderMedia } from "@remotion/renderer";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
const [plan, output, crf, browser] = process.argv.slice(2);
const inputProps = JSON.parse(await readFile(plan, "utf8"));
const serveUrl = await bundle({
  entryPoint: fileURLToPath(new URL("./video/index.tsx", import.meta.url)),
  publicDir: path.dirname(plan),
});
const shared = {
  serveUrl,
  inputProps,
  browserExecutable: browser || null,
  chromiumOptions: { gl: "angle" },
};
const composition = await selectComposition({ ...shared, id: "Reel" });
await renderMedia({
  ...shared,
  composition,
  outputLocation: output,
  codec: "h264",
  pixelFormat: "yuv420p",
  crf: Number(crf),
  concurrency: 2,
  muted: true,
});
