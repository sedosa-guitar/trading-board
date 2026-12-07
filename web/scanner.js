import {locale, translate} from "/i18n.js";
let root, api, knownProducts, state, replay, report, replayError, swingState, swingError, timer, failed, section = 'swing';
const refreshIntervals=[10,30,60];
const refreshKey='trading-board-intraday-refresh';
let refreshSeconds=60, swingTimer, scannerRequest;
try {
  const saved=Number(localStorage.getItem(refreshKey));
  if (refreshIntervals.includes(saved)) refreshSeconds=saved;
} catch { /* Storage can be disabled. */ }
let expanded = new Set();
const openSwingCards = new Set();
const context = new Map();
const contextChecking = new Set();
const contextUpdated = new Map();
const products = new Map();
const productTypes = new Map();
const swingProducts = new Map();
const swingProductSearches = new Map();
const swingAiResults = new Map();
let autoReviewRunning=false;
let autoProductSearchRunning=false;
const appleCallExample = 'example|2026-11-23|AAPL';
let swingReport, swingLoading=false;
const time = value => value ? new Intl.DateTimeFormat(locale(),{dateStyle:'short',timeStyle:'short',timeZone:'Europe/Berlin'}).format(new Date(value)) : '–';
const n = (value, digits=2) => value == null ? '–' : Number(value).toLocaleString(locale(),{maximumFractionDigits:digits,minimumFractionDigits:digits});
const esc = value => String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const status = document.createElement('p');
status.setAttribute('role','status');
const label = {opening:'Eröffnungsspanne (Min.)',atr:'ATR-Kerzen',trend:'Trend-Kerzen',volume:'Min. relatives Volumen',
  trigger_atr:'Triggerabstand (ATR)',proximity_atr:'Beobachtungsabstand (ATR)',stop_atr:'Stopabstand (ATR)',
  reward_r:'Ziel (R)',entry_minutes:'Einstiegsfenster (Min.)',exit_minutes:'Haltedauer (Min.)'};

export function mountScanner(element, client, savedProducts, handbook=false) {
  root=element; api=client; knownProducts=savedProducts;
  if (handbook) section='guide';
  else if (['guide','instrument-settings'].includes(section)) section='swing';
  render();
  if (!handbook&&section==='swing'&&!swingState&&!swingLoading) refreshSwing();
  if (!handbook&&['live','settings'].includes(section)&&!state) refresh();
  if (!timer) scheduleRefresh();
  if (!swingTimer) swingTimer=setInterval(()=>{
    if (canRefresh('swing')) refreshSwing();
  },60000);
}

export function mountInstrumentSettings(element,client,savedProducts) {
  root=element; api=client; knownProducts=savedProducts;
  section='instrument-settings';
  render();
  if (!swingState&&!swingLoading) refreshSwing();
}

function canRefresh(view) {
  return section===view && root.isConnected && root.querySelector('.scanner-app') &&
    !document.activeElement?.matches('input, select, textarea, [contenteditable=true]');
}

function scheduleRefresh() {
  clearInterval(timer);
  timer=setInterval(()=>{
    if (canRefresh('live')) refresh();
  },refreshSeconds*1000);
}

async function refresh() {
  if (root.querySelector('.scanner-app')===null) return;
  if (scannerRequest) return;
  try { scannerRequest=api('scanner'); state=await scannerRequest; failed=''; }
  catch(error) { failed=error.message; }
  finally { scannerRequest=null; }
  if (root.querySelector('.scanner-app')) render();
}

function button(title, action, extra='') {
  return `<button type="button" data-scan="${action}" ${extra}>${title}</button>`;
}

function info(title,value) {
  return `<div class="tile"><small>${title}</small><strong>${value}</strong></div>`;
}

function scanAlerts(plans, {swing=false, unavailable=false, now}={}) {
  if (unavailable) return [];
  const alerts=[];
  for (const p of plans) {
    const openPaper=p.paper?.some(trade=>!trade.exit);
    const tracked=openPaper||(!swing&&p.manual&&Date.parse(now)-Date.parse(p.exit?.time)<86400000);
    const side=swing?(p.sign>0?'Steigende Kurse':'Fallende Kurse'):p.side;
    const price=value=>value==null?'':n(value)+' '+(p.currency||'USD');
    const entry=swing?p.status==='Einstiegsbedingung erfüllt'&&!p.held:p.fresh_entry;
    const watching=p.status==='Beobachten'&&(swing||!p.historical)&&p.trigger!=null;
    const blocked=!entry&&!p.exit&&(swing?p.signal&&p.status==='Trade auslassen':
      p.entry&&!p.historical&&(p.closed_entry||p.current?.temporary_block));
    const base={symbol:p.symbol,side,id:p.id+(swing&&p.held?'|gehalten':'')};
    if (swing&&p.held&&openPaper&&p.extended_events?.length) {
      const event=p.extended_events[0];
      alerts.push({...base,priority:1,color:'warn',title:'Kursmarke außerhalb der Hauptsitzung',
        detail:`${event.reason} · ${price(event.level)} · ${event.session==='premarket'?'Vorbörse':'Nachbörse'}. Produktstatus und Geldkurs in TR prüfen.`,
        stamp:event.time});
    }
    if (p.exit&&tracked) {
      const reason=p.exit.reason;
      const stop=/^Stop/.test(reason);
      const target=/^Ziel/.test(reason);
      alerts.push({...base,priority:0,color:stop?'bad':target?'':'warn',
        title:stop?'Stop ausgelöst':target?'Ziel erreicht':/^Zeit/.test(reason)?'Zeitlimit erreicht':'Ausstieg prüfen',
        detail:`${reason}${p.exit.price!=null?' bei '+price(p.exit.price):''}. Prüfe den Verkaufskurs deines Scheins.`,stamp:p.exit.time});
    } else if (swing&&p.held&&p.reassess&&openPaper) {
      alerts.push({...base,priority:1,color:'warn',title:'Halteplan prüfen',detail:p.reason,stamp:p.next_check_at});
    } else if (entry) {
      alerts.push({...base,priority:1,color:'good',title:'Einstieg gültig',
        detail:swing?'Die Einstiegsbedingung im Basiswert ist erfüllt. Prüfe das Derivat in TR.':`Die Kursregel für den ${side} ist erfüllt. Prüfe den Scheinpreis und die Handelbarkeit in TR.`,stamp:p.signal?.time||p.entry?.time});
    } else if (blocked) {
      alerts.push({...base,priority:2,color:'warn',title:'Einstieg auslassen',
        detail:p.reason||p.closed_entry?.reason||p.current?.temporary_block,stamp:p.closed_entry?.time||p.signal?.time});
    } else if (watching) {
      alerts.push({...base,priority:3,color:'warn',title:'Trigger beobachten',
        detail:`Auf einen Kerzenschluss ${(swing?p.sign<0:side==='Put')?'bei oder unter':'bei oder über'} ${price(p.trigger)} warten.`,stamp:p.observed});
    }
  }
  return alerts.sort((a,b)=>a.priority-b.priority||a.symbol.localeCompare(b.symbol));
}

function alarmPanel(alerts, unavailable) {
  return `<section class="panel scan-alarms" aria-label="Alarme">
    <div class="row split"><h2>Alarme</h2>${button('Trigger und Stop erklärt','guide-alarms')}</div>
    ${unavailable?'<p>Aktuelle Alarme sind wegen des fehlgeschlagenen Abrufs nicht verfügbar.</p>':
      alerts.length?`<div class="scan-alarm-grid">${alerts.map(a=>`<div class="scan-alarm">
      <span class="badge ${a.color}">${esc(a.title)}</span>
      <h3>${esc(a.symbol)} · ${esc(a.side)}</h3>
      <p>${esc(a.detail)}</p>
      <div class="row split">${a.stamp?`<small>${time(a.stamp)}</small>`:''}
      ${button('Zur Karte','alarm-plan',`data-id="${esc(a.id)}" aria-label="Zur Karte für ${esc(a.symbol)} ${esc(a.side)}"`)}</div>
      </div>`).join('')}</div>`:'<p>Aktuell keine Alarme.</p>'}
  </section>`;
}

function render() {
  const instrumentEditor=section==='instrument-settings'?root.querySelector('.instrument-editor[open]'):null;
  for (const card of root.querySelectorAll('[data-swing-card]')) {
    if (card.open) openSwingCards.add(card.dataset.swingCard);
    else openSwingCards.delete(card.dataset.swingCard);
  }
  for (const detail of root.querySelectorAll('details[data-swing-detail]')) {
    if (detail.open) expanded.add(detail.dataset.swingDetail);
    else expanded.delete(detail.dataset.swingDetail);
  }
  root.innerHTML=`<div class="scanner-app${section==='swing'?' scanner-swing':''}">${section==='instrument-settings'?'':section==='guide'?'<div class="heading"><h1>Anleitung</h1></div>':`<div class="heading"><div><h1>Marktscanner</h1>
      <p class="sub">${section==='swing'?'Swing-Ideen auf Tagesdaten':'Intraday-Ausbrüche auf 5-Minuten-Kerzen'} · Zeiten in Berlin</p></div></div>
      <div class="row scan-nav">${[['swing','Swing'],['history','Historischer Durchlauf']].map(([key,title])=>
        button(title,key,key===section?'aria-current="page" class="primary"':'')).join('')}
        <button class="settings-icon" data-scan="settings" title="Scan konfigurieren" aria-label="Scan konfigurieren" ${section==='settings'?'aria-current="page"':''}><span aria-hidden="true">⚙</span></button></div>`}
      ${section==='instrument-settings'?instrumentSettingsView():section==='guide'?guide():section==='swing'?swingView():section==='history'?historyView():state ? ({live:liveView,settings:settingsView})[section]() : `<p class="panel">${esc(failed || 'Scan wird geladen …')}</p>`}</div>`;
  root.querySelector('.scanner-app').prepend(status);
  if (instrumentEditor) root.querySelector('.instrument-editor')?.replaceWith(instrumentEditor);
  if (section==='live'||section==='swing') queueMicrotask(reviewWatching);
  if (section==='swing') queueMicrotask(findProductsForEntry);
  if (section==='live' && state) {
    const activeSymbols=[...new Set(state.plans.filter(p=>p.status==='Einstieg bestätigt'||
      (p.status==='Beobachten'&&!p.historical)).map(p=>p.symbol))];
    queueMicrotask(async ()=>{
      for (const symbol of activeSymbols) {
        if (!root.querySelector('.scanner-app') || section!=='live') break;
        if (Object.hasOwn(state.available,symbol)&&Date.now()-(contextUpdated.get(symbol)||0)>=900000) await fetchContext(symbol);
      }
    });
    const first = root.querySelector('[data-auto-products]');
    if (first && !products.has(first.dataset.autoProducts)) queueMicrotask(()=>{
      if (first.isConnected && !products.has(first.dataset.autoProducts)) loadProducts(first.dataset.autoProducts);
    });
    for (const el of root.querySelectorAll('details[data-plan]')) {
      const show=()=>{
        if (!el.isConnected || !el.open) return;
        draw(el);
        if (!context.has(el.dataset.symbol)) fetchContext(el.dataset.symbol);
      };
      el.addEventListener('toggle',()=>{
        if (!el.isConnected) return;
        if (el.open) { expanded.add(el.dataset.plan); show(); }
        else expanded.delete(el.dataset.plan);
      });
      if (el.open) queueMicrotask(show);
    }
  }
  if (section==='history') { const el=root.querySelector('.scan-replay-chart'); if (el) draw(el); }
}

function liveView() {
  const counts=Object.entries(state.status);
  const active=state.plans.filter(p=>!p.historical && ['Beobachten','Einstieg bestätigt'].includes(p.status));
  const past=state.plans.filter(p=>!active.includes(p));
  const actionable=active.some(p=>p.fresh_entry);
  const session=state.session;
  const beforeFirst=state.market_open && session && Date.parse(state.now)<Date.parse(session.first_bar);
  const collecting=state.market_open && session && Date.parse(state.now)<Date.parse(session.minimum_data_at);
  const progress=counts.reduce((max,[,row])=>Math.max(max,row.session_bars||0),0);
  const currentPrices=counts.filter(([,row])=>row.close!=null);
  const latestCandle=currentPrices.reduce((latest,[,row])=>Date.parse(row.last)>Date.parse(latest||0)||!latest?row.last:latest,null);
  const hasProgress=counts.some(([,row])=>row.session_bars!=null);
  const timingMessage=beforeFirst?'Die erste 5-Minuten-Kerze läuft noch. Kurse gibt es hier nach ihrem Schluss und dem nächsten Abruf.':
    collecting?'Die Kurse der Eröffnungsphase werden gesammelt. Für die erste Setup-Bewertung braucht das Board genügend abgeschlossene Kerzen.':
    state.market_open && hasProgress && !progress?'Für die heutige Sitzung ist noch keine Kerze angekommen. Unter Datenstand findest du den Abrufstatus.':'';
  const shortTime=stamp=>stamp?new Intl.DateTimeFormat(locale(),{timeStyle:'short',timeZone:'Europe/Berlin'}).format(new Date(stamp))+' Uhr':'–';
  return `<section class="panel scanner-today"><div class="row split"><h2>Was ist jetzt dran?</h2><div class="row scanner-refresh">
    <label>Automatisch aktualisieren<select data-scan-refresh>${refreshIntervals.map(seconds=>`<option value="${seconds}" ${seconds===refreshSeconds?'selected':''}>${seconds} Sekunden</option>`).join('')}</select></label>
    ${button('Scan aktualisieren','refresh')}</div></div>
    ${latestCandle?`<p><strong>Neueste geladene Marktkerze</strong> · ${time(latestCandle)}</p>`:''}
    ${session&&state.market_open?`<div class="metrics scan-detail-tiles">
      ${info('US-Börsenstart',shortTime(session.open))}${info('Erster Kerzenschluss',shortTime(session.first_bar))}
      ${info('Erste Setup-Prüfung frühestens',shortTime(session.minimum_data_at))}
      ${info('Heute mit Kerzen',counts.filter(([,row])=>row.session_bars>0).length+' von '+state.planned+' Aktien')}
    </div>`:''}
    ${timingMessage?`<p>${timingMessage}</p>`:actionable?'':`<p><strong>Kein Einstiegssignal.</strong> ${!state.market_open?'Der reguläre US-Handel ist geschlossen. Schau dir unter „Historischer Durchlauf“ einen echten Handelstag an.':
      active.length?'Die folgenden Aktien stehen auf Beobachten. Die Karte zeigt, welche Marke für einen Einstieg noch erreicht werden muss.':'Der Scan hat aktuell keine frische Einstiegsidee.'}</p>`}
    ${currentPrices.length?`<details class="scan-session-prices" ${collecting?'open':''}><summary>Letzte Kurse der heutigen Sitzung</summary>
    <div class="metrics scan-detail-tiles">${currentPrices.map(([symbol,row])=>info(esc(symbol)+' · '+shortTime(row.last),n(row.close)+' USD')).join('')}</div></details>`:''}
    </section>
    ${alarmPanel(scanAlerts(state.plans,{now:state.now,unavailable:failed}),failed)}
    ${active.map((p,i)=>liveCard(p,i===0)).join('')}
    ${past.length?`<h2 class="section-title">Verfolgte und beendete Setups</h2>${past.map(p=>liveCard(p)).join('')}`:''}
    <section class="panel"><h2>Abdeckung</h2>
    <div class="metrics">${info('Vorgesehen',state.planned)}${info('Heute auswertbar',counts.filter(([,row])=>row.session_evaluated).length)}
    ${info('Frische Kurse',state.current)}${info('Letzter vollständig ausgewerteter Scan',time(state.completed))}</div>
    <p>${state.market_open?'Regulärer Handel offen':'Regulärer Handel geschlossen'} · ${esc(state.source)} · ${esc(state.description)}</p>
    <p class="muted">${esc(state.symbols.join(', ') || 'Watchlist-Filter enthält keine Aktie')}.
    ${!state.configured?'Twelve-Data-Schlüssel fehlt.':state.circuit.length?`Teilscan · ${state.circuit.length} Abrufe ausstehend. Begrenztes Abrufkontingent.`:''}
    ${failed?esc(failed):''}</p>
    <details><summary>Datenstand und Ausfälle je Aktie</summary><ul>${counts.map(([s,meta])=>`<li>${s} · ${esc(meta.error || (meta.pending?'Abruf ausstehend':meta.fresh?'Frisch':meta.last?'Historischer oder veralteter Stand':'Keine Daten'))}
      · heute ${meta.session_bars ?? "–"} Kerzen · letzte Kerze ${time(meta.last)}${meta.age==null?'':` · ${n(meta.age,1)} Min.`}</li>`).join('')}</ul></details></section>`;
}

