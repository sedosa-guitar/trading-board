import {installLanguage, locale, translate} from "/i18n.js";
import {mountScanner,mountInstrumentSettings} from "/scanner.js";
const content = document.querySelector('#content');
const notice = document.querySelector('#notice');
let mode = 'replay', tab = 'scanner', state, report, busy = false, edit = '';
let swingJournal, swingJournalPage=0;
let lnState, lnError='', lnReading, lnAction='';
let lnReviewBusy=false, lnReviewError='';
let lnReplay, lnReplayBusy=false, lnReplayError='';
const opened = new Set();
const catalogStates = new Map();
const automaticallyOpened = new Set();
const TEST_STARTED = new Date().toISOString();
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num = (value, digits = 2) => new Intl.NumberFormat(locale(), {maximumFractionDigits: digits, minimumFractionDigits: digits}).format(value);
const stamp = (value, zone = 'Europe/Berlin') => new Intl.DateTimeFormat(locale(), {
  dateStyle:'short', timeStyle:'short', timeZone:zone
}).format(new Date(value));
const money = (value, currency = 'EUR') => new Intl.NumberFormat(locale(), {style:'currency',currency,maximumFractionDigits:4}).format(value);
const clock = value => Intl.DateTimeFormat(locale(),{hour:'2-digit',minute:'2-digit',timeZone:'Europe/Berlin'}).format(new Date(value));
const badge = (label, color = '') => `<span class="badge ${color}">${esc(label)}</span>`;
const metric = (label, value) => `<div class="tile"><small>${label}</small><strong>${value}</strong></div>`;
const statusColor = status => ['Replay','Live','Ausgelöst','Ziel erreicht'].includes(status) ? 'good' :
  status.startsWith('Invalidiert') ? 'bad' : 'warn';
const sim = () => mode === 'replay';

function message(value, error = false) {
  notice.textContent = value;
  notice.classList.toggle('error', error);
}

async function api(path, body) {
  const response = await fetch('/api/' + path, body === undefined ? {} : {
    method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.error || 'Anfrage fehlgeschlagen.');
  return result;
}

async function refresh(action, data, success = '') {
  if (busy) return;
  busy = true;
  content.setAttribute('aria-busy','true');
  try {
    if (action) await api(action, data);
    state = await api('state?mode=' + mode);
    render();
    if (success) message(success);
    else if (notice.classList.contains('error')) message('');
  } catch (error) {
    message(error.message || 'Lokaler Server nicht erreichbar.', true);
  } finally {
    busy = false;
    content.setAttribute('aria-busy','false');
  }
}

function heading(title, sub, aside = '') {
  return `<div class="heading"><div><h1>${title}</h1><p class="sub">${sub}</p></div>${aside}</div>`;
}

function chart(signal, bars) {
  if (!bars.length) return '';
  return `<canvas class="chart" data-chart="${esc(signal.id)}" role="img"
      aria-label="Schlusskursverlauf mit Trigger bei ${signal.trigger} USD und Invalidierung bei ${signal.invalid} USD"></canvas>
    <p class="legend"><span class="mint">● Schlusskurs</span> · Trigger ${num(signal.trigger)} USD · Invalidierung ${num(signal.invalid)} USD</p>`;
}

function drawCharts() {
  for (const canvas of content.querySelectorAll('[data-chart]')) {
    const {signal:s} = state.active.find(item => item.signal.id === canvas.dataset.chart);
    const bars = state.series[s.symbol];
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) continue;
    const scale = devicePixelRatio;
    canvas.width = width * scale; canvas.height = height * scale;
    const ctx = canvas.getContext('2d');
    ctx.scale(scale, scale);
    const levels = [...bars.map(b => b.close), s.trigger, s.invalid];
    const lo = Math.min(...levels), span = Math.max(.2, Math.max(...levels) - lo);
    const x = i => 15 + i * (width - 86) / Math.max(1, bars.length - 1);
    const y = price => 19 + (1 - (price - lo) / span) * (height - 48);
    ctx.font = '11px system-ui';
    for (const [price, color] of [[s.trigger,'#ffd18b'],[s.invalid,'#ffaba6']]) {
      ctx.strokeStyle = color; ctx.fillStyle = color; ctx.setLineDash([4,4]);
      ctx.beginPath(); ctx.moveTo(12,y(price)); ctx.lineTo(width-62,y(price)); ctx.stroke();
      ctx.fillText(num(price),width-58,y(price)+3);
    }
    ctx.strokeStyle = '#acf2b3'; ctx.setLineDash([]); ctx.lineWidth = 2;
    ctx.beginPath(); bars.forEach((b,i) => i ? ctx.lineTo(x(i),y(b.close)) : ctx.moveTo(x(i),y(b.close)));
    ctx.stroke();
    const trigger = bars.findIndex(b => b.end === s.time);
    if (trigger >= 0) {
      ctx.fillStyle = '#ffe2ac'; ctx.beginPath();
      ctx.arc(x(trigger), y(bars[trigger].close), 4, 0, 2*Math.PI); ctx.fill();
    }
    ctx.fillStyle = '#a5b9af';
    ctx.fillText(clock(bars[0].end), 12, height-8);
    if (bars.length > 1) ctx.fillText(clock(bars.at(-1).end), width-102, height-8);
  }
}

function quoteTable(products, now, productCosts = {}) {
  if (!products.length) return '<p class="empty">Signal vorhanden, kein passender bestätigter Optionsschein. Prüfe Produktliste und Filter.</p>';
  return `<div class="scroll" tabindex="0"><table><thead><tr>
    <th>${products[0].demo ? 'Demo-Kennung' : 'ISIN'}</th><th>Strike · Laufzeit</th><th>Geld</th><th>Brief</th>
    <th>Spread / Brief</th><th>Sofortige Kostendifferenz</th><th>Beobachtung</th><th>Auswahl</th></tr></thead><tbody>
    ${products.map(p => {
      const q = p.quote;
      const c = productCosts[p.isin];
      const age = q ? (new Date(now) - new Date(q.observed))/60000 : null;
      return `<tr><td><strong class="iso">${esc(p.isin)}</strong><small>${esc(p.issuer)}</small>
        <small>${p.demo ? 'Synthetisches Beispiel' : `TR manuell bestätigt ${esc(p.confirmed)}`}</small>
        <button data-copy="${esc(p.isin)}">${p.demo ? 'Demo-Kennung' : 'ISIN'} kopieren</button>
        ${p.url ? `<small><a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">Emittent ↗</a></small>` : ''}</td>
        <td>${money(p.strike,p.strike_currency)}<small>${p.days} Tage · ${esc(p.expiry)}</small></td>
        <td>${q ? money(q.bid,p.currency) : '–'}</td><td>${q ? money(q.ask,p.currency) : '–'}</td>
        <td>${q ? num(p.spread)+' %' : '–'}</td>
        <td>${c?.units ? money(c.difference) : '–'}${c?.units ? `<small>${c.units} Stück · inkl. Gebühren</small>` : ''}</td>
        <td>${q ? `${esc(q.source)}<small>${stamp(q.observed)} · ${num(age,1)} Min.</small>` : 'Kein Quote'}
        ${p.fresh ? '' : '<small>Kurs und Spread in TR prüfen</small>'}</td><td>${esc(p.selection)}
        <small>Bezugsverhältnis ${num(p.ratio,4)}</small></td></tr>`;
    }).join('')}</tbody></table></div>`;
}

function quoteCost(q, budget, buyFee, sellFee) {
  const scale = 100000000n;
  const scaled = value => BigInt(Math.round(Number(value)*Number(scale)));
  const ask = scaled(q.ask), bid = scaled(q.bid);
  const available = scaled(budget), buy = scaled(buyFee), sell = scaled(sellFee);
  const units = available >= buy ? (available-buy)/ask : 0n;
  const invested = units ? units*ask+buy : 0n;
  const proceeds = units ? units*bid-sell : 0n;
  const convert = v => Number(v)/Number(scale);
  return {units:Number(units), invested:convert(invested), remainder:convert(available-invested),
    proceeds:convert(proceeds), difference:convert(proceeds-invested),
    percent:invested ? Number(proceeds-invested)/Number(invested)*100 : 0};
}

