// POC P1 capture (charts/chart-poc-plan.md): send each render-* keyword to Open WebUI (backed by the stub server),
// then screenshot the answer in light and dark mode and record what the page shows.
// Run from a folder where `playwright` is installed (scratch only, never the repo):
//   NODE_PATH=<scratch>/node_modules node charts/scripts/poc_p1_capture.cjs [caseFilter]
// Login comes from DEMO_WEBUI_EMAIL / DEMO_WEBUI_PASSWORD in .env, read as literal text (the password has shell chars).
// Output: charts/screenshots/<case>-<theme>.png and charts/screenshots/p1-observations.json. POC chats are deleted at the end.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..', '..');
const OUT = path.join(ROOT, 'charts', 'screenshots');
const BASE = process.env.WEBUI_URL || 'http://localhost:3000';
const CASES = [
  'render-1a', 'render-1b',
  'render-1c-v3-facet', 'render-1c-v3-blocks', 'render-1c-v6-facet', 'render-1c-v6-blocks', 'render-1c-m3', 'render-1c-m6',
  'render-1d-v1', 'render-1d-v2', 'render-1d-m1', 'render-1d-m2', 'render-1d-m3',
  'render-1f-v-default', 'render-1f-v-transparent', 'render-1f-v-dark', 'render-1f-m',
  'render-1g-v', 'render-1g-m', 'render-1h-v', 'render-1h-m', 'render-1i-v',
];

// read .env literally: the value is everything after the first "=" (no shell parsing, no quote stripping)
function envValue(name) {
  const line = fs.readFileSync(path.join(ROOT, '.env'), 'utf8').split('\n').find((l) => l.startsWith(name + '='));
  return line ? line.slice(name.length + 1) : '';
}

async function login(page) {
  await page.goto(BASE + '/auth');
  await page.fill('#email', envValue('DEMO_WEBUI_EMAIL'));
  await page.fill('#password', envValue('DEMO_WEBUI_PASSWORD'));
  await page.click('button[type="submit"]');
  await page.waitForURL((u) => !u.pathname.startsWith('/auth'), { timeout: 20000 });
}

async function runCase(page, key, theme, chatIds) {
  await page.goto(BASE + '/');
  // hide the "chat finished" toasts so they do not land in the screenshot
  await page.addStyleTag({ content: '[data-sonner-toaster]{display:none!important}' });
  const box = page.locator('#chat-input');
  await box.waitFor({ timeout: 20000 });
  await box.click();
  await page.keyboard.type(key);
  await page.keyboard.press('Enter');
  // streamed answer: wait until the stub finished (slow case needs ~10 s) and the page settled
  await page.waitForURL(/\/c\//, { timeout: 20000 });
  chatIds.add(page.url().split('/c/')[1]);
  await page.waitForTimeout(key === 'render-1i-v' ? 0 : 6000);
  const midStream = [];
  if (key === 'render-1i-v') {
    // P1i: sample the page while the answer arrives, to see whether an error box flashes
    for (let i = 0; i < 24; i++) {
      await page.waitForTimeout(500);
      midStream.push(await page.evaluate(() => ({
        svg: document.querySelectorAll('#messages-container svg').length,
        errorText: /error|syntax/i.test(document.querySelector('#messages-container')?.innerText || ''),
      })));
    }
  }
  await page.waitForTimeout(3000);
  const obs = await page.evaluate(() => {
    const root = document.querySelector('#messages-container') || document.body;
    const msgs = root.querySelectorAll('[id^="message-"]');
    const last = msgs[msgs.length - 1] || root;
    const text = last.innerText || '';
    return {
      svgInAnswer: last.querySelectorAll('svg').length,
      codeBlocksInAnswer: last.querySelectorAll('pre code').length,
      mermaidSyntaxError: /syntax error/i.test(text),
      showsRawVegaJson: /"\$schema"/.test(text),
      alertRan: !!window.__xss,
      detailsCount: last.querySelectorAll('details').length,
      textHead: text.slice(0, 160).replace(/\s+/g, ' '),
    };
  });
  obs.midStream = midStream.length ? midStream : undefined;
  const el = page.locator('#messages-container');
  await el.screenshot({ path: path.join(OUT, `${key}-${theme}.png`) }).catch(() => page.screenshot({ path: path.join(OUT, `${key}-${theme}.png`) }));
  return obs;
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const filter = process.argv[2];
  const cases = filter ? CASES.filter((c) => c.includes(filter)) : CASES;
  const browser = await chromium.launch();
  const result = {};
  for (const theme of ['light', 'dark']) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 2600 }, colorScheme: theme });
    // Open WebUI keeps its theme in localStorage; set before any page script runs. A global flag detects <script> execution.
    await ctx.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch (e) {} window.alert = () => { window.__xss = true; }; }, theme);
    const page = await ctx.newPage();
    const pageErrors = [];
    page.on('pageerror', (e) => pageErrors.push(String(e).slice(0, 200)));
    await login(page);
    const chatIds = new Set();
    for (const key of cases) {
      try {
        const before = pageErrors.length;
        result[`${key}-${theme}`] = await runCase(page, key, theme, chatIds);
        result[`${key}-${theme}`].pageErrors = pageErrors.slice(before);
      } catch (e) {
        result[`${key}-${theme}`] = { failed: String(e).slice(0, 300) };
      }
    }
    // delete the POC chats through the same session token (owner rule: POC conversations are removed afterwards)
    const token = await page.evaluate(() => localStorage.token);
    for (const id of chatIds) {
      await page.request.delete(`${BASE}/api/v1/chats/${id}`, { headers: { Authorization: `Bearer ${token}` } }).catch(() => {});
    }
    await ctx.close();
  }
  await browser.close();
  const file = path.join(OUT, filter ? `p1-observations-${filter}.json` : 'p1-observations.json');
  fs.writeFileSync(file, JSON.stringify(result, null, 1));
  console.log('wrote', file, Object.keys(result).length, 'observations');
})();
