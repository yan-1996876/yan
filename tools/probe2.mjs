
import { pathToFileURL } from "node:url";
const p = String.raw`C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\resources\app.asar\dsh\node_modules\@deepseek-ai\dsh-app-boot\lib\index.js`;
const mod = await import(pathToFileURL(p).href);
const anchor = String.raw`C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\resources\app.asar\dsh\node_modules\@deepseek-ai\dsh\package.json`;
const prof = mod.loadProfile("dsh", "desktop", anchor, String.raw`C:\Users\Administrator\.dsh`, { userLayer: false });
console.log("APPLIED", p.length > 0);
console.log("loaded:", prof.layers.map(l => l.packageName).join(","));
console.log("skipped:", prof.skippedBundles.map(s => s.packageName).join(",") || "none");
for (const s of prof.skippedBundles.slice(0,5)) console.log(" -", s.packageName, "=>", String(s.reason).slice(0,160));
