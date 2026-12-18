'use strict';
const $ = (s) => document.querySelector(s);
const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const fmt = (n) => n.toLocaleString('en-US');
const date = (value) =>
  value
    ? new Date(value + 'T12:00:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
    : '—';
const ref = (id) => esc(id.slice(0, 8).toUpperCase());
const names = { board: 'Dispatch', lots: 'Stock', suppliers: 'Suppliers', weather: 'Humidity' };
let dashboardURL =
  'http://127.0.0.1:53843/csp/sc/_DeepSee.UserPortal.DashboardViewer.zen?DASHBOARD=Firline/Warehouse.dashboard&WORKLISTS=0&RESIZE=0';
const symbols = {
  board: 'M2 3H20L23 6V10H2ZM2 13H13V21H2ZM16 13H23V21H16ZM5 6V8H11V6Z',
  lots: 'M1 6 12 1 17 3.3 6 8.4ZM8.3 9.5 19.2 4.4 23 6 12 11.1ZM1 8.3 11 13V23L1 18ZM13 13 23 8.3V18L13 23Z',
  suppliers:
    'M1 4H15V15H1ZM17 8H20L24 13V18H22A3.5 3.5 0 0 0 15 18H9A3.5 3.5 0 0 0 2 18H1V16H17ZM18 10V13H22L19.5 10ZM3.3 18.8a2.4 2.4 0 1 0 4.8 0 2.4 2.4 0 1 0-4.8 0M16 18.8a2.4 2.4 0 1 0 4.8 0 2.4 2.4 0 1 0-4.8 0',
  weather: 'M12 1 5 10A8.5 8.5 0 1 0 19 10ZM7 13Q5.3 18 11 20L11 18Q7.5 16.8 9 13Z',
  archive: 'M2 3H22V8H2ZM4 10H20V21H4ZM9 12V14H15V12Z',
  go: 'M3 5H8L15 12 8 19H3L10 12ZM12 5H17L24 12 17 19H12L19 12Z',
};
const sig = (key, size = 20) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="${symbols[key]}" fill-rule="evenodd"/></svg>`;

const glyphs = {
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  chevron: 'm9 5 7 7-7 7',
  up: 'M5 19 19 5M5 5h14v14',
  pin: 'M19 10q0 5-7 12Q5 15 5 10a7 7 0 0 1 14 0M14.5 10a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
  warn: 'M10.5 4q1.5-3 3 0L22 19q.8 2-2 2H4q-2.8 0-2-2zM12 9v5m0 3v.2',
  search: 'M17 10A7 7 0 1 1 3 10a7 7 0 1 1 14 0m-2 5 6 6',
  print: 'M6 8V3h12v5M6 17H3V9h18v8h-3m-12-3h12v7H6z',
  refresh: 'M3 12a9 9 0 0 1 15-7l3 3m0-5v5h-5M21 12a9 9 0 0 1-15 7l-3-3m0 5v-5h5',
};
const icon = (key, size = 17) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="square" stroke-linejoin="miter" aria-hidden="true"><path d="${glyphs[key]}"/></svg>`;
const button = (action, text, value = '', cls = 'btn') =>
  `<button class="${cls}" data-action="${action}" data-value="${esc(value)}">${text}</button>`;
const badge = (text, tone = '') =>
  `<span class="badge ${tone}">${esc(text.charAt(0).toUpperCase() + text.slice(1))}</span>`;
const search = (placeholder) =>
  `<label class="search">${icon('search', 16)}<input id="search" type="search" aria-label="${placeholder}" placeholder="${placeholder}" maxlength="80"></label>`;
const pane = $('dialog');
document.addEventListener('keydown', (e) => {
  if (
    pane.open ||
    e.ctrlKey ||
    e.metaKey ||
    e.altKey ||
    e.shiftKey ||
    e.repeat ||
    !/^[1-4]$/.test(e.key) ||
    e.target.closest('input,textarea,select,[contenteditable]')
  )
    return;
  $('nav [aria-keyshortcuts="' + e.key + '"]')?.click();
});
let board,
  page,
  sku = 'PART004',
  basis = 'committed',
  supplier = '',
  data,
  filter = 'all',
  keyword = '',
  offset = 0;
let when = '2026-12-11',
  hold = '',
  rescue = '',
  arrival = '',
  quantities = '',
  version = 0;
const qs = () => ({ asOf: when, hold, rescue, arrival, ...(quantities ? { quantities } : {}) });
const product = (k) => esc(board.products[k] || k);
const pretty = (k) => product(k).replace(/ \([^)]*\)$/, '');
let noticeTimer;
function notify(message) {
  clearTimeout(noticeTimer);
  const status = $('#notice');
  status.textContent = message;
  if (message)
    noticeTimer = setTimeout(() => {
      status.textContent = '';
    }, 3400);
}
function fail(error, reload = false) {
  const message =
    error instanceof TypeError || error instanceof SyntaxError
      ? 'No response from Firline. Check the local server.'
      : error.message;
  $('#alert').hidden = false;
  $('#alert').innerHTML =
    `<span>${esc(message)}</span>${button(reload ? 'retry' : 'dismiss', reload ? 'Retry' : 'Dismiss')}`;
  if (reload) {
    $('#view').inert = true;
    if (!page) $('#view').innerHTML = '<p class="loading">Waiting for warehouse data.</p>';
    $('#alert button').focus({ preventScroll: true });
  }
}
async function api(path, params = {}, post = false) {
  if (window.firlinePreview) return window.firlinePreview(path, params, post);
  const query = new URLSearchParams(params).toString();
  const response = await fetch(
    '/api/' + path + (query ? '?' + query : ''),
    post ? { method: 'POST', headers: { 'X-Firline': 'replay' } } : {},
  );
  const value = await response.json();
  if (!response.ok) throw Error(value.error);
  return value;
}

