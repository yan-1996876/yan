
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const SECRET = 'C:/Users/Administrator/.dsh/secrets/doubao.txt';
const KEY = readFileSync(SECRET, 'utf8').split(/\r?\n/)[0].trim();
const BASE = 'https://ark.cn-beijing.volces.com/api/v3/chat/completions';

const args = process.argv.slice(2);
// 简称 → 完整 ID（2026-11-01：pro 已开通）
const ALIAS = {
  pro: 'doubao-seed-2-1-pro-260915',
  'pro-old': 'doubao-seed-2-1-pro-260628',
  turbo: 'doubao-seed-2-1-turbo-260628',
  lite: 'doubao-seed-2-1-lite-260915',
};
let model = ALIAS.pro;
let system = '';
let out = '';
let maxTokens = 2048;
const parts = [];
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === '--model') { const m = args[++i]; model = ALIAS[m] ?? m; }
  else if (a === '--system') { system = args[++i]; }
  else if (a === '--out') { out = args[++i]; }
  else if (a === '--max') { maxTokens = Number(args[++i]); }
  else parts.push(a);
}
const prompt = parts.join(' ');
if (!prompt) { console.error('用法: node ask-doubao.mjs [--model M] [--system S] [--out FILE] 你的问题'); process.exit(2); }

const messages = [];
if (system) messages.push({ role: 'system', content: system });
messages.push({ role: 'user', content: prompt });

const t0 = Date.now();
const resp = await fetch(BASE, {
  method: 'POST',
  headers: { 'Authorization': `Bearer ${KEY}`, 'Content-Type': 'application/json' },
  body: JSON.stringify({ model, messages, max_tokens: maxTokens }),
});
const ms = Date.now() - t0;
const raw = await resp.text();
let data;
try { data = JSON.parse(raw); } catch { data = null; }

let text;
if (!resp.ok) {
  const code = data?.error?.code ?? resp.status;
  const msg = data?.error?.message ?? raw.slice(0, 300);
  text = `ERROR ${code}: ${msg}`;
} else {
  const c = data.choices?.[0]?.message ?? {};
  text = (c.content ?? '').trim();
  if (!text && c.reasoning_content) text = '[仅思考内容] ' + c.reasoning_content.trim().slice(0, 800);
}

const usage = data?.usage ?? {};
const header = `# ${model} · ${(ms/1000).toFixed(1)}s · in=${usage.prompt_tokens ?? '?'} out=${usage.completion_tokens ?? '?'}\n\n`;
const result = header + text + '\n';
if (out) writeFileSync(out, result, 'utf8');
console.log(`ok ${(ms/1000).toFixed(1)}s chars=${text.length}` + (out ? ` -> ${out}` : ''));
