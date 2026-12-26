/*
 * Verweise zwischen den Voten: wer nimmt wo auf welches Votum Bezug?
 *
 * Grundlage ist data/register/vote_references.json, gerechnet von
 * scripts/build_vote_references.py aus zwei von Hand gepflegten Tabellen: den
 * Verweisen im Text der Schlussredaktion und den Randverweisen des Drucks von
 * 1528 («Sůch hieuor am 63. blatt»).
 *
 * Adresse: #/ressourcen/verweise[/verweisend|/rand][?votum=184&von=…&auf=…&these=4&art=antwort&ordnung=anzahl&q=…]
 */
(function (root) {
  "use strict";

  const SOURCE = "data/register/vote_references.json";
  const KINDS = { antwort: "Antwort, Widerspruch", zustimmung: "Zustimmung, Berufung", eigen: "eigenes früheres Votum", erwaehnung: "Erwähnung" };
  const VIEWS = { ziel: "Nach gemeintem Votum", verweisend: "Nach verweisendem Votum", rand: "Randverweise im Druck 1528" };
  const FILTERS = { votum: "", von: "", auf: "", these: "", art: "", ordnung: "" };
  const TOP = 12, REST = "übrige", STEP = 25;
  const state = { data: null, votes: [], view: "ziel", filters: { ...FILTERS }, query: "", shown: STEP };

  const esc = (v) => String(v).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const speaker = (n) => (state.votes[n - 1] || {}).sprecher || "";
  const thesis = (n) => (state.votes[n - 1] || {}).these || "";
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

  function parseUrl(extra) {
    const m = String(extra || "").match(/^verweise(?:\/(verweisend|rand))?(?:\?(.*))?$/);
    if (!m) return null;
    const given = new URLSearchParams(m[2] || ""), filters = { ...FILTERS };
    Object.keys(FILTERS).forEach((k) => { if (given.get(k)) filters[k] = given.get(k); });
    if (!(filters.art in KINDS)) filters.art = "";
    if (filters.ordnung !== "anzahl") filters.ordnung = "";
    return { view: m[1] || "ziel", filters, query: given.get("q") || "" };
  }

  function buildUrl(view) {
    const out = Object.keys(FILTERS).filter((k) => view.filters[k]).map((k) => `${k}=${encodeURIComponent(view.filters[k])}`);
    const q = (view.query || "").replace(/[&#%+]/g, " ").trim();
    if (q) out.push(`q=${encodeURIComponent(q)}`);
    return `#/ressourcen/verweise${view.view === "ziel" ? "" : `/${view.view}`}${out.length ? `?${out.join("&")}` : ""}`;
  }

  /* Verweise zu den Filtern; `votum` gilt für beide Seiten eines Verweises. */
  function filterEntries(entries, filters, query, votes, matches) {
    const who = (n) => (votes[n - 1] || {}).sprecher || "", range = root.Bibelstellen.parseRange(filters.votum);
    const inside = (n) => n && n >= range[0] && n <= range[1];
    return entries.filter((e) => (!filters.von || who(e.von) === filters.von) && (!filters.auf || who(e.auf) === filters.auf)
      && (!range || inside(e.von) || inside(e.auf)) && (!filters.art || e.art === filters.art)
      && (!filters.these || (votes[e.von - 1] || {}).these === filters.these)
      && (!query || matches(`${e.beleg} ${e.was} ${e.ziel || ""} ${who(e.von)} ${who(e.auf)}`)));
  }

  /* Wer verweist auf wen: die häufigsten Personen, der Rest zusammengefasst. */
  function matrix(entries, votes, top = TOP) {
    const who = (n) => votes[n - 1].sprecher, total = {};
    const pairs = entries.filter((e) => e.auf);
    pairs.forEach((e) => [e.von, e.auf].forEach((n) => { total[who(n)] = (total[who(n)] || 0) + 1; }));
    const ranked = Object.keys(total).sort((a, b) => total[b] - total[a] || a.localeCompare(b, "de"));
    const names = ranked.length > top + 1 ? [...ranked.slice(0, top), REST] : ranked;
    const at = (n) => { const i = names.indexOf(who(n)); return i < 0 ? names.length - 1 : i; };
    const cells = names.map(() => names.map(() => 0));
    pairs.forEach((e) => { cells[at(e.von)][at(e.auf)] += 1; });
    return { names, cells };
  }

  function matcher() {
    const query = state.query.trim();
    if (!query) return null;
    const pattern = root.FuzzySearch.compile(query, "0");
    return (text) => Boolean(root.FuzzySearch.matchText(text, pattern));
  }

  const current = () => filterEntries(state.data.verweise, state.filters, state.query.trim(), state.votes, matcher());

  function voteLink(n) {
    return `<a href="${root.Voten.address("S", n)}">Votum ${n}</a>`;
  }

  function placeLinks(n, pages) {
    return Object.keys(root.Voten.WITNESS).filter((k) => pages[k])
      .map((k) => `<a href="${root.Voten.address(k, n, pages[k])}">${root.Voten.WITNESS[k]}&nbsp;${pages[k]}</a>`).join(", ");
  }

  function startPages(n) {
    const pages = {}, given = (state.votes[n - 1] || {}).seiten || {};
    Object.keys(given).forEach((k) => { pages[k] = given[k][0]; });
    return pages;
  }

  function matrixHtml(entries) {
    const { names, cells } = matrix(entries, state.votes), max = Math.max(1, ...cells.flat());
    if (names.length < 2) return "";
    const last = (name) => (name === REST ? name : name === "Pelagius am Stein" ? "am Stein" : name.split(" ").pop());
    const cell = (value, i, j) => {
      if (!value) return "<td></td>";
      const share = Math.sqrt(value / max), dark = share > 0.6;
      const paint = `background:hsl(214 62% ${Math.round(94 - 58 * share)}%);color:${dark ? "#fff" : "#1d2b3f"}`;
      const text = `${names[i]} verweist auf ${names[j]}: ${value}`;
      return names[i] === REST || names[j] === REST ? `<td style="${paint}" title="${esc(text)}">${value}</td>`
        : `<td style="${paint}"><button type="button" data-von="${esc(names[i])}" data-auf="${esc(names[j])}" title="${esc(text)}" aria-label="${esc(text)}">${value}</button></td>`;
    };
    return `<div class="rd-scroll"><table class="vr-matrix"><caption>Wer verweist auf wen? Zeile: verweisende Person, Spalte: gemeinte Person. Ein Klick filtert die Liste.</caption>
      <thead><tr><th></th>${names.map((n) => `<th scope="col" title="${esc(n)}">${esc(last(n))}</th>`).join("")}</tr></thead>
      <tbody>${names.map((n, i) => `<tr><th scope="row">${esc(n)}</th>${cells[i].map((v, j) => cell(v, i, j)).join("")}</tr>`).join("")}</tbody></table></div>`;
  }

  function rowHtml(e, byTarget) {
    const other = byTarget ? e.von : e.auf;
    const head = other ? `${voteLink(other)}<div class="bs-n">${esc(speaker(other))}<br>${root.Voten.thesisName(thesis(other))}</div>`
      : `<span class="bs-n">nicht bestimmbar: ${esc(e.ziel || "")}</span>`;
    return `<tr><td>${head}</td><td>«${esc(e.beleg)}»<div class="bs-n">${esc(e.was)}</div></td>
      <td>${KINDS[e.art]}${e.unsicher ? '<br><span class="bs-flag">unsicher</span>' : ""}</td><td class="vr-places">${placeLinks(e.von, e.orte)}</td></tr>`;
  }

  function groupsHtml(entries) {
    const byTarget = state.view === "ziel", groups = new Map();
    entries.forEach((e) => { const n = (byTarget ? e.auf : e.von) || 0; if (!groups.has(n)) groups.set(n, []); groups.get(n).push(e); });
    const order = [...groups.keys()].sort((a, b) => (!a) - (!b) || (state.filters.ordnung ? groups.get(b).length - groups.get(a).length : 0) || a - b);
    if (!order.length) return "<p>Kein Verweis passt zu diesen Filtern.</p>";
    const margins = (n) => state.data.rand.filter((m) => (byTarget ? m.im_text.includes(n) : m.von === n));
    const html = order.slice(0, state.shown).map((n) => {
      const rows = groups.get(n), notes = n ? margins(n) : [];
      const title = n ? `${voteLink(n)} ${esc(speaker(n))}, ${root.Voten.thesisName(thesis(n))}` : "Gemeintes Votum nicht bestimmbar";
      const count = byTarget ? plural(rows.length, "Verweis darauf", "Verweise darauf") : plural(rows.length, "Verweis", "Verweise");
      return `<section class="vr-group"><h4>${title} <span class="bs-n">${count}</span></h4>
        ${n ? `<p class="vr-places">Das Votum bei: ${placeLinks(n, startPages(n))}${notes.length ? `<br>Am Rand des Drucks: ${notes.map((m) => `S. <a href="${root.Voten.address("D", m.von, m.seite)}">${m.seite}</a>, «am ${m.blatt.map((b) => b[0]).join(". ")}. blatt»`).join("; ")}` : ""}</p>` : ""}
        <div class="rd-scroll"><table class="rd-table vr-table"><thead><tr><th>${byTarget ? "Verweisendes Votum" : "Gemeintes Votum"}</th><th>Wortlaut des Verweises</th><th>Art</th><th>Seite des Verweises</th></tr></thead>
        <tbody>${rows.map((e) => rowHtml(e, byTarget)).join("")}</tbody></table></div></section>`;
    }).join("");
    const left = order.length - state.shown;
    return html + (left > 0 ? `<button class="vg-toggle" type="button" id="vr-more">${Math.min(left, 100)} weitere Voten zeigen (noch ${left})</button>` : "");
  }

  function margins() {
    const f = state.filters, range = root.Bibelstellen.parseRange(f.votum), match = matcher();
    const inside = (n) => n >= range[0] && n <= range[1];
    return state.data.rand.filter((m) => {
      const there = m.blatt.flatMap((b) => b[1]);
      return (!f.von || speaker(m.von) === f.von) && (!f.auf || there.some((n) => speaker(n) === f.auf)) && (!f.these || thesis(m.von) === f.these)
        && (!range || inside(m.von) || there.some(inside)) && (!match || match([m.von, ...there].map(speaker).join(" ")));
    });
  }

  function marginsHtml(rows) {
    if (!rows.length) return "<p>Kein Randverweis passt zu diesen Filtern.</p>";
    return `<p class="reg-note">Der Druck vom 23. März 1528 verweist am Rand selbst auf frühere Blätter. Auf einem Blatt stehen meist mehrere Voten; <strong>fett</strong> ist,
      worauf der Text an dieser Stelle auch ausdrücklich Bezug nimmt. Das trifft auf ${state.data.rand.filter((m) => m.im_text.length).length} der ${state.data.rand.length} Stellen zu.
      Die Blattzahlen sind am Bild geprüft; Randverweise, die der Texterkennung entgangen sind, fehlen.</p>
      <div class="rd-scroll"><table class="rd-table vr-margins"><thead><tr><th>Im Druck</th><th>Verweisendes Votum</th><th>Genannte Blätter und Voten darauf</th></tr></thead><tbody>${rows.map((m) => `<tr>
        <td><a href="${root.Voten.address("D", m.von, m.seite)}">S.&nbsp;${m.seite}</a></td><td>${voteLink(m.von)}<div class="bs-n">${esc(speaker(m.von))}<br>${root.Voten.thesisName(thesis(m.von))}</div></td>
        <td>${m.blatt.map(([leaf, there]) => `<div><a href="#/drucke/druck-1528/${2 * leaf + 15}">Blatt ${leaf}</a>: ${there.map((n) => {
          const link = `<a href="${root.Voten.address("D", n)}" title="${esc(speaker(n))}">${n}</a>`;
          return m.im_text.includes(n) ? `<strong>${link}</strong>` : link;
        }).join(", ") || "kein Votum"}</div>`).join("")}</td></tr>`).join("")}</tbody></table></div>`;
  }

  function formHtml() {
    const f = state.filters, options = (list, value) => list.map(([k, t]) => `<option value="${esc(k)}"${k === value ? " selected" : ""}>${esc(t)}</option>`).join("");
    const people = (key) => [...new Set(state.data.verweise.map((e) => speaker(e[key])).filter(Boolean))].sort((a, b) => a.split(" ").pop().localeCompare(b.split(" ").pop(), "de")).map((x) => [x, x]);
    const theses = [...new Set(state.votes.map((v) => v.these))].map((t) => [t, root.Voten.thesisName(t)]);
    return `<p class="vr-views">${Object.entries(VIEWS).map(([k, t]) => `<button class="vg-toggle${state.view === k ? " active" : ""}" type="button" data-view="${k}" aria-pressed="${state.view === k}">${t}</button>`).join(" ")}</p>
      <form class="bs-filter" id="vr-filter" aria-label="Verweise filtern">
      <fieldset><legend>Votum</legend><label>Nummer <input type="text" data-filter="votum" value="${esc(f.votum)}" placeholder="184 oder 90–120" size="12" autocomplete="off"></label></fieldset>
      <fieldset><legend>Person</legend><label>verweist <select data-filter="von">${options([["", "alle"], ...people("von")], f.von)}</select></label>
        <label>gemeint <select data-filter="auf">${options([["", "alle"], ...people("auf")], f.auf)}</select></label></fieldset>
      <fieldset><legend>Ort des Verweises</legend><label><span class="bs-hidden">Schlussrede</span> <select data-filter="these">${options([["", "alle Schlussreden"], ...theses], f.these)}</select></label></fieldset>
      ${state.view === "rand" ? "" : `<fieldset><legend>Art</legend><label><span class="bs-hidden">Art</span> <select data-filter="art">${options([["", "alle"], ...Object.entries(KINDS)], f.art)}</select></label></fieldset>
      <fieldset><legend>Reihenfolge</legend><label><span class="bs-hidden">Reihenfolge</span> <select data-filter="ordnung">${options([["", "Lauf der Disputation"], ["anzahl", "meiste Verweise zuerst"]], f.ordnung)}</select></label></fieldset>`}
      </form><p class="bs-count" aria-live="polite"><span id="vr-count"></span> <button class="vg-toggle" type="button" id="vr-reset" hidden>Filter aufheben</button></p>`;
  }

  function note() {
    const all = state.data.verweise, open = all.filter((e) => !e.auf).length, unsure = all.filter((e) => e.auf && e.unsicher).length;
    return `${all.length} Stellen der Schlussredaktion, an denen jemand ausdrücklich auf ein früheres Votum Bezug nimmt, je Paar von Voten einmal mit der deutlichsten Stelle.
      Bei ${open} ist das gemeinte Votum nicht bestimmbar, bei ${unsure} ist es unsicher. Voten, die ohne ausdrücklichen Bezug aufeinander folgen, zählen nicht.
      Die Verweise hat ein Sprachmodell im maschinell gelesenen Text bestimmt, die Belege sind am Text geprüft, nicht jeder einzelne von Hand. Eine zweite, unabhängige Lesung
      von 60 Voten fand rund neun von zehn Verweisen gleich.`;
  }

  function render() {
    const host = document.getElementById("vr-root");
    if (!host || !state.data) return;
    host.innerHTML = `${formHtml()}<div id="vr-view"></div>`;
    host.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => {
      state.view = b.dataset.view; state.shown = STEP; render();
      host.querySelector(`[data-view="${state.view}"]`).focus();
    }));
    const form = document.getElementById("vr-filter");
    form.addEventListener("submit", (ev) => ev.preventDefault());
    form.querySelectorAll("[data-filter]").forEach((input) => input.addEventListener("input", () => {
      state.filters[input.dataset.filter] = input.value.trim(); state.shown = STEP;
      if (input.tagName === "INPUT") input.setAttribute("aria-invalid", String(root.Bibelstellen.parseRange(input.value) === null));
      renderView();
    }));
    document.getElementById("vr-reset").addEventListener("click", () => {
      Object.assign(state, { filters: { ...FILTERS }, query: "", shown: STEP });
      const search = document.getElementById("reg-filter");
      if (search) search.value = "";
      render();
    });
    renderView();
  }

  function renderView() {
    const host = document.getElementById("vr-view");
    if (!host) return;
    const hash = buildUrl(state);
    if (root.location.hash !== hash) root.history.replaceState(null, "", hash);
    const rand = state.view === "rand", entries = rand ? margins() : current(), all = (rand ? state.data.rand : state.data.verweise).length;
    const narrowed = Boolean(state.query.trim() || Object.keys(FILTERS).some((k) => k !== "ordnung" && state.filters[k]));
    document.getElementById("vr-count").textContent = `${narrowed ? `${entries.length} von ${all}` : all} ${rand ? "Randverweise" : "Verweise"}${narrowed ? "n" : ""}`;
    document.getElementById("vr-reset").hidden = !narrowed;
    host.innerHTML = rand ? marginsHtml(entries) : `${matrixHtml(entries)}<div id="vr-list">${groupsHtml(entries)}</div>`;
    host.querySelectorAll("[data-von]").forEach((b) => b.addEventListener("click", () => {
      Object.assign(state.filters, { von: b.dataset.von, auf: b.dataset.auf }); state.shown = STEP; render();
    }));
    const more = document.getElementById("vr-more");
    if (more) more.addEventListener("click", () => { state.shown += 100; renderView(); });
  }

  async function show(view) {
    const host = document.getElementById("vr-root"), line = document.getElementById("reg-note");
    if (view) Object.assign(state, view, { shown: STEP });
    if (!state.data) {
      host.innerHTML = '<p class="vg-empty">Lade Verweise…</p>';
      try {
        const [response, voten] = await Promise.all([fetch(SOURCE), root.Voten.load()]);
        if (!response.ok) throw new Error(String(response.status));
        state.data = await response.json(); state.votes = voten.votes;
      } catch (error) {
        host.innerHTML = '<p class="vg-warn">Die Verweise konnten nicht geladen werden.</p>';
        return;
      }
    }
    if (host.style.display === "none") return;
    line.innerHTML = note();
    render();
  }

  function filter(query) {
    if (query === state.query) return;
    state.query = query; state.shown = STEP;
    renderView();
  }

  root.Verweise = { parseUrl, buildUrl, filterEntries, matrix, show, filter };
}(typeof window === "undefined" ? globalThis : window));
