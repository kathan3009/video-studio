#!/usr/bin/env node
/**
 * Crawl a product (after optional login) to discover all reachable routes.
 *
 * Output:
 *   <out>/routes.json  — [{ url, title, h1, links, data_test_selectors, screenshot }, ...]
 *   <out>/screenshots/ — one PNG per visited page
 *
 * Strategy:
 *   1. (Optional) login via record_pages.js auth block
 *   2. From entry URL, BFS up to --max-depth, --max-pages
 *   3. Only follows same-origin links
 *   4. Captures: URL, page title, first h1, all <a href>, all [data-test] selectors
 *   5. Detects "danger buttons" — heuristic match: text "Delete", "Remove", "Run", "Trigger",
 *      "Reset", "Purge", "Cancel subscription", or class hints btn-danger / destructive
 *
 * Usage:
 *   node scripts/discover_routes.js plan.json [--max-depth 3] [--max-pages 30] [--out work/routes]
 *
 * plan.json shape (auth optional):
 *   {
 *     "entry": "https://app.example.com/",
 *     "auth": { "url": "...", "email": "...", "password": "...", "steps": 2 }
 *   }
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

function arg(name, def) {
  const i = process.argv.indexOf(name);
  return i >= 0 ? process.argv[i + 1] : def;
}

const planPath = process.argv[2];
if (!planPath) { console.error('usage: discover_routes.js <plan.json> [--max-depth N] [--max-pages N] [--out DIR]'); process.exit(1); }
const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));
const MAX_DEPTH = parseInt(arg('--max-depth', '3'));
const MAX_PAGES = parseInt(arg('--max-pages', '30'));
const OUT = path.resolve(arg('--out', 'work/routes'));
fs.mkdirSync(path.join(OUT, 'screenshots'), { recursive: true });

const DANGER_TEXTS = [
  /\bdelete\b/i, /\bremove\b/i, /\brun\b/i, /\btrigger\b/i, /\breset\b/i,
  /\bpurge\b/i, /\bcancel subscription\b/i, /\bdestroy\b/i, /\brevoke\b/i,
  /\bdisable\b/i, /\bsuspend\b/i,
];
const DANGER_CLASS_RE = /(btn-danger|destructive|delete-btn|btn-destructive)/i;

// Reuse record_pages.js helpers via require trick? Simpler to redefine the email/password fill.
const EMAIL_SELECTORS = ['input[type="email"]','input[name="email"]','input[autocomplete="email"]','input[autocomplete="username"]','input[placeholder*="@" i]','input[placeholder*="email" i]'];
const PASS_SELECTORS = ['input[type="password"]','input[name="password"]','input[autocomplete*="password"]'];
const SUBMIT_TEXTS = ['Continue','Sign in','Sign In','Log in','Log In','Login','Submit'];

async function firstVisible(page, sels, timeout = 2500) {
  for (const s of sels) {
    try { const el = await page.waitForSelector(s, { timeout, state: 'visible' }); if (el) return el; } catch {}
  }
  return null;
}
async function clickSubmit(page) {
  for (const t of SUBMIT_TEXTS) {
    const btn = await page.$(`button:has-text("${t}")`).catch(() => null);
    if (btn) { await btn.click().catch(() => {}); return true; }
  }
  const submit = await page.$('button[type="submit"]').catch(() => null);
  if (submit) { await submit.click().catch(() => {}); return true; }
  return false;
}
async function doLogin(context, auth) {
  const page = await context.newPage();
  await page.goto(auth.url, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForTimeout(1500);
  const emailEl = await firstVisible(page, EMAIL_SELECTORS, 4000);
  if (!emailEl) throw new Error('email field not found');
  await emailEl.fill(auth.email);
  if (!(await clickSubmit(page))) await emailEl.press('Enter');
  await page.waitForTimeout(2500);
  const passEl = await firstVisible(page, PASS_SELECTORS, 6000);
  if (passEl) {
    await passEl.fill(auth.password);
    if (!(await clickSubmit(page))) await passEl.press('Enter');
    try { await page.waitForLoadState('networkidle', { timeout: 12000 }); } catch {}
    await page.waitForTimeout(2000);
  }
  await page.close();
}

async function inspect(page, url) {
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 25000 });
  await page.waitForTimeout(1500);
  const data = await page.evaluate(() => {
    const links = Array.from(document.querySelectorAll('a[href]'))
      .map(a => a.href)
      .filter(h => h && !h.startsWith('javascript:') && !h.startsWith('mailto:') && !h.startsWith('tel:'));
    const dataTests = Array.from(new Set(Array.from(document.querySelectorAll('[data-test], [data-testid]'))
      .map(el => el.getAttribute('data-test') || el.getAttribute('data-testid'))
      .filter(Boolean)));
    const buttonsText = Array.from(document.querySelectorAll('button, [role=button], a.btn'))
      .map(b => (b.textContent || '').trim()).filter(Boolean);
    const dangerClassButtons = Array.from(document.querySelectorAll('button, [role=button]'))
      .filter(b => /(btn-danger|destructive|delete-btn|btn-destructive)/i.test(b.className || ''))
      .map(b => (b.textContent || '').trim()).filter(Boolean);
    return {
      title: document.title,
      h1: (document.querySelector('h1')?.textContent || '').trim(),
      links,
      dataTests,
      buttonsText,
      dangerClassButtons,
    };
  });
  data.url = url;
  data.dangerButtons = Array.from(new Set([
    ...data.buttonsText.filter(t => DANGER_TEXTS.some(rx => rx.test(t))),
    ...data.dangerClassButtons,
  ]));
  return data;
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  if (plan.auth) {
    try { await doLogin(ctx, plan.auth); console.log('→ auth complete'); }
    catch (e) { console.error(`auth failed: ${e.message}`); }
  }
  const entry = plan.entry;
  const origin = new URL(entry).origin;
  const visited = new Set();
  const queue = [{ url: entry, depth: 0 }];
  const results = [];
  const page = await ctx.newPage();

  while (queue.length && results.length < MAX_PAGES) {
    const { url, depth } = queue.shift();
    if (visited.has(url)) continue;
    visited.add(url);
    try {
      const info = await inspect(page, url);
      const shot = path.join(OUT, 'screenshots', `${results.length.toString().padStart(3, '0')}.png`);
      await page.screenshot({ path: shot }).catch(() => {});
      info.screenshot = path.relative(OUT, shot);
      results.push(info);
      console.log(`[${results.length}/${MAX_PAGES}] depth=${depth} ${url}  (${info.dangerButtons.length} danger)`);
      if (depth < MAX_DEPTH) {
        for (const link of info.links) {
          if (link.startsWith(origin) && !visited.has(link)) {
            queue.push({ url: link, depth: depth + 1 });
          }
        }
      }
    } catch (e) {
      console.error(`failed: ${url}: ${e.message}`);
    }
  }

  fs.writeFileSync(path.join(OUT, 'routes.json'), JSON.stringify(results, null, 2));
  console.log(`done. wrote ${OUT}/routes.json (${results.length} pages)`);
  await ctx.close();
  await browser.close();
})();