const unit = (n, word) => `${fmt(n)} ${word}${n === 1 ? '' : 's'}`;
const stamp = (value) => (value ? date(value) + ' ' + value.slice(0, 4) : '—');
const label = (text) => `<span class="micro">${text}</span>`;
const idCell = (id) => `<code title="${esc(id)}">${ref(id)}</code>`;
const searchRow = (name, term) => `<div class="row heading"><h2>${name}</h2>${search(term)}</div>`;
function sheet(title, html, type = 'Order details') {
  $('#sheetType').textContent = type;
  $('#sheetTitle').textContent = title;
  $('article').innerHTML = html;
  if (!pane.open) pane.showModal();
  pane.scrollTop = 0;
}
function layout(note, content) {
  const index = Object.keys(names).indexOf(page) + 1;
  const movable = ['board', 'lots'].includes(page);
  const clock = movable
    ? `<label class="date">${label('Plan date')}<span>${stamp(when)} <svg width="17" height="17" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.55" aria-hidden="true"><path d="M2 4H16V16H2ZM5 2V6M13 2V6M2 8H16M5 11H8"/></svg></span><input type="date" id="date" min="2026-12-11" max="2027-01-31" value="${when}" aria-label="Plan date"/></label>`
    : `<div class="date">${label('Snapshot')}<span>Dec 11 2026</span></div>`;
  return `<aside class="station">
    <div class="location"><div><span class="micro">${icon('pin', 14)} CrunchCo Distribution</span><h2>Harrisburg <span>PA</span></h2></div>
      <span class="coords">LOC-WARE-001</span></div>
    <div class="figure">${yard(page)}<div class="scale">Site schematic</div></div>
    <section class="hero">${note}</section>
  </aside>
  <div class="work">
    <div class="title"><div class="pageName"><span class="ix">0${index}</span><h1>${names[page]}</h1></div>${clock}</div>
    ${movable ? scenario() : ''}${content}
  </div>`;
}
function matchesLoad(target) {
  const { quantities } = board.arrival;
  return Object.keys(target).every((item) => quantities[item] === target[item]);
}
function loadPlan() {
  const { cargo, minimum, quantities, fullReady, boundary } = board.arrival;
  const canReduce = Object.keys(cargo).some((item) => minimum[item] < cargo[item]);
  const fields = Object.keys(cargo).sort().map((item) => {
    const id = esc(item), max = cargo[item], qty = quantities[item], need = minimum[item];
    const name = pretty(item);
    const attrs = `data-part="${id}" min="0" max="${max}" step="1" value="${qty}"`;
    return `<div class="loadPart">
      <label for="qty-${id}">${name}<small>${need ? `Minimum ${fmt(need)}` : 'None needed'}</small></label>
      <div class="loadTrack${need ? ' marked' : ''}" style="--need:${100 * need / (max || 1)}%;--fill:${100 * qty / (max || 1)}%">
        <input type="range" id="range-${id}" aria-label="Adjust ${name}" ${attrs}>
      </div>
      <div class="loadCount"><input type="number" inputmode="numeric" id="qty-${id}" aria-label="${name} quantity" required ${attrs}>
        <span>/ ${fmt(max)}</span></div>
    </div>`;
  });
  const edges = Object.keys(boundary).sort().map((item) => {
    const last = board.orders.find((o) => o.id === boundary[item]);
    const less = minimum[item] - 1;
    const short = matchesLoad({ ...minimum, [item]: less });
    const customer = button('order', esc(last.customer) + ' ' + icon('up', 13), last.id, 'link');
    const link = short ? 'Restore ' + fmt(minimum[item]) : 'Test ' + fmt(less);
    return `<div class="loadEdge${short ? ' atRisk' : ''}">
      <div>${pretty(item)} · ${short ? 'One short for' : 'Last pick at minimum'} ${customer}</div>
      ${button('shortLoad', link + ' ' + icon('arrow', 15), item, 'link')}</div>`;
  });
  return `<section class="loadPlan" aria-label="Test shipment quantities">
    <div class="loadHeader"><b>Full load covers ${unit(fullReady, 'order')}</b>
      <div class="presets">
        ${canReduce ? `<button data-action="minimum" aria-pressed="${matchesLoad(minimum)}">Use minimum</button>` : ''}
        <button data-action="full" aria-pressed="${matchesLoad(cargo)}">Full load</button>
      </div></div>
    ${fields.join('')}${edges.join('')}
  </section>`;
}
function scenario() {
  const warning =
    when === '2026-12-11'
      ? ''
      : `<div class="note">${date(when)} plan uses Dec 11 stock and receipts.</div>`;
  if (!hold && !rescue && !arrival) return warning;
  const lost = board.lost.length,
    gained = board.gained.length;
  const shortages = new Map();
  for (const order of board.orders.filter((o) => o.change === 'lost')) {
    for (const k of Object.keys(order.short)) shortages.set(k, 1 + (shortages.get(k) || 0));
  }
  const common = [...shortages].filter(([k, n]) => n === lost).map(([k]) => pretty(k));
  const action = arrival
    ? `${esc(board.arrival.name)} · ${ref(arrival)}`
    : rescue
      ? `Add ${Object.entries(board.supplement)
          .map(([item, n]) => n + ' × ' + pretty(item))
          .join(', ')} for ${ref(rescue)}`
      : `Hold lot ${ref(hold)}`;
  const msg = rescue && hold ? `Hold ${ref(hold)} · ${action}` : action;
  const before = board.ready + lost - gained;
  const change =
    [gained && `${gained} newly ready`, lost && `${lost} displaced`].filter(Boolean).join(' · ') ||
    'No orders changed';
  const cause = common.length ? ` · Short of ${common.join(' and ')}` : '';
  const details = `${before} → ${board.ready} ready · ${change}${cause}`;
  return (
    warning +
    `<div class="scenario"><div>
    ${label(arrival ? 'Receipt test' : 'Simulation')}<b>${msg}</b>
    <p>${details}${rescue && hold ? ' (vs. hold alone)' : ''}</p></div>
    ${button('reset', 'Clear ' + icon('refresh', 14))}</div>` +
    (board.arrival?.minimum && page === 'board' ? loadPlan() : '')
  );
}
function hero(eyebrow, figure, main, description, actions) {
  return `<div class="kicker">${eyebrow}</div>
    <div class="readout">${figure}</div>
    <h2>${main}</h2><p>${description}</p><div class="actions">${actions}</div>`;
}
function metrics() {
  const list = [
    ['all', 'Open orders', board.open],
    ['ready', 'Ready to pack', board.ready],
    ['blocked', 'Short on stock', board.blocked],
    ['late', 'Overdue', board.late],
  ];
  return `<div class="metrics">${list
    .map(([key, name, n]) =>
      button('filter', `<strong>${fmt(n)}</strong><span>${name}</span>`, key, 'metric'),
    )
    .join('')}</div>`;
}
function home() {
  const late = board.orders.filter((o) => o.late && o.state === 'ready');
  const first = late[0] || board.orders.find((o) => o.state === 'ready');
  const short = board.orders.find((o) => o.state === 'blocked');
  const current = board.climate.current;
  const high = current?.status === 'open' || board.climate.error;
  const prompt = hero(
    'Next pick',
    first
      ? `${late.length || board.ready}<span>${late.length ? 'overdue<br>ready to pack' : 'ready to pack'}</span>`
      : '0 ready',
    first ? esc(first.customer) : 'No complete orders',
    first
      ? `${idCell(first.id)} <i></i> ${unit(first.baskets, 'basket')} <i></i> Ship by ${date(first.due)}`
      : 'Open the first shortage to see what’s missing.',
    (first ? button('order', 'Pick list ' + sig('go', 17), first.id, 'primary') : '') +
      (short ? button('order', 'First shortage ' + icon('up', 14), short.id, 'link') : ''),
  );
  const footer = `<div class="lower"><section class="pressure dark">
    <div class="row"><h2>Shortages</h2>${button('allparts', 'All parts ' + icon('chevron', 14), '', 'link')}</div>
    <div class="minirow">${label('Item')}${label('Orders')}</div>
    ${
      board.bottlenecks
        .slice(0, 3)
        .map((r) =>
          button(
            'short',
            `<span>${pretty(r.item)}</span>
      <span class="track"><i style="width:${(100 * r.orders) / board.blocked}%"></i></span><b>${r.orders}</b>`,
            r.item,
            'barbtn',
          ),
        )
        .join('') || '<p>No shortages.</p>'
    }
  </section><section class="quick">
    ${button('calls', `${sig('suppliers', 25)}<b>Call list</b>${sig('go', 18)}`, '', 'compare')}
    ${button('metric', `${label('On-time delivery')}<strong>${board.scores.rate ?? '—'}<em>%</em></strong>${icon('up', 14)}`, 'suppliers', 'quickKey')}
    ${button('metric', `${label('Humidity · Sim')}<strong>${board.climate.error ? '—' : (current?.reading.rh ?? '—')}<em>%</em></strong>${high ? icon('warn', 16) : icon('up', 14)}`, 'weather', 'quickKey ' + (high ? 'high' : ''))}
  </section></div>`;
  return layout(
    prompt,
    `<section class="paper queue" id="queue">${metrics()}
    ${searchRow(`Orders <small>${fmt(board.baskets)} baskets</small>`, 'Store or order ID')}
    <div class="tabs" id="tabs"></div><div id="rows"></div></section>${footer}`,
  );
}
function paging(list, render) {
  if (offset >= list.length) offset = 0;
  const shown = list.slice(offset, offset + 6);
  if (!shown.length)
    return `<div class="empty"><b>${keyword ? 'No matches' : 'No orders in this group'}</b>
    ${button('clearSearch', keyword ? 'Clear search' : 'Show all', '', 'link')}</div>`;
  return `<div class="scroll">${render(shown)}</div>
    <div class="row foot"><code>${offset + 1}–${offset + shown.length} of ${fmt(list.length)}</code>
    <div>${offset ? button('page', 'Previous', offset - 6, 'link prev') : ''}${list.length > offset + 6 ? button('page', 'Next ' + icon('chevron', 13), offset + 6, 'link next') : ''}</div></div>`;
}
const receiptLabels = {
  on_time: 'On time',
  missing: 'Not received',
  partial: 'Partial',
  pending: 'Not due',
  undated: 'No date',
  unknown: 'Unknown',
  late: 'Late',
};
const outcome = (s) =>
  badge(
    receiptLabels[s] || s,
    s === 'on_time' ? 'green' : ['late', 'missing', 'partial'].includes(s) ? 'amber' : '',
  );