function budgetCard(p) {
  if (!p.quote || p.currency !== 'EUR') return '';
  const s = state.settings;
  const c = quoteCost(p.quote,s.budget,s.buy_fee,s.sell_fee);
  return `<details><summary>Kostenbeispiel · ${esc(p.isin)}</summary>
    <p class="muted">${p.fresh ? esc(p.quote.source) : 'Historisches Rechenbeispiel · Kurs und Spread in TR prüfen'} · Budget ${money(s.budget)} · Kaufkosten ${money(s.buy_fee)} · Verkaufskosten ${money(s.sell_fee)}</p>
    <div class="metrics">${metric('Ganze Stücke',c.units)}${metric('Kauf inkl. Gebühren',money(c.invested))}
    ${metric('Restbetrag',money(c.remainder))}${metric('Sofortiger Verkauf netto',money(c.proceeds))}
    ${metric('Differenz',money(c.difference)+' · '+num(c.percent)+' %')}</div></details>`;
}

function scenario(p, price) {
  const choices = [-1,0,1].map(change => `<option value="${(price*(1+change*.02)).toFixed(2)}">${['Fällt','Seitwärts','Steigt'][change+1]} · ${money(price*(1+change*.02),'USD')}</option>`).join('');
  const supported = p.settlement === 'standard_fx';
  return `<details class="scenario"><summary>Szenarien · ${esc(p.isin)}</summary>
    <p class="muted">Basiswert-Szenarien bei −2 %, 0 % und +2 % ab Signalschluss. Vor Fälligkeit fehlen Modell- und Marktdaten für einen Euro-Produktwert.${p.quote ? ' Beobachtete Spreadbelastung '+num(p.spread)+' %.' : ''}</p>
    ${supported ? `<form class="inline" data-form="scenario" data-strike="${p.strike}" data-ratio="${p.ratio}" data-side="${p.side}">
      <label>Basiswert bei Fälligkeit<select name="price">${choices}</select></label>
      <label>EUR je USD<input name="fx" type="number" min="0.000001" max="100" step="any" required></label>
      <button>Auszahlung berechnen</button><output aria-live="polite"></output></form>
      <small>Brutto je Stück aus innerem Wert × Bezugsverhältnis × angenommenem EUR/USD-Umrechnungsfaktor in EUR je USD.</small>`
      : `<p class="muted">Basiswert: ${[-.02,0,.02].map(change => money(price*(1+change),'USD')).join(' · ')}. Euro-Auszahlung erfordert bestätigte Standardbedingungen mit USD→EUR-Umrechnung.</p>`}</details>`;
}

function scoreExplanation(rank) {
  if (!rank) return '<p class="muted">Dieser ältere Eintrag hat keinen gespeicherten Ranking-Stand.</p>';
  return `<p class="muted">Ranking v${esc(rank.version)} · ${num(rank.score,1)} / 100 Punkte</p>
    <div class="metrics">
    ${metric('Alter',num(rank.age,1)+' Min. · '+num(rank.recency_points,1)+' / 40')}
    ${metric('Abstand jenseits des Triggers',num(rank.confirmation)+' % · '+num(rank.confirmation_points,1)+' / 35')}
    ${metric('Abstand zur Invalidierung',num(rank.risk)+' % · '+num(rank.risk_points,1)+' / 25')}
    </div>`;
}

function selectionTrace(selection) {
  if (!selection) return '<p class="muted">Für diesen älteren Eintrag fehlt die Auswahlbegründung.</p>';
  if (!selection.decisions.length) return '<p class="muted">Zum Entscheidungszeitpunkt war kein Produkt zu diesem Basiswert hinterlegt.</p>';
  return `<h3>Geprüfte Produkte · ${esc(selection.method)}</h3>
    <div class="scroll" tabindex="0"><table><thead><tr><th>Kennung</th><th>Entscheidung</th><th>TR-Bestätigung</th><th>Fälligkeit</th><th>Quote / Alter</th></tr></thead>
    <tbody>${selection.decisions.map(p => `<tr><td>${esc(p.isin)}</td><td>${esc(p.reason)}</td>
    <td>${esc(p.confirmed || '–')}</td><td>${esc(p.expiry)}${p.last_trade ? `<small>Handelsende ${esc(p.last_trade)}</small>` : ''}</td>
    <td>${p.observed ? `${stamp(p.observed)} · ${num(p.quote_age,1)} Min.<small>${num(p.spread)} % Spread</small>` : '–'}</td></tr>`).join('')}</tbody></table></div>`;
}

function catalogCards(entry) {
  if (entry?.loading) return '<p role="status">Société Générale wird abgefragt …</p>';
  const report = entry?.report;
  if (!report) return '';
  const labels = {empty:'Keine passenden Scheine', unavailable:'Datenquelle nicht erreichbar',
    unsupported:'Basiswert von dieser Datenquelle nicht abgedeckt', currency:'Basispreissuche benötigt einen USD-Basiswertkurs'};
  if (report.status !== 'ok') return `<p class="empty" role="status">${esc(labels[report.status])}</p>`;
  return `<p class="sub">Société Générale · abgerufen ${stamp(report.retrieved_at)} Berlin ·
    ${report.filters.min_days}–${report.filters.max_days} Tage · maximal ${num(report.filters.distance)} % Basispreisabstand
    zu ${money(report.filters.price,'USD')}</p>
    <div class="catalog-grid">${report.results.map(p => {
      const remembered = state.products.find(product => product.isin === p.isin);
      const q = p.quote && (Date.now()-new Date(p.quote.observed))/60000 <= 5 ? p.quote : null;
      return `<article class="tile catalog-card">
        <div class="row split"><h3>${esc(p.underlying)} · ${esc(p.side)}</h3>${badge(remembered?.confirmed ? 'TR bestätigt · '+remembered.confirmed : 'In TR prüfen','warn')}</div>
        <p><strong class="iso">${esc(p.isin)}</strong><small>${esc(p.issuer)} · WKN ${esc(p.wkn)}</small></p>
        <dl><dt>Basispreis</dt><dd>${money(p.strike,p.strike_currency)}</dd>
        <dt>Restlaufzeit</dt><dd>${p.days} Tage</dd>
        <dt>Letzter Börsenhandelstag</dt><dd>${esc(p.last_trade)}${p.last_trade_derived ? ' · nach SG-Regel' : ''}</dd>
        <dt>Finaler Bewertungstag</dt><dd>${esc(p.exercise)}</dd>
        <dt>Fälligkeit / Auszahlung</dt><dd>${esc(p.payout_date)}</dd>
        ${q ? `<dt>Kaufkurs (Brief)</dt><dd>${money(q.ask,p.currency)}</dd>
        <dt>Verkaufskurs (Geld)</dt><dd>${money(q.bid,p.currency)}</dd>
        <dt>Geld-Brief-Spanne</dt><dd>${money(q.spread,p.currency)}</dd>` : ''}</dl>
        ${q ? `<small>Indikativer Emittentenkurs · ${esc(q.source)} · ${stamp(q.observed)} Berlin</small>` :
          '<p class="muted">Kein aktueller Kurs</p>'}
        <p class="sub">${num(p.distance_pct)} % Abstand zum Referenzkurs · ${p.days} Tage im gewählten Laufzeitfenster.
        ${q && p.ranked_by_spread ? `Vergleichbare Geld-Brief-Spanne ${num(q.spread_pct)} % vom Brief.` : ''}</p>
        <div class="row"><button class="primary" data-copy="${esc(p.isin)}">ISIN kopieren</button>
          <a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">Emittent öffnen ↗</a>
          <button data-action="remember" data-catalog-key="${esc(entry.key)}" data-isin="${esc(p.isin)}" ${remembered ? 'disabled' : ''}>${remembered ? 'Gemerkt' : 'Merken'}</button>
        </div></article>`;
    }).join('')}</div>`;
}

function catalogPanel(key, symbol, side, price, source, time) {
  const entry = catalogStates.get(key);
  const values = entry?.filters || {min_days:14,max_days:120,distance:10};
  return `<section class="catalog">
    <form class="inline" data-form="catalog" data-key="${esc(key)}" data-symbol="${esc(symbol)}" data-side="${esc(side)}" data-price="${price}">
      ${input('Restlaufzeit ab (Tage)','min_days',values.min_days,'required min="1" max="365"','number')}
      ${input('Restlaufzeit bis (Tage)','max_days',values.max_days,'required min="1" max="365"','number')}
      ${input('Max. Basispreisabstand (%)','distance',values.distance,'required min="0" max="100" step="0.1"','number')}
      <button ${entry?.loading ? 'disabled' : ''}>${entry?.report ? 'Neu suchen' : 'Scheine suchen'}</button>
    </form>
    <p class="muted">Basiswert ${esc(symbol)} · Richtung ${esc(side)} · Referenz ${money(price,'USD')} · ${esc(source)}${time ? ' · '+stamp(time)+' Berlin' : ''}</p>
    ${catalogCards(entry)}
  </section>`;
}

