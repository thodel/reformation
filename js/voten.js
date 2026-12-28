/*
 * Voten in den Ansichten der Fassungen hervorheben.
 *
 * Grundlage ist data/comparison/redaktionen/zeilen.json, gerechnet von
 * scripts/build_redaktionen.py: für jede Fassung [Votum, Seite, Zeile, letzte
 * Seite, letzte Zeile], Zeilen ohne Leerzeilen von 0 gezählt. Aufeinander
 * folgende Voten wechseln die Farbe, im Text und auf dem Faksimile. Was der
 * Schreiber zwischen zwei Voten notiert, bleibt ohne Farbe.
 *
 * Adresse: #/disputation/<Fassung>/<Seite>?votum=72 öffnet die Seite mit
 * hervorgehobenem Votum 72.
 */
(function (root) {
  "use strict";

  const LINES = "data/comparison/redaktionen/zeilen.json";
  const VOTES = "data/comparison/redaktionen/index.json";
  const REFERENCES = "data/register/vote_references.json";
  const STORE = "reformation.voten";
  const VARIANT = { S: "a-v-1447", H: "a-v-1443", C: "a-v-1444", O: "a-v-1445", R: "a-v-1446", D: "druck-1528" };
  const WITNESS = { S: "Schlussredaktion", H: "Hertwig", C: "Cyro", O: "Schöni", R: "Rümlang", D: "Druck 1528" };
  const state = { on: false, focus: 0, data: null, loading: null, tint: new Map(), page: null };
  try { state.on = root.localStorage.getItem(STORE) === "1"; } catch (e) { /* privater Modus: gilt nur für diese Seite */ }

  const esc = (v) => String(v).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const thesisName = (t) => (t === "0" ? "Eröffnung" : t === "Schluss" ? "Beschluss" : `${t}. Schlussrede`);
  const sigil = (variantId) => Object.keys(VARIANT).find((k) => VARIANT[k] === variantId) || "";
  const after = (p, l, q, m) => p > q || (p === q && l > m);

  function load() {
    if (!state.loading) {
      const get = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(url); return r.json(); });
      state.loading = Promise.all([get(LINES), get(VOTES), get(REFERENCES).catch(() => ({ verweise: [] }))])
        .then(([lines, index, refs]) => { state.data = { lines, votes: index.voten, refs: refs.verweise }; return state.data; })
        .catch((error) => { state.loading = null; throw error; });
    }
    return state.loading;
  }

  /* Votum je Zeile einer Seite, 0 ohne Votum. Beginnt eines im andern, gilt das spätere. */
  function votesOfPage(spans, page, count) {
    const out = new Array(count).fill(0);
    spans.forEach(([n, p, l, q, m]) => {
      if (p > page || q < page) return;
      const from = p < page ? 0 : l, to = q > page ? count - 1 : Math.min(m, count - 1);
      for (let i = from; i <= to; i += 1) out[i] = n;
    });
    return out;
  }

  const span = (k, n) => state.data && state.data.lines[k].find((s) => s[0] === n);

  function address(k, n, page) {
    const s = span(k, n), at = page || (s && s[1]);
    return at ? `#/${k === "D" ? "drucke" : "disputation"}/${VARIANT[k]}/${at}?votum=${n}` : "";
  }

  /* Anhang an die Adresse, solange die Seite zum gewählten Votum gehört. */
  function suffix(variantId, page) {
    if (!state.focus) return "";
    const s = span(sigil(variantId), state.focus);
    if (state.data && (!s || page < s[1] || page > s[3])) { state.focus = 0; return ""; }
    return `?votum=${state.focus}`;
  }

  /* Aus der Adresse; wahr, wenn sich die Auswahl ändert. */
  function focus(n) {
    const value = Number(n) || 0;
    if (value) state.on = true;
    if (value === state.focus) return false;
    state.focus = value;
    return true;
  }

  function refsHtml(k, n) {
    const list = (rows, key) => rows.map((r) => r[key]).filter((x, i, all) => x && all.indexOf(x) === i).sort((a, b) => a - b)
      .map((x) => `<a href="${address(k, x) || address("S", x)}">${x}</a>`).join(", ");
    const to = list(state.data.refs.filter((r) => r.von === n), "auf"), by = list(state.data.refs.filter((r) => r.auf === n), "von");
    const parts = [to && `verweist auf Votum ${to}`, by && `darauf verweist Votum ${by}`].filter(Boolean);
    return parts.length ? `<div>${parts.join("; ")}</div>` : "";
  }

  function headHtml(k, n, continued, tone) {
    const v = state.data.votes[n - 1];
    const others = Object.keys(VARIANT).filter((x) => x !== k && span(x, n))
      .map((x) => `<a href="${address(x, n)}">${WITNESS[x]}</a>`).join(", ");
    return `<div class="vt-head ${tone}${n === state.focus ? " vt-on" : ""}" data-vote="${n}">
      <a class="vt-n" href="${address(k, n)}">Votum ${n}</a> ${esc(v.sprecher)}${continued ? ' <span class="vt-soft">(Fortsetzung)</span>'
        : `<div class="vt-soft">${thesisName(v.these)}. <a href="#/vergleich/redaktionen/votum-${n}">Fassungen nebeneinander</a>; dasselbe Votum: ${others}${refsHtml(k, n)}</div>`}</div>`;
  }

  /* Druck: die Seite in Zeilen, gezählt wie in scripts/align_witnesses.py (page_body). */
  function printLines(markdown) {
    const lines = markdown.split(/\r?\n/);
    while (lines.length && (!lines[0].trim() || /^\s*#*\s*Seite\s+\[?[IVXLCDM\d]+\]?\s*#*\s*$/i.test(lines[0]))) lines.shift();
    return lines.join("\n").replace(/<\/?[a-zA-Z][^>]{0,60}>/g, " ").replace(/\*\*/g, "").split("\n").map((l) => l.trim()).filter(Boolean);
  }

  /* Farbe und Kopfzeilen in die fertig aufgebaute Seite setzen. */
  async function decorate(container, variantId, page, current) {
    state.tint = new Map(); state.page = null;
    const k = sigil(variantId);
    if (!k || !state.on) { bar(variantId, page); return; }
    try { await load(); } catch (error) { bar(variantId, page, "Die Voten konnten nicht geladen werden."); return; }
    if (!current()) return;
    const nodes = [...container.querySelectorAll(".transcription-line")].filter((x) => x.textContent.trim());
    const foreign = ((state.data.lines.fremd || {})[k] || []).includes(page);
    const votes = foreign ? new Array(nodes.length).fill(0) : votesOfPage(state.data.lines[k], page, nodes.length);
    nodes.forEach((node, i) => {
      const n = votes[i];
      if (!n) return;
      const tone = n % 2 ? "vt-a" : "vt-b", s = span(k, n);
      node.classList.add(tone);
      if (n === state.focus) node.classList.add("vt-on");
      if (node.dataset.lineId) state.tint.set(node.dataset.lineId, `${tone}${n === state.focus ? " vt-on" : ""}`);
      if (n !== votes[i - 1]) node.insertAdjacentHTML("beforebegin", headHtml(k, n, after(page, i, s[1], s[2]), tone));
    });
    state.page = votes;
    bar(variantId, page);
    const head = state.focus && container.querySelector(`.vt-head[data-vote="${state.focus}"]`);
    if (head) container.scrollTop += head.getBoundingClientRect().top - container.getBoundingClientRect().top - 8;
  }

  function overlay(element) {
    const tone = state.tint.get(element.dataset.lineId);
    if (tone) element.classList.add(...tone.split(" "));
  }

  function step(k, from, by) {
    const all = state.data.lines[k], at = all.findIndex((s) => s[0] === from);
    return at < 0 ? 0 : (all[at + by] || [0])[0];
  }

  /* Schalter und Sprung zum Votum, über den Spalten. */
  function bar(variantId, page, error) {
    const host = document.getElementById("vt-bar"), k = sigil(variantId);
    if (!host) return;
    host.hidden = !k;
    if (!k) return;
    let jump = "";
    if (state.on && state.data && !error) {
      const here = state.focus || (state.page || []).find(Boolean) || 0;
      const link = (n, text) => (n ? `<a href="${address(k, n)}">${text}</a>` : "");
      const total = state.data.votes.length;
      jump = `<form id="vt-jump"><label>Votum <input type="number" id="vt-number" min="1" max="${total}" value="${here || ""}"></label>
        von ${total} <button class="vg-toggle" type="submit">Öffnen</button></form>
        <span>${link(step(k, here, -1), "← voriges Votum")} ${link(step(k, here, 1), "nächstes Votum →")}</span>
        <span id="vt-say" role="status">${here || !state.page ? "" : "Auf dieser Seite steht kein Text eines Votums."}</span>`;
    }
    host.innerHTML = `<label><input type="checkbox" id="vt-toggle"${state.on ? " checked" : ""}> Voten hervorheben</label> ${jump}${error ? esc(error) : ""}`;
    document.getElementById("vt-toggle").addEventListener("change", (ev) => {
      state.on = ev.target.checked;
      if (!state.on) state.focus = 0;
      try { root.localStorage.setItem(STORE, state.on ? "1" : "0"); } catch (e) { /* s. o. */ }
      state.redraw();
      document.getElementById("vt-toggle")?.focus();
    });
    const form = document.getElementById("vt-jump");
    if (form) form.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const n = Number(document.getElementById("vt-number").value), to = address(k, n);
      if (to) root.location.hash = to;
      else document.getElementById("vt-say").textContent = `Votum ${n} fehlt in dieser Fassung.`;
    });
  }

  root.Voten = { VARIANT, WITNESS, sigil, load, votesOfPage, printLines, address, suffix, focus, decorate, overlay, thesisName,
    active: (variantId) => state.on && Boolean(sigil(variantId)), onredraw: (f) => { state.redraw = f; }, _state: state };
}(typeof window === "undefined" ? globalThis : window));
