// Default mode needs a fresh W01 instance. It advances to W05 and creates a second test issue.
// Use --sco --read-only on an existing W05 instance to inspect it without sending any writes.
const assert = require('node:assert/strict');
const { chromium } = require('../.local/qa/node_modules/playwright-core');
const path = require('node:path');
const fs = require('node:fs');
const args = process.argv.slice(2);
const [port, output] = args.filter((arg) => !arg.startsWith('--'));
const base = 'http://127.0.0.1:' + (port || '53842');
const native = args.includes('--sco');
const readOnly = args.includes('--read-only');
const initialRH = readOnly ? 75 : 78;
const initialSample = readOnly ? '08:00 EST / 75% RH' : '06:00 EST / 78% RH';
if (output) fs.mkdirSync(output, { recursive: true });

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    console.log('Chrome', browser.version());
    const page = await browser.newPage({
      viewport: { width: 1380, height: 1010 },
      serviceWorkers: 'block',
    });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    page.setDefaultTimeout(8000);
    const errors = [];
    const writes = [];
    if (readOnly) {
      await page.context().route('**/*', (route) => {
        const request = route.request();
        if (['GET', 'HEAD'].includes(request.method())) return route.continue();
        errors.push('Blocked in read-only mode: ' + request.method() + ' ' + request.url());
        return route.abort('blockedbyclient');
      });
    }
    page.on('request', (r) => {
      if (r.method() === 'POST') writes.push(new URL(r.url()).pathname);
    });
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('requestfailed', (r) => errors.push(r.url() + ': ' + r.failure()?.errorText));
    page.on('console', (m) => {
      if (['error', 'warning'].includes(m.type())) errors.push(m.text());
    });
    page.on('response', (r) => {
      if (r.status() >= 400) errors.push(r.url() + ':' + r.status());
    });
    const visible = async (s) => page.locator(s).first().waitFor({ state: 'visible' });
    const click = async (s) => page.locator(s).first().click();
    const wait = async (s, text) => page.locator(s).filter({ hasText: text }).first().waitFor();
    const readout = (value) =>
      wait('.hero .readout', new RegExp('^\\s*' + String(value).replace('.', '\\.') + '(?![.0-9])'));
    async function navigate(key, diagram = false) {
      const link = '[href="#' + key + '"]';
      await click(diagram ? '.yardLink' + link + ' rect' : 'nav a' + link);
      await visible('body[data-route="' + key + '"] nav a' + link + '[aria-current=page]');
      if (page.viewportSize().width > 600) await visible('.yardLink.here' + link);
    }
    async function shot(name, fullPage = true) {
      await page.mouse.move(0, 0);
      await page.evaluate(async () => {
        if (document.activeElement.tagName === 'INPUT') document.activeElement.blur();
        if (!document.querySelector('dialog[open]')) window.scrollTo(0, 0);
        await document.fonts.ready;
        await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
      });
      assert.equal(
        await page.locator('#alert').isVisible(),
        false,
        await page.locator('#alert').textContent(),
      );
      const width = await page.evaluate(() => document.documentElement.scrollWidth);
      assert.ok(width <= page.viewportSize().width, name + ' content too wide: ' + width);
      if (output) {
        await page.screenshot({
          path: path.join(output, name + '.png'),
          fullPage,
          animations: 'disabled',
        });
      }
      console.log('Checked', name);
    }
    await page.goto(base);
    await wait('#source', native ? 'SCO' : 'CSV preview');
    await readout(82);
    await wait('.quick', '52.6');
    await wait('.foot', '1–6 of 504');
    await page.setViewportSize({ width: 1430, height: 900 });
    await shot('board');
    await page.setViewportSize({ width: 1380, height: 1010 });
    // Hold the response until the desk has switched pages. No old dialog may reopen.
    let release;
    const heldResponse = new Promise((resolve) => {
      release = resolve;
    });
    const detailPath = '**/api/board?*detail=*';
    let pendingRequests = 0;
    await page.route(detailPath, async (route) => {
      pendingRequests++;
      await heldResponse;
      await route.fallback();
    });
    const finished = page.waitForResponse((r) => r.url().includes('detail='));
    await click('.hero .primary');
    await visible('.hero .primary[aria-busy=true]');
    await click('.hero .primary');
    await navigate('suppliers');
    release();
    await (await finished).finished();
    await page.unroute(detailPath);
    await navigate('board');
    assert.equal(pendingRequests, 1);
    assert.equal(await page.locator('dialog[open]').count(), 0);
    // Simulate a local gateway returning a non-JSON document, then recover.
    await page.route('**/api/lots?*', (r) => r.fulfill({ contentType: 'text/plain', body: 'offline' }), {
      times: 1,
    });
    await click('nav [href="#lots"]');
    await visible('#alert [data-action=retry]');
    assert.equal(await page.locator('#view').evaluate((v) => v.inert), true);
    await click('[data-action=retry]');
    await readout(93);
    await wait('#notice', 'Warehouse data loaded');
    await navigate('board');
    await page.keyboard.press('4');
    await visible('#probe');
    await page.keyboard.press('1');
    await visible('#search');
    await page.locator('#search').press('2');
    assert.equal(await page.locator('#search').inputValue(), '2');
    await page.locator('#search').clear();
    await page.locator('#search').fill('de9a5575');
    await wait('.foot', '1–1 of 1');
    await wait('#rows', 'Main Street Market');
    await page.locator('#search').fill('No Such Store 123');
    await wait('#rows', 'No matches');
    await click('[data-action=clearSearch]');
    assert.equal(await page.locator('#search').inputValue(), '');
    await wait('.foot', '1–6 of 504');
    await navigate('lots', true);
    await readout(93);
    await navigate('suppliers', true);
    await readout(52.6);
    await navigate('weather', true);
    await readout(initialRH);
    await navigate('board', true);
    await readout(82);
    await click('[data-action=calls]');
    await wait('.trip', '104 newly ready · 9 displaced');
    await shot('calls', false);
    await click('[data-action=arrival]');
    await wait('.metrics', '268');
    await click('[data-action=minimum]');
    await visible('[data-action=minimum][aria-pressed=true]');
    assert.equal(await page.locator('#qty-PART001').inputValue(), '229');
    assert.equal(await page.locator('#qty-PART003').inputValue(), '0');
    await wait('.scenario', '9 displaced');
    await wait('.metrics', '268');
    await shot('minimum', false);
    await click('[data-action=shortLoad]');
    await wait('.metrics', '267');
    await wait('.loadEdge', 'Hearthside Gifts');
    await click('.loadEdge [data-action=order]');
    await wait('dialog', '81e74160');
    await click('.close');
    await click('[data-action=shortLoad]');
    await wait('.metrics', '268');
    await click('[data-action=full]');
    await visible('[data-action=full][aria-pressed=true]');
    await click('#tabs [data-value=lost]');
    await wait('.foot', 'of 9');
    await click('[data-action=reset]');
    await wait('.metrics', '173');
    await page.evaluate(() => window.scrollTo(0, 0));
    await click('.hero .primary');
    await wait('dialog', '6742eed0');
    await shot('picks', false);
    await click('.close');
    await click('.hero .link');
    await wait('dialog', '+2 units');
    await click('[data-action=rescue]');
    await wait('.scenario', '1 newly ready');
    await wait('.metrics', '174');
    await wait('#rows', 'Newly ready');
    await shot('rescue');
    await click('[data-action=reset]');
    await wait('.metrics', '173');
    await click('[data-action=allparts]');
    await wait('dialog', 'Missing components');
    await wait('dialog', '249 orders');
    await click('.close');
    await click('.barbtn[data-value=PART001]');
    await wait('#tabs', 'PART001');
    await wait('#rows', '249');
    await click('#rows [data-action=page]');
    await wait('.foot', '7–12 of 249');
    await wait('#rows [data-action=page]:focus', 'Next');
    const dispatchOrder = await page.locator('#rows .cell').first().getAttribute('data-value');
    await click('#rows .cell');
    await wait('dialog', 'Inbound');
    await click('dialog [data-action=supplier]');
    await wait('#rows', '1–1');
    await click('#rows .cell');
    await wait('dialog', 'Purchase order');
    await page.keyboard.press('Escape');
    const inboundSupplier = await page.locator('.ledger h2').innerText();
    const inboundPO = await page.locator('#search').inputValue();
    assert.ok(inboundPO);
    await page.goBack();
    await wait('#tabs', 'PART001');
    await wait('.foot', '7–12 of 249');
    assert.equal(await page.locator('#rows .cell').first().getAttribute('data-value'), dispatchOrder);
    await page.goForward();
    await wait('.ledger h2', inboundSupplier);
    await wait('#rows', '1–1');
    assert.equal(await page.locator('#search').inputValue(), inboundPO);
    await navigate('lots');
    await readout(93);
    const boundary = page.locator('tbody tr').filter({ hasText: '2027-01-01' });
    await boundary.locator('.badge').filter({ hasText: '≤21 days' }).waitFor();
    assert.equal(await boundary.locator('[data-action=hold]').count(), 0);
    await boundary.locator('.cell').click();
    await wait('dialog', '21 days');
    await click('.close');
    await shot('lots');
    await click('.hero .primary');
    await wait('.scenario', '11 displaced');
    await wait('.metrics', '162');
    await wait('#rows', 'Displaced');
    await shot('hold');
    await navigate('lots');
    await wait('.stock', '140 units eligible');
    await readout(50);
    await wait('.hero', '258F96F8');
    const held = page.locator('.stock tbody tr').filter({ hasText: '7C6C1FEC' });
    await held.filter({ hasText: 'Held' }).waitFor();
    assert.equal(await held.locator('[data-action=hold]').count(), 0);
    await navigate('board');
    await wait('.scenario', '11 displaced');
    await click('[data-action=calls]');
    await wait('dialog', 'from 173 ready orders');
    await wait('dialog', 'replaces the current test');
    await click('.close');
    await click('.hero .link');
    await click('[data-action=rescue]');
    await wait('.scenario', 'Hold 7C6C1FEC');
    await wait('.scenario', 'vs. hold alone');
    await click('[data-action=reset]');
    await wait('.metrics', '173');
    await navigate('lots');
    await page.locator('#sku').selectOption('PART008');
    await wait('.hero', '992DB0B1');
    await click('.hero .primary');
    await wait('#view', 'No orders changed');
    await wait('.foot', '1–6 of 504');
    await visible('.metric[data-value=all][aria-pressed=true], #tabs .chosen[data-value=all]');
    await click('[data-action=reset]');
    await page.locator('.scenario').waitFor({ state: 'hidden' });
    await page.locator('#date').fill('2026-12-14');
    await wait('.note', 'Dec 14');
    await navigate('suppliers');
    await readout(52.6);
    // A change of date basis must compare the same supplier and purchase order.
    const selectSupplier = async (id, name) => {
      const target = '.supplierGrid [data-value="' + id + '"]';
      if (!(await page.locator(target + '.active').count())) await click(target);
      await wait('.ledger h2', name);
    };
    await selectSupplier('SUP-0004', 'Harvest Hollow Nut Co.');
    const po = await page.locator('#rows .cell').first().getAttribute('data-value');
    assert.ok(po);
    await page.locator('#search').fill(po);
    await wait('.foot', '1–1 of 1');
    for (const [basis, rate] of [
      ['requested', 79.4],
      ['committed', 52.6],
    ]) {
      await page.locator('#basis').selectOption(basis);
      await readout(rate);
      await wait('.ledger h2', 'Harvest Hollow Nut Co.');
      assert.equal(await page.locator('#search').inputValue(), po);
      await wait('.foot', '1–1 of 1');
      assert.equal(await page.locator('#rows .cell').getAttribute('data-value'), po);
    }
    await page.locator('#search').clear();
    await selectSupplier('SUP-0002', 'Golden Oven Bakery');
    await page.locator('#search').fill('Peppermint Bark');
    await wait('#rows .cell', 'BD62C1BF');
    await page.locator('#search').fill('bd62c1bf');
    await click('#rows .cell');
    await wait('dialog', '240 of 240 units received');
    await wait('.receiptLine:has-text("Peppermint Bark")', '1 day late');
    await wait('.receiptLine:has-text("Cocoa")', 'On time');
    await shot('receipt', false);
    await click('.ids summary');
    await wait('.ids code', 'bd62c1bf-1222-4df4-a885-58902db60a14');
    await page.keyboard.press('Escape');
    await page.locator('#search').fill('');
    await shot('suppliers');
    await navigate('weather');
    await visible('.feedHealth');
    if (native) await wait('.feedHealth', 'SCO production');
    await wait('table', 'W01');
    await readout(initialRH);
    await wait('#sample', initialSample);
    await page.locator('#probe').press('End');
    await wait('#sample', '23:30 EST / 68% RH');
    await readout(initialRH);
    await wait('.incident', readOnly ? 'FL-RH-W05' : 'FL-RH-W01');
    assert.equal(await page.locator('tbody tr').count(), readOnly ? 5 : 1);
    assert.deepEqual(writes, [], 'Inspecting a future reading must leave the station untouched');
    await page.locator('#probe').press('Home');
    await wait('#sample', '06:00 EST / 78% RH');
    if (readOnly) {
      for (let i = 0; i < 4; i++) await page.locator('#probe').press('ArrowRight');
      await wait('#sample', initialSample);
    } else {
      await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/weather/refresh')),
        click('[data-value=refresh]'),
      ]);
      await readout(78);
      await wait('#notice', 'Checked · 06:00 EST');
      assert.equal(await page.locator('tbody tr').count(), 1);
      await click('[data-value=outage]');
      await wait('.note', 'Refresh to reconnect');
      await wait('.feedCauses .hadError', 'Station offline');
      await shot('outage');
      await wait('.hero', 'Station offline');
      await readout(78);
      assert.equal(await page.locator('[data-value=next]').count(), 0);
      await click('[data-value=refresh]');
      await visible('[data-value=next]');
      await wait('#notice', 'Reconnected');
      for (const [rh, status] of [
        [84, 'open'],
        [71, 'open'],
        [67, 'closed'],
        [75, 'open'],
      ]) {
        if (rh === 84) await click('[data-value=next]');
        else await page.keyboard.press('Enter');
        await readout(rh);
        await visible('[data-value=next]:focus');
        await wait('tbody tr:first-child', status);
        await wait('.incident', rh === 75 ? 'FL-RH-W05' : 'FL-RH-W01');
        assert.equal(await page.locator('nav .lamp').count(), status === 'open' ? 1 : 0);
      }
    }
    assert.equal(await page.locator('tbody tr').count(), 5);
    await wait('.hero', 'FL-RH-W05');
    await shot('humidity');
    await click('.incident [data-action=lot]');
    await visible('#sku');
    assert.equal(await page.locator('#sku').inputValue(), 'PART004');
    await navigate('board');
    await page.locator('#date').fill('2026-12-11');
    await page.locator('.note').waitFor({ state: 'hidden' });
    await readout(82);
    await page.setViewportSize({ width: 390, height: 844 });
    await shot('mobile');
    await click('[data-action=calls]');
    await click('[data-action=arrival]');
    await click('[data-action=shortLoad]');
    await wait('.metrics', '267');
    await shot('mobile-quantity');
    await click('[data-action=reset]');
    await wait('.metrics', '173');
    await click('.hero .link');
    await wait('dialog', '+2 units');
    await shot('mobile-order', false);
    await click('.close');
    for (const [key, target] of [
      ['suppliers', '#basis'],
      ['weather', '#probe'],
      ['lots', '#sku'],
    ]) {
      await navigate(key);
      await visible(target);
      await shot('mobile-' + key);
    }
    await page.locator('#sku').selectOption('PROD001');
    await wait('.hero', 'No eligible lot');
    assert.equal(await page.locator('.hero [data-action=hold]').count(), 0);
    await click('.about');
    await wait('dialog', 'Data and rules');
    await wait('dialog', native ? 'SC_Data' : 'CrunchCo CSV');
    if (native) await wait('dialog a', 'Open native dashboard');
    assert.deepEqual(
      writes,
      readOnly
        ? []
        : ['refresh', 'outage', 'refresh', 'next', 'next', 'next', 'next'].map(
            (action) => '/api/weather/' + action,
          ),
    );
    assert.deepEqual(errors, []);
    console.log(
      'PASS: schematic navigation, history, orders, FEFO, holds, expedite, ETA → PO, OTD, probe,',
      readOnly ? 'read-only W05,' : 'weather lifecycle,',
      'both viewports, console and network.',
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