function derivativeDirection(kind, rising) {
  return kind==='warrant' ? (rising?'Call':'Put') : (rising?'Long':'Short');
}

function trDerivativeGuide(rising) {
  return `<div class="metrics scan-detail-tiles">
    <div class="tile"><strong>Optionsscheine${rising==null?'':' · '+derivativeDirection('warrant',rising)}</strong>
      <p>Call für steigende Kurse, Put für fallende. Prüfe Basispreis, Delta und Laufzeit. Zeit und erwartete Schwankung beeinflussen den Preis.</p></div>
    <div class="tile"><strong>Knockouts${rising==null?'':' · '+derivativeDirection('knockout',rising)}</strong>
      <p>Long für steigende Kurse, Short für fallende. Prüfe Hebel, Knockout-Preis und Laufzeit. Wird der Knockout-Preis erreicht, kann ein Totalverlust entstehen.</p></div>
    <div class="tile"><strong>Faktor-Zertifikate${rising==null?'':' · '+derivativeDirection('factor',rising)}</strong>
      <p>Long für steigende Kurse, Short für fallende. Prüfe Faktor, Verhältnis und Laufzeit. Der Faktor gilt pro Tag. Über mehrere Tage zählt der Kursverlauf.</p></div>
  </div>`;
}

function syncInstrumentDirection(form) {
  const {kind,side}=form.elements;
  for (const option of side.options) {
    option.textContent=translate(derivativeDirection(kind.value,option.value==='Call'));
  }
}

function instrumentSettingsView() {
  if (!swingState) return `<section class="panel"><h2>Eigene Instrumente beobachten</h2>
    <p>${esc(swingError||'Scan wird geladen …')}</p>
    ${swingError?button('Erneut versuchen','instrument-refresh'):''}</section>`;
  const ideas=swingError?[]:swingState.cards.filter(c=>c.sign&&!c.held)
    .map(c=>({...c,side:c.sign>0?'Call':'Put'}));
  return instrumentWatch(ideas,swingState);
}

function instrumentWatch(active,feed) {
  const kinds={warrant:'Optionsschein',knockout:'Knockout',factor:'Faktor-Zertifikat'};
  return `<section class="panel instrument-watch"><h2>Eigene Instrumente beobachten</h2>
    <details class="instrument-editor"><summary class="instrument-add">ISIN oder WKN hinzufügen</summary>
    <p>Füge ein Derivat aus Trade Republic hinzu. Bei einer passenden Swing-Idee findest du es auf der Karte unter Derivate bei Trade Republic.</p>
    <form class="inline" data-scan-form="instrument">
      <label>WKN<input name="wkn" minlength="6" maxlength="6" autocapitalize="characters"></label>
      ${button('WKN suchen','lookup-wkn')}
      <label>ISIN<input name="isin" required minlength="12" maxlength="12" autocapitalize="characters"></label>
      <label>NASDAQ-Kürzel<input name="symbol" list="instrument-symbols" required maxlength="10" placeholder="z. B. NBIS" autocapitalize="characters"></label>
      <datalist id="instrument-symbols">${Object.entries(feed.available).map(([symbol,name])=>`<option value="${esc(symbol)}" label="${esc(name)}"></option>`).join('')}</datalist>
      <label>Produktart<select name="kind">${Object.entries(kinds).map(([key,label])=>`<option value="${key}">${label}</option>`).join('')}</select></label>
      <label>Richtung<select name="side"><option value="Call">Call</option><option value="Put">Put</option></select></label>
      <label class="instrument-barrier">Knockout-Preis in USD<input name="barrier" type="number" min="0.00000001" step="any" value=""></label>
      <label class="instrument-factor">Faktor<input name="factor" type="number" min="1" max="100" step="any" value=""></label>
      <button class="primary">ISIN beobachten</button>
    </form><p data-wkn-status role="status"></p></details>
    <div class="watch-grid">${(feed.instruments||[]).map(item=>{
      const plan=active.find(p=>p.symbol===item.symbol&&p.side===item.side);
      const quote=feed.status?.[item.symbol];
      return `<article class="tile"><h3>${esc(item.isin)} · ${derivativeDirection(item.kind,item.side==='Call')}</h3>
        <p>${esc(item.symbol)} · ${kinds[item.kind]}</p>
        ${item.assessment?`<p><strong>${esc(item.assessment.status)}</strong></p>
          ${item.assessment.distance!=null?`<p>Abstand zum Knockout-Preis · ${n(item.assessment.distance)} % · ${n(item.assessment.close)} USD · ${item.assessment.price_at?time(item.assessment.price_at):'Letzter Tagesschluss'}</p>`:''}
          ${item.assessment.touch_bar_end?`<p>Kerze mit Berührung · ${time(item.assessment.touch_bar_end)}</p>`:''}
          ${item.assessment.modeled_return!=null?`<p>${item.assessment.sessions} Handelstage · ${n(item.assessment.modeled_return)} % im Modell</p>`:''}`:''}
        <p><strong>${quote?.error?esc(quote.error):plan?esc(plan.status):'Kein aktuelles Signal in dieser Richtung'}</strong></p>
        ${quote?.close!=null?`<p>Basiswert · ${n(quote.close)} USD · ${time(quote.last)}</p>`:''}
        ${plan?button('Zur Karte','alarm-plan',`data-id="${esc(plan.id)}" data-open-products`):''}
        ${button('Beobachtung entfernen','remove-instrument',`data-isin="${esc(item.isin)}"`)}</article>`;
    }).join('')}</div></section>`;
}

function guide() {
  return `<article class="scanner-handbook" aria-labelledby="scanner-handbook-title">
    <header class="panel guide-intro">
      <div><h2 id="scanner-handbook-title" tabindex="-1">So benutzt du das Board</h2>
      <p>Signal lesen, Derivat in Trade Republic prüfen und den Ausstieg vor dem Einstieg planen.</p></div>
      <a href="#guide-swing">Zum Swing-Beispiel</a>
    </header>
    <section class="panel" id="guide-swing" aria-labelledby="guide-swing-title">
      <div class="row split"><h3 id="guide-swing-title">Swing-Beispiel mit einem Call</h3><small>Fiktive Kurse und beispielhaftes Qwen-Urteil</small></div>
      <ol class="guide-timeline">
        <li><span class="badge good">Kursregel erfüllt</span><strong>1. Warum jetzt?</strong>
          <p>Apple schließt um 16:05 Uhr bei 351 USD. Die Einstiegsmarke bei 350 USD ist erreicht. Markt und Branche stützen die Richtung, der Kalenderfilter meldet kein Hindernis. Das Einstiegsfenster endet um 16:20 Uhr.</p></li>
        <li><span class="badge warn">Produktprüfung offen</span><strong>2. Was prüfe ich in TR?</strong>
          <p>Öffne Derivate bei Trade Republic und suche die angezeigte ISIN. Bei Optionsscheinen entspricht die Richtung Call, bei Knockouts und Faktor-Zertifikaten Long. Qwen sieht Argumente dafür, aber der Briefkurs fehlt. Warte auf einen aktuellen Geld- und Briefkurs.</p></li>
        <li><span class="badge">3 Handelstage</span><strong>3. Wie lange?</strong>
          <p>Der Einstiegstag zählt mit. Der Plan endet am dritten Handelstag zum US-Börsenschluss. Erreicht Apple vorher 355 USD (Ziel) oder 348 USD (Stop), prüfe den Verkaufskurs des Derivats in TR. Der erste Auslöser zählt.</p></li>
      </ol>
      <p><strong>Was, wenn ein Termin dazwischenkommt?</strong> Meldet der Kalenderfilter vor dem Einstieg einen wichtigen Termin im Haltefenster, zeigt das Board Auslassen. Erfährt das Board bei einer erfassten Paper-Position später davon, erscheint Halteplan prüfen.</p>
    </section>
    <section class="guide-columns" aria-label="Handelsmodus wählen">
      <div class="panel"><h3>Intraday</h3><p>Ideen für denselben Handelstag.</p><div class="row">${button('Zum Intraday-Scan','live')}${button('Intraday-Beispiel mit Qwen','guide-qwen')}</div></div>
      <div class="panel"><h3>Swing</h3><p>Ideen für mehrere Tage, mit Markt- und Terminprüfung.</p>${button('Zum Swing-Scan','swing')}</div>
    </section>
    <section class="panel signal" aria-labelledby="guide-qwen-title">
      <h3 id="guide-qwen-title" tabindex="-1">Intraday-Beispiel mit Qwen</h3>
      <div class="scan-action row"><strong>CALL</strong><b>Beobachten</b></div>
      <p><strong>AAPL · Demo mit fiktiven Kursen und beispielhafter Qwen-Antwort.</strong></p>
      <p>Apple steht bei ${n(349.80)} USD. Das Board wartet auf einen 5-Minuten-Schluss bei mindestens ${n(350.02)} USD.</p>
      ${aiEvidence({assessment:'Gemischt',supports:['Apple liegt über dem Durchschnitt der letzten 5-Minuten-Kerzen.'],risks:['Der letzte Kerzenschluss liegt noch unter der Einstiegsmarke.'],missing:['Der nächste abgeschlossene 5-Minuten-Block.']})}
      <p><strong>Was tun?</strong> Jetzt abwarten. Wenn eine 5-Minuten-Kerze bei mindestens ${n(350.02)} USD schließt und das Board den Einstieg bestätigt, kannst du einen Call in TR prüfen.</p>
    </section>
    <section class="panel">
      <h3>Was mache ich jetzt?</h3>
      <div class="guide-status">
        <div class="tile"><strong>Beobachten</strong><p>Warte auf den nächsten Kerzenschluss.</p></div>
        <div class="tile"><strong>Einstieg bestätigt</strong><p>Prüfe Einstiegsfenster und Scheinpreis.</p></div>
        <div class="tile"><strong>Trade auslassen</strong><p>Überspringe die Idee. Der Grund steht auf der Karte.</p></div>
        <div class="tile"><strong>Halten</strong><p>Behalte Stop, Ziel und Zeitlimit im Blick.</p></div>
        <div class="tile"><strong>Ausstieg ausgelöst</strong><p>Wenn du den Schein hältst, prüfe den Verkaufskurs in TR.</p></div>
      </div>
    </section>
    <section class="panel">
      <div class="row split"><h3>Apple-Call vom Signal bis zum Ausstieg</h3><small>23.11.2026 · Berliner Zeit</small></div>
      ${button('Apple-Call durchspielen','guide-apple')}
      <ol class="guide-timeline">
        <li><time>16:25</time><strong>Ausbruch bestätigt</strong><p>Apple schließt bei 351,01 USD. Der Trigger lag bei 350,02 USD.</p></li>
        <li><time>16:30</time><strong>Einstiegsfenster zu</strong><p>Die verbleibende Chance ist im Verhältnis zum Risiko zu klein.</p></li>
        <li><time>17:10</time><strong>Zeitlimit erreicht</strong><p>Apple steht bei 348,82 USD. Die Regel meldet den Ausstieg.</p></li>
      </ol>
      <small>Für eine gehaltene Position galten 354,96 USD als Ziel und 348,37 USD als Stop. Das Zeitlimit kam zuerst. Bei Berührung kann ein Stop schon vor Kerzenschluss auslösen. Die Order bleibt bei dir.</small>
    </section>
    <section class="panel guide-questions">
      <h3>Wenn du es genauer wissen willst</h3>
      <details id="guide-alarms"><summary>Was bedeuten Trigger, Stop und Ziel?</summary>
        <p><strong>Trigger = Startmarke der Aktie.</strong> Beispiel Call: Bei 350,02 USD wartet das Board auf eine Fünf-Minuten-Kerze, die bei oder über dieser Marke endet. Gelb heißt beobachten. Grün heißt, die stärkeren Einstiegsbedingungen sind aktuell erfüllt.</p>
        <p><strong>Stop = Grenze gegen deine Idee.</strong> Fällt Apple bei einem gehaltenen Call auf den Stop von 348,37 USD, erscheint ein roter Hinweis. Der Stop bezieht sich auf die Aktie. Bei einem Kurssprung kann dein Verkaufskurs schlechter ausfallen.</p>
        <p><strong>Ziel = geplante Ausstiegsmarke.</strong> Auch das Zeitlimit kann zuerst eintreten. Das Board zeigt die Ereignisse an. Deine Order entscheidest du in TR.</p>
      </details>
      <details><summary>Wann lässt Swing eine Idee bewusst aus?</summary>
        <p>Am 11.11.2026 zeigte Apple eine Call-Idee. Die Kursregel stieg im Replay bei rund 354,23 USD ein. Der Kalenderfilter ließ den Call aus. Zwei Tage später stand der US-Erzeugerpreisindex an, mitten im Haltefenster. <a href="https://www.bls.gov/schedule/2026/11_sched.htm" target="_blank" rel="noopener">Offizieller BLS-Kalender</a></p>
      </details>
      <details><summary>Derivate bei Trade Republic</summary>
        ${trDerivativeGuide()}
        <p>Die Haltedauer im Swing-Board gilt für die Handelsidee. Die Laufzeit in TR gehört zum Derivat.</p>
        <p><a href="https://support.traderepublic.com/de-lu/1572-Que-sont-les-Turbos-les-certificats-et-les-warrants-" target="_blank" rel="noopener">Produktarten bei TR</a></p>
      </details>
      <details><summary>Was prüfe ich in Trade Republic?</summary>
        <ol><li>Suche nach der ISIN oder WKN. Alternativ öffne in der Suche den Bereich Derivate.</li><li>Prüfe Basiswert, Produktart, Richtung und Handelbarkeit.</li><li><strong>Brief</strong> ist der Kaufkurs und <strong>Geld</strong> der Verkaufskurs. Die Differenz heißt Spread. Prüfe beide Kurse in TR.</li></ol>
      </details>
      <details><summary>Wie rechne ich einen Paper-Trade?</summary>
        <p>Erfasse beim Üben Stückzahl, beobachtete Kurse, Quelle, Uhrzeit und Gebühren. Ein fiktives Beispiel:</p>
        <div class="metrics scan-detail-tiles">
          ${info('Kauf · 100 × 0,65 € + 1 €','66 €')}
          ${info('Verkauf · 100 × 0,50 € − 1 €','49 €')}
          ${info('Paper-Ergebnis','−17 €')}
        </div>
      </details>
    </section>
    <footer class="guide-footer"><p>„Heute kein geeigneter Trade“ heißt: Du kannst den Scan beenden. Die Swing-Regel ist experimentell.</p>
    <a href="https://chatgpt.com/space/page_7548d7d8422481918f92820596ebe119" target="_blank" rel="noopener">Ausführliche Doc-Seite öffnen</a></footer>
  </article>`;
}

