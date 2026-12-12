// Renders the GitHub social preview (1280x640) to docs/social-preview.png in the JamDevLab house style:
// left column icon, name, tagline, subline and footer; right side the real product (see CONFIG.variant).
// Usage: node tools/make-social.mjs [--variant phones|watches|window|terminal|icon] [--out file.png]
// Needs Chrome/Chromium/Edge (set CHROME=<path> if not found), no npm packages: the page is rendered in
// headless Chrome over the DevTools protocol (CDP) and all images are embedded as data: URIs.
// Upload: GitHub repo > Settings > General > Social preview.
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

// ---- Edit this block per project ------------------------------------------------------------
const CONFIG = {
  name: 'BeatSaver Playlist Proxy',
  tag: 'Sync your private BeatSaver playlists in Beat Saber',  // same text as in the README header
  sub: ['Logs in for you, serves your LAN.'],  // one or two short lines
  foot: ['AGPL-3.0', 'Docker', 'Self-hosted'],  // shown after "Open source ·"
  icon: 'docs/icon.svg',
  colors: { bg: '#11111a', text: '#eceef4', accent: '#ff3b5c', muted: '#9a9db0', frame: '#34364a' },
  // phones: 1-3 phone screenshots, centre first | watches: 1-3 round watch screenshots, centre first
  // window: one screenshot in a window frame
  // terminal: text file shown in a terminal | icon: big icon and chips, only if there is nothing to show
  variant: 'terminal',   // service without UI: real commands and output
  phones: ['docs/screenshots/en/1.png', 'docs/screenshots/en/2.png', 'docs/screenshots/en/3.png'],
  watches: ['docs/screenshots/en/1.png', 'docs/screenshots/en/2.png', 'docs/screenshots/en/3.png'],
  window: { image: 'docs/screenshots/en/overview.png', title: 'BeatSaver Playlist Proxy' },
  terminal: { file: 'docs/social-terminal.txt', title: 'bash' },
  chips: ['One-click sync', 'Several playlists', 'Outage fallback'],
  out: 'docs/social-preview.png',
};
// -----------------------------------------------------------------------------------------------