function catalogTest() {
  return `<section class="panel"><h2>Optionsschein-Vorschläge · Apple-Testsignal</h2>
    <p class="sub">Echte Scheine von Société Générale für einen Test mit 360 USD Referenzkurs. Testzeitpunkt ${stamp(TEST_STARTED)} Berlin.</p>
    ${['Call','Put'].map(side => {
      const id='catalog-test-'+side;
      return `<details data-open="${id}" ${opened.has(id) ? 'open' : ''}>
        <summary>${side === 'Call' ? 'Bullisch · Apple-Calls' : 'Bärisch · Apple-Puts'}</summary>
        ${catalogPanel(id,'AAPL',side,360,'Testreferenz',null)}</details>`;
    }).join('')}</section>`;
}

async function runCatalog(form) {
  const {key,symbol,side,price} = form.dataset;
  if (catalogStates.get(key)?.loading || !form.reportValidity()) return;
  const filters = Object.fromEntries(new FormData(form));
  if (Number(filters.min_days)>Number(filters.max_days)) {
    message('Die Mindestlaufzeit muss innerhalb des gewählten Laufzeitfensters liegen.',true);
    return;
  }
  const entry = {key,filters,loading:true};
  catalogStates.set(key,entry);
  render();
  try {
    entry.report = await api('catalog',{...filters,symbol,side,price,currency:'USD'});
  } catch (error) {
    entry.report = {status:'unavailable'};
    message(error.message,true);
  } finally {
    entry.loading=false;
    render();
  }
}

function opportunities() {
  const first = sim() || !state.active.length ? 'catalog-test-Call' : state.active[0].signal.id;
  if (!automaticallyOpened.has(first) && (!state.active.length || !sim())) {
    automaticallyOpened.add(first);
    opened.add(first);
  }
  const replayControls = sim() ? `<div class="row"><span class="progress">${state.step} / 24 Kerzen · ${clock(state.now)} Uhr</span>
    <button data-action="reset" ${state.step ? '' : 'disabled'}>Zurücksetzen</button>
    <button class="primary" data-action="step" ${state.step<24 ? '' : 'disabled'}>Nächste Kerze</button></div>` :
    '<button data-action="refresh">Aktualisieren</button>';
  const status = Object.entries(state.feeds).map(([symbol,f]) => `<div class="tile">
    <div class="row split"><strong>${symbol} <small>${state.symbols[symbol]}</small></strong>${badge(f.status,statusColor(f.status))}</div>
    ${f.last ? `<p>${money(f.last.close,'USD')} <small>· ${num(f.age,1)} Min. seit Kerzenschluss</small></p>
    <small>${esc(f.last.source)}${f.historical ? ' · Historisch' : ''} · 5 Min. · ${stamp(f.last.end)} Berlin</small>
    <details><summary>Datenherkunft</summary><small>Börsenzeit (Kerzenbeginn) ${stamp(f.last.start,'America/New_York')} ET · Empfang ${stamp(f.last.received)} Berlin · Anbieter-Verzögerung ${f.last.known_delay_minutes ?? 'unbekannt'}.</small></details>` :
    '<p class="muted">Keine abgeschlossene Kerze dieser Sitzung.</p>'}</div>`).join('');
  return heading('Gelegenheiten',sim() ? 'Synthetischer Replay · 23. November 2026 · keine handelbaren Demo-Kennungen.' :
    'Regulärer Nasdaq-Handel · Berlin-Zeit · abgeschlossene 5-Minuten-Kerzen.',replayControls)
    + (!sim() && !state.key ? '<p class="panel">Marktfeed benötigt TWELVE_DATA_API_KEY in der lokalen .env-Datei. Replay ist verfügbar.</p>' : '')
    + (state.active.length ? '' : catalogTest())
    + `<div class="watch-grid">${status}</div><h2>Aktive Signale <span class="badge">${state.active.length}</span></h2>`
    + (state.active.length ? state.active.map(({signal:s,products,age,priority,costs},index) => `
      <article class="signal ${s.side === 'Put' ? 'put' : ''}"><div class="row split"><div class="chips">
      ${badge('Rang '+(index+1)+' · '+num(priority.score,1)+' Punkte','good')}${badge(s.side,s.side === 'Call' ? 'good' : 'bad')}${badge(s.rule)}${badge(state.feeds[s.symbol].status,statusColor(state.feeds[s.symbol].status))}
      </div><small>Ausgelöst ${clock(s.time)} Uhr · vor ${num(age,1)} Min.</small></div>
      <h2>${s.symbol} · ${state.symbols[s.symbol]}</h2><p>${esc(s.reason)}</p>
      <div class="metrics">${metric('Einstiegstrigger',money(s.trigger,'USD'))}
      ${metric('Invalidierung',money(s.invalid,'USD'))}${metric('Kursziel',money(s.target,'USD'))}
      ${metric('Horizont',clock(s.horizon)+' Uhr')}</div>
      <details data-open="${esc(s.id)}" ${opened.has(s.id) ? 'open' : ''}><summary>Verlauf und Optionsscheine</summary>
      ${scoreExplanation(priority)}${chart(s,state.series[s.symbol])}
      ${sim() ? `<h3>Passende ${s.side === 'Call' ? 'Calls' : 'Puts'}</h3>
      ${quoteTable(products,state.now,costs)}${products.map(p => budgetCard(p)+scenario(p,s.price)).join('')}` :
      `<h3>Optionsscheine aus dem Emittentenkatalog</h3>
      ${catalogPanel(s.id,s.symbol,s.side,state.series[s.symbol].at(-1)?.close ?? s.price,
        'Twelve Data · 5-Minuten-Schluss',state.series[s.symbol].at(-1)?.end ?? s.time)}`}
      <small>Regelversion ${s.version} · ${esc(s.source)} · Signalrichtung und Produktauswahl werden unabhängig bewertet.</small>
      </details></article>`).join('') :
      `<div class="empty"><h3>${sim() && state.step < 6 ? 'Beobachten · Eröffnungsspanne baut sich auf' : 'Aktuell kein aktives Signal'}</h3>
      <p class="muted">${sim() ? 'Schalte Kerzen weiter oder prüfe abgeschlossene Ideen im Journal.' : 'Für neue Ideen braucht es einen frischen Feed, regulären Handel, ausreichende Kerzenhistorie und einen bestätigten Trigger.'}</p></div>`) + (state.active.length ? catalogTest() : '');
}

function input(label,name,value='',attrs='',type='text') {
  return `<label>${label}<input type="${type}" name="${name}" value="${esc(value)}" ${attrs}></label>`;
}

function select(label,name,options,current) {
  return `<label>${label}<select name="${name}">${Object.entries(options).map(([key,label]) =>
    `<option value="${esc(key)}" ${key===current ? 'selected' : ''}>${esc(label)}</option>`).join('')}</select></label>`;
}

