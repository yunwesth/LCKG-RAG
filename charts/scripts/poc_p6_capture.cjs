// POC P6 capture (charts/chart-poc-plan.md): ask real questions in Open WebUI (backed by the e2e server on :8000),
// wait until the answer is complete, then screenshot it in light and dark mode. Same login/cleanup way as P1:
//   NODE_PATH=<scratch>/pw/node_modules node charts/scripts/poc_p6_capture.cjs
// Output: charts/screenshots/p6-<case>-<theme>.png and p6-observations.json (numbers only). POC chats are deleted at the end.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..', '..');
const OUT = path.join(ROOT, 'charts', 'screenshots');
const BASE = process.env.WEBUI_URL || 'http://localhost:3000';
const ALL = [
  ['p6a', 'How are the students in Algebra 1 (3) with Smith0010 doing on S.ID.B.6? Show it as a pie chart.'],
  ['p6b', 'How is Algebra 1 (3) with Smith0010 doing? Show a pie chart.'],
  ['p6c', 'What should I reteach in Algebra 1 (3) with Smith0010? Draw a pie chart.'],
  ['p6d', 'Show a pie chart of how Jane0003 Doe0003 is doing.'],
  ['p6f', 'How is Algebra 1 (3) with Smith0010 doing?'],
];
// optional first argument: only the cases whose key contains it (e.g. p6b); the output file then carries the suffix
const FILTER = process.argv[2];
const CASES = FILTER ? ALL.filter(([k]) => k.includes(FILTER)) : ALL;

// read .env literally: the password has shell characters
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

// the answer is done when the text of the last message has not changed for 8 s and holds the fold ("Details and sources") or is short
async function waitDone(page, started) {
  let last = '', same = 0;
  for (let i = 0; i < 90; i++) {
    await page.waitForTimeout(2000);
    const t = await page.evaluate(() => {
      const m = document.querySelectorAll('#messages-container [id^="message-"]');
      return (m[m.length - 1] || document.body).innerText || '';
    });
    same = t === last && t.length > 40 ? same + 1 : 0;
    last = t;
    if (same >= 4) return Date.now() - started;
  }
  return -1;
}

async function runCase(page, key, question, theme, chatIds) {
  await page.goto(BASE + '/');
  await page.addStyleTag({ content: '[data-sonner-toaster]{display:none!important}' });
  const box = page.locator('#chat-input');
  await box.waitFor({ timeout: 20000 });
  await box.click();
  await page.keyboard.type(question);
  const started = Date.now();
  await page.keyboard.press('Enter');
  await page.waitForURL(/\/c\//, { timeout: 20000 });
  chatIds.add(page.url().split('/c/')[1]);
  const doneMs = await waitDone(page, started);
  await page.waitForTimeout(1500);
  const obs = await page.evaluate(() => {
    const m = document.querySelectorAll('#messages-container [id^="message-"]');
    const last = m[m.length - 1] || document.body;
    const text = last.innerText || '';
    return {
      pieSvgs: last.querySelectorAll('svg.marks').length,
      showsRawVegaJson: /"\$schema"/.test(text),
      hasFold: !!last.querySelector('details'),
      hasTable: !!last.querySelector('table'),
      textChars: text.length,
    };
  });
  obs.answerSeconds = doneMs < 0 ? null : Math.round(doneMs / 100) / 10;
  await page.locator('#messages-container').screenshot({ path: path.join(OUT, `p6-${key}-${theme}.png`) })
    .catch(() => page.screenshot({ path: path.join(OUT, `p6-${key}-${theme}.png`) }));
  return obs;
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const result = {};
  for (const theme of ['light', 'dark']) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 3000 }, colorScheme: theme });
    await ctx.addInitScript((t) => { try { localStorage.setItem('theme', t); } catch (e) {} }, theme);
    const page = await ctx.newPage();
    await login(page);
    const chatIds = new Set();
    for (const [key, q] of CASES) {
      try { result[`${key}-${theme}`] = await runCase(page, key, q, theme, chatIds); }
      catch (e) { result[`${key}-${theme}`] = { failed: String(e).slice(0, 300) }; }
      console.log(key, theme, JSON.stringify(result[`${key}-${theme}`]));
    }
    // delete the POC chats through the same session token
    const token = await page.evaluate(() => localStorage.token);
    for (const id of chatIds) {
      await page.request.delete(`${BASE}/api/v1/chats/${id}`, { headers: { Authorization: `Bearer ${token}` } }).catch(() => {});
    }
    await ctx.close();
  }
  await browser.close();
  fs.writeFileSync(path.join(OUT, FILTER ? `p6-observations-${FILTER}.json` : 'p6-observations.json'), JSON.stringify(result, null, 1));
  console.log('wrote p6-observations.json', Object.keys(result).length);
})();