function rows() {
  let list, html;
  if (page === 'board') {
    const choices = { all: 'All' };
    if (board.lost.length || board.gained.length) choices.change = 'Changed';
    if (board.lost.length) choices.lost = 'Displaced';
    if (board.gained.length) choices.gained = 'Newly ready';
    if (filter.startsWith('PART')) choices[filter] = filter + ' / ' + pretty(filter);
    const multi = Object.keys(choices).length > 1;
    if (!Object.hasOwn(choices, filter) && !['late', 'ready', 'blocked'].includes(filter)) filter = 'all';
    $('#tabs').innerHTML = multi
      ? Object.entries(choices)
          .map(([k, v]) => button('filter', v, k, filter === k ? 'chosen' : ''))
          .join('')
      : '';
    document
      .querySelectorAll('.metric')
      .forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.value === filter)));
    list = board.orders.filter(
      (o) =>
        (filter === 'all' ||
          filter === o.state ||
          o.short[filter] ||
          (filter === 'late' && o.late) ||
          (filter === 'change' && o.change) ||
          filter === o.change) &&
        (o.customer + ' ' + o.id + ' ' + o.customerId)
          .toLowerCase()
          .includes(keyword.trim().toLowerCase().replace(/^#/, '')),
    );
    html = paging(
      list,
      (
        items,
      ) => `<table class="orders"><thead><tr><th>Store</th><th>Order ID</th><th>Ship by</th><th>Qty</th><th>Status</th><th></th></tr></thead>
    <tbody>${items
      .map(
        (o) => `<tr data-action="order" data-value="${esc(o.id)}">
      <td>${button('order', esc(o.customer), o.id, 'cell')}<span class="narrowOnly">${idCell(o.id)}</span></td><td>${idCell(o.id)}</td>
      <td class="${o.late ? 'red' : ''}">${o.late ? '<span class="lateMark" title="Overdue" aria-hidden="true">!</span><span class="srOnly">Overdue </span>' : ''}${date(o.due)}</td>
      <td>${o.baskets}</td><td>${o.change ? badge(o.change === 'lost' ? 'Displaced' : 'Newly ready', o.change === 'lost' ? 'amber' : 'green') : o.state === 'ready' ? badge('Ready', 'green') : o.state === 'unknown' ? badge('Unknown') : badge('Short ' + unit(Object.keys(o.short).length, 'part'), 'amber')}</td><td>${icon('chevron', 15)}</td></tr>`,
      )
      .join('')}</tbody></table>`,
    );
  } else if (page === 'suppliers') {
    list = data.selected.orders.filter(
      (o) =>
        (filter === 'all' || filter === o.status) &&
        (
          o.id +
          ' ' +
          o.lines
            .map(
              (l) =>
                l.item +
                ' ' +
                (board.products[l.item] || '') +
                ' ' +
                l.receipts.map((r) => r.id).join(' '),
            )
            .join(' ')
        )
          .toLowerCase()
          .includes(keyword.trim().toLowerCase().replace(/^#/, '')),
    );
    html = paging(
      list,
      (
        items,
      ) => `<table class="purchase"><thead><tr><th>PO number</th><th>Due</th><th>In full</th><th>Receipt</th><th></th></tr></thead>
    <tbody>${items.map((o) => `<tr data-action="po" data-value="${esc(o.id)}"><td>${button('po', ref(o.id), o.id, 'cell')}</td><td>${date(o.due)}</td><td>${date(o.completed)}</td><td>${outcome(o.status)}</td><td>${icon('chevron', 15)}</td></tr>`).join('')}</tbody></table>`,
    );
  }
  if (html) {
    $('#rows').innerHTML = html;
    document
      .querySelectorAll('.tabs button,.pressure button[data-action="short"]')
      .forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.value === filter)));
    $('#resultCount').textContent = $('.foot code')?.textContent || 'No matching orders';
    if ($('#search').value !== keyword) $('#search').value = keyword;
  }
}