function productsView() {
  const p = state.products.find(item => item.isin === edit) || {};
  const fields = input('ISIN','isin',p.isin,`required minlength="12" maxlength="12" ${edit ? 'readonly' : ''}`)
    + input('WKN optional','wkn',p.wkn,'maxlength="6"') + input('Emittent','issuer',p.issuer,'required maxlength="100"')
    + input('NASDAQ-Kürzel','symbol',p.symbol,'required maxlength="10" list="product-symbols" placeholder="z. B. NBIS"')
    + select('Richtung','side',{Call:'Call',Put:'Put'},p.side)
    + input('Strike in USD','strike',p.strike,'required min="0.00000001" step="any"','number')
    + input('Bezugsverhältnis','ratio',p.ratio,'required min="0.00000001" step="any"','number')
    + input('Fälligkeit','expiry',p.expiry,'required','date') + input('Letzter Handelstag optional','last_trade',p.last_trade,'','date')
    + select('Produktwährung','currency',{EUR:'EUR',USD:'USD',CHF:'CHF',GBP:'GBP'},p.currency)
    + input('Letzte TR-Bestätigung optional','confirmed',p.confirmed,'','date')
    + input('Emittentenlink optional','url',p.url,'','url')
    + select('Auszahlungsbedingungen','settlement',{'':'Offen / nicht unterstützt',standard_fx:'Standard USD → EUR geprüft',same_currency:'Standard in USD'},p.settlement);
  return heading('Watchlist & Produkte','Persönliche Optionsscheinliste und manuelle Quotes aus der TR-App.')
    + `<div class="forms"><form class="panel" data-form="watch"><h2>Watchlist</h2><div class="form-grid">
    ${Object.entries(state.symbols).map(([symbol,name]) => `<label class="check"><input type="checkbox" name="symbols" value="${symbol}" ${state.watch.includes(symbol) ? 'checked' : ''}>${symbol} · ${name}</label>`).join('')}
    </div><button>Watchlist speichern</button></form>
    <form class="panel" data-form="import"><h2>CSV</h2><p class="muted">Export enthält die Spaltenvorlage. Import ergänzt die Liste und prüft jede Zeile.</p>
    <div class="form-grid">${input('CSV-Datei','file','','accept=".csv,text/csv" required','file')}</div>
    <div class="row"><button>CSV importieren</button><a href="/api/export">CSV exportieren</a></div></form></div>
    <form class="panel" data-form="product"><h2>${edit ? 'Optionsschein bearbeiten' : 'Optionsschein hinzufügen'}</h2>
    <datalist id="product-symbols">${Object.keys(state.symbols).map(symbol=>`<option value="${esc(symbol)}"></option>`).join('')}</datalist>
    <div class="form-grid">${fields}</div>
    <label class="check"><input type="checkbox" name="kind" value="classic" required ${edit ? 'checked' : ''}>
    Klassischer Call-/Put-Optionsschein laut Produktbedingungen</label>
    <button class="primary">Optionsschein speichern</button>
    ${edit ? '<button type="button" data-action="cancel">Abbrechen</button>' : ''}</form>
    <h2 class="section-title">Persönliche Produktliste · ${state.products.length}</h2>
    ${state.products.length ? state.products.map(productEditor).join('') : '<div class="empty">Noch keine persönliche ISIN hinterlegt.</div>'}`;
}

function productEditor(p) {
  const q = state.quotes[p.isin];
  const product = q ? {...p, quote:q, fresh:(new Date(state.real)-new Date(q.observed))/60000<=state.settings.quote_age} : p;
  return `<article class="panel"><div class="row split"><div>
    <h3>${esc(p.symbol)} · ${p.side} · ${esc(p.isin)}</h3>
    <p class="muted">${esc(p.issuer)} · Strike ${money(p.strike,'USD')} · Fälligkeit ${esc(p.expiry)} · ${esc(p.currency)}</p>
    <small>${p.confirmed ? 'TR manuell bestätigt '+esc(p.confirmed) : 'TR-Bestätigung fehlt'}</small></div>
    <div class="row"><button data-action="edit" data-isin="${p.isin}">Bearbeiten</button>
    <button data-action="confirm" data-isin="${p.isin}">Heute in TR bestätigt</button>
    <button data-copy="${p.isin}">ISIN kopieren</button><button data-action="delete" data-isin="${p.isin}">Löschen</button></div></div>
    <form class="inline" data-form="quote" data-isin="${p.isin}">
    ${input('Geld '+p.currency,'bid',q?.bid,'required min="0.00000001" step="any"','number')}
    ${input('Brief '+p.currency,'ask',q?.ask,'required min="0.00000001" step="any"','number')}
    ${input('Beobachtet (Berlin)','observed','','required','datetime-local')}
    <button type="button" data-action="now">Jetzt</button><button>Quote speichern</button></form>
    ${q ? `<p class="sub">${badge('Manueller Quote')}${badge(product.fresh ? 'Frisch' : 'Veraltet',product.fresh ? 'good' : 'warn')}
    ${money(q.bid,p.currency)} / ${money(q.ask,p.currency)} · ${stamp(q.observed)} · ${num((new Date(state.real)-new Date(q.observed))/60000,1)} Min. · Spread ${num((q.ask-q.bid)/q.ask*100)} %</p>` : ''}
    ${budgetCard(product)}</article>`;
}

const labels = {opening:'Eröffnungsspanne (Min.)',trend:'Trendkerzen',pullback:'Rücksetzer mindestens (%)',
  horizon:'Horizont (Min.)',buffer:'Laufzeitpuffer (Tage)',spread:'Maximaler Spread (%)',
  quote_age:'Frischer Quote bis (Min.)',budget:'Beispielbudget (€)',buy_fee:'Kaufkosten (€)',sell_fee:'Verkaufskosten (€)'};
const steps = {opening:5,trend:1,horizon:5,buffer:1,quote_age:1};
function settingsView() {
  return heading('Einstellungen','Regeln, passende Laufzeiten und Kosten des Rechenbeispiels.')
    + `<form class="panel" data-form="settings"><div class="form-grid">${Object.entries(labels).map(([k,label]) =>
    input(label,k,state.settings[k],`required step="${steps[k] || 'any'}" min="0"`,'number')).join('')}</div>
    <button class="primary">Einstellungen speichern</button></form>
    <div class="panel"><h2>Regeln</h2><p>Eröffnungsausbruch: erster Schlusskurs, der die abgeschlossene Eröffnungsspanne je Richtung kreuzt.</p>
    <p>Trendrücksetzer: Folge strikt gleichgerichteter Schlüsse, eine Gegenbewegung ab Mindestgröße und ein Schluss jenseits des Hochs bzw. Tiefs der Rücksetzerkerze.</p>
    <p class="muted">Je Instrument, Sitzung, Regel und Richtung wird höchstens das erste Signal berücksichtigt. Die Rangfolge richtet sich nach dem Punktescore. Der Horizont endet vor oder mit dem regulären Handelsschluss.</p></div>`;
}

function productResults(entries) {
  const byIsin = new Map();
  for (const entry of entries) {
    for (const product of entry.products) {
      const row = byIsin.get(product.isin) || {suggestions:0, measured:0, net:0};
      row.suggestions++;
      const match = entry.performance.find(performance => performance.isin === product.isin);
      if (match) {
        row.measured++;
        row.net += match.difference;
      }
      byIsin.set(product.isin,row);
    }
  }
  return `<div class="panel"><h2>Hypothetische Produktergebnisse je ISIN</h2>
    <p class="sub">Erster beobachteter Brief ab Entscheidung und erster beobachteter Geldkurs ab Horizontende, jeweils im gespeicherten Quote-Fenster. Beträge je Idee inklusive beider Gebühren.</p>
    ${sim() ? '<p class="muted">Synthetische Replay-Quotes liefern hier keine Euro-Ergebnisse.</p>' :
      byIsin.size ? `<div class="scroll" tabindex="0"><table><thead><tr><th>ISIN</th><th>Vorschläge</th><th>Auswertbare Quote-Paare</th><th>Ø Netto je auswertbarer Idee</th></tr></thead>
      <tbody>${[...byIsin].sort(([a],[b]) => a.localeCompare(b)).map(([isin,row]) =>
        `<tr><td>${esc(isin)}</td><td>${row.suggestions}</td><td>${row.measured}</td><td>${row.measured ? money(row.net/row.measured) : 'Unbekannt'}</td></tr>`).join('')}</tbody></table></div>`
      : '<p class="muted">Für diesen Zeitraum gibt es noch keine gespeicherte Produktauswahl.</p>'}</div>`;
}