function liveCard(plan, first=false) {
  const id=esc(plan.id);
  const manual=plan.manual;
  const marketCandle=state.status[plan.symbol]?.last;
  return `<article class="signal ${plan.side==='Put'?'put':''}" tabindex="-1" data-alarm-plan="${id}">
    <header class="scan-card-header">
      <div><h2>${esc(plan.symbol)}${Object.hasOwn(state.available,plan.symbol)?' · '+esc(state.available[plan.symbol]):''}</h2>
        ${first?'<small>Erste Idee nach Scanner-Ranking</small>':''}</div>
      <dl class="scan-card-times">
        <dt>Setup erkannt</dt><dd><time datetime="${esc(plan.observed)}">${time(plan.observed)}</time></dd>
        <dt>Letzte Kerze für dieses Setup</dt><dd>${plan.current?.time?`<time datetime="${esc(plan.current.time)}">${time(plan.current.time)}</time>`:'–'}</dd>
        <dt>Neueste geladene Marktkerze</dt><dd>${marketCandle?`<time datetime="${esc(marketCandle)}">${time(marketCandle)}</time>`:'–'}</dd>
      </dl>
    </header>
    <div class="scan-action row"><strong>${esc(plan.side.toUpperCase())}</strong><b>${esc(plan.status==='Einstieg bestätigt'&&!plan.fresh_entry?'Einstieg liegt zurück':plan.status)}</b></div>
    ${decisionSummary(plan)}
    ${plan.status==='Beobachten'&&!plan.historical?`<section class="panel">
      <div class="row split"><h3>Qwens Einschätzung</h3>${swingAiButton(plan,'intraday')}</div>
      ${swingAiView(plan,{embedded:true})}</section>`:''}
    ${evaluation(plan)}
    ${plan.fresh_entry?productPanel(plan):''}
    ${paperPanel(plan)}
    ${planSummary(plan)}
    <details data-plan="${id}" data-symbol="${esc(plan.symbol)}" ${expanded.has(plan.id)?'open':''}>
      <summary>Kerzenchart, Regeln und Kontext</summary>
      <canvas class="chart scanner-chart" data-chart-id="${id}" aria-label="Kerzenchart mit Aktienkursniveaus"></canvas>
      ${checks(plan)}${eventList(plan.symbol)}
      ${manual?`<p>Eigene Ausführung · ${esc(manual.instrument)} · ${n(manual.price,4)} ${esc(manual.currency)} · ${time(manual.time)}</p>`:
        plan.status==='Einstieg bestätigt'&&!plan.historical?`<form class="inline" data-scan-form="mark" data-id="${id}">
        <label>Eigenes Instrument<input name="instrument" required value="${esc(plan.symbol)}"></label>
        <label>Mein Ausführungskurs<input name="price" type="number" min="0.00000001" step="any" required></label>
        <label>Währung<input name="currency" required maxlength="3" value="USD"></label><button>Einstieg markieren</button></form>`:''}
    </details></article>`;
}

function productPanel(plan) {
  const id=esc(plan.id);
  const type=productTypes.get(plan.id)||'warrants';
  const direction=plan.side==='Call'?'Long':'Short';
  const labels={warrants:'Optionsscheine',knockouts:'Knockouts',factors:'Faktor-Zertifikate'};
  return `<section class="scan-instruments">
    <h3>Produkt in Trade Republic suchen</h3>
    <div class="row" role="group" aria-label="Produktart">${Object.entries(labels).map(([key,title])=>
      button(title,'product-type',`data-id="${id}" data-kind="${key}" aria-pressed="${type===key}" ${type===key?'class="primary"':''}`)).join('')}</div>
    ${type==='warrants'?`<div data-auto-products="${id}">
      ${showProducts(plan.id)||'<p class="muted">Optionsscheine werden gesucht …</p>'}
      ${button('Scheine neu suchen','products',`data-id="${id}"`)}</div>`:
      `<div class="panel"><p><strong>In TR suchen:</strong> ${esc(plan.symbol)} → ${labels[type]} → ${direction}.</p>
      <p>${type==='knockouts'?
        'Prüfe die Knock-out-Schwelle und ihren Abstand zum aktuellen Aktienkurs. An dieser Schwelle kann der Schein sofort enden.':
        'Prüfe den Tagesfaktor. Beispiel: Ein 3×-Faktor bezieht sich auf die Tagesbewegung. Über mehrere Tage kann das Ergebnis davon abweichen.'}</p>
      <small>Suchhinweis für TR · automatische ISIN-Treffer gibt es hier für Optionsscheine.</small></div>`}
  </section>`;
}

function decisionSummary(p, historical=false) {
  const c=p.checks, up=p.expectation==='steigend', cc=p.currency;
  const name=esc(p.symbol), side=esc(p.side), price=`${n(c.price)} ${cc}`, mean=`${n(c.trend)} ${cc}`;
  const type=productTypes.get(p.id)||'warrants';
  const product=type==='knockouts'?`einen ${up?'Long':'Short'}-Knock-out`:
    type==='factors'?`ein ${up?'Long':'Short'}-Faktor-Zertifikat`:`einen ${side}`;
  const trend=c.price>c.trend?'aufwärts':c.price<c.trend?'abwärts':'neutral';
  const limit=`${n(p.trigger)} ${cc}`;
  const entry=p.entry?`${n(p.entry.price)} ${cc} · ${time(p.entry.time)}`:null;
  let why, action;
  if (p.status==='Beobachten') {
    const reasons=[];
    if (!c.trigger) reasons.push(`Beim letzten 5-Minuten-Ende stand ${name} bei ${price}. Für einen ${side} braucht das Board ${up?'mindestens':'höchstens'} ${limit} am Ende eines 5-Minuten-Blocks.`);
    if (!c.trend_ok) reasons.push(`Auch die letzten Kursbewegungen passen noch nicht zum ${side}.`);
    if (!c.volume_ok) reasons.push('Das Handelsvolumen reicht für diese Einstellung noch nicht.');
    why=reasons.join(' ')||'Die App prüft den Kurs am Ende des nächsten 5-Minuten-Blocks erneut.';
    action=historical?`Hier hätte ich erst weiter zugeschaut. Das Setup galt bis ${time(p.expires)}.`:
      `Jetzt nur schauen. Noch keinen ${side} suchen. Das Board prüft selbst bis ${time(p.expires)}.`;
  } else if (p.status==='Verfallen') {
    why=esc(p.exit?.reason||'Das Einstiegsfenster ist beendet.');
    action='Diesen Einstieg auslassen. Ein neuer Vorschlag braucht ein neues Setup.';
  } else if (p.exit) {
    why=`${esc(p.exit.reason)} · ${time(p.exit.time)}${p.exit.price!=null?' bei '+n(p.exit.price)+' '+cc:''}.`;
    action=historical?`Die Strategie hätte den bestehenden ${side} hier geschlossen.`:'Falls du eine Position hältst, prüfe das Schließen in TR.';
  } else {
    why=`${name} stand am Ende eines 5-Minuten-Blocks bei ${entry}. Damit hat die Aktie die Marke ${limit} ${up?'nach oben':'nach unten'} erreicht. Der Trend passt dazu${p.parameters.require_volume?' und das Handelsvolumen reicht aus':''}.`;
    action=historical?`Hier hätte die Strategie einen ${side} geprüft.`:p.fresh_entry?
      (type==='warrants'?`Falls du den Intraday-Ausbruch handeln willst, kannst du einen ${side} in TR prüfen. Achte auf Handelbarkeit und Geld-Brief-Spanne.`:
        `Falls du den Intraday-Ausbruch handeln willst, kannst du ${product} auf ${name} in TR prüfen.`):
      'Der Einstieg liegt zurück. Wenn du bereits eine Position hältst, verfolge Ziel, Stop und Zeitlimit.';
  }
  return `<dl class="scan-decision">
    <dt>Phase</dt><dd><strong>${esc(p.status)}</strong></dd>
    <dt>Trend am Signal</dt><dd>${trend}. Der zuletzt für das Setup geprüfte Kurs von ${price} liegt ${c.price===c.trend?'auf dem':c.price>c.trend?'über dem':'unter dem'} Durchschnitt der vorigen Kerzen (${mean}).
      ${side} bezeichnet hier die Richtung der Intraday-Idee. Eine Trefferwahrscheinlichkeit für den Schein wurde daraus nicht ermittelt.</dd>
    <dt>Warum?</dt><dd>${why}</dd>
    <dt>${historical?'Strategie im Replay':'Was kannst du tun?'}</dt><dd><strong>${action}</strong></dd>
    ${p.entry&&!p.exit?`<dt>Aussteigen wenn</dt><dd>${name} auf ${n(p.target)} ${cc} ${up?'steigt':'fällt'},
      die Stop-Marke ${n(p.stop)} ${cc} erreicht oder das Zeitlimit um ${time(p.exit_deadline)} abläuft. Der erste Treffer zählt.</dd>`:''}
    </dl>`;
}

function evaluation(p, replayMode=false) {
  const c=p.current;
  if (!c) return '';
  const currency=esc(p.currency), fmt=x=>x==null?'–':n(x)+' '+currency;
  const ratio=x=>x==null?'–':n(x)+' : 1';
  const change=(key,unit='')=>c.change?.[key]==null?'–':(c.change[key]>0?'+':'')+n(c.change[key])+unit;
  const signed=(x,unit)=>x==null?'–':(x>0?'+':'')+n(x)+unit;
  const observationLabel=replayMode?'Letzte ausgewertete historische Kerze':p.quote_stale?
    'Letzter bekannter Aktienkurs · veraltet':'Aktienkurs · letzter abgeschlossener 5-Minuten-Schluss';
  return `<section class="scan-instruments">
    <h3>Neue Bewertung und frühere Marken</h3>
    ${p.entry && p.closed_entry?
    `<p><strong>Ausbruch bestätigt · Einstiegsfenster geschlossen</strong> · ${esc(p.entry_unavailable||p.closed_entry?.reason)}</p>`:
    p.entry && c.temporary_block?`<p><strong>Neuer Einstieg vorübergehend gesperrt</strong> · ${esc(c.temporary_block)}</p>`:
    p.entry&&!replayMode&&p.entry_unavailable?`<p><strong>Neuer Einstieg aktuell nicht freigegeben</strong> · ${esc(p.entry_unavailable)}</p>`:''}
    <div class="metrics">
      ${info('Ausbruchsmarke der Aktie',fmt(p.line))}
      ${info('Einstiegsmarke der Aktie',fmt(p.trigger))}
      ${p.entry?info('Bestätigter Kerzenschluss',fmt(p.entry.price)+' · '+time(p.entry.time)):''}
      ${info(observationLabel,fmt(c.price)+' · '+time(c.time))}
    </div>
    <div class="metrics scan-detail-tiles">
      ${info('Bis zum Ziel',fmt(c.chance))}${info('Bis zum Stop',fmt(c.risk))}
      ${info('Chance zu Risiko jetzt',ratio(c.ratio))}${info('Kursänderung seit voriger Prüfung',change('price',' '+currency))}
    </div>
    ${p.entry?`<details><summary>Chance und Risiko am ursprünglichen Signal</summary>
      <div class="metrics scan-detail-tiles">${info('Am Einstiegstrigger',ratio(p.at_trigger?.ratio))}
      ${info('Am bestätigten Schluss',ratio(p.at_signal?.ratio))}${info('An der Ausbruchsmarke',ratio(p.at_boundary?.ratio))}
      ${info('Änderung des Verhältnisses',change('ratio'))}</div>
      <p>Die Werte messen den Abstand zu Ziel und Stop.</p></details>`:''}
    <details><summary>Markt, Branche und Volumen vergleichen</summary><div class="scroll"><table>
      <thead><tr><th>Prüfung</th><th>Messwert</th><th>Vergleich</th><th>Änderung</th></tr></thead>
      <tbody><tr><td>Abstand zur Ausbruchsmarke in Signalrichtung</td><td>${signed(c.boundary_distance,' '+currency)}</td><td>0 ${currency}</td><td>${change('boundary_distance',' '+currency)}</td></tr>
      <tr><td>Markt · QQQ seit Eröffnung</td><td>${signed(c.market,'%')}</td><td>0 % · Eröffnungskurs</td><td>${change('market',' Pp.')}</td></tr>
      <tr><td>Branchenvergleich seit Eröffnung</td><td>${signed(c.sector,'%')}</td><td>0 % · Gleichgewicht ${esc(c.sector_members?.join(', ')||'ohne passende Peers')}</td><td>${change('sector',' Pp.')}</td></tr>
      <tr><td>Volumen dieser 5-Minuten-Kerze</td><td>${n(c.volume,0)} · ${n(c.volume_ratio)}×</td><td>${n(c.volume_ref,0)} · Median derselben Uhrzeit aus ${c.volume_n ?? 0} früheren Sitzungen</td><td>${change('volume_ratio','×')}</td></tr></tbody>
    </table></div><p>Ein Strich steht für fehlende Vergleichsdaten. QQQ und Branche beeinflussen die Freigabe für neue Einstiege. Das Volumen zur Tageszeit ist hier Beobachtung.</p></details>
    ${p.exit?.evidence?`<p>Erstes Ausstiegsereignis: <strong>${esc(p.exit.reason)}</strong> · Kerze
      ${time(p.exit.evidence.start)} bis ${time(p.exit.evidence.end)} · Hoch ${fmt(p.exit.evidence.high)}, Tief ${fmt(p.exit.evidence.low)},
      Schluss ${fmt(p.exit.evidence.close)}. Die Kerzenzeit bestätigt das Ereignis. Die genaue Sekunde ist aus OHLC nicht ableitbar.</p>`:''}
    <details><summary>Zustandsänderungen und Auslöser</summary><ol>${p.events.map(e=>
      `<li>${time(e.time)} · <strong>${esc(e.state)}</strong> · ${esc(e.reason)}</li>`).join('')}</ol></details>
  </section>`;
}

function paperPanel(p) {
  const open=p.paper?.find(t=>!t.exit);
  if (!open && !p.fresh_entry && !p.paper?.length) return '';
  return `<section class="panel"><h3>Paper-Trading · Optionsschein in Euro</h3>
    <p>Hier kannst du den tatsächlich gesehenen Geld- und Briefkurs für deinen simulierten Handel speichern. Es wird keine Order ausgeführt.</p>
    ${!open&&p.fresh_entry?'<p>Füge die ISIN deines Optionsscheins aus Trade Republic ein.</p>':''}
    ${p.paper?.map(t=>`<p><strong>${esc(t.isin)}</strong> · ${t.entry.units} Stück · Einstieg zum Brief ${n(t.entry.ask,4)} € ·
      ${time(t.entry.observed)} · ${esc(t.entry.source)} · Gebühr ${n(t.entry.fee)} €.
      ${t.exit?`Ausstieg zum Geld ${n(t.exit.bid,4)} € · ${time(t.exit.observed)} · ${esc(t.exit.source)} · Gebühr ${n(t.exit.fee)} € ·
        <strong>Paper-Ergebnis ${n(t.pnl)} €</strong>`:'Euro-Ergebnis fehlt bis zum beobachteten Ausstiegsquote.'}</p>`).join('')||''}
    ${open||p.fresh_entry?`<form class="inline" data-scan-form="paper" data-id="${esc(p.id)}" data-phase="${open?'exit':'entry'}">
      <label>ISIN<input type="text" name="isin" value="${esc(open?.isin||'')}" required minlength="12" maxlength="12" ${open?'readonly':''}></label>
      ${open?'':'<label>Stückzahl<input type="number" name="units" required min="1" step="1"></label>'}
      <label>Geld in €<input type="number" name="bid" step="any" min="0.00000001" required></label>
      <label>Brief in €<input type="number" name="ask" step="any" min="0.00000001" required></label>
      <label>Gebühr in €<input type="number" name="fee" value="0" step="0.01" min="0" required></label>
      <label>Quote gesehen um (Berlin)<input type="datetime-local" name="observed" step="1" required></label>
      <label>Quelle<input name="source" value="Trade Republic · manuell beobachtet" required maxlength="100"></label>
      <button>${open?'Ausstiegsquote speichern':'Einstiegsquote speichern'}</button></form>`:''}
  </section>`;
}

