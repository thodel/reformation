/*
 * Bezüge der Disputation zu anderen Editionen.
 *
 * Drei Tabellen, alle von Hand gepflegt bis auf die zweite:
 *   data/bezuege/rechtsquellen.tsv      Stücke der Schweizer Rechtsquellen, die sich auf die Disputation berufen
 *   data/bezuege/parallelstellen.tsv    Seiten, deren Text auch anderswo gedruckt ist (scripts/build_parallelstellen.py)
 *   data/bezuege/reformationsmandat.tsv Artikel des Mandats und die Schlussreden, die sie umsetzen
 * Dazu data/register/beteiligte.tsv und personen_verweise.tsv für das Personenregister.
 *
 * Adresse: #/ressourcen/rechtsquellen[?these=5&abschnitt=lehre&q=…]
 */
(function (root) {
  "use strict";

  const BASE = "data/bezuege/", REGISTER = "data/register/";
  const PHASES = {
    vorfeld: "Vor der Disputation", disputation: "Die Disputation", umsetzung: "Umsetzung in Bern",
    begruendung: "Die Disputation als Rechtsgrund", lehre: "Die Disputation als Lehrnorm", nachleben: "Vorbild und Nachleben",
  };
  const FILTERS = { these: "", abschnitt: "" };
  const SOURCES = { ssrq: "Rechtsquellen", bullinger: "Bullinger-Briefwechsel", index: "Vernetzte Vormoderne" };
  const NUMBER = { "487": "Wortlaut der zehn Schlussreden", "503": "Akten der Disputation", "25a": "Synodus, Auszug" };
  const state = { data: null, filters: { ...FILTERS }, query: "" };
  let pending = null, pageToken = 0;

  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const out = (url, text, title) => `<a href="${esc(url)}" target="_blank" rel="noopener"${title ? ` title="${esc(title)}"` : ""}>${text}</a>`;
  const sameList = (list) => (list.length > 1 ? `${list.slice(0, -1).join(", ")} und ${list[list.length - 1]}` : list.join(""));

  /* "1-10" → 1…10, "5,7" → 5 und 7. */
  function theses(value) {
    return String(value || "").split(",").filter(Boolean).flatMap((part) => {
      const [a, b] = part.split("-").map(Number);
      return Array.from({ length: (b || a) - a + 1 }, (_, i) => a + i);
    });
  }

  function parseUrl(extra) {
    const m = String(extra || "").match(/^rechtsquellen(?:\?(.*))?$/);
    if (!m) return null;
    const given = new URLSearchParams(m[1] || ""), filters = { ...FILTERS };
    if (/^([1-9]|10)$/.test(given.get("these") || "")) filters.these = given.get("these");
    if (Object.hasOwn(PHASES, given.get("abschnitt") || "")) filters.abschnitt = given.get("abschnitt");
    return { filters, query: given.get("q") || "" };
  }

  function buildUrl(view) {
    const given = Object.keys(FILTERS).filter((k) => view.filters[k]).map((k) => `${k}=${encodeURIComponent(view.filters[k])}`);
    const q = (view.query || "").replace(/[&#%+]/g, " ").trim();
    if (q) given.push(`q=${encodeURIComponent(q)}`);
    return `#/ressourcen/rechtsquellen${given.length ? `?${given.join("&")}` : ""}`;
  }

  function filterPieces(pieces, filters, matches) {
    return pieces.filter((p) => (!filters.abschnitt || p.phase === filters.abschnitt)
      && (!filters.these || theses(p.thesen).includes(Number(filters.these)))
      && (!matches || matches(`${p.titel} ${p.erklaerung} ${p.zitat} ${p.datum_text} ${p.band} ${p.nummer}`)));
  }

  /* Die Seiten der anderen Editionen, die den Text einer oder mehrerer unserer Seiten haben. */
  function parallels(rows, witness, first, last = first) {
    const found = new Map();
    rows.filter((r) => r.witness === witness && Number(r.seite) >= first && Number(r.seite) <= last).forEach((r) => {
      const key = `${r.werk} Nr. ${r.nummer}`;
      if (!found.has(key)) found.set(key, { werk: r.werk, nummer: r.nummer, url: r.url, seiten: [] });
      const pages = found.get(key).seiten, page = Number(r.seite_dort);
      if (!pages.includes(page)) pages.push(page);
    });
    found.forEach((p) => p.seiten.sort((a, b) => a - b));
    return [...found.values()];
  }

  /* 1246, 1247, 1248, 1254 → «1246–1248, 1254» */
  function ranges(pages) {
    const parts = [];
    pages.forEach((p) => {
      const last = parts[parts.length - 1];
      if (last && p === last[1] + 1) last[1] = p; else parts.push([p, p]);
    });
    return parts.map(([a, b]) => (a === b ? `${a}` : `${a}–${b}`)).join(", ");
  }

  async function table(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error(`${path}: ${response.status}`);
    return root.parseTsv(await response.text());
  }

  function load() {
    if (!pending) {
      pending = Promise.all([table(`${BASE}rechtsquellen.tsv`), table(`${BASE}parallelstellen.tsv`), table(`${BASE}reformationsmandat.tsv`),
        table(`${REGISTER}beteiligte.tsv`), table(`${REGISTER}personen_verweise.tsv`)])
        .then(([pieces, pages, mandate, people, links]) => {
          state.data = { pieces, pages, mandate, people: new Map(people.map((p) => [p.key, p])), links };
          return state.data;
        }).catch((error) => { pending = null; throw error; });
    }
    return pending;
  }

  /* ---- Ansicht unter Ressourcen ---- */

  const quote = (text) => esc(text).replace(/\s*---\s*/g, " […] ");

  function thesisTags(value) {
    const list = theses(value);
    if (!list.length) return "";
    if (list.length === 10) return '<span class="bz-tag">alle zehn Schlussreden</span>';
    return list.map((n) => `<button type="button" class="bz-tag" data-these="${n}" title="Alle Stücke zur ${n}. Schlussrede zeigen">${n}. Schlussrede</button>`).join(" ");
  }

  function hereLinks(value) {
    return String(value || "").split(";").map((s) => s.trim()).filter(Boolean).map((place) => {
      const [key, page] = place.split(":");
      return `<a href="${root.Bezuege.pageAddress(key, page)}">${esc(root.witnessShort(key))}, S.&nbsp;${esc(page)}</a>`;
    }).join(", ");
  }

  function mandateHtml() {
    return `<details class="bz-mandate"${state.filters.these ? " open" : ""}><summary>Welche Artikel welche Schlussrede umsetzen</summary>
      <div class="rd-scroll"><table class="rd-table"><thead><tr><th>Artikel</th><th>Schlussrede</th><th>Was der Artikel regelt</th></tr></thead>
      <tbody>${state.data.mandate.map((m) => `<tr${state.filters.these && theses(m.thesen).length < 10 && theses(m.thesen).includes(Number(state.filters.these)) ? ' class="bz-on"' : ""}>
        <td>${esc(m.artikel)}</td><td>${theses(m.thesen).length === 10 ? "alle" : theses(m.thesen).join(", ")}</td>
        <td>${esc(m.erklaerung)}<div class="bz-quote">«${quote(m.zitat)}» <span class="bz-src">S.&nbsp;${esc(m.seite)}</span></div></td></tr>`).join("")}</tbody></table></div>
      <p class="bz-src">Die Zuordnung zu den Schlussreden ist unsere Deutung nach Inhalt und Wortwahl. Der Rechtsquellenband druckt das Mandat gekürzt; übrige Artikel regeln Güter, Pfründen und Zuständigkeiten.</p></details>`;
  }

  function pieceHtml(p) {
    const [also, alsoUrl] = String(p.auch || "").split("|"), here = hereLinks(p.hier);
    return `<li class="bz-piece" id="bz-${esc(p.id)}">
      <div class="bz-date">${esc(p.datum_text)}</div>
      <div class="bz-body"><h4>${esc(p.titel)}</h4>
        <p>${esc(p.erklaerung)}</p>
        ${p.zitat ? `<p class="bz-quote">«${quote(p.zitat)}»</p>` : ""}
        ${p.anklang ? `<p class="bz-echo">Vergleiche den Wortlaut der 5. Schlussrede im Druck von 1528: «${esc(p.anklang)}»</p>` : ""}
        ${p.id === "mandat" ? mandateHtml() : ""}
        <p class="bz-src">${out(p.url, `SSRQ ${esc(p.band)} Nr.&nbsp;${esc(p.nummer)}, S.&nbsp;${esc(p.seite)}`)} · ${out(p.url_online, "gedruckte Seite")}${
          also ? ` · auch in ${out(alsoUrl, esc(also))}` : ""}${here ? ` · in dieser Edition: ${here}` : ""}</p>
        ${p.thesen ? `<p class="bz-tags">${thesisTags(p.thesen)}</p>` : ""}</div></li>`;
  }

  function matcher() {
    const query = state.query.trim();
    if (!query) return null;
    const pattern = root.FuzzySearch.compile(query, "0");
    return (text) => Boolean(root.FuzzySearch.matchText(text, pattern));
  }

  function note() {
    const n = state.data.pieces.length;
    return `${n} Stücke aus der Sammlung Schweizerischer Rechtsquellen (SSRQ), die die Berner Disputation, ihre Schlussreden oder ihren Druck nennen oder ihre Beschlüsse unmittelbar umsetzen.
      Gesucht wurde über alle Bände nach «Disputation», «Disputatz», «Gespräch» und «Schlussreden»; Stücke in ungewöhnlicher Schreibung können fehlen.
      Die Zitate sind am Bild des gedruckten Bands gelesen, übergeschriebenes e ist als Umlaut wiedergegeben. Auswahl, Erklärungen und Zuordnung zu den Schlussreden stammen von einem Sprachmodell und sind nicht von Fachleuten geprüft.`;
  }

  function render() {
    const host = document.getElementById("bz-root");
    if (!host || !state.data) return;
    const f = state.filters, options = (list, value) => list.map(([k, t]) => `<option value="${esc(k)}"${k === value ? " selected" : ""}>${esc(t)}</option>`).join("");
    const hash = buildUrl(state);
    if (root.location.hash !== hash) root.history.replaceState(null, "", hash);
    const all = state.data.pieces, found = filterPieces(all, f, matcher()), narrowed = Boolean(f.these || f.abschnitt || state.query.trim());
    host.innerHTML = `<form class="bs-filter" aria-label="Stücke filtern">
      <fieldset><legend>Schlussrede</legend><label><span class="bs-hidden">Schlussrede</span> <select data-filter="these">${options([["", "alle"], ...Array.from({ length: 10 }, (_, i) => [`${i + 1}`, `${i + 1}. Schlussrede`])], f.these)}</select></label></fieldset>
      <fieldset><legend>Abschnitt</legend><label><span class="bs-hidden">Abschnitt</span> <select data-filter="abschnitt">${options([["", "alle"], ...Object.entries(PHASES)], f.abschnitt)}</select></label></fieldset></form>
      <p class="bs-count" aria-live="polite">${narrowed ? `${found.length} von ${all.length} Stücken <button class="vg-toggle" type="button" id="bz-reset">Filter aufheben</button>` : `${all.length} Stücke`}</p>
      ${found.length ? Object.entries(PHASES).map(([key, title]) => {
        const rows = found.filter((p) => p.phase === key);
        return rows.length ? `<section class="bz-phase"><h3>${title}</h3><ol>${rows.map(pieceHtml).join("")}</ol></section>` : "";
      }).join("") : "<p>Kein Stück passt zu diesen Filtern.</p>"}`;
    host.querySelector("form").addEventListener("submit", (ev) => ev.preventDefault());
    host.querySelectorAll("[data-filter]").forEach((input) => input.addEventListener("change", () => {
      state.filters[input.dataset.filter] = input.value; render();
      host.querySelector(`[data-filter="${input.dataset.filter}"]`).focus();
    }));
    host.querySelectorAll("[data-these]").forEach((b) => b.addEventListener("click", () => { state.filters = { ...FILTERS, these: b.dataset.these }; render(); host.scrollIntoView({ block: "start" }); }));
    const reset = document.getElementById("bz-reset");
    if (reset) reset.addEventListener("click", () => {
      Object.assign(state, { filters: { ...FILTERS }, query: "" });
      const search = document.getElementById("reg-filter");
      if (search) search.value = "";
      render();
    });
  }

  async function show(view) {
    const host = document.getElementById("bz-root");
    if (view) Object.assign(state, view);
    if (!state.data) host.innerHTML = '<p class="vg-empty">Lade Stücke…</p>';
    try { await load(); } catch (error) {
      host.innerHTML = '<p class="vg-warn">Die Bezüge konnten nicht geladen werden.</p>';
      return;
    }
    if (host.style.display === "none") return;
    document.getElementById("reg-note").innerHTML = note();
    render();
  }

  function filter(query) {
    if (query === state.query) return;
    state.query = query;
    render();
  }

  /* ---- Hinweis an einer Seite und in der Übersicht ---- */

  function parallelLinks(list) {
    return list.map((p) => out(p.url, `${esc(p.werk)} Nr.&nbsp;${esc(p.nummer)}, S.&nbsp;${ranges(p.seiten)}`, NUMBER[p.nummer])
      + ` (${NUMBER[p.nummer]})`);
  }

  async function page(witness, number) {
    const host = document.getElementById("disputation-bezuege"), token = ++pageToken;
    if (!host) return;
    try { await load(); } catch (error) { host.innerHTML = ""; return; }
    if (token !== pageToken) return;
    const links = parallelLinks(parallels(state.data.pages, witness, number));
    host.innerHTML = links.length ? `<p class="bz-page">Text dieser Seite, ganz oder teilweise, auch gedruckt in ${sameList(links)}.</p>` : "";
  }

  /* Für die Übersicht: leer, solange die Tabellen nicht geladen sind. */
  function segment(witness, first, last) {
    if (!state.data) return "";
    const links = parallels(state.data.pages, witness, first, last).filter((p) => p.nummer !== "487");
    return links.length ? `<span class="conc"><span class="conc-label">Auch gedruckt:</span>${links.map((p) =>
      `<a class="conc-item" href="${esc(p.url)}" target="_blank" rel="noopener" title="${NUMBER[p.nummer]}">${esc(p.werk)} Nr.&nbsp;${esc(p.nummer)}, S.&nbsp;${ranges(p.seiten)}</a>`).join("")}</span>` : "";
  }

  function thesis(number) {
    if (!state.data) return "";
    const own = state.data.pieces.filter((p) => theses(p.thesen).includes(Number(number)) && theses(p.thesen).length < 10);
    const articles = state.data.mandate.filter((m) => theses(m.thesen).includes(Number(number)) && theses(m.thesen).length < 10).map((m) => m.artikel);
    const parts = [];
    if (articles.length) parts.push(`Artikel ${sameList(articles)} des Reformationsmandats`);
    if (own.length) parts.push(`${own.length} ${articles.length ? (own.length === 1 ? "weiteres " : "weitere ") : ""}${own.length === 1 ? "Rechtsstück" : "Rechtsstücke"}`);
    return parts.length ? `<p class="bz-thesis">Wie diese Schlussrede Recht wurde: <a href="#/ressourcen/rechtsquellen?these=${number}">${parts.join(", ")}</a></p>` : "";
  }

  /* ---- Personenregister ---- */

  const person = (key) => (state.data && state.data.people.get(key)) || null;

  function personLinks(name) {
    if (!state.data) return "";
    const mine = state.data.links.filter((l) => l.name === name);
    if (!mine.length) return "";
    return `<div class="reg-links">${Object.entries(SOURCES).map(([source, title]) => {
      const rows = mine.filter((l) => l.quelle === source);
      return rows.length ? `<div><span class="reg-links-label">${title}:</span> ${rows.map((l) =>
        `${out(l.url, esc(l.dort), `Zugeordnet nach: ${l.grund}`)}${l.zusatz ? ` (${esc(l.zusatz)})` : ""}${l.sicher === "nein" ? ' <span class="bs-flag">wahrscheinlich</span>' : ""}`).join(" · ")}</div>` : "";
    }).join("")}</div>`;
  }

  function pageAddress(key, number) {
    const variant = (typeof VARIANT_BY_KEY === "undefined" ? {} : VARIANT_BY_KEY)[key] || key;
    return `#/${key.startsWith("druck") ? "drucke" : "disputation"}/${variant}/${number}`;
  }

  root.Bezuege = { parseUrl, buildUrl, theses, filterPieces, parallels, ranges, load, show, filter, page, segment, thesis, person, personLinks, pageAddress };
}(typeof window === "undefined" ? globalThis : window));