function journalView() {
  const entries = state.journal;
  const counts = entries.reduce((groups,item) => {
    const status = item.status.split(' · ')[0];
    (groups[status] ??= []).push(item);
    return groups;
  },{});
  const summary = Object.entries(counts).map(([status,items]) => metric(esc(status),items.length)).join('');
  return heading('Journal','Gespeicherte Swing-Entscheidungen und historische Signale.')
    + swingJournalView() + `<details class="panel"><summary>Historische Signaljournale</summary>`
    + `<div class="panel"><h2>Auswertung Basiswert</h2><p class="sub">${entries.length} Signale${entries.length ?
      ' · '+stamp(entries.at(-1).signal.time)+' bis '+stamp(entries[0].signal.time) : ''}
      · Danach beobachtete Kerzen bis zum jeweiligen Horizont. Treffen Ziel und Invalidierung in derselben Kerze ein, bleibt das Ergebnis uneindeutig.</p><div class="metrics">${summary}</div></div>`
    + productResults(entries)
    + (entries.length ? entries.map(e => `<article class="panel"><div class="row split">
      <h2>${e.signal.symbol} · ${e.signal.side} · ${e.signal.rule}</h2>${badge(e.status,statusColor(e.status))}</div>
      <small>${stamp(e.signal.time)} · Regelversion ${e.signal.version} · Horizont bis ${clock(e.signal.horizon)}</small>
      <p>${esc(e.signal.reason)} Ziel ${money(e.signal.target,'USD')}, Invalidierung ${money(e.signal.invalid,'USD')}.</p>
      <details data-open="${esc(e.signal.id)}" ${opened.has(e.signal.id) ? 'open' : ''}><summary>Entscheidungsgrundlage und Produkte</summary>
      <small>Entscheidung ${stamp(e.decision_time || e.signal.time)}</small>
      ${scoreExplanation(e.priority)}
      ${quoteTable(e.products,e.decision_time || e.signal.time,e.costs)}
      ${selectionTrace(e.selection)}
      <p>Hypothetisches Optionsscheinergebnis</p><small>Snapshot · Budget ${money(e.settings.budget)} · Kaufkosten ${money(e.settings.buy_fee)} · Verkaufskosten ${money(e.settings.sell_fee)}</small>
      ${e.products.map(p => {
        const item = e.performance.find(result => result.isin===p.isin);
        if (!item) return `<p class="muted">${esc(p.isin)} · unbekannt · kein verwertbares Quote-Paar</p>`;
        return `<p class="muted">${esc(p.isin)} · ${item.units} Stück · Einstieg ${money(item.entry.ask)} je Stück · ${stamp(item.entry.observed)}
        · Ausstieg ${money(item.exit.bid)} je Stück · ${stamp(item.exit.observed)} · ${money(item.difference)} netto</p>`;
      }).join('') || '<p class="muted">Unbekannt · keine Produktauswahl</p>'}</details></article>`).join('') : '<div class="empty">In diesem Modus wurde noch kein Signal ausgelöst.</div>')+'</details>';
}

function swingJournalView() {
  const observedNumber=value=>value==null?'–':num(value);
  return `<section class="panel"><h2>Swing-Entscheidungen</h2>
    ${swingJournal?.entries.length?swingJournal.entries.map(({kind,time,data})=>{
      const plan=data.plan||data;
      const title={products:'Produktprüfung',ai:'Qwen-Prüfung',paper:'Paper-Trade'}[kind]||plan.status;
      return `<details class="panel"><summary>${esc(plan.symbol)} · ${plan.sign>0?'CALL · ':plan.sign<0?'PUT · ':''}${esc(title)} · ${stamp(time)}</summary>
        <p>${esc(plan.reason)}${plan.hold_days?` · ${plan.hold_days} Handelstage · ${esc(plan.hold_reason)} · ${esc(plan.end)}`:''}</p>
        ${plan.next_check_at?`<p>Nächste Prüfung · ${stamp(plan.next_check_at)}</p>`:''}
        ${plan.entry_until?`<p>Einstiegsfenster spätestens bis · ${stamp(plan.entry_until)}</p>`:''}
        ${plan.trigger!=null?`<p>Einstiegstrigger ${money(plan.trigger,'USD')} · Stop ${money(plan.stop,'USD')} · Ziel ${money(plan.target,'USD')}</p>`:''}
        ${plan.indicators?`<p>RSI 14 ${observedNumber(plan.indicators.rsi_14)} · SMA 50 ${observedNumber(plan.indicators.sma_50)} · SMA 200 ${observedNumber(plan.indicators.sma_200)} · QQQ ${observedNumber(plan.indicators.relative_qqq)} pp · ATR ${observedNumber(plan.indicators.atr_pct)} %</p>`:''}
        ${plan.current?.ranking?`<p>Dafür · ${esc(plan.current.ranking.supports.join(' · ')||'–')}<br>Dagegen · ${esc(plan.current.ranking.risks.join(' · ')||'–')}<br>Fehlt noch · ${esc(plan.current.ranking.missing.join(' · ')||'–')}</p>`:''}
        ${[...(plan.events||[]),...(plan.news||[])].map(e=>`<p>${esc(e.title)} · ${esc(e.source)} · ${esc(e.scheduled_at?stamp(e.scheduled_at):e.day||stamp(e.published||e.first_seen))}</p>`).join('')}
        ${kind==='ai'?`<p><strong>${esc(data.review.assessment)}</strong> · ${esc(data.review.model)} · ${stamp(data.review.as_of)}</p>
        <p>Dafür · ${esc(data.review.supports.join(' · ')||'–')}<br>Dagegen · ${esc(data.review.risks.join(' · ')||'–')}<br>Fehlt noch · ${esc(data.review.missing.join(' · ')||'–')}</p>`:''}
        ${kind==='paper'?`<p><strong>${esc(data.entry.isin)}</strong> · ${data.entry.units} Stück</p>
        <p>Einstieg zum Brief · ${money(data.entry.ask)} · ${stamp(data.entry.observed)} · ${esc(data.entry.source)} · Gebühr ${money(data.entry.fee)}</p>
        ${data.exit?`<p>Ausstieg zum Geld · ${money(data.exit.bid)} · ${stamp(data.exit.observed)} · ${esc(data.exit.source)} · Gebühr ${money(data.exit.fee)}</p>
        <p><strong>Paper-Ergebnis ${money(data.pnl)} netto</strong></p>`:'<p>Ausgang offen</p>'}`:''}
        ${kind==='products'?`<p>${esc(data.assessment)} · Budget ${money(data.budget)} · Kaufgebühr ${money(data.buy_fee)} · Verkaufsgebühr ${money(data.sell_fee)}</p>
        ${(data.results||[]).map(p=>`<p><strong>${esc(p.isin)}${p.wkn?' · '+esc(p.wkn):''}</strong> · ${esc(p.issuer)} · ${esc(p.selection_reason)}
          ${p.quote?` · Geld ${money(p.quote.bid)} · Brief ${money(p.quote.ask)} · ${stamp(p.quote.observed)}`:''}
          ${p.swing_model?.immediate_cost!=null?` · Spread und Gebühren ${money(p.swing_model.immediate_cost)}`:''}</p>`).join('')}`:''}
      </details>`;
    }).join(''):swingJournal?'<p>Noch keine Swing-Entscheidungen gespeichert.</p>':'<p>Swing-Journal wird geladen …</p>'}
    <div class="row">${swingJournalPage?`<button data-action="swing-journal" data-page="${swingJournalPage-1}">Neuere Einträge</button>`:''}
    ${swingJournal?.more?`<button data-action="swing-journal" data-page="${swingJournalPage+1}">Ältere Einträge</button>`:''}</div></section>`;
}

async function loadSwingJournal(page=0) {
  try {
    swingJournal=await api('swing-journal?page='+page);
    swingJournalPage=page;
    if (tab==='journal') render();
  } catch (error) { message(error.message,true); }
}

function rankingWindow(window, index) {
  const label = index ? 'Späterer Prüfzeitraum' : 'Früherer Referenzzeitraum';
  if (!window.sessions) return '';
  const methods = [['recency','Bisher · neuestes Signal'],['priority','Neu · Punktescore']];
  return `<h3 class="section-title">${label} · ${esc(window.start)} bis ${esc(window.end)}</h3>
    <p class="sub">${window.sessions} Sitzungen · ${window.decisions} Entscheidungen mit mehreren Signalen ·
    ${window.different} unterschiedliche Auswahlen · ${window.unresolved} Paare mit Datenlücke</p>
    <div class="scroll" tabindex="0"><table><thead><tr><th>Sortierung</th><th>Gemeinsam auswertbar</th>
    <th>Ø gerichtete Kursänderung</th><th>Richtige Kursrichtung</th></tr></thead><tbody>
    ${methods.map(([key,name]) => `<tr><td>${name}</td><td>${window.measured}</td>
    <td>${window.measured ? num(window.methods[key].mean,3)+' %' : '–'}</td>
    <td>${window.measured ? window.methods[key].positive+' / '+window.measured : '–'}</td></tr>`).join('')}
    </tbody></table></div>`;
}