function calls(trips, baseline) {
  sheet(
    'Call list',
    `<p class="intro">${trips.length} shipments with an ETA of ${date(when)} or earlier. Each row shows the change from ${baseline} ready orders if that truck arrives in full.${hold || rescue || arrival ? ' This replaces the current test.' : ''}</p>
    <div class="ruler">${label('Supplier / shipment')}${label('Net ready')}</div>
    ${trips
      .map(
        (
          t,
          i,
        ) => `<section class="trip"><div class="row"><h3><span class="rank">${String(i + 1).padStart(2, '0')}</span>${esc(t.name)}</h3>
    <strong class="${t.net === 0 ? 'neutral' : t.net < 0 ? 'loss' : ''}">${t.net > 0 ? '+' : ''}${t.net}</strong></div>
    <div class="metadata">${idCell(t.id)} <i></i> ETA ${date(t.eta)} <i></i> ${t.rate ?? '—'}% on time</div>
    <p>${Object.entries(t.cargo)
      .sort()
      .map(([k, n]) => n + ' × ' + pretty(k))
      .join(' · ')}</p>
    <div class="row totals">${t.gained} newly ready · ${t.lost} displaced ${button('arrival', 'Test receipt ' + icon('arrow', 16), t.id, 'link')}</div>
    ${t.po.map((id) => button('supplier', 'PO ' + ref(id) + ' ' + icon('up', 12), t.supplier + '|' + id, 'link small')).join('')}</section>`,
      )
      .join('')}`,
    'Inbound / simulation',
  );
}
function inbound(item) {
  const lines = board.inbound[item] || [];
  if (!lines.length) return '<p>No open shipments for this item.</p>';
  return lines
    .map(
      (r) => `<div class="line">
    <div>${button('supplier', esc(r.name) + ' ' + icon('up', 12), r.supplier + '|' + r.po, 'link')}<code>PO ${ref(r.po)} · ${ref(r.id)}</code></div><div>${r.qty} units<small>ETA ${date(r.eta)}</small></div>
    </div>`,
    )
    .join('');
}
function order(id, d) {
  const o = board.orders.find((r) => r.id === id);
  const missing = Object.keys(o.short);
  const displacedByExtra = rescue && o.change === 'lost';
  const actions = missing.length
    ? displacedByExtra
      ? button('removeExtra', 'Clear extra stock', '', 'primary')
      : arrival
        ? button('reset', 'Clear receipt test', '', 'primary')
        : button(
            'rescue',
            (rescue ? 'Replace extra stock ' : 'Test extra stock ') + icon('arrow'),
            id,
            'primary',
          )
    : button('print', icon('print') + ' Print pick list', '', 'primary');
  sheet(
    o.customer,
    `<div class="row intro">${badge(o.state === 'ready' ? 'Ready' : o.state === 'unknown' ? 'Unknown' : 'Short on stock', missing.length ? 'amber' : 'green')}
    <b>${unit(o.baskets, 'basket')} · Due ${date(o.due)}</b></div>
    <code>Order ${esc(id)}</code>
    ${hold || rescue || arrival ? `<div class="note">Simulation · ${arrival ? 'Receipt ' + ref(arrival) : [hold && 'Hold ' + ref(hold), rescue && 'Extra stock for ' + ref(rescue)].filter(Boolean).join(' · ')}</div>` : ''}
    ${d.reason ? `<p>${esc(d.reason)}</p>` : o.due !== o.ship ? `<p>Next ship date ${date(o.ship)}</p>` : ''}
    ${
      missing.length
        ? `<h3>Still needed</h3>${missing.map((k) => `<div class="line">${pretty(k)}<b>+${unit(o.short[k], 'unit')}</b></div>`).join('')}
    <p>${displacedByExtra ? 'Removing the extra stock restores this order’s allocation.' : arrival ? 'Clear the receipt to test extra stock.' : 'Reserve these units for this order and check the rest of the queue.'}</p>`
        : ''
    }
    ${o.state === 'unknown' ? '' : actions}
    ${d.picks.length ? `<h3>Pick list</h3>${d.picks.map((p) => `<div class="line"><div>${pretty(p.item)}<code>${esc(p.lot)}</code></div><div>× ${p.qty}<small>${p.expiry ? 'Exp. ' + date(p.expiry) : 'Test lot'}</small></div></div>`).join('')}` : ''}
    <h3>Stock after earlier picks</h3><table><thead><tr><th>Component</th><th>Need</th><th>Left</th></tr></thead><tbody>
    ${Object.entries(d.needs)
      .map(
        ([k, n]) =>
          `<tr><td>${button('lot', pretty(k) + ' ' + icon('up', 12), k, 'link')}<code>${esc(k)}</code></td><td>${n}</td><td>${d.available[k] ?? '—'}</td></tr>`,
      )
      .join('')}</tbody></table>
    ${missing.map((k) => `<h3>Inbound · ${pretty(k)}</h3>${inbound(k)}`).join('')}
    <h3>Sales lines</h3>${d.lines
      .map(
        (
          l,
        ) => `<details><summary>${product(l.item)} · ${l.remaining ?? '?'} left</summary><code>${esc(l.id)}</code>
    <p>${l.ordered} ordered · ${l.shipped} shipped</p>${l.shipments.map((s) => `<code>${date(s.date)} · ${s.qty} × ${esc(s.line)}</code>`).join('')}</details>`,
      )
      .join('')}`,
    `Dispatch / ${ref(id)}`,
  );
}
const canPick = (lot) => lot.reason === 'eligible' && lot.id !== hold;
const lotState = (lot) =>
  lot.id === hold ? 'Held' : lot.reason === 'too soon' ? '≤21 days' : lot.reason;
const holdButton = (lot, cls = 'link') =>
  button(
    'hold',
    (hold || arrival || rescue ? 'New hold' : 'Test hold') +
      (cls === 'primary' ? ' ' + sig('go', 16) : ''),
    lot.id,
    cls,
  );
function lots() {
  const eligible = data.lots.filter(canPick);
  const r = hold ? eligible[0] : data.lot;
  const available = hold ? eligible.reduce((sum, lot) => sum + lot.qty, 0) : data.available;
  const prompt = hero(
    'First eligible lot',
    r ? `${r.qty}<span>units<br>${esc(sku)}</span>` : '—',
    r ? pretty(sku) : 'No eligible lot',
    r
      ? `${idCell(r.id)} <i></i> Expires ${stamp(r.expiry)}`
      : data.lots.length
        ? 'No unheld lots with over 21 days left.'
        : 'No inventory for this item.',
    (r ? holdButton(r, 'primary') : '') +
      (window.firlinePreview
        ? button('showLotJSON', 'View JSON', '', 'link')
        : `<a class="link" href="/api/lots?item=${encodeURIComponent(sku)}&asOf=${when}" target="_blank" rel="noopener">${hold || rescue || arrival ? 'Original JSON' : 'View JSON'} ${icon('up', 14)}</a>`),
  );
  const source = board.source === 'SCO' ? 'IRIS REST' : 'CSV';
  return layout(
    prompt,
    `<section class="paper stock">
    <div class="row heading"><h2>Lots</h2><label class="choose"><select id="sku" aria-label="Stock item">${Object.keys(
      board.products,
    )
      .sort()
      .map(
        (k) =>
          `<option value="${esc(k)}" ${sku === k ? 'selected' : ''}>${esc(k)} · ${product(k)}</option>`,
      )
      .join('')}</select></label></div>
    <div class="summary"><b>${fmt(available)} units eligible</b><span>Must expire after ${stamp(data.after)} · 21 days</span></div>
    <div class="scroll"><table><thead><tr><th>Lot ID</th><th>Expiry</th><th>Units</th><th>Status</th><th></th></tr></thead>
    <tbody>${data.lots
      .map(
        (
          l,
        ) => `<tr class="${l.id === r?.id ? 'best' : l.id === hold ? 'held' : ''}" data-action="lotinfo" data-value="${esc(l.id)}"><td>${button('lotinfo', ref(l.id), l.id, 'cell')}</td>
      <td><span class="wideOnly">${esc(l.expiry)}</span><span class="narrowOnly">${date(l.expiry)}</span></td><td>${l.qty ?? '—'}</td>
      <td>${badge(lotState(l), canPick(l) ? 'green' : 'amber')}</td>
      <td>${canPick(l) ? holdButton(l) : ''}</td></tr>`,
      )
      .join('')}</tbody></table>
      ${data.lots.length ? '' : '<p class="empty">No lots on file for this item.</p>'}</div>
    <div class="row foot"><span>${arrival || rescue ? 'On hand only · Excludes simulated additions' : 'Before order allocation'}</span>${label(source + ' / FEFO')}</div></section>
    <section class="dark incoming"><div class="row"><h2>In transit</h2>${label('As of Dec 11')}</div>
    <div class="inline-list">${inbound(sku)}</div></section>`,
  );
}
function suppliers() {
  const s = data.selected,
    t = data.totals;
  const prompt = hero(
    'All suppliers',
    `${t.rate ?? '—'}<span>%<br>on time</span>`,
    'Orders received in full',
    `${fmt(t.onTime)} of ${fmt(t.total)} orders due by Dec 11`,
    `<label class="onDark">${label('Compare against')}<select id="basis" aria-label="Compare against"><option value="committed">Supplier promise</option>
      <option value="requested" ${basis === 'requested' ? 'selected' : ''}>Buyer request</option></select></label>`,
  );
  return layout(
    prompt,
    `<section class="dark suppliers"><div class="row"><h2>On-time delivery</h2>${label(basis === 'committed' ? 'Supplier promise' : 'Buyer request')}</div>
    <div class="supplierGrid">${data.suppliers.map((v) => button('supplier', `<span class="row">${esc(v.name)}<b>${v.rate ?? '—'}%</b></span><span class="track"><i style="width:${v.rate || 0}%"></i></span>`, v.id, 'barbtn ' + (s.id === v.id ? 'active' : ''))).join('')}</div>
    </section><section class="paper ledger">${searchRow(esc(s.name), 'PO, item, shipment')}
    <div class="summary"><div><b>${s.onTime} of ${s.total} on time</b><small>${s.counts.pending} not due · ${s.counts.undated} unconfirmed dates${s.counts.unknown ? ' · ' + s.counts.unknown + ' unknown' : ''}</small></div>
      <select id="outcome" aria-label="Receipt status">${['all', ...Object.keys(s.counts)].map((k) => `<option value="${k}" ${filter === k ? 'selected' : ''}>${k === 'all' ? 'All receipts' : receiptLabels[k] + ' (' + s.counts[k] + ')'}</option>`).join('')}</select></div>
    <div id="rows"></div></section>`,
  );
}
function lineTiming(line, po) {
  if (po.status === 'unknown') return outcome('unknown');
  if (!line.completed) return outcome(line.received ? 'partial' : 'missing');
  if (!po.due) return outcome('undated');
  const days = (Date.parse(line.completed) - Date.parse(po.due)) / 86400000;
  return days > 0 ? badge(unit(days, 'day') + ' late', 'amber') : outcome('on_time');
}
function purchase(id) {
  const p = data.selected.orders.find((o) => o.id === id);
  const compare = basis === 'committed' ? 'Promised' : 'Requested';
  sheet(
    data.selected.name,
    `<div class="intro row">${outcome(p.status)}<b>${p.received} of ${p.ordered} units received</b></div>
  <div class="poDates">${[
    ['Requested', p.requested],
    ['Promised', p.promised],
    ['In full', p.completed],
  ]
    .map(
      ([name, d]) =>
        `<div class="${name === compare ? 'basis' : ''}">${label(name)}<strong>${date(d)}</strong></div>`,
    )
    .join('')}</div>
  <div class="ruler">${label('Order lines')}${label('Against ' + (basis === 'committed' ? 'promise' : 'request'))}</div>
  ${p.lines
    .map(
      (l) => `<section class="receiptLine">
    <div class="row"><h3>${product(l.item)}</h3>${lineTiming(l, p)}</div>
    <div class="row"><span>${l.received} of ${l.ordered ?? '—'} units</span><span>${l.completed ? 'In full ' + date(l.completed) : 'Open on Dec 11'}</span></div>
    ${l.receipts.map((r) => `<div class="line"><div>Shipment ${ref(r.id)}<small>${unit(r.qty, 'unit')}</small></div><div>${esc(r.status)} ${r.actual ? date(r.actual) : ''}<small>Promised ${date(r.promised)}</small></div></div>`).join('') || '<p>No shipment linked.</p>'}
  </section>`,
    )
    .join('')}
  <details class="ids"><summary>Order and shipment IDs</summary>
  <h3>Purchase order</h3><code>${esc(id)}</code>
  ${p.lines.map((l) => `<h3>${pretty(l.item)}</h3><code>Line ${esc(l.id)}</code>${l.receipts.map((r) => `<code>Shipment ${esc(r.id)}</code><code>Receipt line ${esc(r.line)}</code>`).join('')}`).join('')}</details>`,
    `Purchase order / ${ref(id)}`,
  );
}
let tape;
// The replay uses a fixed local clock, even on computers in other time zones.
const sampleTime = (i) =>
  new Date(Date.parse(tape.start + 'Z') + 60000 * i * tape.intervalMinutes).toISOString().slice(11, 16);
