/* Abi-Stand page. The server computes every rule (app/rules.py, app/grades.py); this file only
   shows what /api/me says, and each change answers with the whole new state.
   Addresses: #start, #faecher, #fach/<key>, #einbringung, #pruefungen, #konto; #regeln is public. */
'use strict';

const TERMS = ['11.I', '11.II', '12.I', '12.II'];
const SUBJECTS = [['de', 'Deutsch'], ['ma', 'Mathematik'], ['en', 'Englisch'], ['sk', 'Slowakisch'], ['bi', 'Biologie'],
  ['ph', 'Physik'], ['ge', 'Geschichte'], ['wi', 'Wirtschaft'], ['et', 'Ethik'], ['ku', 'Musik/Kunst'], ['sp', 'Sport']];
const NAME = Object.fromEntries(SUBJECTS);
const FIELD = { de: 'I', ma: 'III', en: 'I', bi: 'III', ph: 'III', ge: 'II', wi: 'II', ku: 'I' };
const SLOTS = [['de'], ['ma', 'en'], ['ma', 'en', 'bi', 'ph', 'ge'],
  ['de', 'ma', 'en', 'bi', 'ph', 'ge', 'wi', 'et', 'ku'], ['de', 'ma', 'en', 'bi', 'ph', 'ge', 'wi', 'et', 'ku']];
const SLOT_KIND = ['schriftlich', 'schriftlich', 'schriftlich', 'mündlich', 'Präsentation'];
const SLOT_RULE = ['Deutsch, fest', 'Mathematik oder Englisch', 'Mathe, Englisch, Biologie, Physik oder Geschichte',
  'frei, Wirtschaft und Ethik nur hier', 'frei, Wirtschaft und Ethik nur hier'];
const RULE = { de: 'alle 4 zählen', ma: 'alle 4 zählen', en: 'Fremdsprache', sk: 'Fremdsprache', bi: 'Naturwiss.', ph: 'Naturwiss.',
  ge: 'Gesellschaftswiss., mind. 2', wi: 'Gesellschaftswiss.', et: 'Gesellschaftswiss.', ku: 'mind. 2', sp: 'höchstens 3' };
const CHECKS = {
  no_zero: 'Keine 00 unter den 36', max_7_under: 'Höchstens 7 Unterkurse (unter 05)', sum_180: 'Mindestens 180 Rohpunkte, also E I ab 200',
  three_of_five: '3 von 5 Prüfungen ab 05, eine davon Deutsch, Mathe oder Englisch', sum_25: 'Prüfungen zusammen mindestens 25, also E II ab 100',
  eI_200: 'E I mindestens 200', eII_100: 'E II mindestens 100', E_300: 'Gesamt mindestens 300',
};
const EXAM_ERR = {
  duplicate_subject: 'Ein Fach ist zweimal gewählt.', slot1_de: 'Prüfung 1 ist immer Deutsch.',
  field_I: 'Aufgabenfeld I fehlt (Deutsch, Englisch, Musik/Kunst).', field_II: 'Aufgabenfeld II fehlt (Geschichte oder Wirtschaft).',
  field_III: 'Aufgabenfeld III fehlt (Mathe, Biologie oder Physik).',
};
const RULES_TEXT = [
  ['Punkte statt Noten', 'Ab Klasse 11 gibt es 0 bis 15 Punkte. 15 bis 13 ist sehr gut, 12 bis 10 gut, 9 bis 7 befriedigend, 6 bis 4 ausreichend, 3 bis 1 mangelhaft, 0 ungenügend. Ab 05 ist bestanden, 04 und weniger ist ein Unterkurs.'],
  ['Die Halbjahresnote', 'Pro Fach und Halbjahr eine Note: etwa zur Hälfte Klausuren, zur Hälfte sonstige Mitarbeit. Abi-Stand rechnet mit den Gewichten, die der Lehrer in EduPage eingestellt hat, und rundet wie EduPage ab ,5 auf. Sobald das Zeugnis da ist, trägst du die echte Note ein; sie gilt dann.'],
  ['E I: 36 von 44 Halbjahren', '11 Fächer mal 4 Halbjahre sind 44 Ergebnisse, 36 davon zählen. Pflicht: Deutsch und Mathe je 4, eine Fremdsprache 4 (Englisch oder Slowakisch), Naturwissenschaften 4, Gesellschaftswissenschaften 4 mit mindestens 2 Geschichte, Musik/Kunst 2, jedes Prüfungsfach 4, Sport höchstens 3. Fremdsprachen und Naturwissenschaften zusammen mindestens 12. Ein Fach, das zählt, immer mit mindestens 2 Halbjahren. E I ist die Summe mal 10/9, höchstens 600, mindestens 200.'],
  ['Slowakisch', 'Slowakisch ist eines der 11 Fächer: es zählt bei den 36 Halbjahren mit wie jedes andere Fach und kann die Fremdsprache sein, die alle 4 Halbjahre zählt. Eine DIA-Prüfung ist es nicht. Die slowakische Maturita legt jeder zusätzlich ab; sie zählt fürs DIA 0 Punkte.'],
  ['E II: die 5 Prüfungen', '3 schriftlich, 1 mündlich, 1 Präsentation. Prüfung 1 ist Deutsch, Prüfung 2 Mathe oder Englisch, Prüfung 3 Mathe, Englisch, Biologie, Physik oder Geschichte. Alle drei Aufgabenfelder müssen vorkommen. Wirtschaft und Ethik nur als Prüfung 4 oder 5, Ethik nur mit Genehmigung für die Schule, Sport nie. Jede Prüfung zählt mal 4, zusammen höchstens 300, mindestens 100.'],
  ['Die Abiturnote', 'E I plus E II, höchstens 900. Ab 823 Punkten 1,0, jede Zehntelnote 18 Punkte weniger: 643 ist 2,0, 463 ist 3,0, 300 ist 4,0. Unter 300 nicht bestanden. E I und E II müssen jeweils für sich reichen.'],
  ['Bedingungen', 'Unter den 36 keine 00 und höchstens 7 unter 05. In den Prüfungen mindestens 3 von 5 ab 05, darunter Deutsch, Mathe oder Englisch. Eine 00 in irgendeinem Halbjahr eines Prüfungsfachs bedeutet: keine Zulassung.'],
  ['Was die Prognose annimmt', 'Für Halbjahre ohne Noten nimmt Abi-Stand deinen bisherigen Schnitt im Fach an, sonst deinen Gesamtschnitt. Für offene Prüfungen das, was du unter Prüfungen einstellst. Die Prognose ist eine Rechnung, keine Zusage der Schule.'],
];
const ICON = {
  ok: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
  no: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',
  warn: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 8v5M12 17h.01"/></svg>',
  dot: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 12h.01"/></svg>',
  back: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>',
};