function evaluationView() {
  const top = heading('Replay-Auswertung','Vergleich der Signalrangfolgen auf chronologisch getrennten Sitzungen.',
    '<button data-action="evaluate">Vergleich neu berechnen</button>');
  if (!report) return top+'<p class="panel">Vergleich wird geladen …</p>';
  return top+`<div class="panel"><h2>Basiswert · gespeicherte Marktdaten</h2>
    <p class="sub">${esc(report.symbols.join(', '))} · bis zu 90 Kalendertage aus der lokalen Kurshistorie</p>
    ${report.market.sessions >= 2 ? report.market.windows.map(rankingWindow).join('') :
      '<p class="empty">Mindestens zwei gespeicherte Handelssitzungen nötig. Der Marktfeed füllt die lokale Historie.</p>'}</div>
    <div class="panel"><h2>Basiswert · synthetischer Funktionstest</h2>
    <p class="sub">AAPL, MSFT und NVDA · acht konstruierte Sitzungen. Die Ergebnisse messen die Funktion des Vergleichs.</p>
    ${report.demo.windows.map(rankingWindow).join('')}</div>
    <div class="panel"><h2>Auswertungsmethode und Produkte</h2>
    <p>Bei jedem neuen Trigger vergleichen beide Sortierungen dieselbe Gruppe gleichzeitig aktiver Signale.
    Pro Rangfolge zählt Platz 1. Dieselbe Idee kann bei einer späteren Entscheidung erneut auftauchen.
    Der gerichtete Kurswechsel wird vom Entscheidungsschluss bis ${report.settings.horizon} Minuten später gemessen.
    Die Regeln v${esc(report.version)} sind in beiden Zeiträumen fest.</p>
    <p class="sub">Hypothetische Euro-Ergebnisse je ISIN stehen separat im Marktfeed-Journal, sobald passende beobachtete Quotes vorliegen.</p></div>`;
}

async function loadReport() {
  try {
    report = await api('ranking');
    if (tab === 'evaluation') render();
  } catch (error) {
    message(error.message,true);
  }
}

function lnTradeCards(trade) {
  const mark=(time,price)=>time
    ?`<strong>${stamp(time)}</strong><small>${money(price,'USD')}</small>`
    :'<strong>–</strong>';
  return `<div class="metrics ln-trade-cards">
    <div class="tile"><span>Einstieg</span>${mark(trade?.opened,trade?.entry)}</div>
    <div class="tile"><span>Ausstieg</span>${mark(trade?.closed,trade?.exit)}</div>
  </div>`;
}

function lnPaperControls(model) {
  const account=model?.account;
  const position=account?.position;
  const signal=model?.signal;
  const wait=lnAction?'Paper-Änderung wird gespeichert …':
    lnError?'Aktualisiere die Kurse, um fortzufahren.':
    !model?'Warte auf die aktuellen LN-Markets-Kurse.':'';
  const alreadyUsed=signal?.signal_at&&account?.trades.some(t=>t.signal.signal_at===signal.signal_at);
  const entryBlock=wait||(position?'Es läuft bereits ein Paper-Trade.':
    signal?.action!=='Einstieg prüfen'?signal?.reason:
    alreadyUsed?'Für dieses Stundensignal wurde bereits ein Paper-Trade erfasst.':'');
  const exitBlock=lnAction?wait:!position?'Es gibt noch keinen offenen Paper-Trade.':'';
  const control=(action,title,block,next)=>`<div class="tile ln-paper-step">
    <button class="primary" data-action="ln-${action}" ${block?'disabled':''} aria-describedby="ln-${action}-hint">${title}</button>
    <p id="ln-${action}-hint">${esc(block||next)}</p></div>`;
  return `<section class="panel ln-paper-controls" aria-labelledby="ln-paper-title">
    <div class="row split"><h2 id="ln-paper-title">Paper-Konto · Spielgeld</h2>
    <button data-action="ln-refresh">Daten aktualisieren</button></div>
    ${lnError?`<p role="status">${esc(lnError)}</p>`:''}
    <p><strong>${esc(signal?.action||'Marktdaten werden geladen …')}</strong>
      · ${model?money(model.equity_eur):'100 €'} ${position?'BTC-Guthaben ohne offenen Gewinn oder Verlust':'virtuelles Guthaben'}</p>
    <p>Du entscheidest über beide Klicks. Die App simuliert den Trade mit dem dann beobachteten Kurs und schreibt das Ergebnis ins Paper-Journal.</p>
    <div class="metrics ln-trade-cards">
      ${control('entry','Paper-Einstieg erfassen',entryBlock,'Das Signal ist bestätigt. Ein Klick eröffnet die virtuelle Position.')}
      ${control('exit','Paper-Ausstieg erfassen',exitBlock,'Ein Klick schließt die virtuelle Position und berechnet das Ergebnis.')}
    </div>
    ${!position?`<p><strong>Sofort üben</strong> · Ohne Scanner-Signal. Stop 1 %, Ziel 2 %, maximal 48 Stunden.</p>
    <div class="row">
      <button data-action="ln-practice-long" ${wait?'disabled':''}>Übungs-Long öffnen</button>
      <button data-action="ln-practice-short" ${wait?'disabled':''}>Übungs-Short öffnen</button>
    </div>`:position.practice?'<p><strong>Manueller Übungstrade</strong></p>':''}
    <small>${position?'Offener Paper-Trade':account?.trades.length?'Letzter abgeschlossener Paper-Trade':'Noch kein Paper-Trade'}</small>
    ${lnTradeCards(position??account?.trades[0])}
  </section>`;
}

