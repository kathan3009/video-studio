#!/usr/bin/env node
/**
 * Browser-recorder for reel-editor.
 *
 * Usage:  node record_pages.js <plan.json>
 *
 * plan.json shape:
 * {
 *   "auth": {                        // optional, shared login for all auth-required captures
 *     "url": "http://app.example/",
 *     "email": "...",
 *     "password": "...",
 *     "steps": 2                     // 1 = email+password on same page; 2 = email → continue → password
 *   },
 *   "outDir": "work",                // base dir for recordings + debug shots
 *   "viewport": [1280, 800],         // [w, h]; default 1280x800
 *   "captures": [
 *     {
 *       "label": "landing",          // becomes <outDir>/<label>.webm
 *       "url": "https://example.com/",
 *       "auth": false,               // if true, log in first
 *       "duration": 30,              // seconds
 *       "scroll": "down",            // "down" | "none" | "click:#selector,scroll:bottom,..."
 *       "wait": 2.5                  // initial settle wait in seconds
 *     }
 *   ]
 * }
 *
 * Each capture is recorded to <outDir>/<label>.webm. The script writes
 * a debug screenshot per step to <outDir>/__debug/<label>_<step>.png.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const planPath = process.argv[2];
if (!planPath) { console.error('usage: record_pages.js <plan.json>'); process.exit(1); }
const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));

const OUT = path.resolve(plan.outDir || 'work');
const DBG = path.join(OUT, '__debug');
fs.mkdirSync(DBG, { recursive: true });
const [VW, VH] = plan.viewport || [1280, 800];

const EMAIL_SELECTORS = [
  'input[type="email"]',
  'input[name="email"]',
  'input[autocomplete="email"]',
  'input[autocomplete="username"]',
  'input[placeholder*="@" i]',
  'input[placeholder*="email" i]',
  'input[placeholder*="company" i]',
];
const PASS_SELECTORS = [
  'input[type="password"]',
  'input[name="password"]',
  'input[autocomplete*="password"]',
];
const SUBMIT_TEXTS = ['Continue', 'Sign in', 'Sign In', 'Log in', 'Log In', 'Login', 'Submit'];

async function firstVisible(page, sels, timeout = 2500) {
  for (const s of sels) {
    try {
      const el = await page.waitForSelector(s, { timeout, state: 'visible' });
      if (el) return el;
    } catch {}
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

async function login(context, auth, label = 'auth') {
  const page = await context.newPage();
  await page.goto(auth.url, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${DBG}/${label}_0.png` }).catch(() => {});

  const emailEl = await firstVisible(page, EMAIL_SELECTORS, 3000);
  if (!emailEl) {
    await page.screenshot({ path: `${DBG}/${label}_no_email.png`, fullPage: true }).catch(() => {});
    throw new Error('email field not found');
  }
  await emailEl.fill(auth.email);
  if (!(await clickSubmit(page))) await emailEl.press('Enter');
  await page.waitForTimeout(2500);
  await page.screenshot({ path: `${DBG}/${label}_1.png` }).catch(() => {});

  const passEl = await firstVisible(page, PASS_SELECTORS, 5000);
  if (passEl) {
    await passEl.fill(auth.password);
    if (!(await clickSubmit(page))) await passEl.press('Enter');
    try { await page.waitForLoadState('networkidle', { timeout: 15000 }); } catch {}
    await page.waitForTimeout(2000);
    await page.screenshot({ path: `${DBG}/${label}_2.png` }).catch(() => {});
  } else if ((auth.steps || 2) >= 2) {
    await page.screenshot({ path: `${DBG}/${label}_no_password.png`, fullPage: true }).catch(() => {});
    throw new Error('password field not found after email submit');
  }
  await page.close();
}

async function applyScrollScript(page, scroll, durationMs) {
  if (scroll === 'none') {
    await page.waitForTimeout(durationMs);
    return;
  }
  // Default: continuous downward smooth scroll, reset to top when bottom is reached
  const start = Date.now();
  while (Date.now() - start < durationMs) {
    try {
      await page.evaluate(() => window.scrollBy({ top: 60, behavior: 'smooth' }));
    } catch {}
    await page.waitForTimeout(700);
    try {
      const atBottom = await page.evaluate(
        () => window.innerHeight + window.scrollY >= document.body.scrollHeight - 50
      );
      if (atBottom) {
        await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
        await page.waitForTimeout(1500);
      }
    } catch {}
  }
}

async function recordOne(browser, sharedContextForAuth, cap, idx) {
  // Each capture gets its own context for clean recording, but reuses storageState from auth context if needed
  const ctxOpts = {
    viewport: { width: VW, height: VH },
    recordVideo: { dir: path.join(OUT, `__rec_${idx}`), size: { width: VW, height: VH } },
    deviceScaleFactor: 2,
  };
  if (cap.auth && sharedContextForAuth) {
    ctxOpts.storageState = await sharedContextForAuth.storageState();
  }
  const ctx = await browser.newContext(ctxOpts);
  const page = await ctx.newPage();

  console.log(`→ [${cap.label}] goto ${cap.url}`);
  try {
    await page.goto(cap.url, { waitUntil: 'domcontentloaded', timeout: 30000 });
  } catch (e) {
    console.error(`  goto failed: ${e.message}`);
  }
  await page.waitForTimeout((cap.wait ?? 2.5) * 1000);
  await page.screenshot({ path: `${DBG}/${cap.label}_landed.png` }).catch(() => {});

  await applyScrollScript(page, cap.scroll || 'down', (cap.duration || 20) * 1000);

  await ctx.close();
  // Find the webm and rename to <label>.webm
  const recDir = path.join(OUT, `__rec_${idx}`);
  const files = fs.readdirSync(recDir).filter(f => f.endsWith('.webm'));
  if (files.length) {
    const final = path.join(OUT, `${cap.label}.webm`);
    fs.renameSync(path.join(recDir, files[0]), final);
    fs.rmdirSync(recDir);
    console.log(`  saved ${final}`);
  } else {
    console.error(`  no webm produced for ${cap.label}`);
  }
}

(async () => {
  const browser = await chromium.launch({ headless: true });

  // If any capture needs auth, do auth once into a shared context, then reuse storageState
  let authCtx = null;
  if (plan.auth && plan.captures.some(c => c.auth)) {
    authCtx = await browser.newContext({ viewport: { width: VW, height: VH } });
    try {
      await login(authCtx, plan.auth);
      console.log('→ auth complete');
    } catch (e) {
      console.error(`auth failed: ${e.message}`);
    }
  }

  for (let i = 0; i < plan.captures.length; i++) {
    await recordOne(browser, authCtx, plan.captures[i], i);
  }

  if (authCtx) await authCtx.close();
  await browser.close();
  console.log('done');
})();