let S = null, term = null, busy = false;
const $ = s => document.querySelector(s);
const h = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const f1 = x => (x === null || x === undefined || isNaN(x)) ? '–' : (Math.round(x * 10) / 10).toFixed(1).replace('.', ',');
const fG = g => g === null || g === undefined ? 'nicht bestanden' : g.toFixed(1).replace('.', ',');
const fDate = iso => { if (!iso) return ''; const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleDateString('de-DE', { day: 'numeric', month: 'numeric', year: 'numeric' }); };
const fWhen = iso => { if (!iso) return ''; const d = new Date(iso); if (isNaN(d)) return iso;
  const today = new Date(); const same = d.toDateString() === today.toDateString();
  const t = d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
  return same ? 'heute ' + t : fDate(iso) + ' ' + t; };
const cell = (k, t) => S.cells[k + '|' + t];
const examKeys = () => S.settings.exam.map(e => e.subject);

/* ---------- talking to the server ---------- */
async function api(method, url, body) {
  const r = await fetch(url, { method, headers: body !== undefined ? { 'content-type': 'application/json' } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined, credentials: 'same-origin' });
  if (r.status === 204) return null;
  let data = null;
  try { data = await r.json(); } catch (e) { /* not JSON */ }
  if (!r.ok) { const err = new Error((data && (data.error || data.detail)) || `Fehler ${r.status}`); err.status = r.status; err.data = data; throw err; }
  return data;
}
async function change(method, url, body) {
  if (busy) return;
  busy = true;
  try { S = await api(method, url, body); render(); }
  catch (e) { if (e.status === 401) return signedOut(); toast(e.message); render(); }
  finally { busy = false; }
}
let toastTimer = 0;
function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.add('on');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('on'), 3200);
}
function confirmDlg(title, text, yes) {
  return new Promise(resolve => {
    const d = $('#confirmDlg');
    $('#confirmHead').textContent = title; $('#confirmText').textContent = text; $('#confirmYes').textContent = yes;
    d.onclose = () => resolve(d.returnValue === 'yes');
    d.returnValue = ''; d.showModal();
  });
}