const sampleX = (i) => 38 + (i * 625) / (tape.rh.length - 1);
const sampleY = (value) => 12 + (100 - value) * 3.1;
function humidityPlot(climate) {
  const current = climate.current?.reading;
  const samples = tape.rh;
  const x = sampleX,
    y = sampleY;
  const path = samples.map((v, i) => `${x(i)},${y(v)}`);
  const k = current
    ? samples.findIndex((v, i) => current.id === 'W' + String(i + 1).padStart(2, '0'))
    : -1;
  const startX = x(0),
    endX = x(samples.length - 1);
  return `<div class="plot">
  <svg class="trace" viewBox="0 0 692 208" aria-label="Replay from 06:00 to 23:30. Dashed line shows upcoming simulated readings." role="img">
    <defs>
    <pattern id="alarmBand" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(30)">
      <rect width="7" height="7" fill="#fff018" opacity=".025"/><path d="M0 0V7" stroke="#ffed5e" opacity=".13" stroke-width="2"/>
    </pattern>
    </defs>
    <rect x="${startX}" width="625" y="12" height="${y(75) - 12}" fill="url(#alarmBand)"/>
    ${[100, 90, 80, 75, 70, 60, 50]
      .map(
        (v) => `<text class="${v === 75 ? 'thresholdLabel' : ''}" x="0" y="${y(v) + 4}">${v}</text>
      <path d="M${startX} ${y(v)}H${endX}" stroke="${v === 75 ? '#fff018' : '#616769'}" stroke-dasharray="${[70, 75].includes(v) ? '5 3' : '2 4'}"/>`,
      )
      .join('')}
    ${[0, 6, 12, 18, 24, 30, 35]
      .map(
        (i) => `<path d="M${x(i)} 12V167" stroke="#52585a" stroke-width=".7"/>
      <text x="${x(i)}" y="191" text-anchor="middle">${sampleTime(i)}</text>`,
      )
      .join('')}
    <polyline points="${path.join(' ')}" stroke="#c6cccd" stroke-width="2.25" stroke-dasharray="6 5" fill="none"/>
    ${
      k >= 0
        ? `<polygon points="${startX},167 ${path.slice(0, k + 1).join(' ')} ${x(k)},167" fill="#fff018" opacity=".18"/>
      <polyline points="${path.slice(0, k + 1).join(' ')}" fill="none" stroke="#fff018" stroke-width="3"/>
      <path d="M${x(k)} 12V167" stroke="#fff018" stroke-width="1.5"/>
      <circle cx="${x(k)}" cy="${y(samples[k])}" r="6.5" fill="#fff018" stroke="#161a1e" stroke-width="2.6"/>`
        : ''
    }
    ${samples.map((v, i) => `<circle cx="${x(i)}" cy="${y(v)}" r="${i === k ? 0 : 2.6}" fill="${i <= k ? '#fff018' : '#c6cccd'}"/>`).join('')}
    <g id="cursor" visibility="hidden"><path d="M0 12V167" stroke="#fff" stroke-width="1.5" stroke-dasharray="3 2"/><circle r="5" fill="#222528" stroke="white" stroke-width="2"/></g>
  </svg>
  <input type="range" min="0" max="${samples.length - 1}" value="${Math.max(0, k)}" aria-label="Inspect a replay sample" aria-valuetext="${sampleTime(Math.max(k, 0))} EST / ${samples[Math.max(k, 0)]}% RH" id="probe">
  <div class="plotFoot"><output id="sample">${current ? esc(current.at.slice(11, 16)) + ' EST / ' + current.rh + '% RH' : 'Awaiting data'}</output> <span><i></i> Upcoming readings</span></div></div>`;
}
function inspectSample(i) {
  const value = sampleTime(i) + ' EST / ' + tape.rh[i] + '% RH';
  $('#probe').value = i;
  $('#probe').setAttribute('aria-valuetext', value);
  $('#sample').textContent = value;
  const cursor = $('#cursor');
  cursor.setAttribute(
    'visibility',
    board.climate.current?.reading.id === 'W' + String(i + 1).padStart(2, '0') ? 'hidden' : 'visible',
  );
  cursor.setAttribute('transform', 'translate(' + sampleX(i) + ' 0)');
  cursor.querySelector('circle').setAttribute('cy', sampleY(tape.rh[i]));
}
function inspectPoint(e) {
  const graph = e.target.closest('.trace');
  if (!graph || (e.pointerType !== 'mouse' && !e.buttons)) return;
  const bounds = graph.getBoundingClientRect();
  const proportion = (((e.clientX - bounds.left) * 692) / bounds.width - 38) / 625;
  const i = Math.round(Math.max(0, Math.min(1, proportion)) * (tape.rh.length - 1));
  if (e.type === 'pointerdown') delete graph.dataset.restore;
  else if (!graph.dataset.restore) graph.dataset.restore = $('#probe').value;
  inspectSample(i);
}
document.addEventListener('pointermove', inspectPoint);
document.addEventListener('pointerdown', inspectPoint);
document.addEventListener('pointerout', (e) => {
  const graph = e.target.closest('.trace');
  if (!graph?.dataset.restore || graph.contains(e.relatedTarget)) return;
  inspectSample(Number(graph.dataset.restore));
  delete graph.dataset.restore;
});
function healthLog(h) {
  if (!h) return '';
  const last = h.lastSuccess;
  const ok = last ? `${esc(last.slice(5, 10))} · ${esc(last.slice(11, 19))} UTC` : 'No successful checks';
  const failed = h.failureRate == null ? '—' : fmt(Math.round(h.failureRate * 10) / 10) + '%';
  const causes = [['unavailable', 'Station offline'], ['invalid', 'Invalid data'], ['sync', 'Write failed']];
  return `<section class="paper feedHealth" aria-label="Weather feed checks">
    <div class="row"><h2>Feed checks</h2>${label(h.source === 'SCO' ? 'SCO production' : 'This replay')}</div>
    <div class="feedStats">
      <div><strong>${fmt(h.attempts)}</strong> checked</div>
      <div><strong>${fmt(h.failures)}</strong> failed · ${failed}</div>
      <div class="lastOK">${label('Last success')}<code>${ok}</code></div>
    </div>
    <div class="feedCauses">${causes.map(([key, text]) =>
      `<span${h.categories[key] ? ' class="hadError"' : ''}>${text} <b>${fmt(h.categories[key])}</b></span>`
    ).join('')}</div>
    ${h.stale ? '<p>Feed statistics unavailable. Check the connection.</p>' : ''}
    </section>`;
}
function climate() {
  const c = board.climate,
    now = c.current,
    r = now?.reading;
  const prompt = hero(
    c.error ? 'Last reading' : 'Outdoor humidity',
    `${r ? r.rh : '—'}<span>% RH<br>${r ? esc(r.at.slice(11, 16)) + ' EST' : 'No data'}</span>`,
    c.error
      ? 'Station offline'
      : now?.status === 'open'
        ? 'Inspect exposed stock'
        : now?.status === 'closed'
          ? 'Issue closed'
          : 'Within range',
    r
      ? `${esc(now.uid) || 'No issue'} <i></i> ${r.last ? 'Replay complete' : 'Simulated'}`
      : 'Check the station connection.',
    (r && !r.last && !c.error
      ? button('weather', 'Next reading ' + sig('go', 16), 'next', 'primary')
      : '') +
      button('weather', icon('refresh', 15) + ' Refresh', 'refresh', c.error ? 'primary' : 'link'),
  );
  return layout(
    prompt,
    `${c.error ? '<div class="note" role="status">Showing the last reading. Refresh to reconnect.</div>' : ''}
    <section class="paper recording"><div class="row heading"><h2>Relative humidity</h2>${label('Simulated · 30 min')}</div>
    ${humidityPlot(c)}
    <div class="summary"><span>Opens at <b>75%</b> · Closes below <b>70%</b></span>
    ${c.error ? '' : button('weather', 'Simulate outage', 'outage', 'link')}</div></section>
    <section class="incident dark ${now?.status === 'open' ? 'raised' : ''}">
    <div class="row"><div>${label(board.source === 'SCO' ? 'SCO issue' : 'Local issue')}<h2>${esc(now?.uid) || 'No open issue'} ${now ? badge(now.status, now.status === 'open' ? 'amber' : 'green') : ''}</h2></div>
    ${button('lot', 'Check gingerbread lots ' + icon('arrow'), 'PART004', 'link')}</div>
    <p>${now?.status === 'open' ? 'Inspect cookies and candy for moisture before packing.' : 'Humidity is below the alert threshold.'}</p>
    </section>${healthLog(c.health)}<section class="paper log"><div class="row heading"><h2>Readings</h2>${label('Dec 11 / EST')}</div>
    <div class="scroll"><table><thead><tr><th>Time</th><th>RH</th><th>Issue</th><th>State</th></tr></thead><tbody>
    ${[...c.history]
      .reverse()
      .map(
        (e) =>
          `<tr><td>${esc(e.reading.at.slice(11, 16))}<code class="wideOnly">${esc(e.reading.id)}</code></td><td>${e.reading.rh}%</td><td>${esc(e.uid) || '—'}</td><td>${badge(e.status, e.status === 'open' ? 'amber' : 'green')}</td></tr>`,
      )
      .join('')}</tbody></table></div></section>`,
  );
}
function about() {
  sheet(
    'Data and rules',
    `<h3>Harrisburg · Dec 11, 2026</h3>
    <p>${board.source === 'SCO' ? 'Firline reads SC_Data at startup.' : 'This preview uses CrunchCo CSV files and a local weather log.'} A later plan date changes shelf life and overdue counts. Stock and receipts stay at Dec 11.</p>
    <h3>Dispatch</h3><p>Pick the earliest ship date first. Break ties by order ID. Each order gets all its remaining baskets or none. Forecasts take no stock.</p>
    <h3>Stock</h3><p>Use the earliest expiry with more than 21 days left at shipment. Break ties by lot ID. A test hold takes one lot out of the queue.</p>
    <h3>Call list</h3><p>Rank trucks by net gain if the full load arrives. Each test starts from the original stock. Assume the delivery stays fresh through the last pick. Subtract displaced orders from newly ready orders to get the net gain.</p>
    <p>Test receipt lets you change each quantity. Use minimum keeps the exact orders covered by a full truck. The team picks from existing stock first. The last store that needs each item from the truck is the first to run short if one unit is missing.</p>
    <h3>Suppliers</h3><p>Count each purchase order due by Dec 11 once. All lines must arrive by the due date. A partial or missing delivery misses the deadline. Orders with missing or conflicting dates drop out of the comparison.</p>
    <h3>Humidity</h3><p>The station replays 36 simulated outdoor readings. Next reading advances the log. Refresh checks the connection. A humidity alert calls for inspection. Holds are manual.</p>
    ${board.source === 'SCO' ? `<a class="link" href="${esc(dashboardURL)}" target="_blank" rel="noopener">Open native dashboard ↗</a>` : ''}`,
    'Firline / CrunchCo',
  );
}
function clearFilters() {
  filter = 'all';
  keyword = '';
  offset = 0;
}