const arg = (name) => { const i = process.argv.indexOf(`--${name}`); return i > 0 ? process.argv[i + 1] : undefined; };
const ROOT = path.resolve(arg('root') ?? path.join(path.dirname(fileURLToPath(import.meta.url)), '..'));
const variant = arg('variant') ?? CONFIG.variant;
const OUT = path.resolve(ROOT, arg('out') ?? CONFIG.out);
const PROFILE = path.join(ROOT, '.tools', 'chrome-social');   // .tools/ is git-ignored; no system temp folder
const BROWSERS = [process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
const browser = BROWSERS.find((b) => b && fs.existsSync(b));
if (!browser) { console.error('No Chrome/Chromium/Edge found (set the CHROME environment variable).'); process.exit(1); }
if (!['phones', 'watches', 'window', 'terminal', 'icon'].includes(variant)) { console.error(`Unknown variant: ${variant}`); process.exit(1); }

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const TYPES = { '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml', '.webp': 'image/webp' };
const dataUri = (file) => {
  const full = path.join(ROOT, file);
  if (!fs.existsSync(full)) { console.error(`Missing file: ${file}`); process.exit(1); }
  return `data:${TYPES[path.extname(file).toLowerCase()] ?? 'image/png'};base64,${fs.readFileSync(full).toString('base64')}`;
};
const c = CONFIG.colors;

const right = {
  phones() {
    const shots = CONFIG.phones.slice(0, 3);
    // Positions for 1, 2 or 3 phones; the first screenshot is always in front.
    const layouts = { 1: [[808, 77, 0]], 2: [[860, 77, 4], [720, 95, -4]], 3: [[808, 77, 0], [668, 95, -5], [948, 95, 5]] };
    return shots.map((s, i) => {
      const [x, y, r] = layouts[shots.length][i];
      return `<div class="phone" style="left:${x}px;top:${y}px;transform:rotate(${r}deg);z-index:${3 - i}"><img src="${dataUri(s)}"></div>`;
    }).join('');
  },
  watches() {
    const shots = CONFIG.watches.slice(0, 3);
    // Round faces in a bezel: [left, top, diameter]; the first screenshot is always in front and largest.
    const layouts = { 1: [[790, 145, 350]], 2: [[850, 160, 320], [690, 200, 250]], 3: [[805, 150, 340], [655, 215, 240], [1025, 215, 240]] };
    return shots.map((s, i) => {
      const [x, y, d] = layouts[shots.length][i];
      return `<div class="watch" style="left:${x}px;top:${y}px;width:${d}px;height:${d}px;z-index:${3 - i}"><img src="${dataUri(s)}"></div>`;
    }).join('');
  },
  window: () => `<div class="win"><div class="bar"><i></i><i></i><i></i><span>${esc(CONFIG.window.title)}</span></div>
    <img class="winshot" src="${dataUri(CONFIG.window.image)}"></div>`,
  terminal() {
    const text = fs.readFileSync(path.join(ROOT, CONFIG.terminal.file), 'utf8').replace(/\s+$/, '');
    const lines = text.split('\n').map((l) => l.startsWith('$ ') ? `<b>$</b> ${esc(l.slice(2))}` : esc(l)).join('\n');
    return `<div class="win"><div class="bar"><i></i><i></i><i></i><span>${esc(CONFIG.terminal.title)}</span></div><pre>${lines}</pre></div>`;
  },
  icon: () => `<div class="big"><img src="${dataUri(CONFIG.icon)}"><div class="chips">${CONFIG.chips.map((t) => `<span>${esc(t)}</span>`).join('')}</div></div>`,
};

const html = `<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1280px;height:640px;overflow:hidden}
body{font-family:"Noto Sans","DejaVu Sans",sans-serif;color:${c.text};position:relative;background:${c.bg}}
.left{position:absolute;overflow:hidden;left:64px;top:30px;bottom:80px;width:560px;display:flex;flex-direction:column;justify-content:center}
.icon{width:140px;height:140px;border-radius:32px;box-shadow:0 10px 30px rgba(0,0,0,.5)}
h1{font-size:80px;font-weight:800;letter-spacing:-2px;line-height:1;margin-top:36px}
.tag{font-size:38px;font-weight:600;color:${c.accent};margin-top:16px;line-height:1.2}
.sub{font-size:23px;line-height:1.45;color:${c.muted};margin-top:22px;max-width:540px}
.foot{position:absolute;left:64px;bottom:40px;font-size:19px;color:${c.muted};letter-spacing:.3px}
.foot b{color:${c.accent}}
.phone{position:absolute;width:226px;height:458px;border-radius:26px;border:3px solid ${c.frame};background:${c.bg};
  overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.6)}
.phone img{width:100%;height:100%;object-fit:cover;object-position:top}
.watch{position:absolute;border-radius:50%;border:10px solid ${c.frame};background:#000;overflow:hidden;
  box-shadow:0 20px 50px rgba(0,0,0,.6)}
.watch img{width:100%;height:100%;object-fit:cover}
.win{position:absolute;left:660px;top:90px;width:572px;height:460px;border-radius:14px;border:2px solid ${c.frame};
  background:${c.bg};overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.6);display:flex;flex-direction:column}
.bar{height:34px;flex:none;display:flex;align-items:center;gap:8px;padding:0 14px;background:rgba(255,255,255,.05);
  border-bottom:1px solid ${c.frame}}
.bar i{width:12px;height:12px;border-radius:50%;background:${c.frame}}
.bar span{margin-left:10px;font-size:15px;color:${c.muted}}
.winshot{flex:1;min-height:0;width:100%;object-fit:cover;object-position:top left}
pre{flex:1;padding:18px 20px;font:17px/1.5 "DejaVu Sans Mono","Noto Sans Mono",monospace;color:${c.text};white-space:pre-wrap;overflow:hidden}
pre b{color:${c.accent};font-weight:700}
.big{position:absolute;left:700px;top:0;bottom:0;width:500px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:40px}
.big img{width:260px;height:260px;border-radius:58px;box-shadow:0 20px 50px rgba(0,0,0,.6)}
.chips{display:flex;flex-wrap:wrap;justify-content:center;gap:12px}
.chips span{font-size:20px;padding:8px 18px;border-radius:999px;border:1px solid ${c.frame};background:rgba(255,255,255,.05)}
</style></head><body>
<div class="left">
  <img class="icon" src="${dataUri(CONFIG.icon)}">
  <h1>${esc(CONFIG.name)}</h1>
  <div class="tag">${esc(CONFIG.tag)}</div>
  <div class="sub">${CONFIG.sub.map(esc).join('<br>')}</div>
</div>
<div class="foot"><b>Open source</b> &middot; ${CONFIG.foot.map(esc).join(' &middot; ')}</div>
${right[variant]()}
</body></html>`;

// Long names and taglines are shrunk until they fit the left column (name at most 2 lines, tagline and
// subline at most 3 lines each), so nothing is clipped. Runs in the page after layout.
const FIT = `(() => {
  const fit = (sel, min, lines) => {
    const el = document.querySelector(sel);
    let size = parseFloat(getComputedStyle(el).fontSize);
    const line = () => parseFloat(getComputedStyle(el).lineHeight) || size * 1.2;
    while (size > min && (el.scrollWidth > el.clientWidth || el.offsetHeight > line() * lines + 2)) { el.style.fontSize = (--size) + 'px'; }
  };
  fit('h1', 40, 2); fit('.tag', 22, 3); fit('.sub', 16, 3);
})()`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(PROFILE, { recursive: true });
const port = 9300 + Math.floor(Math.random() * 500);
const chrome = spawn(browser, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${PROFILE}`,
  '--no-first-run', '--disable-gpu', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });
process.on('exit', () => chrome.kill());
try {
  let targets;
  for (let i = 0; i < 50 && !targets; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch { await sleep(200); } }
  if (!targets) throw new Error('Chrome did not start');
  const ws = new WebSocket(targets.find((t) => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener('open', r));
  let id = 0; const pending = new Map();
  ws.addEventListener('message', (m) => {
    const d = JSON.parse(m.data);
    if (d.id && pending.has(d.id)) { const [res, rej] = pending.get(d.id); pending.delete(d.id); d.error ? rej(new Error(d.error.message)) : res(d.result); }
  });
  const cdp = (method, params = {}) => new Promise((res, rej) => { const n = ++id; pending.set(n, [res, rej]); ws.send(JSON.stringify({ id: n, method, params })); });
  await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride', { width: 1280, height: 640, deviceScaleFactor: 1, mobile: false });
  const { frameTree } = await cdp('Page.getFrameTree');
  await cdp('Page.setDocumentContent', { frameId: frameTree.frame.id, html });
  await sleep(800);
  await cdp('Runtime.evaluate', { expression: FIT });
  const { data } = await cdp('Page.captureScreenshot', { format: 'png' });
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, Buffer.from(data, 'base64'));
  const kb = Math.round(fs.statSync(OUT).size / 1024);
  console.log(`Wrote ${path.relative(ROOT, OUT)} (${variant}, ${kb} KB)${kb > 1000 ? ' - over 1 MB, GitHub rejects it' : ''}`);
} catch (e) {
  console.error(e.message);
  process.exitCode = 1;
}
process.exit();
