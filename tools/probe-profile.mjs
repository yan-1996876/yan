
const base = "file:///C:/Users/Administrator/AppData/Local/Programs/DeepSeek%20Harness/resources/app.asar/dsh/node_modules/@deepseek-ai/dsh-app-boot/lib/index.js";
const mod = await import(base);
const anchor = "C:\Users\Administrator\AppData\Local\Programs\DeepSeek Harness\resources\app.asar\dsh\node_modules\@deepseek-ai\dsh\package.json";
const p = mod.loadProfile("dsh", "desktop", anchor, "C:\Users\Administrator\.dsh", { userLayer: false });
console.log("loaded:", p.layers.map(l => l.packageName).join(", "));
console.log("skipped:", JSON.stringify(p.skippedBundles, null, 2));