// Save the list position on each history entry. The plan itself follows the operator
// across pages, so Back never silently changes the plan date or undoes a test.
history.scrollRestoration = 'manual';
const view = $('#view');
function remember() {
  if (!page || view.inert) return;
  const cell = document.activeElement.closest('.cell');
  history.replaceState(
    { page, filter, keyword, offset, sku, basis, supplier, top: scrollY, cell: cell?.dataset.value },
    '',
  );
}
function activate(selector) {
  $(selector)?.focus({ preventScroll: true });
}
function syncNav() {
  for (const link of document.querySelectorAll('nav a')) {
    if (link.hash === '#' + page) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  const link = $('nav [href="#weather"]');
  link.querySelector('.lamp')?.remove();
  if (board.climate.current?.status === 'open')
    link.insertAdjacentHTML('beforeend', '<i class="lamp"></i>');
}
$('nav').innerHTML = Object.entries(names)
  .map(([k, v], i) => `<a href="#${k}" aria-keyshortcuts="${i + 1}">${sig(k)}${v}<kbd>${i + 1}</kbd></a>`)
  .join('');
function paint(enter) {
  syncNav();
  view.classList.toggle('enter', enter);
  view.innerHTML = { board: home, lots, suppliers, weather: climate }[page]();
  if (page === 'board' || page === 'suppliers') rows();
  if (page === 'suppliers')
    document.querySelectorAll('.supplierGrid button').forEach((b) => {
      b.setAttribute('aria-pressed', String(b.dataset.value === data.selected.id));
    });
}
let pending;
let syncing;
function cancelDetail() {
  if (!pending) return;
  pending.removeAttribute('aria-busy');
  pending = undefined;
}
async function openDetail(btn, action, id) {
  if (pending === btn) return;
  cancelDetail();
  pending = btn;
  btn.setAttribute('aria-busy', 'true');
  const request = ++version;
  try {
    if (action === 'order') {
      const result = await api('board', { ...qs(), detail: id });
      if (request === version && pending === btn) order(id, result.detail);
    } else {
      const [trips, baseline] = await Promise.all([
        api('calls', { asOf: when }),
        hold && rescue
          ? api('board', { asOf: when }).then((b) => b.ready)
          : board.ready + board.lost.length - board.gained.length,
      ]);
      if (request === version && pending === btn) calls(trips, baseline);
    }
  } catch (e) {
    if (request === version && pending === btn) fail(e);
  } finally {
    if (request === version) cancelDetail();
  }
}
function go(target, options = {}) {
  pane.close();
  const changed = target !== (location.hash.slice(1) || 'board');
  if (changed) {
    remember();
    history.pushState(null, '', '#' + target);
  }
  clearFilters();
  if (options.sku) sku = options.sku;
  if (options.supplier) supplier = options.supplier;
  if (options.po) keyword = options.po;
  if (options.filter) filter = options.filter;
  return render({ top: changed || target === 'board' ? 0 : scrollY, ...options });
}
async function render({ top, cell, focus, ledger, message } = {}) {
  const current = ++version;
  const target = location.hash.slice(1);
  const route = Object.hasOwn(names, target) ? target : 'board';
  pane.close();
  cancelDetail();
  notify('');
  $('#alert').hidden = true;
  view.inert = true;
  view.setAttribute('aria-busy', 'true');
  try {
    if (syncing) await syncing;
    if (current !== version) return;
    const [summary, extra] = await Promise.all([
      api('board', qs()),
      route === 'lots'
        ? api('lots', { item: sku, asOf: when })
        : route === 'suppliers'
          ? api('suppliers', supplier ? { basis, id: supplier } : { basis })
          : route === 'weather' && !tape
            ? fetch('./data/harrisburg.json').then((r) => r.json())
            : null,
    ]);
    if (current !== version) return;
    const enter = page !== route;
    page = route;
    board = summary;
    if (board.gateway) dashboardURL = dashboardURL.replace(/:\d+\//, ':' + board.gateway + '/');
    data = extra;
    if (route === 'weather' && extra) tape = extra;
    if (route === 'suppliers') supplier = data.selected.id;
    document.title = 'Firline · ' + names[page];
    document.body.dataset.route = page;
    $('#source').innerHTML =
      board.source === 'CSV'
        ? sig('archive', 16) + (window.firlinePreview ? 'Snapshot demo' : 'CSV preview')
        : `<a href="${esc(dashboardURL)}" target="_blank" rel="noopener" title="Open native dashboard">SCO dashboard ${icon('up', 13)}</a>`;
    paint(enter);
    view.inert = false;
    if (top != null) window.scrollTo(0, top);
    if (cell) activate(`.cell[data-value="${CSS.escape(cell)}"]`);
    else if (focus) activate(focus);
    if (
      ledger &&
      (matchMedia('(max-width:960px)').matches ||
        $('.ledger').getBoundingClientRect().top > innerHeight - 190)
    ) {
      $('.ledger').scrollIntoView({ block: 'start' });
    }
    if (message) notify(message);
    remember();
  } catch (e) {
    if (current === version) fail(e, true);
  } finally {
    if (current === version) view.removeAttribute('aria-busy');
  }
}
window.addEventListener('popstate', ({ state }) => {
  if (state?.page) ({ filter, keyword, offset, sku, basis, supplier } = state);
  else clearFilters();
  render(state || { top: 0 });
});

async function station(action) {
  const controls = [...document.querySelectorAll('[data-action=weather]')];
  controls.forEach((btn) => {
    btn.setAttribute('aria-disabled', 'true');
    if (btn.dataset.value === action) btn.setAttribute('aria-busy', 'true');
  });
  const offline = board.climate.error;
  try {
    const result = await api('weather/' + action, {}, true);
    board.climate = result;
    syncNav();
    if (!view.inert && page === 'weather') {
      paint(false);
      const selected = `[data-action=weather][data-value="${action}"]`;
      activate($(selected) ? selected : '[data-value=refresh]');
    }
    const r = result.current?.reading;
    const time = r ? r.at.slice(11, 16) + ' EST · ' + r.rh + '% RH' : 'No reading';
    notify(
      result.error
        ? 'Station offline'
        : action === 'refresh'
          ? (offline ? 'Reconnected · ' : 'Checked · ') + time
          : time +
            ' · ' +
            (result.current?.status === 'closed'
              ? 'Issue closed'
              : result.current?.status === 'open'
                ? 'Issue open'
                : 'Within range'),
    );
  } catch (error) {
    fail(error);
  } finally {
    controls.forEach((btn) => {
      btn.removeAttribute('aria-busy');
      btn.removeAttribute('aria-disabled');
    });
  }
}
function lotInfo(id) {
  const lot = data.lots.find((l) => l.id === id);
  sheet(
    (board.products[sku] || sku).replace(/ \([^)]*\)$/, ''),
    `<div class="row intro">${badge(lotState(lot), canPick(lot) ? 'green' : 'amber')}<b>${lot.qty ?? '—'} units</b></div>
    <code>Lot ${esc(id)}</code>
    <div class="line">Expires <b>${stamp(lot.expiry)}</b></div>
    <div class="line">Must expire after <b>${stamp(data.after)}</b></div>
    <p>${hold === id ? 'This lot is on hold in the current simulation.' : 'Lots need more than 21 days left on the plan date.'}</p>
    ${canPick(lot) ? holdButton(lot, 'primary') : ''}`,
    'Stock / ' + sku,
  );
}

async function testLoad(target, focus) {
  if (matchesLoad(target)) return;
  quantities = Object.entries(target).map(([k, n]) => `${k}:${n}`).join(',');
  clearFilters();
  filter = 'change';
  await render({ top: scrollY, focus });
  if (!view.inert && page === 'board' && arrival && matchesLoad(target)) {
    const count = Object.values(target).reduce((a, n) => a + n, 0);
    const same = matchesLoad(board.arrival.minimum);
    notify(`${unit(count, 'unit')} · ${same ? 'Same ' : ''}${unit(board.ready, 'order')} ready`);
  }
}
function previewCount(el) {
  const item = el.dataset.part, row = el.closest('.loadPart');
  const value = el.valueAsNumber;
  if (!el.validity.valid) return;
  row.querySelector(el.type === 'range' ? '[type=number]' : '[type=range]').value = value;
  row.querySelector('.loadTrack').style.setProperty('--fill', 100 * value / (Number(el.max) || 1) + '%');
  row.classList.toggle('edited', value !== board.arrival.quantities[item]);
}
function commitCount(el, next) {
  const part = el.dataset.part;
  const current = board.arrival.quantities;
  if (!el.validity.valid || next?.closest('[data-action]')) {
    if (!el.validity.valid) notify('Enter a whole number from 0 to ' + el.max);
    el.value = current[part];
    previewCount(el);
    return;
  }
  return testLoad({ ...current, [part]: el.valueAsNumber }, '#' + CSS.escape(el.id));
}
document.addEventListener('click', async (e) => {
  const link = e.target.closest('nav a,.brand,.yardLink');
  if (link && !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey)) {
    e.preventDefault();
    const target = link.getAttribute('href').slice(1);
    if (target === page && !view.inert && !link.matches('.brand')) {
      cancelDetail();
      window.scrollTo(0, 0);
      return;
    }
    return go(target);
  }
  const btn = e.target.closest('[data-action]');
  if (!btn || btn.getAttribute('aria-disabled') === 'true') return;
  const { action: a, value: v } = btn.dataset;
  if (a === 'retry' && window.firlinePreview && !board) return location.reload();
  if (a === 'retry') return render({ message: 'Warehouse data loaded' });
  if (a === 'dismiss') {
    $('#alert').hidden = true;
    return;
  }
  if (!board || view.inert) return;
  $('#alert').hidden = true;
  notify('');
  const trigger = btn.matches('tr') ? btn.querySelector('.cell') : btn;
  if (trigger !== btn) trigger.focus({ preventScroll: true });
  if (a === 'calls' || a === 'order') return openDetail(trigger, a, v);
  cancelDetail();
  if (a === 'about') about();
  if (a === 'lotinfo') lotInfo(v);
  if (a === 'close') pane.close();
  if (a === 'print') window.print();
  if (a === 'po') purchase(v);
  if (a === 'metric') return go(v);
  if (a === 'clearSearch') {
    if (keyword) keyword = '';
    else {
      clearFilters();
      if ($('#outcome')) $('#outcome').value = 'all';
    }
    offset = 0;
    rows();
    activate('#search');
  }
  if (a === 'filter' || a === 'page' || a === 'short') {
    const direction = Number(v) > offset ? 'next' : 'prev';
    if (a === 'page') offset = Number(v);
    else {
      offset = 0;
      if (a === 'short') keyword = '';
      filter = v;
    }
    rows();
    if (a === 'page') {
      const focus = '.foot .' + direction;
      activate($(focus) ? focus : '.foot button');
    } else if (!btn.isConnected) activate('.tabs .chosen, .metric[aria-pressed=true]');
    if (a === 'short' || (a === 'page' && $('#rows').getBoundingClientRect().top < 0)) {
      ($('.queue') || $('.ledger')).scrollIntoView({ block: 'start' });
    }
    remember();
  }
  if (a === 'allparts')
    sheet(
      'Missing components',
      board.bottlenecks
        .map(
          (b) =>
            `<div class="line">${button('lot', pretty(b.item) + ' ' + icon('up', 13), b.item, 'link')}<b>${unit(b.orders, 'order')}</b></div>`,
        )
        .join('') + '<p>Orders missing several parts count once under each part.</p>',
    );
  if (a === 'lot') return go('lots', { sku: v });
  if (a === 'supplier') {
    const [id, po] = v.split('|');
    if (page === 'suppliers' && id === supplier && !po && !keyword && filter === 'all') {
      $('.ledger').scrollIntoView({ block: 'nearest' });
      return;
    }
    return go('suppliers', {
      supplier: id,
      po,
      ledger: true,
      focus: po ? '#rows .cell' : `.supplierGrid [data-value="${CSS.escape(id)}"]`,
    });
  }
  if (a === 'removeExtra') {
    rescue = '';
    return go('board', { filter: hold ? 'change' : 'all', message: 'Extra stock removed' });
  }
  if (['minimum', 'full', 'shortLoad'].includes(a)) {
    const { cargo, minimum } = board.arrival;
    const oneLess = a === 'shortLoad';
    const target = { ...(a === 'full' ? cargo : minimum) };
    if (oneLess && !matchesLoad({ ...minimum, [v]: minimum[v] - 1 })) target[v]--;
    const focus = oneLess ? `[data-action=shortLoad][data-value="${CSS.escape(v)}"]` : `[data-action=${a}]`;
    return testLoad(target, focus);
  }
  if (['hold', 'reset', 'rescue', 'arrival'].includes(a)) {
    const replacing = !!(hold || rescue || arrival);
    quantities = '';
    arrival = a === 'arrival' ? v : '';
    if (a !== 'rescue') hold = a === 'hold' ? v : '';
    rescue = a === 'rescue' ? v : '';
    await go('board', {
      filter: a === 'reset' ? 'all' : 'change',
      message:
        a === 'reset'
          ? 'Original plan restored'
          : replacing && !(a === 'rescue' && hold)
            ? 'Previous test replaced'
            : '',
      focus: a === 'reset' ? '.metric[data-value=all]' : '.scenario button',
    });
    if (a === 'arrival' && !view.inert && page === 'board' && matchMedia('(max-width:960px)').matches) {
      $('.scenario')?.scrollIntoView({ block: 'start' });
    }
    return;
  }
  if (a === 'showLotJSON') {
    sheet(sku, '<pre class="lotJSON">' + esc(JSON.stringify(data, null, 2)) + '</pre>', 'Snapshot · Lot selection');
    return;
  }
  if (a === 'weather' && !syncing) {
    syncing = station(v);
    try {
      await syncing;
    } finally {
      syncing = null;
    }
  }
});
document.addEventListener('input', (e) => {
  if (e.target.matches('.loadPart input')) previewCount(e.target);
  if (e.target.id === 'probe') inspectSample(Number(e.target.value));
  if (e.target.id === 'search') {
    cancelDetail();
    keyword = e.target.value;
    offset = 0;
    rows();
  }
});
document.addEventListener('focusout', (e) => {
  if (!view.inert && e.target.matches('.loadCount input')) commitCount(e.target, e.relatedTarget);
});
document.addEventListener('change', (e) => {
  const el = e.target;
  if (el.matches('.loadTrack input')) return commitCount(el);
  let message;
  if (el.id === 'date') {
    if (!el.validity.valid || !el.value) {
      el.value = when;
      notify('Choose Dec 11, 2026 through Jan 31, 2027');
      return;
    }
    if (when === el.value) return;
    when = el.value;
    if (hold || rescue || arrival) message = 'New plan date · Simulation cleared';
    hold = rescue = arrival = quantities = '';
    clearFilters();
  } else if (el.id === 'basis') {
    basis = el.value;
    supplier = data.selected.id;
    filter = 'all';
    offset = 0;
  } else if (el.id === 'search') {
    remember();
    return;
  } else if (el.id === 'outcome') {
    filter = el.value;
    offset = 0;
    rows();
    remember();
    return;
  } else if (el.id === 'sku') {
    sku = el.value;
    clearFilters();
  } else return;
  render({ focus: '#' + el.id, message });
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && pending) cancelDetail();
  if (e.target.matches('.loadCount input')) {
    if (e.key === 'Enter') commitCount(e.target);
    if (e.key === 'Escape') {
      e.target.value = board.arrival.quantities[e.target.dataset.part];
      previewCount(e.target);
    }
  }
});
pane.addEventListener('click', (e) => {
  if (e.target === pane) {
    const box = pane.getBoundingClientRect();
    if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)
      pane.close();
  }
});
render();