function variantReport() {
  if (!report) return '';
  if (!Array.isArray(report.scenarios) || !Array.isArray(report.development) || !Array.isArray(report.test)) {
    return '<section class="panel"><h2>Strategievergleich</h2><p>Der Vergleich ist mit der laufenden Serverversion noch nicht verfügbar. Ein Neustart des Trading-Board-Servers lädt die aktuelle Auswertung.</p></section>';
  }
  const periods=d=>d.length?esc(d[0])+' bis '+esc(d.at(-1)):'keine Daten';
  const percent=x=>x==null?'–':n(x,3)+' %';
  return `<section class="panel"><h2>Vergleich im späteren Aktien-Testzeitraum</h2>
    <p>Entwicklung ${periods(report.development)} · Test ${periods(report.test)} · Regel ${esc(report.policy)}.
    Spalten in Prozent der Aktie, Drawdown in Prozentpunkten der kumulierten Signalreihe.</p>
    <p>Ausführung frühestens zur ersten Folgekerzen-Eröffnung, zusätzlich mit fünf Minuten Verzögerung für den Wechsel zu TR.</p>
    <div class="scroll"><table><thead><tr><th>Variante</th><th>Verzögerung</th><th>Trades / messbar</th>
    <th>Ø Gewinn</th><th>Ø Verlust</th><th>Ø je Trade</th><th>Max. Drawdown</th><th>Ausgelassen ggü. Basis</th></tr></thead>
    <tbody>${report.scenarios.map(s=>`<tr><td>${esc(s.variant)}</td><td>${s.delay} Min.</td><td>${s.entries} / ${s.measured}</td>
    <td>${percent(s.avg_win)}</td><td>${percent(s.avg_loss)}</td><td>${percent(s.expectancy)}</td><td>${s.measured?n(s.drawdown,3)+' Pp.':'–'}</td>
    <td>${s.omitted} · ${s.omitted_stats.wins} Gewinner, ${s.omitted_stats.losses} Verlierer · Ø ${percent(s.omitted_stats.expectancy)}
    ${Object.entries(s.skip_reasons||{}).map(([reason,count])=>`<small>${count}× ${esc(reason)}</small>`).join('')}</td></tr>`).join('')}</tbody></table></div>
    ${report.news_ready?'':`<p><strong>Chart + Nachrichtenpause: keine belastbare historische Auswertung.</strong>
      Zeitgerechte News-Abdeckung bei ${report.news_covered} von ${report.news_required} Signalen.</p>`}
    <p>Diese Tabelle enthält Aktienbewegungen. Euro-Ergebnisse zu einzelnen Optionsscheinen stehen getrennt im Paper-Trading, sobald beide beobachteten Quotes gespeichert sind.</p></section>`;
}

function planSummary(p) {
  return `<p><strong>Aktie: ${p.expectation==='steigend'?'bullisch':'bärisch'}</strong> · Aktion: ${esc(p.status)}.
    ${p.fresh_entry?'':p.entry&&!p.exit?' Einstiegszeitpunkt liegt zurück.':''}</p>
    <small>Beobachtet ${time(p.observed)} · Einstieg bis ${time(p.expires)} · ${esc(p.source)}${p.venue?' · '+esc(p.venue):''}</small>
    <div class="metrics">${info('Ausbruchsmarke',n(p.line)+' '+p.currency)}${info('Einstiegstrigger',n(p.trigger)+' '+p.currency)}
    ${info('Stop im Basiswert',n(p.stop)+' '+p.currency)}${info(p.entry?'Ziel im Basiswert':'Vorläufiges Ziel',n(p.target)+' '+p.currency)}</div>
    ${p.entry?`<p>Signal-Schlusskurs ${n(p.entry.price)} ${p.currency} um ${time(p.entry.time)} · Zeitlimit ${time(p.exit_deadline)}</p>`:''}
    ${p.exit?`<p><strong>${esc(p.exit.reason)}</strong> · ${time(p.exit.time)}${p.exit.price!=null?' · '+n(p.exit.price)+' '+p.currency:''}
      ${p.entry?' · Bestehende Position prüfen und gegebenenfalls schließen.':''}</p>`:''}`;
}

function checks(p) {
  const c=p.checks;
  return `<p>Letzter für den Einstieg ausgewerteter Schluss ${n(c.price)} ${p.currency} · Trigger ${c.trigger?'erfüllt':'offen'}.
    Trendmittel ${n(c.trend)} ${p.currency} · Trend ${c.trend_ok?'erfüllt':'offen'}.
    Relatives Volumen ${n(c.relative_volume,2)}× · ${p.parameters.require_volume?(c.volume_ok?'erfüllt':'offen'):'Kontext, kein Filter'}.
    ATR bei Beobachtung ${n(p.atr,4)} ${p.currency}. Ausstieg beim ersten Ziel, Stop oder Zeitlimit.
    Die Niveaus beziehen sich auf ${esc(p.symbol)}.</p>`;
}

async function fetchContext(symbol) {
  if (contextChecking.has(symbol)) return;
  contextChecking.add(symbol);
  contextUpdated.set(symbol,Date.now());
  try { context.set(symbol,await api('scanner-context?symbol='+encodeURIComponent(symbol))); }
  catch { context.set(symbol,{status:'Ereignisquelle nicht erreichbar',items:[]}); }
  finally {contextChecking.delete(symbol);}
  const html=eventList(symbol);
  for (const el of root.querySelectorAll('[data-news]')) if (el.dataset.news===symbol) el.outerHTML=html;
}

function eventList(symbol) {
  const result=context.get(symbol);
  return `<section class="panel" data-news="${esc(symbol)}"><h3>Unternehmensmeldungen</h3>
    <p class="muted">${esc(result?.status || 'Meldungen beim Öffnen laden')}</p>
    ${result?.items?.length?`<ul>${result.items.map(item=>`<li><a href="${esc(item.url)}" target="_blank" rel="noopener" data-no-i18n>${esc(item.title)}</a>
    · ${esc(item.source)} · ${esc(item.timestamp_kind||'veröffentlicht')} ${time(item.time)} · dem Board bekannt ab ${time(item.first_seen)}
    <small>${esc(item.company)} · ${esc(item.event)} · ${esc(item.contribution)} ${esc(item.model_status||'')}</small>${modelReview(item)}</li>`).join('')}</ul>`:''}</section>`;
}

function modelReview(item) {
  const review=item.model_review;
  if (!review) return '';
  return `<p class="muted"><strong>Gegenprüfung · ${esc(review.model)}</strong> ${review.error?esc(review.error):
    `Dafür ${esc(review.positive)} · Risiko ${esc(review.risk)} · Offen ${esc(review.missing)}`}</p>`;
}

function showProducts(id) {
  const report=products.get(id);
  if (!report) return '';
  if (!report.results?.length) {
    const labels={empty:'Keine passenden Scheine',unsupported:'Dieser Basiswert ist im verbundenen Katalog nicht abgedeckt.',
      unavailable:'Produktquelle nicht erreichbar',not_active:'Einstieg ist nicht mehr aktuell.',loading:'Katalog wird geladen …'};
    return `<p class="panel">${esc(labels[report.status]||'Keine passenden Scheine')} ${esc(report.issuer||'')}</p>
      ${catalogSources(report)}`;
  }
  return `<p class="sub">Abruf ${time(report.retrieved_at)} · ${esc(report.filters.min_days)}–${esc(report.filters.max_days)} Tage ·
      maximal ${n(report.filters.distance)} % Strike-Abstand zum Aktienkurs ${n(report.filters.price)} USD.</p>
    ${catalogSources(report)}
    <div class="catalog-grid">${report.results.map((p,i)=>`<article class="tile">
      ${i===0?'<small>Diesen Schein zuerst in TR suchen</small>':''}<h3>${esc(p.side)} · ${esc(p.isin)}</h3><p>${esc(p.issuer)} · Basispreis ${n(p.strike)} ${esc(p.strike_currency)} · noch ${p.days} Kalendertage bis zum Bewertungstag</p>
      ${i===0?`<p><strong>Warum dieser Schein?</strong> ${p.side==='Call'?'Die Idee setzt auf steigende Aktienkurse.':'Die Idee setzt auf fallende Aktienkurse.'}
      Die ${p.days} Tage passen in das Suchfenster von ${report.filters.min_days} bis ${report.filters.max_days} Tagen.
      So sortiert das Board sehr kurz laufende Scheine aus. Der geplante Ausstieg steht oben auf der Ideenkarte.</p>`:''}
      <p>${n(p.distance_pct)} % Basispreisabstand · letzter Handelstag ${esc(p.last_trade)}.
      ${p.ranked_by_spread?'Auswahl nach vergleichbarer Geld-Brief-Spanne.':'Auswahl nach Abstand zum Basispreis und Laufzeit.'}
      ${knownProducts.some(o=>o.isin===p.isin&&o.confirmed)?'Persönlich in TR bestätigt':'In TR prüfen'}</p>
      ${p.issuer_tr_flag===false?'<small>Beim Emittenten fehlt das TR-Kennzeichen. Deshalb ist dieser Schein nachrangig.</small>':''}
      ${p.quote&&Date.now()-new Date(p.quote.observed)<=300000?`<p>Brief ${n(p.quote.ask,3)} EUR · Geld ${n(p.quote.bid,3)} EUR · Geld-Brief-Spanne ${n(p.quote.spread,3)} EUR</p>
      <small>${esc(p.quote.source)} · ${time(p.quote.observed)}</small>`:'<p class="muted">Kein aktueller Kurs</p>'}
      <div class="row"><a href="${esc(p.url)}" target="_blank" rel="noopener">Emittent öffnen</a>
      ${button('ISIN kopieren','copy',`data-isin="${esc(p.isin)}"`)}</div></article>`).join('')}</div>`;
}

function catalogSources(report) {
  const labels={ok:'Treffer',unsupported:'Basiswert außerhalb der Abdeckung',empty:'keine Treffer',unavailable:'Abruf ausgefallen'};
  return report.sources?.length ? `<p class="muted">${report.sources.map(s=>
    `${esc(s.issuer)} · ${esc(labels[s.status]||s.status)}`).join(' / ')}</p>`:'';
}

function settingsView() {
  const cfg=state.cfg;
  return `<form class="panel" data-scan-form="settings"><h2>Nasdaq-100-Auswahl · Universum</h2>
    <div class="form-grid">${Object.entries(state.available).map(([s,name])=>
      `<label class="check"><input type="checkbox" name="symbols" value="${s}" ${cfg.symbols.includes(s)?'checked':''}>${s} · ${esc(name)}</label>`).join('')}</div>
    <label class="check"><input name="watch_only" type="checkbox" ${cfg.watch_only?'checked':''}>Nur markierte Aktien scannen</label>
    <h3 class="section-title">Regelparameter</h3><div class="form-grid">${Object.entries(label).map(([k,title])=>
      `<label>${title}<input type="number" required step="any" name="${k}" value="${esc(cfg.settings[k])}"></label>`).join('')}</div>
    <label class="check"><input name="require_volume" type="checkbox" ${cfg.settings.require_volume?'checked':''}>Relatives Volumen als Einstiegsfilter verlangen</label>
    <button class="primary">Scan-Konfiguration speichern</button></form>
    <form class="panel" data-scan-form="watch"><h2>Persönlicher Scanfilter</h2><div class="form-grid">
    ${Object.keys(state.available).map(s=>`<label class="check"><input type="checkbox" name="symbols" value="${s}" ${state.watch.includes(s)?'checked':''}>${s}</label>`).join('')}
    </div><button>Watchlist speichern</button></form>`;
}

async function refreshSwing() {
  if (swingLoading) return;
  swingLoading=true;
  try {
    swingState=await api('swing');
    for (const [id,report] of Object.entries(swingState.product_reports||{})) {
      if (swingProductSearches.get(id)?.pending||swingProducts.has(id)) continue;
      swingProducts.set(id,report);
      if (report.assessed_at&&Date.now()-Date.parse(report.assessed_at)<=300000) swingProductSearches.set(id,{});
    }
    for (const [key,review] of Object.entries(swingState.ai_reviews||{})) {
      if (!swingAiResults.has(key)) swingAiResults.set(key,review);
    }
    swingError='';
  }
  catch(error) { swingError=error.message; }
  finally { swingLoading=false; }
  if (['swing','instrument-settings'].includes(section)&&root.isConnected&&root.querySelector('.scanner-app')) render();
}

function swingSource(event) {
  const url=String(event.schedule_source_url || event.url || '');
  const title=/^https:\/\//i.test(url)?`<a href="${esc(url)}" target="_blank" rel="noopener" ${event.kind?'':'data-no-i18n'}>${esc(event.title)}</a>`:esc(event.title);
  return `${title} · ${esc(event.source)} · ${event.scheduled_at?'Geplant '+time(event.scheduled_at)+' · ':''}${event.public_by
    ?'Archivbeleg · öffentlich spätestens '+time(event.public_by)
    :'dem Board bekannt seit '+time(event.first_seen)} · veröffentlicht ${event.publication_date?esc(event.publication_date):time(event.published)}`;
}

