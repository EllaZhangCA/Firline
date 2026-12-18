const { chromium } = require('../.local/qa/node_modules/playwright-core');
const assert = require('node:assert/strict');
const url = process.argv[2] || 'http://127.0.0.1:53864/Firline/';

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const errors = [];
    async function tab(width) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      page.on('pageerror', e => errors.push(e.message));
      page.on('response', r => { if (r.status() >= 400) errors.push(r.url()); });
      page.on('request', r => {
        if (r.method() !== 'GET' || new URL(r.url()).pathname.startsWith('/api/')) errors.push(r.url());
      });
      await page.goto(url);
      await page.locator('#source').filter({ hasText: 'Snapshot demo' }).waitFor({ timeout: 60000 });
      return page;
    }
    for (const width of [1430, 390]) {
      const page = await tab(width);
      const click = selector => page.locator(selector).first().click();
      const has = (selector, text) => page.locator(selector).filter({ hasText: text }).first().waitFor();
      const fits = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await has('.metrics', '173');
      await click('[data-action=calls]');
      await has('.trip', '104 newly ready');
      await click('[data-action=arrival]');
      await has('.metrics', '268');
      await click('[data-action=minimum]');
      await page.locator('[data-action=minimum][aria-pressed=true]').waitFor();
      assert.equal(await page.locator('#qty-PART001').inputValue(), '229');
      await click('[data-action=shortLoad]');
      await has('.metrics', '267');
      await fits();
      await click('.loadEdge [data-action=order]');
      await has('dialog', '81e74160');
      await click('.close');
      await click('[data-action=reset]');
      await has('.metrics', '173');
      await click('nav a[href="#lots"]');
      await has('.hero', '93');
      await click('[data-action=showLotJSON]');
      await has('dialog', '2027-01-04');
      await click('.close');
      await click('.hero .primary');
      await has('.scenario', '11 displaced');
      await click('nav a[href="#suppliers"]');
      await has('.hero', '52.6');
      await page.locator('#basis').selectOption('requested');
      await has('.hero', '79.4');
      await click('nav a[href="#weather"]');
      await has('.hero', '78');
      await click('[data-value=outage]');
      await has('.feedCauses .hadError', 'Station offline');
      await click('[data-value=refresh]');
      await click('[data-value=next]');
      await has('.hero', '84');
      await fits();
      console.log('PASS', width, 'px · receipt, boundary, FEFO, hold, OTD, independent W01→W02');
      await page.close();
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