function lnMarketsView() {
  const title=heading('LN Markets · BTC/USD','Perpetual Futures · 100 € virtuelles Startkapital');
  const controls=lnPaperControls(lnState);
  if (!lnState) return title+controls+lnReplayView();
  const {account, signal, quote, btc_eur, bars}=lnState;
  const position=account.position;
  const leverage=position?(position.leverage??1):lnState.leverage;
  const marginBtc=position?.margin_btc;
  const liquidation=position?.liquidation;
  const marginShare=position?marginBtc/position.before_btc:null;
  const value=(label,data)=>`<div class="tile"><small>${label}</small><strong>${data}</strong></div>`;
  return title+controls+`<section class="panel"><h2>Signal und Kursmarken</h2>
    <p>${esc(signal.reason)}</p>
    ${signal.sign?`<div class="metrics">
      ${value('Richtung',esc(signal.direction))}
      ${value('Stundenschluss / Einstiegsschwelle',num(signal.close)+' / '+num(signal.trigger)+' USD')}
      ${value('Stop / Ziel',num(signal.stop)+' / '+num(signal.target)+' USD')}
      ${value('Maximale Haltedauer',position?stamp(position.deadline):signal.hold_hours+' Stunden')}
      </div><p>${esc(signal.hold_reason)}</p>`:''}
    <details data-open="ln-market-details" ${opened.has('ln-market-details')?'open':''}>
    <summary>Kursdetails, Hebel und Kosten</summary><div class="metrics">
      ${signal.short_mean!=null?value('Durchschnitt 12 / 48 Stunden',num(signal.short_mean)+' / '+num(signal.long_mean)+' USD'):''}
      ${value(position?'Hebel auf die Position':'Hebel für einen neuen Paper-Trade',leverage+'×')}
      ${value('Gebundene Margin',position?`${money(marginBtc*btc_eur.bid)} · ${num(marginBtc*100000000,0)} sats`:'–')}
      ${position?value('Positionswert relativ zum Guthaben',`${num(marginShare*leverage,2)}×`):''}
      ${position?value('Anteil als Margin',num(100*marginShare,0)+' %'):''}
      ${liquidation?value('Modell-Liquidationsmarke',num(liquidation)+' USD'):''}
      ${value(position?'Kontraktgröße':'Vorschau · Kontraktgröße für die Kursabfrage',money(quote.quantity,'USD'))}
      ${value('Geld / Brief für diese Größe',num(quote.bid)+' / '+num(quote.ask)+' USD')}
      ${value('Quote-Alter beim Abruf',num(quote.age_seconds,1)+' s')}
      ${value('Nächstes Funding',num(100*quote.funding_rate,4)+' % · '+stamp(quote.funding_at))}
      ${value('BTC/EUR Geld / Brief',num(btc_eur.bid)+' / '+num(btc_eur.ask)+' EUR')}
    </div>
    ${position?'<p><small>Die gebundene Margin wird zum aktuellen BTC/EUR-Geldkurs bewertet.</small></p>':
      '<p><small>Margin wird erst beim erfassten Paper-Einstieg gebunden.</small></p>'}
    <p><small>${position?'Offene Position · Kursprüfung':bars.length+' abgeschlossene Stundenkerzen'} · Kurs beobachtet ${stamp(quote.observed)} · BTC/EUR von Kraken</small></p>
    <p><small>Ausführung und Währungsumrechnung werden simuliert. Stop und Ziel werden beim Abruf geprüft.</small></p>
    <p><small>Modellgebühren · LN Markets ${num(lnState.fee_rate*100,2)} % pro Seite · BTC/EUR ${num(lnState.fx_fee_rate*100,2)} % je Umrechnung. Die Liquidationsmarke ist eine Näherung ohne Anpassung durch Gebühren und Funding. Zwischen Abrufen können Berührungen unbemerkt bleiben.</small></p>
    </details>
    </section>
    ${signal.sign?lnReviewView(lnState.review):''}
    ${lnReplayView()}
    <section class="panel"><h2>Paper-Journal · LN Markets</h2>
      ${account.trades.length?`<div class="scroll"><table><thead><tr><th>Richtung</th><th>Einstieg</th><th>Ausstieg</th><th>Netto in EUR</th><th>Funding</th></tr></thead>
      <tbody>${account.trades.map(t=>`<tr><td>${esc(t.signal.direction)} · ${num(t.quantity,0)} USD${t.practice?'<small>Manueller Übungstrade</small>':''}</td><td>${num(t.entry)} USD · ${stamp(t.opened)}</td>
      <td>${num(t.exit)} USD · ${stamp(t.closed)} · ${esc(t.reason)}</td><td>${money(t.net_eur)}</td>
      <td>${num(t.funding.reduce((sum,row)=>sum+row.btc,0)*100000000,2)} sats</td></tr>
      <tr><td colspan="5"><details><summary>Entscheidung, Gebühren und Wechselkurse</summary>
      <p>${esc(t.signal.reason)} · Stop ${num(t.signal.stop)} USD · Ziel ${num(t.signal.target)} USD · Zeitlimit ${stamp(t.deadline)}</p>
      <p>LN-Gebühren ${num(t.entry_fee*100000000,2)} / ${num(t.exit_fee*100000000,2)} sats · Perpetual netto ${num(t.net_btc*100000000,2)} sats.</p>
      ${t.isolated_loss_adjustment_btc?`<p>Verlust im Modell auf die isolierte Margin begrenzt.</p>`:''}
      <p>BTC/EUR Geld / Brief beim Einstieg ${num(t.fx.bid)} / ${num(t.fx.ask)} EUR · beim Ausstieg ${num(t.exit_fx.bid)} / ${num(t.exit_fx.ask)} EUR.</p>
      ${t.review?.assessment?`<p>Gespeichertes Qwen-Urteil · ${esc(t.review.assessment)} · ${stamp(t.review.as_of)}</p>`:''}
      </details></td></tr>`).join('')}</tbody></table></div>`:'<p>Noch kein geschlossener Paper-Trade.</p>'}
    </section>`;
}

function lnReplayView() {
  const amount=value=>value==null?'–':money(value);
  const latest=lnReplay?.windows.findLast(row=>row.spread_bps===2&&row.trades.length);
  return `<section class="panel"><div class="row split"><h2>Replay · zwei getrennte Zeitfenster</h2>
    <button data-action="ln-replay" ${lnReplayBusy?'disabled':''}>${lnReplayBusy?'Replay läuft …':'Replay auswerten'}</button></div>
    <h3>Letzter simulierter Trade · 2 bp Spread · Berliner Zeit</h3>
    ${lnTradeCards(latest?.trades.at(-1))}
    <p>Je Fenster 100 € Startkapital. Historische Stundenkerzen, BTC/EUR-Kurse und Funding-Abrechnungen. Geld und Brief werden aus Kerzenkursen mit 2 oder 10 Basispunkten Spread geschätzt.</p>
    <p>Einstieg am nächsten Stundenbeginn, Stop und Ziel am Stundenschluss geprüft. Qwen und Nachrichten sind in diesem historischen Modell nicht enthalten.</p>
    ${lnReplayError?`<p role="status">${esc(lnReplayError)}</p>`:''}
    ${lnReplay?`<div class="scroll"><table><thead><tr><th>Fenster</th><th>Spread</th><th>Geschlossen</th>
      <th>Netto im Modell</th><th>BTC-Halten im Modell</th><th>Datenlücken</th></tr></thead>
      <tbody>${lnReplay.windows.map(row=>`<tr><td>${stamp(row.start)} – ${stamp(row.end)}</td><td>${row.spread_bps} bp</td>
       <td>${row.trades.length}</td><td>${amount(row.net_eur)}</td><td>${amount(row.btc_hold_net_eur)}</td>
       <td>${row.gaps.candles} Kerzen · ${row.gaps.fx} Wechselkurse · ${row.gaps.funding} Funding-Abrechnungen
       ${row.open_issue?`<small>${esc(row.open_issue)}</small>`:''}</td></tr>
       ${row.trades.length?`<tr><td colspan="6"><details
         data-open="ln-replay|${esc(row.start)}|${row.spread_bps}" ${opened.has(`ln-replay|${row.start}|${row.spread_bps}`)?'open':''}>
         <summary>Simulierte Einstiege und Ausstiege · Berliner Zeit</summary>
         <table><thead><tr><th>Richtung</th><th>Einstieg · Uhrzeit und Kurs</th><th>Ausstieg · Uhrzeit und Kurs</th>
         <th>Ausstiegsgrund</th><th>Perpetual netto</th></tr></thead><tbody>
         ${row.trades.map(trade=>`<tr><td>${esc(trade.direction)}</td>
           <td><strong>${stamp(trade.opened)}</strong> · ${money(trade.entry,'USD')}</td>
           <td>${stamp(trade.closed)} · ${money(trade.exit,'USD')}</td>
           <td>${esc(trade.reason)}</td><td>${num(trade.trade_btc*100000000,2)} sats</td></tr>`).join('')}
         </tbody></table></details></td></tr>`:''}`).join('')}</tbody></table></div>`:''}
  </section>`;
}

async function replayLnMarkets() {
  if (lnReplayBusy) return;
  lnReplayBusy=true;
  lnReplayError='';
  render();
  try {
    const report=await api('lnmarkets-replay');
    const latest=report.windows.findLast(row=>row.trades.length&&row.spread_bps===2)??
      report.windows.findLast(row=>row.trades.length);
    if (latest&&(!lnReplay||!lnReplay.windows.some(row=>row.start===latest.start&&row.spread_bps===latest.spread_bps))) {
      opened.add(`ln-replay|${latest.start}|${latest.spread_bps}`);
    }
    lnReplay=report;
  }
  catch(error) { lnReplayError=error.message; }
  finally { lnReplayBusy=false; if (tab==='crypto') render(); }
}

function lnReviewView(review) {
  const link=(title,url)=>typeof url==='string'&&url.startsWith('https://')
    ?`<a href="${esc(url)}" target="_blank" rel="noopener">${esc(title)}</a>`:esc(title);
  return `<section class="panel"><div class="row split"><h2>Qwen · Bitcoin und Makrotermine</h2>
    <button data-action="ln-review" ${lnReviewBusy?'disabled':''}>${lnReviewBusy?'Qwen prüft …':'Mit Qwen prüfen'}</button></div>
    ${lnReviewError||review?.error?`<p role="status">${esc(lnReviewError||review.error)}</p>`:''}
    ${review?`<p>${esc(review.model||'Quellenabruf')} · ${stamp(review.as_of)}</p>
      ${review.assessment?`<p><strong>${esc(review.assessment)}</strong></p><dl class="scan-decision">
      ${[['supports','Dafür'],['risks','Dagegen'],['missing','Fehlt noch']].map(([key,title])=>
        `<dt>${title}</dt><dd>${review[key].map(text=>link(text,review.sources?.[text])).join(' · ')||'–'}</dd>`).join('')}</dl>`:''}
      ${Object.entries(review.context.sources).filter(([name,ok])=>!ok&&
        !(name==='BLS-Kalender'&&review.context.bls_archive_checked)).map(([name])=>`<p>${esc(name)} · Live-Abruf fehlgeschlagen</p>`).join('')}
      ${review.context.bls_archive_checked?`<p>US-Termine aus dem geprüften BLS-Kalenderstand vom ${esc(review.context.bls_archive_checked)}. Live-Abgleich derzeit nicht verfügbar.</p>`:''}
      <details><summary>Geprüfte Nachrichten und Termine</summary>
      <ul>${[...review.context.news,...review.context.events].map(row=>
        `<li>${link(row.title,row.url)} · ${esc(row.source)} · ${row.published||row.scheduled_at?stamp(row.published||row.scheduled_at):esc(row.day)}</li>`).join('')||'<li>Keine Einträge im geprüften Zeitraum.</li>'}</ul></details>
      ${review.context.upcoming?.length?`<p><strong>Nächster Termin nach dem Haltefenster</strong> · ${link(review.context.upcoming[0].title,review.context.upcoming[0].url)}
        · ${review.context.upcoming[0].scheduled_at?stamp(review.context.upcoming[0].scheduled_at):esc(review.context.upcoming[0].day)}</p>`:''}`:''}</section>`;
}

