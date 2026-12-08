import { chromium } from 'playwright-core';
const exe = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const browser = await chromium.launch({ executablePath: exe, headless: true });
const page = await browser.newPage({ viewport: { width: 1400, height: 950 } });
await page.goto('file:///C:/Users/Administrator/.dsh/memory/star/index.html');
await page.waitForTimeout(1500);
await page.screenshot({ path: 'C:/Users/Administrator/AppData/Local/Temp/star_sem.png' });
console.log('shots ok');
await browser.close();