function swingProductView(c) {
  const report=swingProducts.get(c.id);
  const search=swingProductSearches.get(c.id);
  const products=report?.results ?? [];
  const watched=(swingState?.instruments||[]).filter(p=>p.symbol===c.symbol&&
    p.side===(c.sign>0?'Call':'Put')&&!products.some(row=>row.isin===p.isin));
  const sourceStatus={ok:'Treffer gefunden',empty:'keine Treffer im Filter',unsupported:'Basiswert nicht angebunden',
    unavailable:'Abruf fehlgeschlagen',currency:'Währung nicht unterstützt'};
  return `${trDerivativeGuide(c.sign>0)}
    <p>Automatische Suche und Kostenmodell für Optionsscheine. Knockouts und Faktor-Zertifikate kannst du per ISIN oder WKN zur Beobachtung hinzufügen.</p>
    ${watched.length?`<h4>Beobachtete Derivate zur Swing-Idee</h4>
    ${watched.map(p=>`<section class="tile"><strong>${{warrant:'Optionsschein',knockout:'Knockout',factor:'Faktor-Zertifikat'}[p.kind]} · ${derivativeDirection(p.kind,c.sign>0)} · ${esc(p.isin)}</strong>
    ${p.assessment?`<p>${esc(p.assessment.status)}${p.assessment.touch_bar_end?' · '+time(p.assessment.touch_bar_end):''}</p>`:`<p>${esc(knownProducts.find(row=>row.isin===p.isin&&
      row.symbol===p.symbol&&row.side===p.side)?.issuer||'Vertragsdaten in Trade Republic prüfen.')}</p>`}
    ${swingIsinAi(c,p.isin)}
    <details><summary>Mit beobachteten TR-Kursen prüfen</summary>
    <form class="form-grid" data-scan-form="swing-tr-quote" data-id="${esc(c.id)}" data-isin="${esc(p.isin)}">
      <label>Geld in €<input name="bid" type="number" min="0.00000001" step="any" required></label>
      <label>Brief in €<input name="ask" type="number" min="0.00000001" step="any" required></label>
      <label>Beobachtet (Berlin)<input name="observed" type="datetime-local" step="1" required></label>
      <label>Budget in €<input name="budget" type="number" min="1" step="0.01" value="500" required></label>
      <label>Kaufgebühr in €<input name="buy_fee" type="number" min="0" step="0.01" value="1" required></label>
      <label>Verkaufsgebühr in €<input name="sell_fee" type="number" min="0" step="0.01" value="1" required></label>
      <label class="check"><input name="confirmed" type="checkbox" required>ISIN und Handelbarkeit in Trade Republic geprüft</label>
      <button>TR-Kosten und ISIN prüfen</button>
    </form></details></section>`).join('')}`:''}
    <button type="button" data-tab="products">Watchlist & Produkte</button>
    ${search?.pending?'<p role="status">Optionsscheine werden gesucht …</p>':''}
    ${search?.error?`<p role="status">${esc(search.error)}</p>`:''}
    ${report?.automatic?'<p>Automatische Suche mit 500 € Beispielbudget. Für dein Budget kannst du die Suche anpassen.</p>':''}
    <form class="form-grid" data-scan-form="swing-products" data-id="${esc(c.id)}">
    <label>Budget in €<input name="budget" type="number" min="1" step="0.01" value="${esc(report?.budget??500)}" required></label>
    <label>Kaufgebühr in €<input name="buy_fee" type="number" min="0" step="0.01" value="${esc(report?.buy_fee??1)}" required></label>
    <label>Verkaufsgebühr in €<input name="sell_fee" type="number" min="0" step="0.01" value="${esc(report?.sell_fee??1)}" required></label>
    <label>Beobachteter USD je EUR für Modell<input name="fx" type="number" min="0.1" max="10" step="any" value="${esc(report?.fx??'')}"></label>
    <label class="check"><input type="checkbox" name="standard_fx" ${report?.fx?'checked':''}>Für das Modell habe ich die normale USD-EUR-Umrechnung des Scheins geprüft</label>
    <button ${search?.pending?'disabled':''}>Optionsscheine und Kosten prüfen</button></form>
    ${report?.sources?.length?`<p>${report.sources.map(s=>esc(s.issuer)+' · '+esc(sourceStatus[s.status]||s.status)).join(' | ')}</p>`:''}
    ${report?.assessed_at?`<p class="muted">Produktprüfung · ${time(report.assessed_at)}</p>`:''}
    ${report?.assessment?`<p><strong>${esc(report.assessment)}</strong></p>`:''}
    ${products.length?`<small>Reihenfolge: persönliche TR-Bestätigung, Spielraum im Modell, frischer Kurs, Kosten im Verhältnis zum Kaufbetrag.</small>`:''}
    ${products.length?products.map(p=>`<section class="panel"><h4>${esc(p.isin)}${p.wkn?' · WKN '+esc(p.wkn):''} · ${esc(p.issuer)}</h4>
    ${swingIsinAi(c,p.isin)}
    <p>Basispreis ${n(p.strike)} USD · Restlaufzeit ${p.days} Kalendertage · Bezugsverhältnis ${n(p.ratio,4)}.</p>
    <p><strong>${p.confirmed?'Persönlich in TR bestätigt · '+esc(p.confirmed):'Handelbarkeit in TR prüfen'}</strong> · ${esc(p.selection_reason)}</p>
    ${swingState?.hours?.tr?`<p>Geplantes TR-Handelsfenster · ${trWindowLabel(/^HSBC\b/i.test(p.issuer)?
      swingState.hours.tr.hsbc_status:swingState.hours.tr.status)}</p>`:''}
    <p>${p.quote?`Geld ${n(p.quote.bid,4)} € · Brief ${n(p.quote.ask,4)} € · ${time(p.quote.observed)} · ${esc(p.quote.source)} · Quote-Alter ${n(Math.max(0,(Date.now()-Date.parse(p.quote.observed))/60000),1)} Min.${Date.now()-Date.parse(p.quote.observed)>300000?' · Quote veraltet':''}`:esc(p.quote_issue || 'Kein aktueller Produktquote')}</p>
    ${p.quote_history?.length?`<details><summary>Beobachtete Emittentenquotes</summary>
    <p>Indikative Kurse aus der Produktsuche. Paper-Ergebnisse verwenden den separat erfassten Einstiegs- und Ausstiegsquote.</p>
    <ul>${p.quote_history.map(q=>`<li>${time(q.observed)} · Geld ${n(q.bid,4)} € · Brief ${n(q.ask,4)} € · ${esc(q.source)} · abgerufen ${time(q.received)}</li>`).join('')}</ul></details>`:''}
    <p>${esc(p.swing_model.status)} ${p.swing_model.immediate_cost!=null?`· ${p.swing_model.units} Stück · Spread und beide Gebühren ${n(p.swing_model.immediate_cost)} €`:''}</p>
    ${p.swing_model.cases.length?`<p>${esc(p.swing_model.model)} · modellierte IV ${n(p.swing_model.implied_vol*100)} %.</p>
    ${p.swing_model.little_headroom?'<p><strong>Wenig Spielraum nach Kosten, selbst bei passender Aktienrichtung.</strong></p>':''}
    <div class="scroll"><table><thead><tr><th>Tage</th><th>Szenario</th><th>Aktie USD</th><th>IV</th><th>Ergebnis €</th></tr></thead>
    <tbody>${p.swing_model.cases.map(row=>`<tr><td>${row.days}${row.exit_day?` <small>${esc(row.exit_day)}</small>`:''}</td><td>${row.scenario}</td><td>${n(row.spot)}</td><td>${row.down_vol?'gesunken':'gleich'}</td><td>${n(row.pnl)}</td></tr>`).join('')}</tbody></table></div>`:''}</section>`).join(''):'<p>Schein derzeit nicht ausreichend bewertbar.</p>'}
    ${c.status==='Einstiegsbedingung erfüllt'?swingPaper(c):''}`;
}

function swingPaper(c) {
  const trade=c.paper?.find(t=>!t.exit);
  const phase=c.held?'exit':'entry';
  const ledger=c.paper?.map(t=>`<p>${esc(t.isin)} · ${t.entry.units} Stück · Brief ${n(t.entry.ask,4)} € ·
    ${time(t.entry.observed)} · ${esc(t.entry.source)} · Gebühr ${n(t.entry.fee)} €.
    ${t.exit?`Geld ${n(t.exit.bid,4)} € · ${time(t.exit.observed)} · ${esc(t.exit.source)} · Gebühr ${n(t.exit.fee)} € · <strong>Paper-Ergebnis ${n(t.pnl)} €</strong>`:'Ausgang offen'}</p>`).join('') || '';
  if (c.held && !trade) return ledger;
  return ledger+`<form class="form-grid" data-scan-form="swing-paper" data-id="${esc(c.id)}" data-phase="${phase}">
    <label>ISIN<input name="isin" maxlength="12" value="${esc(trade?.isin || '')}" required ${trade?'readonly':''}></label>
    ${trade?'':'<label>Stückzahl<input name="units" type="number" min="1" required></label>'}
    ${trade?'':'<label class="check"><input name="contract_checked" type="checkbox" required>Basiswert und Call-/Put-Richtung in TR geprüft</label>'}
    ${!trade&&c.experimental?'<label class="check"><input name="tradable_checked" type="checkbox" required>ISIN ist jetzt in Trade Republic handelbar</label>':''}
    <label>Geld €<input name="bid" type="number" step="any" min="0.00000001" required></label>
    <label>Brief €<input name="ask" type="number" step="any" min="0.00000001" required></label>
    <label>Gebühr €<input name="fee" type="number" step="0.01" min="0" required></label>
    <label>Beobachtet (Berlin)<input name="observed" type="datetime-local" step="1" required></label>
    <label>Quelle<input name="source" value="Trade Republic" required></label>
    <button>Paper-${trade?'Ausstiegsquote':'Einstiegsquote'} speichern</button></form>`;
}

function swingReportView() {
  if (!swingReport) return '';
  const r=swingReport;
  return `<section class="panel"><h3>Swing-Replay · Basiswert</h3>
    ${r.premarket_comparison?.length?`<section class="panel"><h4>Vorbörse gegen US-Hauptsitzung · experimenteller Replay</h4>
    <p>Verglichen werden dieselben Aktien und Tage. Die Vorbörse zählt ab 04:00 Uhr New Yorker Zeit. Auswertung nur bei lückenloser Kursabdeckung in beiden Zeitfenstern.</p>
    <p>Die Prozentwerte zeigen die modellierte Bewegung im Basiswert vor Kosten. Für diesen Vergleich fehlen zeitlich passende Derivate-Kurse für Einstieg und Ausstieg. Ein Derivate-Nettoergebnis ist damit offen.</p>
    <div class="scroll"><table><thead><tr><th>Zeitraum der Thesen</th><th>Gemeinsam abgedeckt</th><th>Vorbörse fehlt</th><th>Hauptsitzung fehlt</th>
      <th>Vorbörse · Basiswert</th><th>Hauptsitzung · Basiswert</th></tr></thead>
      <tbody>${r.premarket_comparison.map(row=>`<tr>
        <td>${row.period==='development'?'Entwicklung':'Späterer Test'} · ${esc(row.start||'–')} – ${esc(row.end||'–')}</td>
        <td>${row.paired} / ${row.candidates}
          ${Object.entries(row.regular_sources||{}).map(([source,count])=>`<small>${esc(source)} · ${count}</small>`).join('')}</td>
        <td>${row.missing_premarket}</td><td>${row.missing_regular}</td>
        ${['premarket','regular'].map(key=>{const s=row.strategies[key];return `<td>
          ${s.measured} messbar · Ø ${s.mean_pct==null?'–':n(s.mean_pct)+' %'}
          <small>${s.signals} Signale · ${s.filtered} gefiltert · ${s.unmeasured} ohne messbaren Ausgang</small></td>`;}).join('')}</tr>`).join('')}
      </tbody></table></div>
      <h4>Vorbörsen-Paper-Test · beobachtete Derivatekurse</h4>
      ${r.premarket_paper_by_isin?.length?`<ul>${r.premarket_paper_by_isin.map(p=>`<li>${esc(p.isin)} · ${p.measured}/${p.total} messbar · ${p.net==null?'–':n(p.net)+' € netto'}</li>`).join('')}</ul>`:
      '<p>Noch keine Vorbörsen-Paper-Einstiege mit Derivatekursen erfasst.</p>'}
      </section>`:''}
    <p>Entwicklung ${esc(r.development[0]||'–')} bis ${esc(r.development.at(-1)||'–')} · Test ${esc(r.test[0]||'–')} bis ${esc(r.test.at(-1)||'–')}.
    ${r.missing_intraday} Thesen ohne Timing-Kerzen.</p>
    ${r.holding_comparison?`<p><strong>Haltedauer im Testzeitraum</strong> · ${r.holding_comparison.baseline.measured}/${r.holding_comparison.total} gemeinsam messbar · bisher fünf Tage Ø ${n(r.holding_comparison.baseline.expectancy)} % · neue Halteregel Ø ${n(r.holding_comparison.adaptive.expectancy)} %</p>`:''}
    ${r.ranking_comparison?`<p><strong>Ranking im Testzeitraum</strong> · Pro Tag steht die Auswahl vor der Folgesitzung fest.</p>
    <ul>${[['baseline','Bisheriges Ranking'],['ranked','Neues Ranking']].map(([key,title])=>{const row=r.ranking_comparison[key];
      return `<li>${title} · ${row.picks??'–'} ausgewählt · ${row.no_fill??'–'} ohne Einstieg · ${row.missing_timing??'–'} ohne ausreichende Einstiegskurse · ${row.measured} messbar · Ø ${row.measured?n(row.expectancy)+' %':'–'}</li>`;
    }).join('')}</ul>`:''}
    ${r.calendar_required?`<p>Earnings-Zeitstand bei ${r.calendar_covered} von ${r.calendar_required} Einstiegen damals im Board belegt und bei ${r.calendar_reconstructed??0} per öffentlichem Archiv rekonstruierbar.
    Wesentliche Meldungen bei ${r.news_observed??0} Einstiegen damals im Board erfasst und bei ${r.news_reconstructed??0} per öffentlichem Archiv belegbar. Die Kontextvarianten bleiben experimentell.</p>`:''}
    ${r.matched?`<details><summary>Vergleich bei zeitgerecht geprüften Quellen</summary>
    <p>Bei ${r.news_coverage??0} Einstiegen war der SEC-Abruf innerhalb der letzten 15 Minuten erfolgreich. Für diese Gegenüberstellung müssen außerdem der Earnings-Zeitstand, QQQ und ein Branchenvergleich vorliegen.</p>
    ${r.matched.some(v=>v.comparable)?`<ul>${r.matched.map(v=>`<li>${v.side} · ${esc(v.name)} · ${v.measured}/${v.comparable} messbare Einstiege · Ø ${n(v.expectancy)} % · Drawdown ${v.measured?n(v.drawdown)+' Pp.':'–'} · ${v.omitted.entries} ausgelassen</li>`).join('')}</ul>`:'<p>Für die drei Varianten liegt bislang keine gemeinsame Stichprobe mit dieser Abdeckung vor.</p>'}</details>`:''}
    <div class="scroll"><table><thead><tr><th>Variante</th><th>Richtung</th><th>Trades / messbar</th><th>Ø Gewinn</th><th>Ø Verlust</th><th>Drawdown Pp.</th><th>Ausgelassen</th><th>Schlechteste Trades</th></tr></thead>
    <tbody>${r.variants.map(v=>`<tr><td>${esc(v.name)}</td><td>${v.side}</td><td>${v.entries} / ${v.measured}</td><td>${n(v.avg_win)} %</td><td>${n(v.avg_loss)} %</td><td>${v.measured?n(v.drawdown):'–'}</td>
    <td>${v.omitted.entries} · ${v.omitted.wins} Gewinner / ${v.omitted.losses} Verlierer · Ø ${n(v.omitted.expectancy)} %</td>
    <td>${v.worst.map(t=>esc(t.plan.symbol)+' '+n(t.return_pct)+' %').join(' · ') || '–'}</td></tr>`).join('')}</tbody></table></div>
    ${r.event_diagnostic?.some(row=>row.entries)?`<details><summary>Ergebnisse der Kursregel rund um belegte Ereignisse</summary>
    <p>Teilmenge der Basisregel. Die übrigen Fälle können weitere, im Archiv fehlende Ereignisse enthalten.</p>
    <ul>${r.event_diagnostic.filter(row=>row.entries).map(row=>`<li>${esc(row.name)} · ${row.side} · ${row.measured} von ${row.entries} messbar · ${row.wins} Gewinner, ${row.losses} Verlierer · Ø ${n(row.expectancy)} %</li>`).join('')}</ul></details>`:''}
    ${r.momentum_diagnostic?.length?`<details><summary>Was hätte ein 5-Tage-Trendfilter geändert?</summary>
    <p>Rückblick auf dieselben Einstiege. Der Filter behält Ideen, bei denen sich die Aktie in den letzten fünf Tagen in der Signalrichtung bewegt hat.</p>
    <ul>${r.momentum_diagnostic.map(v=>`<li>${v.side} · Basis ${v.baseline.measured} Trades, Ø ${n(v.baseline.expectancy)} % ·
    mit Filter ${v.kept.measured} Trades, Ø ${n(v.kept.expectancy)} % · ${v.omitted.entries} ausgelassen, davon ${v.omitted.wins} Gewinner</li>`).join('')}</ul></details>`:''}
    ${r.examples.map(e=>`<p>${esc(e.plan.symbol)} · These seit ${time(e.plan.time)} · Signal ${time(e.entry.signal.time)} · Ausführung ${time(e.entry.time)} bei ${n(e.entry.price)} USD ·
    ${e.exit?esc(e.exit.reason)+' '+time(e.exit.time):'Ausgang unbekannt'} · ${n(e.return_pct)} %. ${esc(e.risk||'Kontextvariante freigegeben.')}
    ${e.events.map(swingSource).join(' · ')}</p>`).join('')}</section>
    <section class="panel"><h3>Swing-Paper-Journal · Ergebnisse je ISIN</h3>
      <p>Erfasster Brief beim Einstieg und Geld beim Ausstieg inklusive Gebühren.</p>
      ${r.paper_by_isin?.length?`<ul>${r.paper_by_isin.map(p=>`<li>${esc(p.isin)} · ${p.measured}/${p.total} messbar · ${p.net==null?'–':n(p.net)+' € netto'}</li>`).join('')}</ul>`:'<p>Noch keine Swing-Paper-Einstiege erfasst.</p>'}
    </section>`;
}

