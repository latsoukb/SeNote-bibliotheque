// Génère les PDF d'exemple depuis sources/*.html avec Chrome (usage local).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const dir = fs.mkdtempSync('/tmp/gen-');
const chrome = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', `--user-data-dir=${dir}`, '--remote-debugging-port=9350', 'about:blank'], { stdio: 'ignore' });
let target; for (let i = 0; i < 60 && !target; i++) { await sleep(200); try { target = (await (await fetch('http://127.0.0.1:9350/json')).json()).find((t) => t.type === 'page'); } catch {} }
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise((r) => ws.addEventListener('open', r));
let id = 0; const pending = new Map();
ws.addEventListener('message', (m) => { const d = JSON.parse(m.data); if (pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } });
const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
await send('Page.enable');
for (const f of fs.readdirSync(path.join(root, 'sources')).filter((f) => f.endsWith('.html'))) {
  await send('Page.navigate', { url: 'file://' + path.join(root, 'sources', f) });
  await sleep(1200);
  const pdf = await send('Page.printToPDF', { printBackground: true, preferCSSPageSize: true });
  const out = path.join(root, 'documents', f.replace('.html', '.pdf'));
  fs.writeFileSync(out, Buffer.from(pdf.result.data, 'base64'));
  console.log(out, fs.statSync(out).size);
}
chrome.kill(); await sleep(500); try { fs.rmSync(dir, { recursive: true, force: true }); } catch {} process.exit(0);
