/*
 * Wer die zehn Schlussreden unterschrieb und wer nicht (Akten Nr. 1465).
 *
 *   data/analyse/unterschriften.tsv          278 Namen mit Amt, Ort und Haltung, von Hand gepflegt
 *   data/analyse/unterschriften_spuren.tsv   was die Akten und die Rechtsquellen danach von ihnen wissen
 *   data/analyse/karte.json                  Umriss, Seen und heutige Kantonsgrenzen (swisstopo)
 *
 * Adresse: #/ressourcen/unterschriften[?haltung=gegen&region=…&amt=…&q=…]
 */
(function (root) {
  "use strict";

  const BASE = "data/analyse/", SHOWN = 40;
  const STANCES = {
    zu: { title: "stimmt allen zehn zu", short: "Zustimmung", codes: "z" },
    vorbehalt: { title: "stimmt nur teilweise zu oder wartet ab", short: "Vorbehalt", codes: "tw" },
    gegen: { title: "steht auf der Gegenseite", short: "Gegenseite", codes: "g" },
    keine: { title: "erklärt sich nicht", short: "ohne Erklärung", codes: "k" },
  };
  const OFFICES = {
    pfarrer: "Pfarrer und Dekane", kaplan: "Kapläne", helfer: "Helfer und Vikare", stift: "Stifts- und Ordensleute",
    praedikant: "Prädikanten", lehrer: "Schulmeister", laie: "Laien", ohne: "ohne Amtsangabe",
  };
  const REGIONS = ["Stadt Bern", "Umland von Bern", "Emmental und Oberaargau", "Oberland", "Seeland", "Berner Aargau", "Aigle", "Basel und Umgebung", "Übrige Orte"];
  const AFTER = {
    im_dienst: "weiter im Kirchendienst", verlor: "verliert die Pfründe", abgefunden: "abgefunden", weltlich: "in weltlichem Amt",
    vorgeladen: "zur Rede gestellt", gestorben: "gestorben", erklaerung: "weitere Erklärung",
  };
  const VIEWS = { bern: { title: "Berner Gebiet", box: [74, 46, 330, 500], dot: 2.35 }, alle: { title: "Ganze Karte", box: [60, 0, 707, 570], dot: 3.1 } };
  const TOWNS = [["Bern", 46.948, 7.4474, -17, 12], ["Thun", 46.758, 7.628, 7, -4], ["Zofingen", 47.288, 7.945, -9, 9], ["Interlaken", 46.6863, 7.8632, 7, 5],
    ["Aigle", 46.318, 6.9646, 8, 3], ["Basel", 47.5596, 7.5886, -12, 12], ["Biel", 47.1368, 7.2468, -14, -5], ["Brugg", 47.4816, 8.2086, 7, -3], ["St. Gallen", 47.4245, 9.3767, -14, -7]];
  const FILTERS = { haltung: "", region: "", amt: "" };
  const state = { data: null, filters: { ...FILTERS }, query: "", view: "bern", all: false };
  let pending = null;

  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const stance = (row) => Object.keys(STANCES).find((k) => STANCES[k].codes.includes(row.haltung));

  function parseUrl(extra) {
    const m = String(extra || "").match(/^unterschriften(?:\?(.*))?$/);
    if (!m) return null;
    const given = new URLSearchParams(m[1] || ""), filters = { ...FILTERS };
    if (Object.hasOwn(STANCES, given.get("haltung") || "")) filters.haltung = given.get("haltung");
    if (REGIONS.includes(given.get("region"))) filters.region = given.get("region");
    if (Object.hasOwn(OFFICES, given.get("amt") || "")) filters.amt = given.get("amt");
    return { filters, query: given.get("q") || "" };
  }

  function buildUrl(view) {
    const given = Object.keys(FILTERS).filter((k) => view.filters[k]).map((k) => `${k}=${encodeURIComponent(view.filters[k])}`);
    const q = (view.query || "").replace(/[&#%+]/g, " ").trim();
    if (q) given.push(`q=${encodeURIComponent(q)}`);
    return `#/ressourcen/unterschriften${given.length ? `?${given.join("&")}` : ""}`;
  }

  function select(rows, filters, matches) {
    return rows.filter((r) => (!filters.haltung || stance(r) === filters.haltung) && (!filters.region || r.region === filters.region)
      && (!filters.amt || r.amtsgruppe === filters.amt) && (!matches || matches(`${r.name} ${r.name_heute} ${r.amt} ${r.ort} ${r.ort_heute} ${r.bemerkung}`)));
  }

  /* Je Gruppe die Zahl der drei Haltungen; wer sich nicht erklärt, zählt nicht mit. */
  function tally(rows, key, order) {
    return order.map((name) => {
      const own = rows.filter((r) => r[key] === name && r.haltung !== "k"), count = (k) => own.filter((r) => stance(r) === k).length;
      return { name, zu: count("zu"), vorbehalt: count("vorbehalt"), gegen: count("gegen"), alle: own.length };
    }).filter((g) => g.alle);
  }

  /* Die folgenreichste sicher zugeordnete Spur einer Person. */
  function outcome(traces) {
    return ["verlor", "abgefunden", "weltlich", "im_dienst", "gestorben"].find((f) => traces.some((t) => t.folge === f && t.sicher === "ja")) || "";
  }

  /* Punkte eines Orts als Spirale, damit jede Person einzeln zu sehen ist. */
  function spiral(n, step) {
    return Array.from({ length: n }, (_, i) => {
      const r = i ? step * Math.sqrt(i) : 0, a = i * 2.399963;
      return [r * Math.cos(a), r * Math.sin(a)];
    });
  }

  async function get(path, kind) {
    const response = await fetch(BASE + path);
    if (!response.ok) throw new Error(`${path}: ${response.status}`);
    return kind === "json" ? response.json() : root.parseTsv(await response.text());
  }

  function load() {
    if (!pending) {
      pending = Promise.all([get("unterschriften.tsv"), get("unterschriften_spuren.tsv"), get("karte.json", "json")]).then(([rows, traces, map]) => {
        const after = new Map();
        traces.forEach((t) => after.set(t.id, [...(after.get(t.id) || []), t]));
        state.data = { rows, map, after };
        return state.data;
      }).catch((error) => { pending = null; throw error; });
    }
    return pending;
  }

  /* ---- Ansicht ---- */

  const point = (lat, lon) => { const m = state.data.map; return [(lon - m.lon0) * m.cos * m.faktor, (m.lat0 - lat) * m.faktor]; };

  function mapHtml(found) {
    const m = state.data.map, view = VIEWS[state.view], [x, y, w, h] = view.box, on = new Set(found.map((r) => r.id)), places = new Map();
    const order = { gegen: 0, vorbehalt: 1, zu: 2 };
    state.data.rows.filter((r) => r.lat && r.haltung !== "k").forEach((r) => places.set(`${r.lat} ${r.lon}`, [...(places.get(`${r.lat} ${r.lon}`) || []), r]));
    const dots = [...places.values()].map((list) => {
      const [px, py] = point(Number(list[0].lat), Number(list[0].lon));
      list.sort((a, b) => order[stance(a)] - order[stance(b)]);
      return spiral(list.length, view.dot * 1.25).map(([dx, dy], i) => {
        const r = list[i];
        return `<circle class="us-dot us-${stance(r)}${on.has(r.id) ? "" : " us-off"}" data-id="${esc(r.id)}" cx="${(px + dx).toFixed(1)}" cy="${(py + dy).toFixed(1)}" r="${view.dot}"/>`;
      }).join("");
    }).join("");
    const size = state.view === "bern" ? 8.4 : 12;
    return `<svg viewBox="${x} ${y} ${w} ${h}" role="img" aria-label="Karte der Unterzeichner nach Ort und Haltung; alle Angaben stehen auch in der Liste darunter">
      <path class="us-land" d="${m.land}"/><path class="us-border" d="${m.grenzen}"/><path class="us-lake" d="${m.seen}"/>${dots}
      ${TOWNS.map(([name, lat, lon, dx, dy]) => { const [px, py] = point(lat, lon); return `<text class="us-town" font-size="${size}" x="${(px + dx).toFixed(1)}" y="${(py + dy).toFixed(1)}"${dx < 0 ? ' text-anchor="end"' : ""}>${name}</text>`; }).join("")}</svg>`;
  }

  function barsHtml(title, groups, names, filter) {
    return `<table class="us-bars"><caption>${title}</caption><thead><tr><th scope="col">Gruppe</th><th scope="col">Anteile</th><th scope="col">Gegen / alle</th></tr></thead><tbody>${groups.map((g) => {
      const parts = ["zu", "vorbehalt", "gegen"].filter((k) => g[k]);
      return `<tr><th scope="row"><button type="button" data-set="${filter}" data-value="${esc(g.name)}">${esc(names[g.name] || g.name)}</button></th>
        <td><div class="us-bar">${parts.map((k) => `<span class="us-${k}" style="flex:${g[k]}" title="${STANCES[k].short}: ${g[k]} von ${g.alle}"></span>`).join("")}</div></td>
        <td class="us-num">${g.gegen} / ${g.alle}</td></tr>`;
    }).join("")}</tbody></table>`;
  }

  const ssrq = (id) => `https://thodel.github.io/ssrq_print_pages/r/eintrag.html#${encodeURIComponent(id)}`;

  function traceHtml(t) {
    const link = t.quelle === "akten" ? `<a href="#/akten/${esc(t.nummer)}">Akten Nr.&nbsp;${esc(t.nummer)}</a>`
      : `<a href="${ssrq(t.nummer)}" target="_blank" rel="noopener">Rechtsquellen</a>`;
    const when = t.datum.split("-").reverse().map(Number).join(".");
    return `<li>${t.folge && t.folge !== "erklaerung" ? `<b>${esc(AFTER[t.folge])}</b>: ` : ""}${esc(t.was)} (${when}, ${link})${t.sicher === "nein" ? ' <span class="bs-flag">unsicher</span>' : ""}</li>`;
  }

  function rowHtml(r) {
    const k = stance(r), traces = state.data.after.get(r.id) || [];
    const place = r.ort_heute ? `${esc(r.ort_heute)}${r.ort_sicher === "nein" ? " (?)" : ""}` : esc(r.ort) || "–";
    const theses = r.haltung === "t" ? `, ausser der ${r.abgelehnt.split(",").map((n) => `${n}.`).join(", ")} Schlussrede` : "";
    return `<tr id="us-${esc(r.id)}"><td>${esc(r.name)}${r.name_heute && r.name_heute !== r.name ? `<div class="us-soft">${esc(r.name_heute)}</div>` : ""}</td>
      <td>${esc(r.amt) || "–"}</td><td>${place}${r.ort && r.ort_heute && r.ort !== r.ort_heute.replace(/ [A-Z]+$/, "") ? `<div class="us-soft">«${esc(r.ort)}»</div>` : ""}</td>
      <td><span class="us-key us-${k}"></span>${r.haltung === "w" ? "wartet ab" : r.haltung === "t" ? `stimmt zu${theses}` : STANCES[k].short}${r.bemerkung ? `<div class="us-soft">${esc(r.bemerkung)}</div>` : ""}</td>
      <td>${traces.length ? `<ul>${traces.map(traceHtml).join("")}</ul>` : ""}</td></tr>`;
  }

  function fateHtml() {
    const count = (codes, list) => state.data.rows.filter((r) => codes.includes(r.haltung) && r.herrschaft === "bern"
      && list.includes(outcome(state.data.after.get(r.id) || []))).length;
    const all = (codes) => state.data.rows.filter((r) => codes.includes(r.haltung) && r.herrschaft === "bern").length;
    const line = (title, codes) => `<tr><th scope="row">${title}</th><td>${all(codes)}</td><td>${count(codes, ["verlor", "abgefunden"])}</td><td>${count(codes, ["im_dienst"])}</td><td>${count(codes, ["weltlich"])}</td></tr>`;
    return `<h3>Wer blieb nach 1528 im Amt?</h3>
      <div class="rd-scroll"><table class="rd-table us-fate"><thead><tr><th>Im Berner Gebiet</th><th>Personen</th><th>verliert die Pfründe oder wird abgefunden</th><th>weiter im Kirchendienst</th><th>in weltlichem Amt</th></tr></thead>
      <tbody>${line("Zustimmung", "z")}${line("Vorbehalt", "tw")}${line("Gegenseite", "g")}</tbody></table></div>
      <p class="us-text">Gezählt sind nur sichere Spuren in den Akten bis 1532 und im Register der Rechtsquellen. Von den meisten Personen gibt es dort keine; die Zahlen zeigen also Fälle, keine Anteile.
      Schon am 5. Februar 1528, zehn Tage nach dem Ende der Disputation, liess der Rat drei Pfarrern im Raum Burgdorf die Pfründe aufkündigen (<a href="#/akten/1509">Akten Nr.&nbsp;1509</a>). Zwei von ihnen hatten nur abwarten wollen, der dritte steht in beiden Lagern.</p>`;
  }

  function note() {
    return `Am Ende der Disputation mussten die Geistlichen erklären, ob sie den zehn Schlussreden zustimmten. Steck und Tobler drucken die Listen als <a href="#/akten/1465">Akten Nr.&nbsp;1465</a>.
      Dort fehlen die 62 Zürcher, die in <a href="#/akten/1466">Nr.&nbsp;1466</a> stehen. Doppelt Genannte zählen einmal.
      Haltung, heutiger Ort und spätere Spuren hat ein Sprachmodell aus dem gedruckten Text bestimmt; sie sind nicht von Fachleuten geprüft. Unsichere Orte tragen ein Fragezeichen.`;
  }

  function matcher() {
    const query = state.query.trim();
    if (!query) return null;
    const pattern = root.FuzzySearch.compile(query, "0");
    return (text) => Boolean(root.FuzzySearch.matchText(text, pattern));
  }

  function render() {
    const host = document.getElementById("us-root");
    if (!host || !state.data) return;
    const f = state.filters, rows = state.data.rows, found = select(rows, f, matcher()), narrowed = Boolean(f.haltung || f.region || f.amt || state.query.trim());
    const hash = buildUrl(state);
    if (root.location.hash !== hash) root.history.replaceState(null, "", hash);
    const options = (list, value) => list.map(([k, t]) => `<option value="${esc(k)}"${k === value ? " selected" : ""}>${esc(t)}</option>`).join("");
    const total = (k) => rows.filter((r) => stance(r) === k).length, shown = state.all ? found : found.slice(0, SHOWN);
    const unplaced = found.filter((r) => !r.lat).length;
    host.innerHTML = `<p class="us-lead">Von ${rows.length} Personen stimmten <b>${total("zu")}</b> allen zehn Schlussreden zu, <b>${total("gegen")}</b> stellten sich dagegen, <b>${total("vorbehalt")}</b> nahmen einzelne aus oder warteten ab. Der Widerstand sass an den Rändern des Berner Gebiets: in Aigle, wo alle ausser Farel ablehnten, und im Aargau um Zofingen und Brugg.</p>
      <form class="bs-filter" aria-label="Unterschriften filtern">
        <fieldset><legend>Haltung</legend><label><span class="bs-hidden">Haltung</span> <select data-filter="haltung">${options([["", "alle"], ...Object.entries(STANCES).map(([k, s]) => [k, s.title])], f.haltung)}</select></label></fieldset>
        <fieldset><legend>Region</legend><label><span class="bs-hidden">Region</span> <select data-filter="region">${options([["", "alle"], ...REGIONS.map((r) => [r, r])], f.region)}</select></label></fieldset>
        <fieldset><legend>Amt</legend><label><span class="bs-hidden">Amt</span> <select data-filter="amt">${options([["", "alle"], ...Object.entries(OFFICES)], f.amt)}</select></label></fieldset></form>
      <p class="bs-count" aria-live="polite">${found.length} von ${rows.length} Personen${unplaced ? `, ${unplaced} davon ohne bestimmbaren Ort` : ""} ${narrowed ? '<button class="vg-toggle" type="button" id="us-reset">Filter aufheben</button>' : ""}</p>
      <div class="us-grid"><figure class="us-map">
        <div class="us-legend">${["zu", "vorbehalt", "gegen"].map((k) => `<span><span class="us-key us-${k}"></span>${STANCES[k].title}</span>`).join("")}
          <span class="vg-granularity">${Object.entries(VIEWS).map(([k, v]) => `<button type="button" class="vg-toggle${k === state.view ? " active" : ""}" data-view="${k}" aria-pressed="${k === state.view}">${v.title}</button>`).join("")}</span></div>
        <div class="us-canvas">${mapHtml(found)}<div class="us-tip" hidden></div></div>
        <figcaption>Jeder Punkt ist eine Person. Heutige Kantonsgrenzen. Karte: swisstopo.</figcaption></figure>
      <div>${barsHtml("Nach Region", tally(rows, "region", REGIONS), {}, "region")}${barsHtml("Nach Amt", tally(rows, "amtsgruppe", Object.keys(OFFICES)), OFFICES, "amt")}
        <p class="us-text">Am meisten Vorbehalte galten der 4. Schlussrede über das Abendmahl: Zehn Personen, darunter Burgauer und Althamer, stimmten sonst zu, nahmen diese aber aus. Drei von ihnen lehnten auch die 5. bis 7. ab.</p></div></div>
      ${fateHtml()}
      <h3>Alle Personen</h3>
      ${found.length ? `<div class="rd-scroll"><table class="rd-table us-list"><thead><tr><th>Name in den Akten</th><th>Amt</th><th>Ort heute</th><th>Haltung</th><th>Danach</th></tr></thead><tbody>${shown.map(rowHtml).join("")}</tbody></table></div>
      ${shown.length < found.length ? `<p><button type="button" class="vg-toggle" id="us-more">Alle ${found.length} zeigen</button></p>` : ""}` : "<p>Niemand passt zu diesen Filtern.</p>"}`;
    wire(host);
  }

  function wire(host) {
    host.querySelector("form").addEventListener("submit", (ev) => ev.preventDefault());
    host.querySelectorAll("[data-filter]").forEach((input) => input.addEventListener("change", () => {
      state.filters[input.dataset.filter] = input.value; render();
      host.querySelector(`[data-filter="${input.dataset.filter}"]`).focus();
    }));
    host.querySelectorAll("[data-set]").forEach((b) => b.addEventListener("click", () => { state.filters[b.dataset.set] = b.dataset.value; render(); }));
    host.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => { state.view = b.dataset.view; render(); }));
    const more = document.getElementById("us-more"), reset = document.getElementById("us-reset");
    if (more) more.addEventListener("click", () => { state.all = true; render(); });
    if (reset) reset.addEventListener("click", () => {
      Object.assign(state, { filters: { ...FILTERS }, query: "" });
      const search = document.getElementById("reg-filter");
      if (search) search.value = "";
      render();
    });
    const canvas = host.querySelector(".us-canvas"), tip = host.querySelector(".us-tip"), byId = new Map(state.data.rows.map((r) => [r.id, r]));
    canvas.addEventListener("pointermove", (ev) => {
      const dot = ev.target.closest(".us-dot");
      tip.hidden = !dot;
      if (!dot) return;
      const r = byId.get(dot.dataset.id), box = canvas.getBoundingClientRect(), after = AFTER[outcome(state.data.after.get(r.id) || [])];
      tip.innerHTML = `<b>${esc(r.name_heute || r.name)}</b><br>${esc([r.amt, r.ort_heute].filter(Boolean).join(", "))}<br>${esc(STANCES[stance(r)].title)}${after ? `<br>danach: ${esc(after)}` : ""}`;
      tip.style.left = `${Math.min(ev.clientX - box.left + 12, box.width - 190)}px`;
      tip.style.top = `${ev.clientY - box.top + 12}px`;
    });
    canvas.addEventListener("pointerleave", () => { tip.hidden = true; });
    canvas.addEventListener("click", (ev) => {
      const dot = ev.target.closest(".us-dot");
      if (!dot) return;
      if (!document.getElementById(`us-${dot.dataset.id}`)) { state.all = true; if (dot.classList.contains("us-off")) state.filters = { ...FILTERS }; render(); }
      const row = document.getElementById(`us-${dot.dataset.id}`);
      if (row) { row.classList.add("us-on"); row.scrollIntoView({ block: "center" }); }
    });
  }

  async function show(view) {
    const host = document.getElementById("us-root");
    if (view) Object.assign(state, view);
    if (!state.data) host.innerHTML = '<p class="vg-empty">Lade Unterschriften…</p>';
    try { await load(); } catch (error) {
      host.innerHTML = '<p class="vg-warn">Die Unterschriften konnten nicht geladen werden.</p>';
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

  root.Unterschriften = { parseUrl, buildUrl, select, tally, outcome, spiral, stance, load, show, filter };
}(typeof window === "undefined" ? globalThis : window));