function swingEntryCriteria(c) {
  const checks=c.entry_checks;
  if (!c.sign||!checks||c.held) return '';
  return `<div class="metrics scan-detail-tiles">
    <div class="tile"><strong>Kursregel</strong>
      <p>${c.sign>0?'Der 5-Minuten-Schluss muss auf oder über':'Der 5-Minuten-Schluss muss auf oder unter'} ${n(c.trigger)} USD liegen.</p>
      <p>${esc(checks.timing_reason)}</p>
      ${c.signal?`<small>Erstes Signal · ${n(c.signal.price)} USD · ${time(c.signal.time)}</small>`:''}</div>
    <div class="tile"><strong>Markt, Termine und Nachrichten</strong>
      ${checks.context_warnings?.length?`<ul>${checks.context_warnings.map(w=>`<li>${esc(w)}</li>`).join('')}</ul>`:
        `<p>${esc(checks.context_block||'Keine zusätzlichen Hinweise aus den verfügbaren Daten.')}</p>`}</div>
  </div>`;
}

function extendedHoursView(card) {
  const context=swingState?.extended?.[card.symbol];
  if (!context||swingState?.hours?.us?.status==='regular') return '';
  const bar=context.bar;
  return `<div class="tile"><strong>US-Vor- und Nachbörse · Beobachtung</strong>
    ${bar?`<p>${bar.session==='premarket'?'Vorbörse':'Nachbörse'} · ${n(bar.close)} USD · ${time(bar.end)}
      · ${context.fresh?'Aktueller 5-Minuten-Schluss':'Veralteter Kurs'}</p><small>${esc(bar.source)}</small>`:
      '<p>Keine belegten Kurse der Vor- oder Nachbörse verfügbar.</p>'}
    ${context.error?`<p>${esc(context.error)}</p>`:''}
    <p>Reguläre Einstiegsprüfung ab US-Börsenstart mit abgeschlossenem 5-Minuten-Schluss.</p></div>`;
}

function extendedPositionView(card) {
  if (!card.held||!card.paper?.some(t=>!t.exit)) return '';
  return `<section class="tile"><strong>Kursüberwachung außerhalb der US-Hauptsitzung</strong>
    ${card.extended_events?.length?`<ul>${card.extended_events.map(event=>`<li><strong>${esc(event.reason)}</strong>
      · ${n(event.level)} USD im Basiswert · ${event.session==='premarket'?'Vorbörse':'Nachbörse'}
      · ${time(event.time)} · ${esc(event.source)}${event.isin?' · ISIN '+esc(event.isin):''}</li>`).join('')}</ul>`:
      `<p>${card.extended_last_at?'In den verfügbaren Kerzen wurde keine Kursmarke berührt.':'Keine belegte Vor- oder Nachbörsenkerze seit Einstieg verfügbar.'}</p>`}
    ${card.extended_last_at?`<p>Letzte geprüfte Kerze · ${time(card.extended_last_at)}</p>`:''}
    ${swingState?.hours?.tr?`<p>Geplantes TR-Handelsfenster · ${trWindowLabel(swingState.hours.tr.status)}</p>`:''}
    <p>Die Hinweise beziehen sich auf den Basiswert. Prüfe Produktstatus und aktuellen Geldkurs in TR. Ein ausgeführter Verkauf wird separat erfasst.</p>
  </section>`;
}

function swingEntryVerdict(card,product,review) {
  if (!(Date.parse(card.entry_until)>Date.now())) {
    return ['bad','Einstieg abgelaufen','Das Zeitfenster im Basiswert ist geschlossen.'];
  }
  if (!product) return ['warn','Produkt suchen','Ein konkreter Optionsschein fehlt.'];
  if (!product.confirmed) return ['warn','In TR prüfen','Die Handelbarkeit der ISIN ist noch offen.'];
  const quoteAge=Date.now()-Date.parse(product.quote?.observed);
  if (!(quoteAge>=0&&quoteAge<=300000) || product.swing_model?.immediate_cost==null) {
    return ['warn','Kosten prüfen','Frischer Geld-/Briefkurs oder Kostenprüfung fehlt.'];
  }
  if (review?.model&&!staleSwingReview(card,review)&&review.assessment==='Eher dagegen') {
    return ['warn','Gegenargument prüfen','Qwen bewertet die Belege zur ISIN eher dagegen.'];
  }
  if (!product.swing_model.cases?.length||product.swing_model.little_headroom) {
    return ['warn','Spielraum prüfen','Das Szenario nach Kosten ist offen oder knapp.'];
  }
  return ['good','Einstieg in TR prüfen','Kursregel und Produktprüfung sind erfüllt.'];
}

function trWindowLabel(status) {
  return ({scheduled:'Im geplanten Handelsfenster',closed:'Außerhalb des geplanten Handelsfensters',
    check_issuer:'Handelszeiten beim Emittenten prüfen'})[status]||'Handelszeiten unbekannt';
}

function swingHoursView(hours) {
  if (!hours) return '';
  const {us,tr}=hours;
  const usLabel={regular:'US-Hauptsitzung geöffnet',premarket:'US-Vorbörse',
    before:'Vor der US-Vorbörse',after:'US-Hauptsitzung beendet',closed:'Kein US-Handelstag',unknown:'US-Kalender nicht verfügbar'};
  return `<div class="metrics scan-detail-tiles">
    <div class="tile"><strong>Trade Republic · Derivate</strong><p>${trWindowLabel(tr.status)}</p>
    <p>Optionsscheine, Knockouts und Faktor-Zertifikate · regulär 08:00–22:00 Uhr (Berlin)</p>
    <p>Für die konkrete ISIN aktuelle Geld- und Briefkurse sowie die Handelbarkeit in TR prüfen.</p>
    ${tr.frankfurt_closed||tr.special_hours?`<p>HSBC · ${trWindowLabel(tr.hsbc_status)} · <a href="${esc(tr.frankfurt_source)}" target="_blank" rel="noopener">Frankfurter Handelskalender</a></p>`:''}
    <a href="${esc(tr.source)}" target="_blank" rel="noopener">Handelszeiten bei TR</a></div>
    <div class="tile"><strong>US-Referenzsitzung · Nasdaq</strong><p>${usLabel[us.status]}</p>
    ${us.status==='regular'?`<p>${us.shortened?'Verkürzte Sitzung bis':'Sitzung bis'} ${time(us.closes)}</p>`:
      us.next_open?`<p>Nächste reguläre Öffnung · ${time(us.next_open)}</p>`:''}
    <p>Neue Swing-Einstiege setzen einen bestätigten 5-Minuten-Schluss in der US-Hauptsitzung voraus.</p>
    <a href="${esc(us.source)}" target="_blank" rel="noopener">Nasdaq-Handelskalender</a></div>
  </div>`;
}

function premarketPaperView(ideas,hours) {
  const ready=idea=>idea.status==='Einstiegsbedingung erfüllt'&&Date.parse(idea.entry_until)>Date.now();
  return `<section class="panel" aria-labelledby="premarket-paper-title">
    <h3 id="premarket-paper-title">Vorbörsen-Paper-Test · experimentell</h3>
    ${hours?`<p><strong>${hours.active?'Testfenster offen':'Testfenster geschlossen'}</strong> · ${time(hours.opens)} bis ${time(hours.closes)} · Berliner Zeit</p>`:''}
    <p>Hier kannst du ein bestätigtes Vorbörsensignal mit tatsächlich beobachteten TR-Geld- und Briefkursen separat testen.</p>
    ${ideas.length?`<div class="watch-grid">${ideas.map(idea=>`<article class="tile"><h3>${esc(idea.symbol)} · ${idea.sign>0?'Steigende Kurse':'Fallende Kurse'}</h3>
      <p>${esc(idea.reason)}</p>
      ${ready(idea)?`<p>Signal · ${time(idea.signal.time)} · ${n(idea.signal.price)} USD. Paper-Einstieg bis ${time(idea.entry_until)}.</p>
      ${swingPaper(idea)}`:''}</article>`).join('')}</div>`:'<p>Aktuell keine Vorbörsen-Idee verfügbar.</p>'}
  </section>`;
}

function swingWatchShortlist(cards) {
  const watch=cards.filter(c=>!c.held&&c.sign&&c.status==='Beobachten');
  const firstInSector=new Map();
  for (const card of watch) {
    const sector=swingState.sectors?.[card.symbol]||card.symbol;
    if (!firstInSector.has(sector)) firstInSector.set(sector,card);
  }
  return [...new Set([...firstInSector.values(),...watch])].slice(0,4);
}

function swingNextEntry(candidates, ready, error) {
  const ideas=swingWatchShortlist(candidates);
  return `${error?`<p role="status">${esc(error)}</p>`:''}
    ${!ready.length?'<p><strong>Aktuell kein bestätigter Einstieg.</strong></p>':''}
    ${ideas.length?`<h3>Beobachten</h3><div class="swing-shortlist">${ideas.map(c=>`<article class="tile">
      <h3>${esc(c.symbol)} · ${c.sign>0?'CALL':'PUT'}</h3>
      <small>${esc(swingState.available[c.symbol]||c.symbol)} · ${esc(swingState.sectors?.[c.symbol]||'')}</small>
      <p>${c.sign>0?'Aktie steigt':'Aktie fällt'} über 20 Handelstage (${n(c.change)} %).
        Geplant sind bis zu ${c.hold_days} Handelstage ab Einstieg.</p>
      <p><strong>Warte auf einen 5-Minuten-Schluss ${c.sign>0?'bei oder über':'bei oder unter'} ${n(c.trigger)} USD.</strong></p>
      <p>Letzter Kurs: ${n(c.current.price)} USD · ${time(c.price_at)} <small>· ${esc(c.price_source||c.source)}</small></p>
      ${c.missing_current_bar?'<p><strong>Der aktuelle 5-Minuten-Kurs fehlt.</strong></p>':
        c.next_check_at?`<small>Nächste Kursprüfung · ${time(c.next_check_at)}</small>`:''}
      ${c.entry_checks?.context_warnings?.length?`<small>${esc(c.entry_checks.context_warnings.find(w=>w.startsWith('Terminrisiko'))||c.entry_checks.context_warnings[0])}</small>`:''}
      ${swingProductSummary(c)}
      ${button('Derivate prüfen','alarm-plan',`data-id="${esc(c.id)}" data-open-products`)}</article>`).join('')}</div>`:
      '<p>Beobachtungsideen erscheinen, sobald ausreichend aktuelle Tagesdaten eine Richtung ergeben.</p>'}`;
}