async function reviewLnMarkets() {
  if (lnReviewBusy||!lnState?.signal.sign) return;
  lnReviewBusy=true;
  lnReviewError='';
  const setup=[lnState.signal.signal_at,lnState.signal.action,lnState.account.position?.opened??null];
  render();
  try {
    const review=await api('lnmarkets-review',{setup});
    const current=[lnState.signal.signal_at,lnState.signal.action,lnState.account.position?.opened??null];
    if (JSON.stringify(current)===JSON.stringify(review.setup)) lnState.review=review;
  } catch(error) { lnReviewError=error.message; }
  finally { lnReviewBusy=false; if (tab==='crypto') render(); }
}

async function loadLnMarkets(action) {
  if (lnAction) return;
  if (action) {
    const request={action,signal_at:lnState?.signal.signal_at,position_id:lnState?.account.position?.opened};
    lnAction=action;
    render();
    try {
      await lnReading;
      lnState=await api('lnmarkets',request);
      lnError='';
    } catch(error) { lnError=error.message; }
    finally { lnAction=''; }
    if (tab==='crypto') render();
    if (lnError) return;
  }
  if (lnReading) return lnReading;
  lnReading=api('lnmarkets')
    .then(data=>{lnState=data;lnError='';})
    .catch(error=>{lnError=error.message;})
    .finally(()=>{lnReading=undefined;if (tab==='crypto') render();});
  return lnReading;
}

setInterval(()=>{if(tab==='crypto') loadLnMarkets();},15000);

function render() {
  if (!state) return;
  document.querySelectorAll('[data-tab]').forEach(b => {
    if (b.dataset.tab === tab) b.setAttribute('aria-current','page');
    else b.removeAttribute('aria-current');
  });
  document.querySelectorAll('[data-mode]').forEach(b => b.setAttribute('aria-pressed',b.dataset.mode===mode));
  document.querySelector('header .mode').hidden = ['scanner','guide','crypto'].includes(tab);
  if (tab === 'scanner' || tab === 'guide') {
    mountScanner(content,api,state.products,tab === 'guide');
    return;
  }
  content.innerHTML = ({opportunities,products:productsView,journal:journalView,evaluation:evaluationView,settings:settingsView,crypto:lnMarketsView})[tab]();
  if (tab==='settings') {
    const instruments=document.createElement('div');
    content.append(instruments);
    mountInstrumentSettings(instruments,api,state.products);
  }
  content.querySelectorAll('details[data-open]').forEach(el => {
    const form = el.querySelector('[data-form=catalog]');
    const load = () => {
      if (el.isConnected && el.open && form && !catalogStates.has(form.dataset.key)) runCatalog(form);
    };
    el.addEventListener('toggle',() => {
      if (!el.isConnected) return;
      if (el.open) opened.add(el.dataset.open); else opened.delete(el.dataset.open);
      drawCharts();
      load();
    });
    if (el.open && form) queueMicrotask(load);
  });
  drawCharts();
}

installLanguage();
document.addEventListener('board-language',render);

function berlinLocalToIso(value) {
  const fmt = new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Berlin',year:'numeric',month:'2-digit',
    day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  const ideal = Date.parse(value+'Z');
  const candidates = [1,2].map(h => new Date(ideal-h*3600000)).filter(d =>
    fmt.format(d).replace(' ','T')===value);
  if (candidates.length !== 1) throw Error('Die Berliner Zeit ist beim Zeitwechsel mehrdeutig oder ungültig.');
  return candidates[0].toISOString();
}

document.addEventListener('click', async event => {
  const button = event.target.closest('button');
  if (!button) return;
  const {tab:next,mode:nextMode,copy,action,isin} = button.dataset;
  if (next) {
    tab=next; message(''); render();
    if (next==='evaluation') await loadReport();
    if (next==='journal') await loadSwingJournal();
    if (next==='crypto') await Promise.all([loadLnMarkets(),!lnReplay&&replayLnMarkets()]);
    return;
  }
  if (action==='ln-refresh') return await loadLnMarkets();
  if (action==='ln-review') return await reviewLnMarkets();
  if (action==='ln-replay') return await replayLnMarkets();
  if (['ln-entry','ln-exit','ln-practice-long','ln-practice-short'].includes(action)) return await loadLnMarkets(action.slice(3));
  if (busy && (nextMode || action)) return;
  if (action==='swing-journal') return await loadSwingJournal(Number(button.dataset.page));
  if (nextMode && nextMode!==mode) { mode=nextMode; message(''); await refresh(); return; }
  if (copy) {
    try { await navigator.clipboard.writeText(copy); message(copy+' kopiert.'); }
    catch { message('Zwischenablage nicht verfügbar. Kennung manuell markieren.',true); }
  }
  if (action === 'remember') {
    const product = catalogStates.get(button.dataset.catalogKey)?.report?.results?.find(p => p.isin===isin);
    if (product) await refresh('product',product,'Optionsschein gemerkt · TR-Verfügbarkeit in der App prüfen.');
  }
  if (action === 'refresh') await refresh();
  if (action === 'evaluate') await loadReport();
  if (action === 'step') await refresh('replay',{});
  if (action === 'reset' && confirm(translate('Replay und zugehöriges Demo-Journal zurücksetzen?'))) await refresh('replay',{reset:true});
  if (action === 'edit' || action === 'cancel') {
    edit=isin || ''; render();
    content.querySelector('[data-form=product]').scrollIntoView({block:'start'});
  }
  if (action === 'delete' && confirm(isin+' '+translate('aus der persönlichen Produktliste entfernen? Historische Quotes bleiben für das Journal gespeichert.'))) await refresh('delete',{isin},'Produkt gelöscht.');
  if (action === 'confirm') await refresh('confirm',{isin},'TR-Bestätigung aktualisiert.');
  if (action === 'now') {
    const fmt = new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Berlin',dateStyle:'short',timeStyle:'short'});
    button.form.elements.observed.value=fmt.format(new Date()).replace(' ','T');
  }
});

document.addEventListener('submit', async event => {
  const form = event.target;
  if (!form.dataset.form) return;
  event.preventDefault();
  if (busy) return;
  const action = form.dataset.form;
  if (action === 'catalog') { await runCatalog(form); return; }
  const fields = new FormData(form);
  const data = Object.fromEntries(fields);
  try {
    if (action === 'scenario') {
      const {strike,ratio,side}=form.dataset;
      const inner = Math.max(0,side==='Call' ? Number(data.price)-Number(strike) : Number(strike)-Number(data.price));
      form.querySelector('output').textContent=money(inner*Number(ratio)*Number(data.fx))+' brutto je Stück';
      return;
    }
    if (action === 'watch') data.symbols=fields.getAll('symbols');
    if (action === 'quote') {data.isin=form.dataset.isin; data.observed=berlinLocalToIso(data.observed);}
    if (action === 'product') {data.strike_currency='USD'; data.update=Boolean(edit);}
    if (action === 'import') {data.csv=await data.file.text(); delete data.file;}
    if (action === 'product') edit = '';
    await refresh(action,data,'Gespeichert.');
  } catch (error) { message(error.message,true); }
});

window.addEventListener('resize',drawCharts);
setInterval(() => {
  if (mode==='live' && tab==='opportunities' && !content.contains(document.activeElement)) refresh();
},60000);
refresh();
