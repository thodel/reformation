/*
 * Akten 1521–1532: die Aktensammlung von Steck und Tobler und die Kapitel der Berner Chronik Anshelms, nach Jahren.
 *
 * data/akten/index.json   [Nummer, ISO-Datum, Datum im Druck, Titel, zur Disputation (0/1), Datum sicher (0/1)]
 * data/akten/<jahr>.json  Nummer -> {p: Absätze, q: Überlieferung, a: Anmerkungen, s: Seiten, c: Canvas-Id bei e-rara}
 * data/akten/personen.json  Schlüssel des Personenregisters -> {n: Name, nr: Nummern}
 * data/akten/anshelm*.json  dasselbe für die Chronik (Nummer «anshelm-5-125»); anshelm-zitate.json: Nummer -> zitierte Kapitel
 * Gebaut von scripts/build_akten.py. Adressen: #/akten/1465 (ein Stück), #/akten/anshelm-5-125 (ein Kapitel),
 * #/akten/jahr-1528, #/akten/quelle-anshelm, #/akten/suche/<Wort>.
 */
(function (root) {
  "use strict";

  const BASE = "data/akten/";
  const SITE = "https://thodel.github.io/swiss-early-modern-reread/v/";
  const ROMAN = { 4: "IV", 5: "V", 6: "VI" };
  const SCAN = "https://www.e-rara.ch/content/pageview/";
  const MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
  const SHOWN = 200;
  const state = { rows: null, persons: {}, cited: {}, citing: {}, years: {}, texts: {}, year: "", source: "", only: false, person: "", query: "", limit: SHOWN, run: 0 };

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /** «1528-01-07» -> «7. Januar 1528»; «1528» bleibt; das Datum im Druck steht dabei, wo es mehr sagt. */
  function dateLabel(iso, printed, sure) {
    const [y, m, d] = String(iso || "").split("-");
    if (!y) return printed || "ohne Datum";
    if (!m) return printed ? `${printed} [${y}]` : y;
    const text = `${d ? `${Number(d)}. ` : ""}${MONTHS[Number(m) - 1]} ${y}`;
    return sure ? text : `${text} (?)`;
  }

  /** «jahr-1528», «suche/zwingli», «person/butzer» oder eine Nummer. */
  function parseExtra(extra) {
    let m;
    if (!extra) return {};
    if ((m = extra.match(/^jahr-(\d{4})$/))) return { year: m[1] };
    if ((m = extra.match(/^suche\/(.+)$/))) return { query: m[1] };
    if ((m = extra.match(/^person\/(.+)$/))) return { person: m[1] };
    if ((m = extra.match(/^quelle-(akten|anshelm)$/))) return { source: m[1] };
    if (extra === "disputation") return { only: true };
    if (/^(\d+[a-z]?|anshelm-[4-6]-\d+)$/.test(extra)) return { no: extra };
    return {};
  }

  function filterRows(rows, f, numbers, hits) {
    return rows.filter((r) => (!f.year || yearOf(r) === f.year) && (!f.source || sourceOf(r[0]) === f.source) && (!f.only || r[4])
      && (!numbers || numbers.has(r[0])) && (!hits || hits.has(r[0])));
  }

  function yearOf(row) { return row[1].slice(0, 4); }

  function sourceOf(no) { return no.startsWith("anshelm-") ? "anshelm" : "akten"; }

  /** «anshelm-5-125» -> {volume: 5, piece: 125} */
  function chapter(no) {
    const [, volume, piece] = no.split("-");
    return { volume, piece };
  }

  /** Nach Jahren; im Jahr zuerst die Chronik, deren Kapitel nur das Jahr tragen, sonst in der Folge des Drucks. */
  function mergeRows(acts, chronicle) {
    const first = (r) => (sourceOf(r[0]) === "anshelm" ? 0 : 1);
    return [...chronicle, ...acts].sort((a, b) => yearOf(a).localeCompare(yearOf(b)) || first(a) - first(b));
  }

  /** Nummern beider Quellen je Person: nr bei Steck/Tobler, an bei Anshelm. */
  function mergePersons(acts, chronicle) {
    const out = {};
    for (const [key, x] of Object.entries(acts)) out[key] = { n: x.n, nr: x.nr, an: [] };
    for (const [key, x] of Object.entries(chronicle)) out[key] = { n: x.n, nr: out[key] ? out[key].nr : [], an: x.nr };
    return out;
  }

  async function json(name) {
    const resp = await fetch(BASE + name);
    if (!resp.ok) throw new Error(`${name}: ${resp.status}`);
    return resp.json();
  }

  async function load() {
    if (state.rows) return;
    const [acts, chronicle, known, cited] = await Promise.all([json("index.json"), json("anshelm.json"), persons(), json("anshelm-zitate.json")]);
    const rows = mergeRows(acts, chronicle);
    state.rows = rows;
    state.persons = known;
    state.cited = cited;
    for (const [no, chapters] of Object.entries(cited)) for (const c of chapters) (state.citing[c] = state.citing[c] || []).push(no);
    const sel = document.getElementById("ak-year");
    const count = {};
    for (const r of rows) count[yearOf(r)] = (count[yearOf(r)] || 0) + 1;
    sel.insertAdjacentHTML("beforeend", Object.keys(count).filter(Boolean).sort().map((y) => `<option value="${y}">${y} (${count[y]})</option>`).join(""));
  }

  function year(y) {
    if (!state.years[y]) {
      state.years[y] = Promise.all([json(`${y}.json`), json(`anshelm-${y}.json`)]).then(([a, b]) => ({ ...a, ...b }))
        .catch((e) => { delete state.years[y]; throw e; });
    }
    return state.years[y];
  }

  /** Nummern, deren Titel oder Text das Wort hat (dieselbe Normalisierung wie die Volltextsuche). */
  async function search(query) {
    const pattern = root.FuzzySearch.compile(query, 0);
    if (pattern.norm.length < 2) return null;
    const years = [...new Set(state.rows.map(yearOf))].filter(Boolean);
    const data = Object.assign({}, ...await Promise.all(years.map(year)));
    const hits = new Set();
    for (const r of state.rows) {
      const no = r[0];
      if (state.texts[no] === undefined) {
        const x = data[no];
        state.texts[no] = root.FuzzySearch.normalizeText([no, r[3], ...(x ? [...x.p, x.q, ...x.a] : [])].join(" "));
      }
      if (state.texts[no].includes(pattern.norm)) hits.add(no);
    }
    return hits;
  }

  function mark(text) {
    if (!state.query) return esc(text);
    const hit = root.FuzzySearch.matchText(text, root.FuzzySearch.compile(state.query, 0));
    return hit ? root.FuzzySearch.highlight(text, hit.spans, esc, "search-highlight") : esc(text);
  }

  const link = (no, text) => `<a href="#/akten/${encodeURIComponent(no)}">${esc(text)}</a>`;

  /** Wo Steck und Tobler die Chronik zitieren, in beiden Richtungen. */
  function crossHtml(no) {
    if (state.cited[no]) {
      const titles = state.cited[no].map((c) => link(c, (state.rows.find((r) => r[0] === c) || [0, 0, 0, c])[3]));
      return `<p class="ak-source">Hier zitiert, bei Anshelm: ${titles.join(" · ")}</p>`;
    }
    if (state.citing[no]) return `<p class="ak-source">Zitiert bei Steck/Tobler: ${state.citing[no].map((n) => link(n, `Nr. ${n}`)).join(", ")}</p>`;
    return "";
  }

  function pieceHtml(no, x) {
    const pages = x.s[0] === x.s[1] ? `S. ${esc(x.s[0])}` : `S. ${esc(x.s[0])}–${esc(x.s[1])}`;
    const at = sourceOf(no) === "anshelm" && chapter(no);
    const label = at ? `Anshelm, Berner-Chronik, Bd. ${ROMAN[at.volume]}` : `Steck/Tobler Nr. ${esc(no)}`;
    const piece = at ? `ANSHELM_${at.volume}/d/${at.piece}` : `STECK_TOBLER/d/${encodeURIComponent(no)}`;
    return x.p.map((t) => `<p>${mark(t)}</p>`).join("")
      + (x.q ? `<p class="ak-source">${mark(x.q)}</p>` : "")
      + (x.a.length ? `<ol class="ak-notes">${x.a.map((t) => `<li>${mark(t)}</li>`).join("")}</ol>` : "")
      + crossHtml(no)
      + `<p class="ak-links">${label}, ${pages} · <a href="${SCAN}${x.c}" target="_blank" rel="noopener">Scan bei e-rara</a>`
      + ` · <a href="${SITE}${piece}.html" target="_blank" rel="noopener">${at ? "Kapitel" : "Stück"} mit gedruckter Seite, Registern und TEI</a>`
      + ` · <a href="#/akten/${encodeURIComponent(no)}">Link auf dieses ${at ? "Kapitel" : "Stück"}</a></p>`;
  }

  async function fill(el) {
    if (el.dataset.filled) return;
    el.dataset.filled = "1";
    const body = el.querySelector(".ub-group-body");
    try {
      body.innerHTML = pieceHtml(el.dataset.no, (await year(el.dataset.year))[el.dataset.no]);
    } catch (e) {
      delete el.dataset.filled;
      body.innerHTML = '<p class="vg-warn">Der Text konnte nicht geladen werden.</p>';
    }
  }

  async function render(open) {
    const run = ++state.run;
    const host = document.getElementById("ak-body");
    let hits = null;
    if (state.query) {
      host.setAttribute("aria-busy", "true");
      hits = await search(state.query);
    }
    if (run !== state.run) return; // inzwischen neu gefiltert
    host.removeAttribute("aria-busy");
    const who = state.persons[state.person] || { n: state.person, nr: [], an: [] };
    const numbers = state.person ? new Set([...who.nr, ...who.an]) : null;
    const rows = filterRows(state.rows, state, numbers, hits);
    document.getElementById("ak-count").textContent = `${rows.length} von ${state.rows.length} Stücken`;
    const chip = document.getElementById("ak-person");
    chip.hidden = !state.person;
    chip.innerHTML = state.person ? `Person: <b>${esc(who.n)}</b> <button type="button" id="ak-person-off">nicht mehr</button>` : "";
    host.innerHTML = rows.length ? rows.slice(0, state.limit).map((r) => `<details class="ub-group" data-no="${esc(r[0])}" data-year="${yearOf(r)}">
      <summary><span class="ak-no">${sourceOf(r[0]) === "anshelm" ? "Anshelm" : esc(r[0])}</span><span>${mark(r[3])}</span><span class="ub-group-meta">${esc(dateLabel(r[1], r[2], r[5]))}</span></summary>
      <div class="ub-group-body"><p class="vg-empty">Lade Text…</p></div></details>`).join("")
      + (rows.length > state.limit ? `<div class="ub-tools"><button type="button" id="ak-more">weitere ${Math.min(SHOWN, rows.length - state.limit)} Stücke zeigen</button></div>` : "")
      : '<p class="ub-empty">Keine Stücke gefunden.</p>';
    const el = open && host.querySelector(`details[data-no="${CSS.escape(open)}"]`);
    if (el) { el.open = true; await fill(el); el.scrollIntoView({ block: "start" }); }
  }

  function url() {
    if (state.query) return `suche/${state.query}`;
    if (state.person) return `person/${state.person}`;
    if (state.year) return `jahr-${state.year}`;
    if (state.source) return `quelle-${state.source}`;
    return state.only ? "disputation" : "";
  }

  function changed() {
    state.limit = SHOWN;
    root.updateSectionUrl("akten", url());
    render();
  }

  function wire() {
    let timer = 0;
    document.getElementById("ak-filter").addEventListener("input", (e) => {
      clearTimeout(timer);
      timer = setTimeout(() => { state.query = e.target.value.trim(); changed(); }, 250);
    });
    document.getElementById("ak-year").addEventListener("change", (e) => { state.year = e.target.value; changed(); });
    document.getElementById("ak-source").addEventListener("change", (e) => { state.source = e.target.value; changed(); });
    document.getElementById("ak-only").addEventListener("change", (e) => { state.only = e.target.checked; changed(); });
    document.getElementById("akten").addEventListener("click", (e) => {
      if (e.target.id === "ak-more") { state.limit += SHOWN; render(); }
      if (e.target.id === "ak-person-off") { state.person = ""; changed(); }
    });
    // «toggle» steigt nicht auf, wird aber in der Fangphase gesehen
    document.getElementById("ak-body").addEventListener("toggle", (e) => { if (e.target.open) fill(e.target); }, true);
  }

  let started = null;

  async function init(extra) {
    if (!started) { wire(); started = load(); }
    try {
      await started;
    } catch (e) {
      started = null;
      document.getElementById("ak-body").innerHTML = '<p class="vg-warn">Die Akten konnten nicht geladen werden.</p>';
      return;
    }
    if (extra !== undefined) {
      const want = parseExtra(extra);
      const row = want.no && state.rows.find((r) => r[0] === want.no);
      Object.assign(state, { year: want.year || (row ? yearOf(row) : ""), source: want.source || "", only: !!want.only, person: want.person || "", query: want.query || "", limit: row ? Infinity : SHOWN });
      document.getElementById("ak-year").value = state.year;
      document.getElementById("ak-source").value = state.source;
      document.getElementById("ak-only").checked = state.only;
      document.getElementById("ak-filter").value = state.query;
      await render(want.no);
    } else {
      await render();
    }
  }

  /** Für das Personenregister; ohne die Akten bleibt es, wie es ist. */
  async function persons() {
    try { return mergePersons(...await Promise.all([json("personen.json"), json("anshelm-personen.json")])); } catch (e) { return {}; }
  }

  const api = { init, url, persons, dateLabel, parseExtra, filterRows, mergeRows, mergePersons };
  if (typeof module === "object" && module.exports) module.exports = api;
  root.Akten = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
