#!/usr/bin/env node
// ask-qwen: 直接问通义千问（DashScope OpenAI 兼容接口）
// 用法: node ask-qwen.mjs "问题" [--model qwen-plus] [--system "..."]
import { readFileSync, existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

const KEY_FILE = join(homedir(), '.dsh', 'secrets', 'qwen.txt');
const BASE = 'https://dashscope.aliyuncs.com/compatible-mode/v1';

const argv = process.argv.slice(2);
let model = 'qwen-plus';
let system = '';
const parts = [];
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === '--model') { model = argv[++i]; }
  else if (a === '--system') { system = argv[++i]; }
  else parts.push(a);
}
const question = parts.join(' ').trim();

if (!existsSync(KEY_FILE)) {
  console.error('no-key: 缺少 ' + KEY_FILE);
  process.exit(2);
}
const key = readFileSync(KEY_FILE, 'utf8').trim();
if (!key) {
  console.error('no-key: 文件是空的');
  process.exit(2);
}
if (!question) {
  console.error('usage: ask-qwen "问题" [--model qwen-plus]');
  process.exit(2);
}

const messages = [];
if (system) messages.push({ role: 'system', content: system });
messages.push({ role: 'user', content: question });

const t0 = Date.now();
let res;
try {
  res = await fetch(BASE + '/chat/completions', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + key },
    body: JSON.stringify({ model, messages, temperature: 0.7 }),
  });
} catch (e) {
  console.error('network-error: ' + (e && e.message ? e.message : e));
  process.exit(3);
}
const raw = await res.text();
if (!res.ok) {
  console.error('http-' + res.status + ': ' + raw.slice(0, 500));
  process.exit(4);
}
let data;
try { data = JSON.parse(raw); } catch { console.error('bad-json: ' + raw.slice(0, 300)); process.exit(5); }
const text = data?.choices?.[0]?.message?.content ?? '';
const usage = data?.usage ?? {};
console.log(text.trim());
console.error(`[${model} ${Date.now() - t0}ms in=${usage.prompt_tokens ?? '?'} out=${usage.completion_tokens ?? '?'}]`);