/* ---------- boot, signed in or out ---------- */
function applyTheme() {
  let t = null;
  try { t = localStorage.getItem('abi.theme'); } catch (e) { /* private mode */ }
  if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
}
function fillRules() {
  for (const host of document.querySelectorAll('[data-rules]'))
    host.innerHTML = RULES_TEXT.map(([t, p]) => `<details><summary>${h(t)}</summary><p>${h(p)}</p></details>`).join('');
}
async function boot() {
  applyTheme(); fillRules();
  try { S = await api('GET', '/api/me'); signedIn(); }
  catch (e) { if (e.status === 401) signedOut(); else { $('#boot').textContent = 'Der Server ist gerade nicht erreichbar. Lade die Seite gleich nochmal.'; return; } }
  $('#boot').hidden = true;
}
function signedOut() {
  S = null;
  $('#app').hidden = true; $('#public').hidden = false; $('#boot').hidden = true;
  $('.skip').setAttribute('href', '#main');
  document.title = 'Abi-Stand · DIA-Noten aus EduPage';
}
function signedIn() {
  $('#public').hidden = true; $('#app').hidden = false;
  $('.skip').setAttribute('href', '#view');
  if (!/^#(start|faecher|fach\/\w+|einbringung|pruefungen|konto)$/.test(location.hash)) history.replaceState(null, '', '#start');
  render();
}
$('#signinForm').addEventListener('submit', async ev => {
  ev.preventDefault();
  const f = new FormData(ev.target), err = $('#signinError'), btn = $('#signinBtn');
  if (!f.get('username') || !f.get('password')) { err.textContent = 'Bitte E-Mail oder Benutzername und Passwort eingeben.'; err.hidden = false; return; }
  err.hidden = true; btn.disabled = true; btn.textContent = 'EduPage wird gelesen …';
  try {
    S = await api('POST', '/api/session', { username: f.get('username'), password: f.get('password'), school: f.get('school') || '' });
    ev.target.reset();
    history.replaceState(null, '', '#start');
    signedIn();
  } catch (e) { err.textContent = e.message; err.hidden = false; }
  finally { btn.disabled = false; btn.textContent = 'Anmelden und Noten holen'; }
});
addEventListener('hashchange', () => { if (S) { term = null; render(); $('#view').focus({ preventScroll: true }); scrollTo(0, 0); } });

/* ---------- the frame ---------- */
function route() {
  const m = location.hash.match(/^#(\w+)(?:\/(\w+))?/);
  const view = m ? m[1] : 'start';
  return { view: view === 'fach' && NAME[m[2]] ? 'fach' : ['start', 'faecher', 'einbringung', 'pruefungen', 'konto'].includes(view) ? view : 'start', key: m && m[2] };
}
function render() {
  if (!S) return;
  const r = route();
  for (const a of document.querySelectorAll('.tabs a')) {
    const here = a.getAttribute('href').slice(1) === r.view || (r.view === 'fach' && a.getAttribute('href') === '#faecher');
    if (here) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  }
  const acc = S.account, st = $('#syncState');
  st.className = 'sync-state' + (acc.running ? '' : !acc.syncOn ? ' off' : acc.lastError ? ' warn' : '');
  st.querySelector('.txt').textContent = acc.running ? 'EduPage wird gelesen …' : !acc.syncOn ? 'Täglicher Abruf aus'
    : acc.lastError ? 'Letzter Abruf ging nicht' : acc.lastSync ? 'EduPage ' + fWhen(acc.lastSync) : 'Noch nicht abgerufen';
  st.setAttribute('aria-label', 'Abruf: ' + st.querySelector('.txt').textContent);
  const views = { start: vStart, faecher: vSubjects, fach: () => vSubject(r.key), einbringung: vEin, pruefungen: vExams, konto: vAccount };
  $('#view').innerHTML = views[r.view]();
  for (const el of document.querySelectorAll('[data-w]')) el.style.width = el.dataset.w + '%';
  const titles = { start: 'Übersicht', faecher: 'Fächer', fach: NAME[r.key], einbringung: 'Einbringung', pruefungen: 'Prüfungen', konto: 'Konto' };
  document.title = titles[r.view] + ' · Abi-Stand';
}
function check(ok, label, extra) {
  const cls = ok === true ? 'ok' : ok === false ? 'no' : ok === 'info' ? 'info' : 'warn';
  return `<div class="check ${cls}">${ICON[cls === 'info' ? 'dot' : cls]}<span>${h(label)}</span><span class="v">${extra === undefined ? '' : h(extra)}</span></div>`;
}
function tile(c) {
  if (!c || c.value === null) return '<span class="pt none" aria-label="keine Note">–</span>';
  const cls = c.kind === 'final' || c.kind === 'expected' ? 'own' : c.flags ? 'unclear' : '';
  return `<span class="pt ${cls}${c.value < 5 ? ' low' : ''}">${c.value}</span>`;
}
function gradeTile(g) {
  const cls = g.ignored || g.points === null ? 'none' : g.isManual || g.edited ? 'own' : g.flag ? 'unclear' : '';
  return `<span class="pt ${cls}">${h(g.value)}</span>`;
}
function syncNotice() {
  const a = S.account;
  if (a.running) return '';
  if (!a.syncOn) return `<div class="notice info"><p>Der tägliche Abruf aus EduPage ist aus. ${a.lastError ? h(a.lastError) : ''}</p><button class="btn sm" data-do="relogin">Neu anmelden</button></div>`;
  if (a.lastError) return `<div class="notice warn"><p>Letzter Abruf ${h(fWhen(a.lastTry))}: ${h(a.lastError)}</p><button class="btn sm" data-do="sync">Nochmal versuchen</button></div>`;
  return '';
}

/* ---------- Übersicht ---------- */
function vStart() {
  const tot = S.tot, ein = S.ein, has = S.overall !== null;
  const yearAsk = S.settings.abiturConfirmed ? '' : `<div class="notice info"><p>In welchem Jahr machst du Abitur? Davon hängt ab, welche Halbjahre 11.I bis 12.II sind.</p>
    <select class="btn sm" data-abitur aria-label="Abiturjahr">${[2027, 2028, 2029, 2030].map(y => `<option${y === S.settings.abitur ? ' selected' : ''}>${y}</option>`).join('')}</select>
    <button class="btn primary sm" data-do="abitur-ok">Stimmt</button></div>`;
  let hero;
  if (!has) {
    hero = `<section class="panel"><p class="label">Prognose Abiturnote</p><p class="empty">Noch keine Noten aus Klasse 11 oder 12. ${S.account.syncOn ? 'Sobald sie in EduPage stehen, erscheint hier deine Prognose.' : ''}</p></section>`;
  } else {
    const eI = ein.error ? null : ein.eI, eII = S.e2.eII;
    const next = tot && tot.next ? `Für die ${fG(tot.next)} fehlen ${tot.missingForNext} Punkte.` : tot && tot.grade === 1.0 ? 'Besser geht es nicht.' : '';
    hero = `<section class="panel" aria-labelledby="fcHead">
      <p class="label" id="fcHead">Prognose Abiturnote, wenn es so weitergeht</p>
      <div class="forecast"><div class="big${tot && !tot.passed ? ' fail' : ''}">${tot ? h(fG(tot.passed ? tot.grade : null)) : '–'}</div>
        <p class="of"><b class="num">${tot ? tot.E : '–'}</b> von 900 Punkten<br>${h(next)}</p></div>
      <div class="split" aria-hidden="true"><div class="seg"><span data-w="${(eI || 0) / 6}"></span></div><div class="seg"><span data-w="${eII / 3}"></span></div>
        <div class="lab">E I, 36 Halbjahre: <b>${eI ?? '–'}</b> / 600</div><div class="lab">E II, Prüfungen: <b>${eII}</b> / 300</div></div>
      <p class="basis">${S.subjectsWithData} von ${S.totalSubjects} Fächern haben schon Noten${S.assumedCount ? `, ${S.assumedCount} Halbjahre sind angenommen` : ''}${S.e2.rows.some(r => r.assumed) ? ', die Prüfungen ebenso' : ''}.</p>
      ${ein.error && ein.error !== 'no_data' ? '<p class="error">Mit diesen Werten gibt es keine gültige Auswahl von 36 Halbjahren. Prüfe die festgelegten Kästchen unter Einbringung.</p>' : ''}
    </section>`;
  }
  const checks = [];
  if (!ein.error) for (const c of ein.checks) checks.push(check(c.ok, CHECKS[c.id], c.value));
  checks.push(check(S.examValid.ok, S.examValid.ok ? 'Prüfungsfächer passen zu den Regeln' : 'Prüfungsfächer: ' + S.examValid.errors.map(examErr).join(' ')));
  if (tot) for (const c of tot.checks) checks.push(check(c.ok, CHECKS[c.id], c.value));
  const terms = TERMS.map(t => `<div class="t"><b>${f1(S.termAvg[t])}</b><span>${t}</span></div>`).join('');
  const cutoff = Date.now() - 14 * 864e5;
  const recent = S.grades.filter(g => g.date && new Date(g.date).getTime() >= cutoff).sort((a, b) => (b.date > a.date ? 1 : -1)).slice(0, 8);
  const flagged = S.grades.filter(g => g.flag && !g.ignored);
  const notes = syncNotice() + yearAsk;
  return `${notes ? `<div class="notices">${notes}</div>` : ''}
    <div class="cols"><div class="stack">${hero}
      <section class="panel"><h2>Schnitt pro Halbjahr</h2><div class="terms4">${terms}</div></section>
      ${flagged.length ? `<section class="panel"><h2>Zu klären</h2><div class="rows">${flagged.map(g => `<button class="row" data-edit="${h(g.id)}"><span class="grow"><span class="t">${h(NAME[g.subject])} ${g.term}: „${h(g.value)}“</span><span class="s">${h(g.event)}. Keine Punktzahl von 0 bis 15: tippe, um sie einzuordnen.</span></span>${gradeTile(g)}</button>`).join('')}</div></section>` : ''}
    </div><div class="stack">
      <section class="panel"><h2>Bedingungen</h2><div class="checks">${checks.join('')}</div></section>
      <section class="panel"><h2>Neu in den letzten 14 Tagen</h2><div class="rows">${recent.length ? recent.map(g => `<button class="row" data-edit="${h(g.id)}"><span class="grow"><span class="t">${h(NAME[g.subject])}</span><span class="s">${h(g.event || '')} · ${h(fDate(g.date))}</span></span>${gradeTile(g)}</button>`).join('') : '<p class="muted">Keine neuen Noten.</p>'}</div></section>
    </div></div>`;
}
const examErr = id => EXAM_ERR[id] || (id.startsWith('zero_in_exam_') ? `${NAME[id.slice(13)]} hat eine 00, damit ist es als Prüfungsfach nicht zugelassen.`
  : id.match(/^slot(\d)_not_(\w+)$/) ? `${NAME[id.match(/_not_(\w+)$/)[1]]} geht nicht als Prüfung ${id[4]}.` : id);

/* ---------- Fächer ---------- */
function vSubjects() {
  const ex = examKeys();
  const rows = SUBJECTS.map(([k, name]) => {
    const i = ex.indexOf(k);
    const hint = i >= 0 ? `Prüfung ${i + 1}, ${SLOT_KIND[i]}` : k === 'sk' ? 'zählt mit, Maturita extra' : RULE[k];
    return `<a class="tr" href="#fach/${k}"><span class="name"><b>${h(name)}</b><span>${h(hint)}</span></span>
      ${TERMS.map(t => `<span class="c">${tile(cell(k, t))}</span>`).join('')}<span class="c avg">${f1(S.subjAvg[k])}</span></a>`;
  }).join('');
  return `<div class="page-head"><h1>Fächer</h1><span class="faint">Abitur ${S.settings.abitur}</span></div>
    <div class="table" role="table" aria-label="Halbjahresnoten aller Fächer"><div class="tr head" role="row"><span>Fach</span>${TERMS.map(t => `<span class="c">${t}</span>`).join('')}<span class="c">Ø</span></div>${rows}</div>
    <div class="legend"><span><span class="pt xs"></span>aus EduPage, vorläufig</span><span><span class="pt xs own"></span>von dir eingetragen</span><span><span class="pt xs unclear"></span>unklar</span><span><span class="pt xs none"></span>noch keine Note</span></div>`;
}

/* ---------- one Fach ---------- */
function latestTerm(k) { for (let i = 3; i >= 0; i--) if (cell(k, TERMS[i]).grades.length) return TERMS[i]; return '11.I'; }
function vSubject(k) {
  if (!term) term = latestTerm(k);
  const c = cell(k, term), est = c.est;
  const cats = {};
  for (const g of c.grades) { const n = g.category || ''; (cats[n] = cats[n] || { name: n, weight: g.catWeight, grades: [] }).grades.push(g); }
  const hasCats = Object.keys(cats).some(n => n);
  const order = Object.values(cats).sort((a, b) => (b.weight || 0) - (a.weight || 0) || (a.name ? -1 : 1));
  const catAvg = cat => { const e = est && est.categories.find(x => x.name === cat.name); return e ? e.avg : null; };
  const row = g => `<button class="row" data-edit="${h(g.id)}"><span class="grow"><span class="t">${h(g.event || 'Eigene Note')}${g.isManual ? '<span class="tag">eigene</span>' : ''}${g.edited ? '<span class="tag">geändert</span>' : ''}</span>
    <span class="s">${h(fDate(g.date))}${g.classAvg ? ' · Klassenschnitt ' + h(String(g.classAvg).replace('.', ',')) : ''}${g.ignored ? ' · zählt nicht' : ''}${hasCats && !g.category ? ' · ohne Kategorie, zählt nicht' : ''}${g.note ? ' · ' + h(g.note) : ''}</span></span>${gradeTile(g)}</button>`;
  const list = order.map(cat => `${hasCats ? `<div class="cat"><span>${h(cat.name || 'Ohne Kategorie')}${cat.weight ? ` <span class="faint">${cat.weight} %</span>` : ''}</span><span class="num">${cat.name ? f1(catAvg(cat)) : ''}</span></div>` : ''}<div class="rows">${cat.grades.map(row).join('')}</div>`).join('');
  const needs = (c.needs || []).map(n => n.need === null ? `Eine ${n.target} ist mit einer weiteren Note nicht mehr erreichbar.`
    : `Für eine ${n.target}: nächste Note${n.category ? ` in „${n.category}“` : ''} mindestens ${n.need}.`);
  const ex = examKeys().indexOf(k);
  const kind = c.kind === 'final' ? 'Zeugnis' : c.kind === 'expected' ? 'erwartet' : c.kind === 'est' ? 'voraussichtlich' : '';
  return `<a class="back" href="#faecher">${ICON.back}Alle Fächer</a>
    <div class="page-head"><h1>${h(NAME[k])}</h1><span class="faint">${ex >= 0 ? `Prüfung ${ex + 1}, alle 4 Halbjahre zählen` : h(k === 'sk' ? 'zählt bei den 36 mit, die Maturita zählt 0' : RULE[k])} · Schnitt ${f1(S.subjAvg[k])}</span></div>
    <div class="seg-ctl" role="group" aria-label="Halbjahr">${TERMS.map(t => `<button data-term="${t}" aria-pressed="${t === term}">${t}</button>`).join('')}</div>
    <div class="cols"><div class="stack">
      <section class="panel"><div class="term-head">${tile(c)}<div><p class="label">Halbjahresnote ${term}${kind ? ', ' + kind : ''}</p>
        ${est ? `<p>Gewichteter Schnitt <b class="num">${f1(est.avg)}</b>, gerundet <b class="num">${est.points}</b></p>` : '<p class="muted">Noch keine Note in diesem Halbjahr.</p>'}</div></div>
        ${est && est.uncategorized ? '<p class="faint">Noten ohne Kategorie zählen hier nicht, weil der Lehrer Kategorien mit Gewichten angelegt hat.</p>' : ''}</section>
      <section class="panel"><h2>Noten</h2>${list || '<p class="muted">Noch keine Noten in diesem Halbjahr.</p>'}
        <p><button class="btn sm" data-add="${k}">Eigene Note eintragen</button></p></section>
    </div><div class="stack">
      ${needs.length ? `<section class="panel"><h2>Was brauche ich?</h2>${needs.map(l => `<p>${h(l)}</p>`).join('')}</section>` : ''}
      <section class="panel">
        <label class="numfield"><span><b>Zeugnisnote</b><small>Wenn das Zeugnis da ist. Sie gilt dann statt der Hochrechnung.</small></span>
          <input inputmode="numeric" data-final="${k}|${term}" value="${c.final ?? ''}" placeholder="–" aria-label="Zeugnisnote ${h(NAME[k])} ${term}"></label>
        <label class="numfield"><span><b>Erwartete Note</b><small>Für ein Halbjahr ohne Noten, nur für die Prognose.</small></span>
          <input inputmode="numeric" data-expected="${k}|${term}" value="${c.expected ?? ''}" placeholder="–" aria-label="Erwartete Note ${h(NAME[k])} ${term}"></label>
      </section>
    </div></div>`;
}

/* ---------- Einbringung ---------- */
function vEin() {
  const ein = S.ein, st = S.settings, ex = examKeys();
  const picked = new Set(ein.error ? [] : ein.picked.map(p => p.subject + '|' + p.term));
  const counts = ein.error ? {} : ein.counts;
  // the 36: those of Deutsch, Mathe and the exam subjects are fixed by the rules, the rest you choose
  const mustKeys = new Set(['de', 'ma', ...ex.filter(Boolean)]);
  const must = ein.error ? 0 : ein.picked.filter(p => mustKeys.has(p.subject)).length;
  const rows = SUBJECTS.map(([k, name]) => {
    const cells = TERMS.map(t => {
      const key = k + '|' + t, c = cell(k, t), v = S.values[k] ? S.values[k][t] : null, fx = st.fixed[k] && st.fixed[k][t];
      const cls = v === null || !picked.has(key) ? 'out' : 'counts';
      const label = v === null ? '–' : c.value === null ? `(${v})` : v;
      const what = fx === true ? 'zählt, von dir festgelegt' : fx === false ? 'zählt nicht, von dir festgelegt' : picked.has(key) ? 'zählt' : 'zählt nicht';
      return `<span class="c"><button class="pt ${cls}${fx === true ? ' fix-in' : fx === false ? ' fix-out' : ''}" data-fix="${key}" aria-label="${h(name)} ${t}: ${label}, ${what}">${label}</button></span>`;
    }).join('');
    return `<div class="tr"><a class="name" href="#fach/${k}"><b>${h(name)}</b><span>${h(ex.includes(k) ? 'Prüfungsfach, alle 4' : RULE[k])} · ${counts[k] || 0} von 4</span></a>${cells}<span></span></div>`;
  }).join('');
  const bar = Array.from({ length: 36 }, (_, i) => `<i class="${ein.error ? '' : i < must ? 'm' : 'f'}"></i>`).join('');
  return `<div class="page-head"><h1>Einbringung</h1><span class="faint">36 von 44 Halbjahren zählen</span></div>
    <div class="cols"><div class="stack">
      <section class="panel">
        <div class="bar36" aria-hidden="true">${bar}</div>
        <p class="faint">Schwarz: ${must} Pflicht (Deutsch, Mathe, Prüfungsfächer). Grün: ${ein.error ? 0 : 36 - must} von dir frei gewählt.</p>
        <div class="tally"><div><b>${ein.error ? '–' : ein.sum}</b><span>Rohpunkte</span></div><div><b>${ein.error ? '–' : ein.eI}</b><span>E I von 600</span></div><div><b>${ein.error ? '–' : ein.under}</b><span>Unterkurse</span></div></div>
        <p class="muted">Abi-Stand wählt die 36 Halbjahre, die die Regeln erfüllen und am meisten bringen. Tippe ein Kästchen, um selbst zu entscheiden: zählt, zählt nicht, wieder automatisch.</p>
        ${S.assumedCount ? `<p class="faint">Zahlen in Klammern sind angenommen: ${S.assumedCount} Halbjahre ohne Note, mit deinem Schnitt im Fach.</p>` : ''}
        ${ein.error ? `<p class="error">${ein.error === 'no_data' ? 'Noch keine Noten.' : 'Mit diesen Festlegungen gibt es keine gültige Auswahl. Nimm eine zurück.'}</p>` : ''}
      </section>
      <div class="table"><div class="tr head"><span>Fach</span>${TERMS.map(t => `<span class="c">${t}</span>`).join('')}<span></span></div>${rows}</div>
      <div class="legend"><span><span class="pt xs counts"></span>zählt</span><span><span class="pt xs out"></span>zählt nicht</span><span><span class="pt xs fix-in"></span>von dir festgelegt</span></div>
    </div><div class="stack">
      <section class="panel"><h2>Bedingungen</h2><div class="checks">${ein.error ? '' : ein.checks.map(c => check(c.ok, CHECKS[c.id], c.value)).join('')}
        ${check('info', 'Fremdsprachen und Naturwissenschaften zusammen mindestens 12')}${check('info', 'Jedes Fach, das zählt, mit mindestens 2 Halbjahren')}</div></section>
    </div></div>`;
}

/* ---------- Prüfungen ---------- */
function vExams() {
  const st = S.settings, e2 = S.e2;
  const slots = st.exam.map((e, i) => {
    const row = e2.rows[i];
    const opts = SLOTS[i].map(k => `<option value="${k}"${e.subject === k ? ' selected' : ''}>${h(NAME[k])}</option>`).join('');
    const f = e.subject ? FIELD[e.subject] : null;
    return `<section class="panel slot"><div class="slot-top"><span class="n">${i + 1}</span>
        <select data-exam="${i}" aria-label="Prüfungsfach ${i + 1}">${i === 0 ? '' : '<option value="">Fach wählen</option>'}${opts}</select>
        ${f ? `<span class="fieldtag">Feld ${f}</span>` : ''}</div>
      <p class="faint">${SLOT_KIND[i]} · ${h(SLOT_RULE[i])}</p>
      <label class="numfield"><span><b>Ergebnis</b><small>${row.value !== null ? `${row.assumed ? 'angenommen ' : ''}${row.value} mal 4 = ${row.value * 4}` : 'trag es ein, sobald du es hast'}</small></span>
        <input inputmode="numeric" data-result="${i}" value="${typeof e.result === 'number' ? e.result : ''}" placeholder="–" aria-label="Ergebnis Prüfung ${i + 1}"></label>
      ${st.eII.mode === 'manual' && typeof e.result !== 'number' && e.subject ? `<label class="field"><span>Erwartet: ${(st.eII.manual || {})[e.subject] ?? 10}</span><input type="range" min="0" max="15" value="${(st.eII.manual || {})[e.subject] ?? 10}" data-slider="${e.subject}"></label>` : ''}
    </section>`;
  }).join('');
  const mat = st.maturita;
  const maturita = `<section class="panel slot"><div class="slot-top"><span class="n zero">0</span><b>Slowakisch, Maturita</b></div>
    <p class="faint">Legt jeder zusätzlich ab. Eigener slowakischer Abschluss: zählt fürs DIA 0 Punkte.</p>
    <label class="numfield"><span><b>Ergebnis</b><small>Nur für dich, ändert nichts an der Abiturnote.</small></span>
      <input inputmode="numeric" data-maturita value="${typeof mat === 'number' ? mat : ''}" placeholder="–" aria-label="Ergebnis Maturita Slowakisch"></label></section>`;
  const errs = S.examValid.errors.map(id => check(false, examErr(id))).join('');
  const caution = S.examValid.cautions.includes('et_needs_approval') ? check(null, 'Ethik als Prüfung nur, wenn die Schule dafür die Genehmigung hat. Frag nach.') : '';
  return `<div class="page-head"><h1>Prüfungen</h1><span class="faint">E II, Wahl am Anfang von Klasse 12</span></div>
    <div class="cols"><div class="stack">${slots}${maturita}</div><div class="stack">
      <section class="panel"><p class="label">${e2.rows.some(r => r.assumed) ? 'E II, mit Annahmen' : 'E II'}</p><p class="big num">${e2.eII}</p><p class="muted">von 300</p></section>
      <section class="panel"><h2>Offene Prüfungen annehmen</h2>
        <div class="seg-ctl" role="group" aria-label="Annahme">${[['avg', 'wie mein Schnitt'], ['notan', '10 Punkte'], ['manual', 'selbst']].map(([m, l]) => `<button data-mode="${m}" aria-pressed="${st.eII.mode === m}">${l}</button>`).join('')}</div>
        <div class="checks">${e2.checks.map(c => check(c.ok, CHECKS[c.id], c.value)).join('')}${errs || check(true, 'Prüfungsfächer passen zu den Regeln')}${caution}
        ${check(S.examValid.fields.length === 3, 'Aufgabenfelder I, II und III', S.examValid.fields.join(', '))}</div></section>
    </div></div>`;
}

/* ---------- Konto ---------- */
function vAccount() {
  const a = S.account;
  let theme = 'system';
  try { theme = localStorage.getItem('abi.theme') || 'system'; } catch (e) { /* private mode */ }
  const status = a.running ? 'Wird gerade gelesen …' : a.lastError ? `Letzter Versuch ${fWhen(a.lastTry)}: ${a.lastError}`
    : a.lastSync ? `Zuletzt ${fWhen(a.lastSync)}, ${a.count ?? 0} Noten` : 'Noch nicht abgerufen';
  return `<div class="page-head"><h1>Konto</h1></div>
    <div class="cols"><div class="stack">
      <section class="panel"><h2>${h(a.name)}</h2><p class="muted">EduPage-Login ${h(a.username)} · ${h(a.school)}.edupage.org</p></section>
      <section class="panel"><h2>Abruf aus EduPage</h2>
        <p>${a.syncOn ? 'Jeden Tag nach 16 Uhr holt der Server deine Noten selbst.' : 'Der tägliche Abruf ist aus. Melde dich neu an, um ihn wieder einzuschalten.'}</p>
        <p class="muted">${h(status)}</p>
        <div class="actions">${a.syncOn ? `<button class="btn primary sm" data-do="sync"${a.running ? ' disabled' : ''}>Jetzt abrufen</button><button class="btn sm" data-do="sync-off">Abruf stoppen</button>` : '<button class="btn primary sm" data-do="relogin">Neu anmelden</button>'}</div>
        ${a.syncOn ? '<p class="faint">Abruf stoppen löscht dein gespeichertes EduPage-Passwort. Deine Noten bleiben.</p>' : ''}</section>
      <section class="panel"><h2>Abiturjahr</h2>
        <label class="field"><span>Ich mache Abitur im Jahr</span><select data-abitur>${[2026, 2027, 2028, 2029, 2030, 2031].map(y => `<option${y === S.settings.abitur ? ' selected' : ''}>${y}</option>`).join('')}</select></label>
        <p class="faint">Klasse 11 beginnt im September ${S.settings.abitur - 2}.</p></section>
    </div><div class="stack">
      <section class="panel"><h2>Darstellung</h2><div class="seg-ctl" role="group" aria-label="Farben">${[['system', 'Wie das Gerät'], ['light', 'Hell'], ['dark', 'Dunkel']].map(([v, l]) => `<button data-theme="${v}" aria-pressed="${theme === v}">${l}</button>`).join('')}</div></section>
      <section class="panel"><h2>Deine Daten</h2>
        <p class="muted">Sicherung aller Noten, Korrekturen und Einstellungen als Datei.</p>
        <p><a class="btn sm" href="/api/export" download>Sicherung herunterladen</a></p></section>
      <section class="panel"><h2>Abmelden oder löschen</h2>
        <div class="actions"><button class="btn sm" data-do="logout">Abmelden</button><span class="spacer"></span><button class="btn quiet danger sm" data-do="delete">Konto löschen</button></div>
        <p class="faint">Löschen entfernt dein Konto, alle Noten und das gespeicherte Passwort sofort und endgültig.</p></section>
      <section class="panel rules"><h2>So wird gerechnet</h2><div data-rules-inline>${RULES_TEXT.map(([t, p]) => `<details><summary>${h(t)}</summary><p>${h(p)}</p></details>`).join('')}</div></section>
    </div></div>`;
}

/* ---------- the edit dialog ---------- */
function openGrade(id, addSubject) {
  const g = id ? S.grades.find(x => x.id === id) : null;
  if (id && !g) return;
  const subject = g ? g.subject : addSubject, t0 = g ? g.term : (term || '11.I'), own = g ? !!g.isManual : true;
  const cats = [...new Set(S.grades.filter(x => x.subject === subject && x.term === t0 && x.category).map(x => x.category + '|' + (x.catWeight || '')))];
  $('#gradeHead').textContent = (g ? 'Note ändern' : 'Eigene Note') + ', ' + NAME[subject];
  $('#gradeSrc').hidden = own;
  if (!own) $('#gradeSrc').textContent = `Aus EduPage: ${g.event || 'ohne Titel'}, Wert ${g.origValue}${g.category ? `, ${g.category}` : ''}. Dein Wert gilt; der aus EduPage bleibt erhalten.`;
  $('#gradeOwn').hidden = !own;
  $('#gEvent').value = g ? g.event || '' : '';
  $('#gTerm').innerHTML = TERMS.map(t => `<option${t === t0 ? ' selected' : ''}>${t}</option>`).join('');
  $('#gCat').innerHTML = '<option value="">keine</option>' + cats.map(c => { const [n, w] = c.split('|'); return `<option value="${h(c)}"${g && g.category === n ? ' selected' : ''}>${h(n)}${w ? ', ' + w + ' %' : ''}</option>`; }).join('');
  $('#gValue').value = g ? g.value : '';
  $('#gScale').value = g ? (g.ignored ? 'ignore' : g.scale || 'p15') : 'p15';
  $('#gNote').value = g ? g.note || '' : '';
  $('#gDel').hidden = !g || (!own && !g.edited);
  $('#gDel').textContent = own ? 'Löschen' : 'Zurücksetzen';
  const d = $('#gradeDlg');
  $('#gradeForm').onsubmit = ev => {
    ev.preventDefault();
    if (!$('#gValue').value.trim()) { $('#gValue').focus(); return; }
    const [cn, cw] = $('#gCat').value ? $('#gCat').value.split('|') : ['', ''];
    const body = { id: g ? g.id : '', subject, value: $('#gValue').value, scale: $('#gScale').value, note: $('#gNote').value };
    if (own) Object.assign(body, { term: $('#gTerm').value, event: $('#gEvent').value, category: cn, catWeight: cw });
    d.close(); change('POST', '/api/grade', body);
  };
  $('#gDel').onclick = async () => {
    if (own && !(await confirmDlg('Note löschen?', 'Deine eigene Note wird entfernt.', 'Löschen'))) return;
    d.close(); change('DELETE', '/api/grade/' + encodeURIComponent(g.id));
  };
  $('#gCancel').onclick = () => d.close();
  d.showModal(); $('#gValue').focus();
}

/* ---------- events ---------- */
const pts = v => { const s = String(v).trim().replace(',', '.'); if (s === '') return null; const n = Number(s); return isFinite(n) && n >= 0 && n <= 15 ? Math.round(n) : undefined; };
document.addEventListener('click', async ev => {
  const t = ev.target.closest('[data-edit],[data-add],[data-term],[data-fix],[data-mode],[data-do],[data-theme]');
  if (!t || !S || !t.closest('#app')) return;
  const d = t.dataset;
  if (d.edit) return openGrade(d.edit);
  if (d.add) return openGrade(null, d.add);
  if (d.term) { term = d.term; return render(); }
  if (d.fix) { const [subject, tm] = d.fix.split('|'); return change('POST', '/api/fixed', { subject, term: tm }); }
  if (d.mode) return change('PUT', '/api/assumption', { mode: d.mode });
  if (d.theme) { try { if (d.theme === 'system') localStorage.removeItem('abi.theme'); else localStorage.setItem('abi.theme', d.theme); } catch (e) { /* private mode */ } applyTheme(); return render(); }
  if (d.do === 'sync') return syncNow();
  if (d.do === 'abitur-ok') { const sel = document.querySelector('[data-abitur]'); return change('PUT', '/api/abitur', { year: Number(sel.value) }); }
  if (d.do === 'sync-off') { if (await confirmDlg('Täglichen Abruf stoppen?', 'Dein gespeichertes EduPage-Passwort wird gelöscht. Deine Noten bleiben hier.', 'Abruf stoppen')) change('POST', '/api/sync/off', {}); return; }
  if (d.do === 'logout' || d.do === 'relogin') { await api('DELETE', '/api/session').catch(() => {}); history.replaceState(null, '', location.pathname); return signedOut(); }
  if (d.do === 'delete') {
    if (!(await confirmDlg('Konto endgültig löschen?', 'Alle Noten, Korrekturen, Einstellungen und das gespeicherte Passwort werden sofort gelöscht. Das lässt sich nicht rückgängig machen.', 'Konto löschen'))) return;
    try { await api('DELETE', '/api/account'); history.replaceState(null, '', location.pathname); signedOut(); toast('Dein Konto ist gelöscht.'); } catch (e) { toast(e.message); }
  }
});
document.addEventListener('change', ev => {
  const t = ev.target;
  if (!S || !t.closest || !t.closest('#app')) return;
  const d = t.dataset;
  for (const which of ['final', 'expected']) {
    const key = d[which];
    if (key === undefined) continue;
    const n = pts(t.value);
    if (n === undefined) { toast('Punkte von 0 bis 15'); t.value = ''; return; }
    const [subject, tm] = key.split('|');
    return change('PUT', '/api/term', { which, subject, term: tm, value: n });
  }
  if (d.exam !== undefined) return change('PUT', '/api/exam', { slot: +d.exam, subject: t.value });
  if (d.result !== undefined) { const n = pts(t.value); if (n === undefined) { toast('Punkte von 0 bis 15'); t.value = ''; return; } return change('PUT', '/api/exam', { slot: +d.result, result: n }); }
  if (d.slider !== undefined) return change('PUT', '/api/assumption', { subject: d.slider, value: +t.value });
  if (d.maturita !== undefined) { const n = pts(t.value); if (n === undefined) { toast('Punkte von 0 bis 15'); t.value = ''; return; } return change('PUT', '/api/maturita', { value: n }); }
  if (d.abitur !== undefined && t.closest('.panel')) return change('PUT', '/api/abitur', { year: Number(t.value) });
});
async function syncNow() {
  S.account.running = true; render();
  try { S = await api('POST', '/api/sync', {}); toast(`${S.account.count ?? 0} Noten aus EduPage gelesen`); }
  catch (e) { if (e.data && e.data.cells) S = e.data; if (e.status === 401) return signedOut(); toast(e.message); }
  if (S) { S.account.running = false; render(); }
}

boot();