function swingView() {
  if (!swingState) return `<section class="panel"><p>${esc(swingError || 'Tagesdaten und Termine werden geladen …')}</p>
    ${swingError?button('Erneut versuchen','swing-refresh'):''}</section>`;
  const {cards,available,calendar_status}=swingState;
  const candidates=cards.filter(c=>!c.held);
  const unavailable=candidates.filter(c=>!c.day||c.stale_daily);
  const skipped=candidates.filter(c=>c.status==='Trade auslassen'&&!unavailable.includes(c));
  const reasons=new Map();
  for (const card of skipped) reasons.set(card.reason,(reasons.get(card.reason)||0)+1);
  const ready=swingError?[]:candidates.filter(c=>c.status==='Einstiegsbedingung erfüllt'&&Date.parse(c.entry_until)>Date.now());
  const alerts=scanAlerts(cards,{swing:true,now:swingState.now,unavailable:swingError});
  const urgent=alerts.filter(a=>a.priority<=1).slice(0,3);
  const nextMacro=swingState.upcoming_events?.find(event=>event.symbol==='*'&&event.kind==='Makro'&&
    (!event.scheduled_at||Date.parse(event.scheduled_at)>=Date.parse(swingState.now)));
  const actions={'Beobachten':'Beobachten','Einstiegsbedingung erfüllt':'Einstieg prüfen','Halten':'Halten',
    'Ausstieg ausgelöst':'Ausstieg prüfen','Trade auslassen':'Auslassen'};
  return `${urgent.length?`<section class="swing-live-alerts" aria-label="Aktuelle Handelssignale">
    ${urgent.map(a=>`<div class="swing-live-alert ${a.color||'good'}">
      <strong>${esc(a.title)} · ${esc(a.symbol)} ${esc(a.side)}</strong>
      ${button('Zur Karte','alarm-plan',`data-id="${esc(a.id)}"`)}</div>`).join('')}</section>`:''}
    <section class="panel swing-overview"><div class="row split"><h2>Wann kann ich einsteigen?</h2><div class="row">${button('Neu bewerten','swing-refresh')}${button('Swing-Replay auswerten','swing-report')}</div></div>

    ${ready.length?`<h3>Einstiegsmarke erreicht</h3><div class="swing-shortlist">${ready.slice(0,3).map(c=>{
      const direction=c.sign>0?'CALL':'PUT';
      const report=swingProducts.get(c.id);
      const search=swingProductSearches.get(c.id);
      const product=report?.results?.[0]||matchingSwingProducts(c)[0];
      const ai=product&&swingAiResults.get(c.id+'|'+product.isin);
      const [color,action,reason]=swingEntryVerdict(c,product,ai);
      return `<article class="tile"><h3>${esc(c.symbol)} · ${direction}</h3>
        <p><span class="badge ${color}">${action}</span> · ${c.hold_days??5} Handelstage</p>
        <p>${reason}</p>
        <p>${esc(c.reason)}${c.entry_until?' · Einstieg bis '+time(c.entry_until):''}</p>
        <p>${product?`<strong>Optionsschein · ${c.sign>0?'Call':'Put'} · ${esc(product.wkn||product.isin)} · ${esc(product.issuer)}</strong> · ${product.confirmed?'Persönlich in TR bestätigt':'Handelbarkeit in TR prüfen'}`
          :esc(report?.assessment||search?.error||'Optionsscheine werden gesucht …')}</p>
        ${swingProductSummary(c)}
        ${ai?.pending?'<p role="status">Qwen prüft die ISIN …</p>':ai?.model&&!staleSwingReview(c,ai)?
          `<p><strong>Qwen · ${esc(ai.assessment)}</strong></p>`:
          ai?.model?'<p>Qwen-Einschätzung veraltet.</p>':ai?.error?`<p>${esc(ai.error)}</p>`:''}
        ${button('Derivate prüfen','alarm-plan',`data-id="${esc(c.id)}" data-open-products`)}</article>`;
    }).join('')}</div>`:''}
    ${swingNextEntry(candidates,ready,swingError)}
    <details><summary>Handelszeiten</summary>${swingHoursView(swingState.hours)}</details>
    ${skipped.length?`<details><summary>Warum werden ${skipped.length} geprüfte Aktien ausgelassen?</summary>
    <ul>${[...reasons].sort((a,b)=>b[1]-a[1]).map(([reason,count])=>`<li>${count}× ${esc(reason)}</li>`).join('')}</ul>
    ${skipped.some(c=>c.sign)?'<p>Bei einer Call- oder Put-Idee kannst du die vorhandenen Belege trotzdem mit Qwen prüfen.</p>':''}</details>`:''}
    <p><small>${candidates.length-unavailable.length} von ${candidates.length} Aktien mit aktuellen, auswertbaren Tagesdaten</small></p>
    </section>
    <details class="panel" data-swing-detail="calendar" ${expanded.has('calendar')?'open':''}><summary>Termine der nächsten 14 Tage${nextMacro?` · ${esc(nextMacro.title)} · ${nextMacro.scheduled_at?time(nextMacro.scheduled_at):esc(nextMacro.day)}`:''}</summary>
      <p>${esc(calendar_status)}.</p>
      ${swingState.upcoming_events?.length?`<ul>${swingState.upcoming_events.map(event=>`<li><strong>${esc(event.day)}</strong> · ${swingSource(event)}</li>`).join('')}</ul>`:'<p>Keine belegten Termine im Kalenderfenster.</p>'}
    </details>
    <details class="panel" data-swing-detail="all-alarms" ${swingError||expanded.has('all-alarms')?'open':''}><summary>Alle Alarme</summary>${alarmPanel(alerts,swingError)}</details>
    ${swingReportView()}
    <h2>Alle gescannten Aktien und Positionen</h2>
    <div class="swing-grid">${cards.map(c=>{
      const key=c.held?c.id+'|gehalten':c.symbol;
      const productKey=`${c.id}|produkte`;
      return `<article class="panel swing-card" tabindex="-1" ${c.id?`data-alarm-plan="${esc(c.id+(c.held?'|gehalten':''))}"`:''}>
      <details class="swing-card-toggle" data-swing-card="${esc(key)}" ${openSwingCards.has(key)?'open':''}>
      <summary>${esc(c.symbol)}${c.sign>0?' · CALL':c.sign<0?' · PUT':''} <span class="badge ${c.status==='Einstiegsbedingung erfüllt'?'good':c.status==='Ausstieg ausgelöst'?'bad':c.status==='Beobachten'||c.reassess?'warn':''}">${!c.day?'Daten fehlen':c.stale_daily?'Daten veraltet':c.reassess?'Halteplan prüfen':esc(actions[c.status]||c.status)}</span></summary>
      <div class="metrics scan-detail-tiles">
      ${info('Aktion',!c.day?'Daten fehlen':c.stale_daily?'Daten veraltet':c.reassess?'Halteplan prüfen':esc(actions[c.status]||c.status))}
      ${info('Warum?',esc(c.reason))}
      ${c.sign&&c.check_day&&c.end?info('Haltedauer ab Einstieg',`${c.hold_days??5} ${translate('Handelstage')}`):''}
      </div>
      ${extendedHoursView(c)}
      ${c.experimental?'<p><strong>Vorbörsen-Paper-Test</strong></p>':''}
      ${extendedPositionView(c)}
      ${c.sign?swingAiButton(c):''}
      ${c.day?`<div class="metrics scan-detail-tiles">
      ${info('Letzter bewerteter Kurs',n(c.current.price)+' USD')}
      ${c.sign?info('Einstiegstrigger',n(c.trigger)+' USD')+info('Stop in der Aktie',n(c.stop)+' USD')+
        info('Ziel in der Aktie',n(c.target)+' USD'):info('Aktie · 20 Handelstage',n(c.change)+' %')}
      </div>
      ${swingEntryCriteria(c)}
      ${c.sign&&c.check_day&&c.end?`<div class="metrics scan-detail-tiles">
        ${info('Warum diese Haltedauer?',esc(c.hold_reason||'Halteplan beim Einstieg festgelegt.'))}
        ${info('Zwischenprüfung',esc(c.check_day))}
        ${info('Spätester geplanter Ausstieg',c.hold_until?time(c.hold_until):esc(c.end))}
        </div><p>Stop oder Ziel können den Trade früher beenden.</p>`:''}
      ${c.next_check_at?`<p><strong>Nächste Prüfung</strong> · ${time(c.next_check_at)}</p>`:''}
      ${c.entry_until?`<p><strong>Einstiegsfenster spätestens bis</strong> · ${time(c.entry_until)}</p>`:''}
      ${!c.held&&c.sign?swingProductSummary(c):''}
      ${c.sign?swingAiView(c):''}
      <details data-swing-detail="${esc(c.id+(c.held?'|gehalten':''))}" ${expanded.has(c.id+(c.held?'|gehalten':''))?'open':''}>
      <summary>Indikatoren, Nachrichten und Termine</summary>
      ${c.current.ranking?`<dl class="scan-decision">${[['supports','Dafür'],['risks','Dagegen'],['missing','Fehlt noch']].map(([key,title])=>`<dt>${title}</dt><dd>${c.current.ranking[key].map(esc).join(' · ')||'–'}</dd>`).join('')}</dl>`:''}
      <div class="metrics scan-detail-tiles">
      ${info('QQQ · 20 Tage',n(c.market)+' %')}${info('Branche · 20 Tage',n(c.sector)+' %')}
      ${info('Ø Tagesspanne',n(c.atr)+' USD')}${info('Datenstand',time(c.time))}
      </div>
      ${c.indicators?`<div class="metrics scan-detail-tiles">
      ${info('Aktie · letzte 5 Handelstage',n(c.indicators.momentum_5)+' %')}
      ${info('Volumen ggü. üblich',c.indicators.volume_ratio==null?'Zu wenig Vergleichsdaten':n(c.indicators.volume_ratio)+' ×')}
      ${info('Ø Handelsspanne inkl. Kurslücken',n(c.indicators.atr_pct)+' %')}
      ${info('RSI 14',n(c.indicators.rsi_14,1))}
      ${info('SMA 50',c.indicators.sma_50==null?'–':n(c.indicators.sma_50)+' USD')}
      ${info('SMA 200',c.indicators.sma_200==null?'–':n(c.indicators.sma_200)+' USD')}
      ${info('Vorsprung gegenüber QQQ',c.indicators.relative_qqq==null?'–':n(c.indicators.relative_qqq)+' pp')}
      ${info('Größte Kurslücke seit 20 Tagen',c.indicators.max_gap==null?'–':n(c.indicators.max_gap)+' %')}
      </div>`:''}
      ${c.sign?`<p><strong>Warum diese Richtung?</strong> 20-Tage-Bewegung ${c.sign>0?'aufwärts':'abwärts'} und Schlusskurs ${c.sign>0?'über':'unter'} dem 20-Tage-Mittel (${n(c.average)} USD).
      <strong>Stärkstes Gegenargument</strong> ${esc(c.counterargument)}</p>`:''}
      ${c.sign?`<div class="metrics scan-detail-tiles">
      ${info(c.sign>0?'Zu spät oberhalb':'Zu spät unterhalb',n(c.late)+' USD')}
      </div>`:''}
      ${c.held && c.check_day?`<p>Zwischenprüfung am dritten Handelstag (${esc(c.check_day)}).
      ${c.exit?`Ausstieg ${time(c.exit.time)} · ${n(c.exit.price)} USD.`:''}</p>`:''}
      <p>Earnings ${c.earnings?swingSource(c.earnings):c.earnings_checked_at
        ?'Datum unbekannt · im Haltefenster kein Termin in der Anbieterantwort vom '+time(c.earnings_checked_at):'unbekannt'}.</p>
      <p>${c.news_checked_at?'SEC EDGAR · Letzter belegter Nachrichtenabruf · '+time(c.news_checked_at):
        c.newsroom_at?'SEC-Abruf fehlt.':'Kein erfolgreicher Nachrichtenabruf für diese Aktie belegt.'}
        ${c.newsroom_at?' · '+esc(c.newsroom)+' · '+time(c.newsroom_at):''}</p>
      ${[...c.events,...c.news].map(e=>`<p>${swingSource(e)}</p>${e.impact?`<p><strong>${esc(e.impact)}</strong> · ${esc(e.impact_reason)}</p>`:''}${e.contribution?`<p>${esc(e.contribution)}</p>`:''}${modelReview(e)}`).join('')}
      ${c.headlines?.length?`<h4>Weitere aktuelle Meldungen zum Basiswert</h4>
      <ul>${c.headlines.map(e=>`<li>${swingSource(e)}</li>`).join('')}</ul>`:''}
      ${c.previous?`<p>Seit der letzten Bewertung: ${Object.entries({price:'Aktie',market:'QQQ',sector:'Branche'}).filter(([k])=>c.changed[k]!=null).map(([k,label])=>label+' '+n(c.previous[k])+' → '+n(c.current[k])).join(' · ') || (Object.keys(c.changed).length?'Entscheidung oder Kontext aktualisiert.':'Keine Änderung.')}</p>`:''}
      </details>${c.held?swingPaper(c):c.sign?`<details data-swing-detail="${esc(productKey)}" ${expanded.has(productKey)?'open':''}><summary>Derivate bei Trade Republic</summary>${swingProductView(c)}</details>`:''}`:`<p>Gespeicherte Sitzungen: ${c.count}.</p>`}</details></article>`;
    }).join('')}</div>
    <details class="panel"><summary>Vorbörsen-Paper-Test</summary>${premarketPaperView(swingState.premarket_paper||[],swingState.hours?.premarket)}</details>
    <details class="panel"><summary>Offiziellen Termin ergänzen</summary><form class="form-grid" data-scan-form="swing-event">
      <label>Aktie<select name="symbol"><option value="*">Gesamtmarkt</option>${Object.keys(available).map(s=>`<option>${esc(s)}</option>`).join('')}</select></label>
      <label>Art<select name="kind"><option>Makro</option><option>Earnings</option><option>Branche</option></select></label>
      <label>Datum<input name="day" type="date" required></label>
      <label>Titel<input name="title" maxlength="240" required></label>
      <label>Quelle<input name="source" maxlength="100" required></label>
      <label>Quelllink<input name="url" type="url" required></label>
      <label>Veröffentlicht (Berlin, falls bekannt)<input name="published" type="datetime-local"></label>
      <button>Termin im Journal speichern</button></form></details>`;
}

function matchingSwingProducts(plan) {
  const side=plan.sign>0?'Call':'Put';
  return knownProducts.filter(p=>p.symbol===plan.symbol&&p.side===side&&p.confirmed&&p.last_trade>plan.end&&p.expiry>plan.end);
}

function swingProductSummary(plan) {
  const report=swingProducts.get(plan.id);
  const saved=matchingSwingProducts(plan);
  const combined=new Map((report?.results??[]).map(p=>[p.isin,p]));
  for (const p of saved) if (!combined.has(p.isin)) combined.set(p.isin,p);
  const items=[...combined.values()].sort((a,b)=>Boolean(b.confirmed)-Boolean(a.confirmed)).slice(0,3);
  const side=plan.sign>0?'Call':'Put';
  const unavailable=report?.sources?.some(source=>source.status==='unavailable');
  return `<div class="swing-product-summary">
    ${items.length?`<ul>${items.map(p=>`<li><strong>${side}-Optionsschein · ${esc(p.wkn||p.isin)}</strong> · ${esc(p.issuer)}
      <small> · ${p.confirmed?'Persönlich in TR bestätigt':'Verfügbarkeit in TR prüfen'}</small>
      <div class="row">${button('ISIN kopieren','copy',`data-isin="${esc(p.isin)}"`)}
      ${p.url?`<a href="${esc(p.url)}" target="_blank" rel="noopener">Produkt beim Emittenten</a>`:''}</div></li>`).join('')}</ul>`:
      `<p>${esc(unavailable?'Die Produktsuche war teilweise nicht erreichbar.':report?.assessment||'Kein passender Optionsschein in TR bestätigt.')}</p>
        <p><strong>In TR suchen</strong> · ${esc(plan.symbol)} → Derivate → ${side}-Optionsschein.
        Restlaufzeit über das geplante Haltedatum hinaus und Geld-/Briefspanne prüfen.</p>`}
    <a href="https://app.traderepublic.com/" target="_blank" rel="noopener">Trade Republic öffnen</a>
    ${items.length&&report?.assessment?`<p>${esc(report.assessment)}</p>`:''}</div>`;
}

function swingIsinAi(c,isin) {
  const result=swingAiResults.get(c.id+'|'+isin);
  return button(result?.pending?'Qwen prüft …':'ISIN mit Qwen prüfen','swing-ai',
    `data-id="${esc(c.id)}" data-isin="${esc(isin)}" ${result?.pending?'disabled':''}`)+
    swingAiView(c,{embedded:true,isin});
}

function swingAiButton(c, mode='swing') {
  const result=swingAiResults.get(c.id+(c.held?'|gehalten':''));
  return button(result?.pending?'Qwen prüft …':'Mit Qwen prüfen','swing-ai',
    `data-id="${esc(c.id)}" data-ai-mode="${mode}" data-held="${Boolean(c.held)}" ${result?.pending?'disabled':''}`);
}

function staleSwingReview(c,result) {
  const report=swingProducts.get(c.id);
  if (result.quote_observed&&Date.now()-Date.parse(result.quote_observed)>300000) return 'quote';
  const staleContext=c.ai_context&&result.ai_context!==c.ai_context;
  const staleProduct=result.product_assessed_at&&report?.assessed_at&&result.product_assessed_at!==report.assessed_at;
  return staleContext||staleProduct?'context':'';
}

function swingAiView(c,{embedded=false,isin}={}) {
  const result=swingAiResults.get(c.id+(isin?'|'+isin:c.held?'|gehalten':''));
  if (!result) return '';
  const stale=staleSwingReview(c,result);
  if (result.model&&stale) {
    return `<p role="status"><strong>Qwen-Einschätzung veraltet.</strong> ${stale==='quote'?
      'Der verwendete Produktkurs ist älter als fünf Minuten.':'Die Entscheidungsgrundlage hat sich geändert.'}
      ${isin?'Prüfe die ISIN mit aktuellen Daten erneut.':
        (c.held&&!c.reassess)||(!c.held&&!['Beobachten','Einstiegsbedingung erfüllt'].includes(c.status))?'Starte die Qwen-Prüfung erneut.':
        'Die Einschätzung wird bei laufendem Swing-Scan aktualisiert.'}</p>`;
  }
  const content=`${embedded?'':'<h4>Lokale Qwen-Prüfung</h4>'}
    <p>${isin?'Qwen prüft diese ISIN anhand von Produktkosten, Terminen und Nachrichten zum Basiswert.':'Die Handelsregel entscheidet über den Einstieg. Qwen ordnet die Belege ein.'}</p>
    ${isin&&result.entry_open===false?`<p><strong>Aktuell kein Einstiegssignal.</strong> ${esc(result.entry_reason)}</p>`:''}
    ${result.model&&isin&&!result.product_ready?`<p><strong>${result.tr_costs?
      'Handelskosten berechnet. Ob das Kursziel des Basiswerts dafür ausreicht, bleibt offen.':
      'Produktprüfung offen. Prüfe TR-Handelbarkeit, aktuelle Kurse und Spielraum nach Kosten.'}</strong></p>`:''}
    ${result.pending?'<p role="status">Qwen prüft das Setup …</p>':''}
    ${result.tr_costs?`<div class="metrics scan-detail-tiles">
      ${info('Beobachteter TR-Kurs',`Geld ${n(result.tr_costs.quote.bid,4)} € · Brief ${n(result.tr_costs.quote.ask,4)} €`)}
      ${info('Spread und beide Gebühren',`${n(result.tr_costs.cost)} € · ${result.tr_costs.units} ${translate('Stück')}`)}
      ${info('Geldkurs für Kostendeckung',n(result.tr_costs.break_even_bid,6)+' €')}
      </div><p>Beobachtet (Berlin) · ${time(result.tr_costs.quote.observed)}</p>`:''}
    ${result.factor_estimate?`<div class="metrics scan-detail-tiles">
      ${info('Basiswert bis Kostendeckung im Modell',n(result.factor_estimate.break_even_move_pct)+' %')}
      ${info('Ergebnis am Kursziel im Modell',n(result.factor_estimate.target_pnl)+' €')}
      </div><p>Modell über ${result.factor_estimate.days} Handelstage mit gleichmäßigen Tagesbewegungen. Anpassungsschwellen und laufende Produktkosten fehlen.</p>`:''}
    ${result?.error?`<p role="status">${esc(result.error)}</p>`:result?.model?`
      <p><small>${esc(result.model)} · Datenstand ${time(result.as_of)}</small></p>
      ${result.product_notes?.length?`<ul>${result.product_notes.map(note=>`<li>${esc(note)}</li>`).join('')}</ul>`:''}
      ${aiEvidence(result)}`:''}
    `;
  return embedded?content:`<section class="panel">${content}</section>`;
}

function aiEvidence(result) {
  const withSource=text=>{
    const url=result.sources?.[text];
    return /^https:\/\//i.test(url||'')
      ?`${esc(text)} <a href="${esc(url)}" target="_blank" rel="noopener">Quelle</a>`:esc(text);
  };
  return `${result.assessment?`<p><strong>Qwens Einschätzung · ${esc(result.assessment)}</strong></p>`:''}
    <dl class="scan-decision">${[['supports','Dafür'],['risks','Dagegen'],['missing','Fehlt noch']].map(([key,label])=>
      `<dt>${label}</dt><dd>${result[key].length?result[key].map(withSource).join(' · '):'–'}</dd>`).join('')}</dl>`;
}

