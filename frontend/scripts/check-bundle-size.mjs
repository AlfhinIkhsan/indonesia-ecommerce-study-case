import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { gzipSync } from "node:zlib";

const dist = path.resolve("dist", "assets");
const baselineGzipBytes = 198_275;
const budgetBytes = Math.ceil(baselineGzipBytes * 1.1);
const files = (await readdir(dist)).filter((file) => file.endsWith(".js"));
const gzipBytes = (
  await Promise.all(
    files.map(async (file) => gzipSync(await readFile(path.join(dist, file))).length),
  )
).reduce((total, size) => total + size, 0);

console.log(`JavaScript gzip: ${gzipBytes} bytes (budget: ${budgetBytes} bytes)`);
if (gzipBytes > budgetBytes) {
  throw new Error("Compressed JavaScript exceeds the 10% growth budget.");
}