async function loadSwingProducts(id,data,automatic=false) {
  if (swingProductSearches.get(id)?.pending) return;
  swingProductSearches.set(id,{pending:true});
  if (!automatic) render();
  try {
    swingProducts.set(id,{...await api('swing-products',{...data,id,automatic}),automatic});
    swingProductSearches.set(id,{});
  } catch(error) {
    swingProductSearches.set(id,{error:error.message});
  }
  if (section==='swing'&&root.querySelector('.scanner-app')) render();
}

async function findProductsForEntry() {
  if (autoProductSearchRunning||section!=='swing'||swingError||!root.querySelector('.scanner-app')) return;
  if (!swingState) return;
  const active=swingState.cards.filter(c=>!c.held&&c.status==='Einstiegsbedingung erfüllt'&&
    Date.parse(c.entry_until)>Date.now());
  const ready=[...active,...swingWatchShortlist(swingState.cards)].find(c=>!swingProductSearches.has(c.id));
  if (!ready) return;
  autoProductSearchRunning=true;
  try { await loadSwingProducts(ready.id,{},true); }
  finally { autoProductSearchRunning=false; }
  queueMicrotask(findProductsForEntry);
}

async function checkSetupAi(id,held,mode,isin,tr_quote,automatic=false) {
  const key=id+(isin?'|'+isin:held?'|gehalten':'');
  const context=mode!=='intraday'?swingState?.cards.find(c=>c.id===id&&Boolean(c.held)===held)?.ai_context:undefined;
  const productReport=isin?swingProducts.get(id)?.assessed_at:undefined;
  swingAiResults.set(key,{pending:true});
  render();
  try { swingAiResults.set(key,{...await api('swing-ai',{id,held,mode,isin,tr_quote,automatic}),
    attempted_context:context,attempted_product_report:productReport}); }
  catch(error) { swingAiResults.set(key,{error:error.message,attempted_context:context,attempted_product_report:productReport}); }
  if ((section==='swing'||section==='live')&&root.querySelector('.scanner-app')) render();
}

async function reviewWatching() {
  if (autoReviewRunning || !root.querySelector('.scanner-app') ||
      [...swingAiResults.values()].some(r=>r.pending)) return;
  const intraday=section==='live';
  const records=intraday?(failed?[]:state?.plans):(section==='swing'&&!swingError?swingState?.cards:[]);
  const heldReview=!intraday&&records?.find(p=>{
    const result=swingAiResults.get(p.id+'|gehalten');
    return p.held&&p.reassess&&(!result||(result.ai_context!==p.ai_context&&result.attempted_context!==p.ai_context));
  });
  const productEntry=!intraday&&records?.find(p=>{
    if (p.held||p.status!=='Einstiegsbedingung erfüllt'||!(Date.parse(p.entry_until)>Date.now())) return false;
    const report=swingProducts.get(p.id);
    const first=report?.results?.[0];
    if (!first) return false;
    const result=swingAiResults.get(p.id+'|'+first.isin);
    return !result||((result.ai_context!==p.ai_context||result.product_assessed_at!==report.assessed_at)&&
      (result.attempted_context!==p.ai_context||result.attempted_product_report!==report.assessed_at));
  });
  const pending=records?.filter(p=>{
    const result=swingAiResults.get(p.id);
    return !p.held&&!p.historical&&(intraday||p.sign)&&
      (!result||(!intraday&&p.ai_context&&p.ai_context!==result.ai_context&&p.ai_context!==result.attempted_context));
  });
  const watch=heldReview||productEntry||(!intraday&&pending?.find(p=>p.status==='Einstiegsbedingung erfüllt'))||
    pending?.find(p=>p.status==='Beobachten');
  if (!watch) return;
  autoReviewRunning=true;
  try { await checkSetupAi(watch.id,Boolean(watch.held),intraday?'intraday':'swing',
    watch===productEntry?swingProducts.get(watch.id).results[0].isin:undefined,undefined,watch===productEntry); }
  finally { autoReviewRunning=false; }
  queueMicrotask(reviewWatching);
}

function historyView() {
  if (replayError) return `<section class="panel"><p>Historische Kerzen konnten nicht geladen werden. ${esc(replayError)}</p>${button('Erneut laden','history')}</section>`;
  if (!replay) return '<p class="panel">Historische Kerzen werden geladen …</p>';
  const p=replay;
  return `<section class="panel"><form class="inline" data-scan-form="replay"><label>Handelstag<select name="session">
    ${p.options.map(o=>`<option value="${esc(o.id)}" ${o.id===p.choice?.id?'selected':''}>${esc(o.day)} · ${o.symbol} · ${o.id===appleCallExample?'Call-Beispiel':o.example?'Put-Beispiel':o.real?'Twelve Data':'synthetischer Test'}</option>`).join('')}</select></label>
    <button class="primary">Ganzer Handelstag</button></form>
    <div class="row"><p>${p.step} / ${p.total} Kerzen · ${time(p.now)}</p>${button('Nächste Kerze','next',p.step>=p.total?'disabled':'')}
    ${button('Zum nächsten Ausstieg','advance',p.step>=p.total?'disabled':'')}
    ${button('Schritt für Schritt starten','start',p.step<=1?'disabled':'')}</div>
    <p class="muted">${p.step===p.total?(p.complete?'Der ganze Handelstag ist im Chart.':'Der Chart zeigt alle gespeicherten Kerzen dieses Tages.'):'Du spielst den Tag gerade Kerze für Kerze ab.'}
    Reguläres Ende ${time(p.scheduled_close)}.</p>
    <div class="scan-replay-chart"><canvas class="chart scanner-chart" aria-label="Historische Fünf-Minuten-Kerzen"></canvas></div>
    ${p.plans.map(plan=>`<article class="signal ${plan.side==='Put'?'put':''}"><h3>${esc(plan.symbol)} · ${esc(plan.side)} · ${esc(plan.status)}</h3>${decisionSummary(plan,true)}${evaluation(plan,true)}${planSummary(plan)}${checks(plan)}</article>`).join('')}</section>
    ${variantReport()}`;
}

function draw(container) {
  const canvas=container.querySelector('canvas');
  if (!canvas?.clientWidth) return;
  const plan=section==='history'?replay.plans.find(p=>p.entry)||replay.plans[0]:state.plans.find(p=>p.id===canvas.dataset.chartId);
  const bars=(section==='history'?replay.bars:plan?.tracked_series||state.series[plan?.symbol])?.slice(-78);
  if (!bars?.length) return;
  const w=canvas.clientWidth,h=canvas.clientHeight,d=devicePixelRatio;
  canvas.width=w*d; canvas.height=h*d;
  const ctx=canvas.getContext('2d');ctx.scale(d,d);
  const lines=plan?[[plan.line,'#b4d2ff','Marke'],[plan.trigger,'#efdc88','Trigger'],[plan.stop,'#ff9a91','Stop'],[plan.target,'#91e6ab','Ziel']]:[];
  const min=Math.min(...bars.map(b=>b.low),...lines.map(l=>l[0]));
  const max=Math.max(...bars.map(b=>b.high),...lines.map(l=>l[0]));
  const y=v=>14+(max-v)/(max-min||1)*(h-35);
  const space=(w-84)/bars.length;
  ctx.font='10px system-ui';
  for (const [v,color,text] of lines) {
    ctx.strokeStyle=color;ctx.fillStyle=color;ctx.setLineDash([4,3]);ctx.beginPath();
    ctx.moveTo(0,y(v));ctx.lineTo(w-70,y(v));ctx.stroke();ctx.fillText(translate(text)+' '+n(v),w-68,y(v)+3);
  }
  ctx.setLineDash([]);
  bars.forEach((bar,i)=>{
    const x=5+(i+.5)*space,c=bar.close>=bar.open?'#8edbaa':'#f59089';
    ctx.strokeStyle=c;ctx.fillStyle=c;ctx.beginPath();
    ctx.moveTo(x,y(bar.high));ctx.lineTo(x,y(bar.low));ctx.stroke();
    const body=Math.max(1,Math.min(space*.65,9));
    ctx.fillRect(x-body/2,y(Math.max(bar.open,bar.close)),body,Math.max(1,Math.abs(y(bar.open)-y(bar.close))));
  });
  const events = [[plan?.observed,plan?.line,'#b4d2ff'],[plan?.entry?.time,plan?.entry?.price,'#efdc88'],
    [plan?.exit?.time,plan?.exit?.price,'#ff9a91']];
  for (const [at,price,color] of events) {
    const index=bars.findIndex(bar=>bar.end===at);
    if (index<0 || price==null) continue;
    ctx.fillStyle=color;ctx.beginPath();ctx.arc(5+(index+.5)*space,y(price),4,0,2*Math.PI);ctx.fill();
  }
}

async function playback(body={}) {
  replay=await api('scanner-replay',body);
  render();
}

async function loadProducts(id) {
  products.set(id,{status:'loading'});render();
  try {
    products.set(id,await api('scanner-products',{id,min_days:14,max_days:120,distance:10}));
  } catch {
    products.set(id,{status:'unavailable'});
  }
  if (root.querySelector('.scanner-app')) render();
}

document.addEventListener('click',async event=>{
  const b=event.target.closest('[data-scan]');
  if (!b) return;
  const action=b.dataset.scan;
  try {
    if (section==='guide'&&['live','swing','guide-apple'].includes(action)) {
      document.querySelector('[data-tab="scanner"]').click();
    }
    if (action==='live'||action==='settings') {section=action;render();if(!state) await refresh();}
    if (action==='guide'||action==='guide-alarms'||action==='guide-qwen') {
      if (section!=='guide') document.querySelector('[data-tab="guide"]').click();
      if (action==='guide-alarms') {
        const details=root.querySelector('#guide-alarms');
        details.open=true;
        details.querySelector('summary').focus();
      } else if (action==='guide-qwen') {
        const heading=root.querySelector('#guide-qwen-title');
        heading.focus();
        heading.scrollIntoView({block:'start'});
      } else {
        root.querySelector('#scanner-handbook-title').focus();
      }
    }
    if (action==='alarm-plan') {
      if (section==='instrument-settings') document.querySelector('[data-tab="scanner"]').click();
      const card=root.querySelector(`[data-alarm-plan="${CSS.escape(b.dataset.id)}"]`);
      const disclosure=card?.querySelector('[data-swing-card]');
      if (disclosure) disclosure.open=true;
      if (b.hasAttribute('data-open-products')) {
        const products=card?.querySelector(`[data-swing-detail="${CSS.escape(b.dataset.id+'|produkte')}"]`);
        if (products) products.open=true;
      }
      card?.focus();
      card?.scrollIntoView({block:'start'});
    }
    if (action==='refresh') await refresh();
    if (action==='instrument-refresh') await refreshSwing();
    if (action==='lookup-wkn') {
      const form=b.form, output=form.closest('details').querySelector('[data-wkn-status]');
      b.disabled=true;
      try {
        const match=await api('scanner-wkn',{wkn:form.elements.wkn.value});
        if (match.verified) {
          for (const key of ['isin','symbol','side','kind']) form.elements[key].value=match[key];
          syncInstrumentDirection(form);
          output.textContent=translate('Produkt gefunden. Prüfe die Angaben und klicke auf ISIN beobachten.');
        } else {
          form.elements.isin.value='';
          output.textContent=`${match.isin} · ${translate('Berechnete deutsche ISIN. Prüfe sie in Trade Republic und füge die bestätigte ISIN ein.')}`;
        }
      } catch(error) {output.textContent=translate(error.message);}
      finally {b.disabled=false;}
    }
    if (action==='remove-instrument') {
      await api('scanner-instrument',{isin:b.dataset.isin,remove:true});
      await refreshSwing();
    }
    if (action==='swing-report') {swingReport=await api('swing-report');render();}
    if (action==='swing-ai') {
      await checkSetupAi(b.dataset.id,b.dataset.held==='true',b.dataset.aiMode,b.dataset.isin);
    }
    if (action==='swing'||action==='swing-refresh') {section='swing';render();await refreshSwing();}
    if (action==='history'||action==='guide-apple') {
      section='history';
      replayError='';
      status.textContent='';
      render();
      const comparison=api('scanner-report').catch(()=>null);
      try { await playback(action==='guide-apple'?{session:appleCallExample,step:7}:{full:true}); }
      catch(error) { replayError=error.message; if(section==='history') render(); }
      report=await comparison;
      if(section==='history') render();
    }
    if (action==='next') await playback({session:replay.choice.id,step:replay.step+1});
    if (action==='advance') await playback({session:replay.choice.id,step:replay.step+1,next_exit:true});
    if (action==='start') await playback({session:replay.choice.id,step:1});
    if (action==='copy') {await navigator.clipboard.writeText(b.dataset.isin);status.textContent=b.dataset.isin+' kopiert.';}
    if (action==='products') await loadProducts(b.dataset.id);
    if (action==='product-type') {productTypes.set(b.dataset.id,b.dataset.kind);render();}
  } catch(error) {status.textContent=error.message;}
});

function localQuoteTime(value) {
  const display=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Berlin',year:'numeric',month:'2-digit',day:'2-digit',
    hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});
  const local=value.length===16?value+':00':value;
  const utc=Date.parse(local+'Z');
  const matches=[1,2].map(hours=>new Date(utc-hours*3600000))
    .filter(candidate=>display.format(candidate).replace(' ','T')===local);
  if (matches.length!==1) throw Error('Ungültige oder mehrdeutige Zeit in Europe/Berlin.');
  return matches[0].toISOString();
}

document.addEventListener('submit',async event=>{
  const form=event.target;
  const action=form.dataset.scanForm;
  if (!action) return;
  event.preventDefault();
  const input=new FormData(form), data=Object.fromEntries(input);
  try {
    if (action==='replay') return await playback({...data,full:true});
    if (action==='swing-tr-quote') {
      return await checkSetupAi(form.dataset.id,false,'swing',form.dataset.isin,
        {...data,observed:localQuoteTime(data.observed),confirmed:input.has('confirmed')});
    }
    if (action==='swing-products') return await loadSwingProducts(form.dataset.id,data);
    if (action==='swing-paper') {
      if (form.dataset.phase==='entry' && !input.has('contract_checked')) throw Error('Bitte Basiswert und Richtung der ISIN in TR prüfen.');
      await api('scanner-paper',{...data,setup:form.dataset.id,phase:form.dataset.phase,observed:localQuoteTime(data.observed)});
      status.textContent='Beobachteter Paper-Quote gespeichert.';
      return await refreshSwing();
    }
    if (action==='swing-event') {
      if (data.published) data.published=localQuoteTime(data.published);
      await api('swing-event',data);
      status.textContent='Termin mit Quelle gespeichert.';
      return await refreshSwing();
    }
    if (action==='settings'||action==='watch') {
      data.symbols=input.getAll('symbols');data.watch_only=input.has('watch_only');data.require_volume=input.has('require_volume');
    }
    if (action==='mark') data.id=form.dataset.id;
    if (action==='paper') {
      data.setup=form.dataset.id; data.phase=form.dataset.phase;
      data.observed=localQuoteTime(data.observed);
    }
    await api('scanner-'+(action==='settings'?'config':action),data);
    if (action==='instrument') {
      form.reset();syncInstrumentDirection(form);form.closest('details').open=false;
      status.textContent='Gespeichert.';
      return await refreshSwing();
    }
    status.textContent='Gespeichert.';
    await refresh();
  } catch(error) {status.textContent=error.message;}
});

document.addEventListener('change', async event=>{
  const field=event.target;
  if (field.matches('[data-scan-form=instrument] select[name=kind]')) {
    syncInstrumentDirection(field.form);
    return;
  }
  if (field.matches('[data-scan-refresh]')) {
    refreshSeconds=Number(field.value);
    try { localStorage.setItem(refreshKey,String(refreshSeconds)); }
    catch { /* The selection still applies for this visit. */ }
    scheduleRefresh();
    field.blur();
    return;
  }
  if (!field.matches('[data-scan-form=replay] select[name=session]')) return;
  try { await playback({session:field.value,full:true}); }
  catch(error) { status.textContent=error.message; }
});
