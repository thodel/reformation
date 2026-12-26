/*
 * Bibelstellen der Disputation: Sankey und Nachweisliste.
 *
 * Grundlage ist data/register/bible_citations.json, gerechnet von
 * scripts/build_bible_citations.py aus der von Hand gepflegten Tabelle
 * bible_citations.tsv. Gezählt wird jede Nennung in der Schlussredaktion
 * einmal; die übrigen Fassungen dienen der Gegenprobe.
 *
 * Zwei Ebenen: Bücher, wie sie der Text nennt, und Verse. Verszahlen gab es
 * 1528 nicht, sie sind aus dem Zitat erschlossen; Nennungen ohne Zitat bleiben
 * auf der Versebene als eigener Posten sichtbar.
 *
 * Adressen: #/ressourcen/bibelstellen[/verse[/<Buch>]]
 */
(function (root) {
  "use strict";

  const SOURCE = "data/register/bible_citations.json";
  const VARIANT = "a-v-1447";
  const WITNESS = { H: "Hertwig", C: "Cyro", O: "Schöni", R: "Rümlang", D: "Druck 1528" };
  const PART = { A: "Altes Testament", S: "Spätschriften", N: "Neues Testament" };
  // Kanonische Reihenfolge, die Spätschriften zwischen den Testamenten.
  const CANON = ("Gen Ex Lev Num Dtn Jos Ri Rut 1Sam 2Sam 1Kön 2Kön 1Chr 2Chr Esra Neh Est Ijob Ps Spr Koh Hld Jes Jer Klgl "
    + "Ez Dan Hos Joel Am Obd Jona Mi Nah Hab Zef Hag Sach Mal Tob Jdt Weish Sir Bar 1Makk 2Makk Mt Mk Lk Joh Apg Röm 1Kor "
    + "2Kor Gal Eph Phil Kol 1Thess 2Thess 1Tim 2Tim Tit Phlm Hebr Jak 1Petr 2Petr 1Joh 2Joh 3Joh Jud Offb").split(" ");
  const TOP = { speakers: 12, verses: 30, bookMin: 4, rest: 10 };
  const state = { data: null, level: "buecher", left: "these", book: "", node: null, query: "", shown: 60 };

  const esc = (v) => String(v).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const thesisName = (t) => (t === "0" ? "Eröffnung" : t === "Schluss" ? "Beschluss" : `${t}. Schlussrede`);

  /* Platz eines Buchs, auch in der Schreibung «1 Kor»; Unbekanntes steht am Schluss. */
  function canon(book) {
    const at = CANON.indexOf(String(book).replace(/\s/g, ""));
    return at < 0 ? CANON.length : at;
  }

  /* Nach Buch, Kapitel, Vers; ohne Kapitel oder Vers zuerst, Gleiches im Lauf der Disputation. */
  function byBible(a, b) {
    return canon(a.b) - canon(b.b) || (a.k || 0) - (b.k || 0) || (a.von || 0) - (b.von || 0)
      || (a.bis || 0) - (b.bis || 0) || a.s - b.s || a.v - b.v;
  }

  function parseUrl(extra) {
    const m = String(extra || "").match(/^bibelstellen(?:\/(verse)(?:\/([0-9]?[A-Za-zö]+))?)?$/);
    return m ? { level: m[1] || "buecher", book: m[2] || "" } : null;
  }

  /*
   * Überlappende Versangaben eines Kapitels gehören zur selben Stelle:
   * «26,26» und «26,26–28» sind ein Posten. Eine lange Angabe soll aber nicht
   * mehrere sonst getrennte Stellen verschmelzen, darum zählt sie bei der
   * Stelle, mit der sie am meisten Verse teilt, und bildet nur eine eigene,
   * wenn es keine gibt.
   */
  function passages(entries) {
    const byChapter = new Map();
    entries.filter((e) => e.von).forEach((e) => {
      const key = `${e.b} ${e.k}`;
      if (!byChapter.has(key)) byChapter.set(key, []);
      byChapter.get(key).push(e);
    });
    const label = new Map();
    byChapter.forEach((list, chapter) => {
      const groups = [];
      [...list].sort((x, y) => (x.bis - x.von) - (y.bis - y.von) || x.von - y.von).forEach((e) => {
        let best = null, most = 0;
        groups.forEach((g) => {
          const shared = Math.min(g.bis, e.bis) - Math.max(g.von, e.von) + 1;
          if (shared > most) { most = shared; best = g; }
        });
        if (best && Math.max(best.bis, e.bis) - Math.min(best.von, e.von) < 6) {
          const from = Math.min(best.von, e.von), to = Math.max(best.bis, e.bis);
          const clash = groups.some((g) => g !== best && g.von <= to && g.bis >= from);
          if (!clash) { best.von = from; best.bis = to; }
          best.list.push(e);
        } else if (best) {
          best.list.push(e);
        } else {
          groups.push({ von: e.von, bis: e.bis, list: [e] });
        }
      });
      groups.forEach((g) => {
        const name = `${chapter},${g.von}${g.bis > g.von ? `–${g.bis}` : ""}`;
        g.list.forEach((e) => label.set(e, name));
      });
    });
    return label;
  }

  function columns(data, level, left, book) {
    const order = new Map(data.buecher.map((b, i) => [b[0], i]));
    const name = Object.fromEntries(data.buecher.map((b) => [b[0], b[1]]));
    const part = Object.fromEntries(data.buecher.map((b) => [b[0], b[2]]));
    const entries = book ? data.stellen.filter((e) => e.b === book) : data.stellen;
    const count = (f) => entries.reduce((m, e) => m.set(f(e), (m.get(f(e)) || 0) + 1), new Map());

    const speakers = [...count((e) => e.wer)].sort((a, b) => b[1] - a[1]).slice(0, TOP.speakers).map((x) => x[0]);
    const theses = [...new Set(data.stellen.map((e) => e.t))];
    const first = left === "these"
      ? { of: (e) => e.t, sort: (k) => theses.indexOf(k), text: thesisName }
      : { of: (e) => (speakers.includes(e.wer) ? e.wer : "*"), sort: (k) => (k === "*" ? 99 : speakers.indexOf(k)), text: (k) => (k === "*" ? "übrige" : k) };

    const books = count((e) => e.b);
    const own = (b) => level === "verse" || books.get(b) >= TOP.bookMin;
    const bookColumn = {
      of: (e) => (own(e.b) ? e.b : `*${part[e.b]}`),
      sort: (k) => "ASN".indexOf(k[0] === "*" ? k[1] : part[k]) * 1000 + (k[0] === "*" ? 999 : order.get(k)),
      text: (k) => (k[0] === "*" ? `übrige, ${PART[k[1]]}` : name[k]),
    };
    const chapterColumn = {
      of: (e) => (e.k ? String(e.k) : "*"),
      sort: (k) => (k === "*" ? 999 : Number(k)),
      text: (k) => (k === "*" ? "ohne Kapitel" : `Kapitel ${k}`),
    };
    if (level !== "verse") return { entries, part, cols: [first, bookColumn] };

    const passage = passages(entries);
    const ranking = [...count((e) => passage.get(e) || "")].filter((x) => x[0]).sort((a, b) => b[1] - a[1]);
    const top = new Set(ranking.slice(0, TOP.verses).map((x) => x[0]));
    const place = new Map();
    entries.forEach((e) => { const p = passage.get(e); if (p && !place.has(p)) place.set(p, (order.get(e.b)) * 1e6 + e.k * 1000 + e.von); });
    // The rest stays with its book (with its chapter, once a book is chosen),
    // so that the bands show where it belongs instead of ending in one block.
    const group = (e) => (book ? `${e.b} ${e.k}` : e.b);
    const rest = new Map(), groupPlace = new Map();
    entries.forEach((e) => {
      const p = passage.get(e);
      if (!p || top.has(p)) return;
      const g = group(e);
      if (!rest.has(g)) { rest.set(g, { n: 0, passages: new Set() }); groupPlace.set(g, order.get(e.b) * 1e6 + (book ? e.k * 1000 : 0) + (book ? 999 : 999999)); }
      rest.get(g).n += 1; rest.get(g).passages.add(p);
    });
    const alone = (g) => rest.get(g).n >= TOP.rest;
    const others = new Set([...rest].filter(([g]) => !alone(g)).flatMap(([, r]) => [...r.passages]));
    const verseColumn = {
      of: (e) => {
        const p = passage.get(e);
        if (!p) return "*ohne";
        if (top.has(p)) return p;
        return alone(group(e)) ? `*${group(e)}` : "*weitere";
      },
      sort: (k) => (k === "*weitere" ? 1e9 : k === "*ohne" ? 2e9 : k[0] === "*" ? groupPlace.get(k.slice(1)) : place.get(k)),
      text: (k) => {
        if (k === "*ohne") return "Vers nicht bestimmbar";
        if (k === "*weitere") return `${others.size} weitere, ${book ? "übrige Kapitel" : "übrige Bücher"}`;
        return k[0] === "*" ? `${k.slice(1)}, ${rest.get(k.slice(1)).passages.size} weitere` : k;
      },
    };
    return { entries, part, cols: [first, book ? chapterColumn : bookColumn, verseColumn] };
  }

  /* Knoten und Bänder; Höhen in Anteilen, das Zeichnen kennt nur diese Zahlen. */
  function layout(model, width, options) {
    const { gap = 6, minSlot = 15, bar = 12, unit = 1.1, minHeight = 420, padLeft = 150, padRight = 190 } = options || {};
    const { cols, entries, part } = model;
    const nodes = cols.map((c) => {
      const m = new Map();
      entries.forEach((e) => { const k = c.of(e); if (!m.has(k)) m.set(k, { key: k, text: c.text(k), n: 0 }); m.get(k).n += 1; });
      return [...m.values()].sort((a, b) => c.sort(a.key) - c.sort(b.key));
    });
    const need = (scale) => Math.max(...nodes.map((l) => l.reduce((s, x) => s + Math.max(x.n * scale, minSlot - gap) + gap, 0)));
    const scale = Math.max(unit, minHeight / Math.max(1, entries.length) * 0.8);
    const height = need(scale);
    nodes.forEach((list, i) => {
      const x = padLeft + (cols.length === 1 ? 0 : (i * (width - padLeft - padRight - bar)) / (cols.length - 1));
      const total = list.reduce((s, n) => s + Math.max(n.n * scale, minSlot - gap) + gap, 0);
      let y = (height - total) / 2;
      list.forEach((n) => {
        const slot = Math.max(n.n * scale, minSlot - gap);
        Object.assign(n, { col: i, x, h: Math.max(n.n * scale, 1), slot, y: y + (slot - Math.max(n.n * scale, 1)) / 2, out: 0, in: 0 });
        y += slot + gap;
      });
    });
    const find = nodes.map((l) => new Map(l.map((n) => [n.key, n])));
    const links = [];
    for (let i = 0; i + 1 < cols.length; i += 1) {
      const m = new Map();
      entries.forEach((e) => {
        const a = cols[i].of(e), b = cols[i + 1].of(e), p = part[e.b] === "N" ? "N" : "A";
        const key = `${a}\u0000${b}\u0000${p}`;
        if (!m.has(key)) m.set(key, { a: find[i].get(a), b: find[i + 1].get(b), part: p, n: 0 });
        m.get(key).n += 1;
      });
      const list = [...m.values()];
      const rank = (n) => nodes[n.col].indexOf(n);
      list.sort((p, q) => rank(p.a) - rank(q.a) || rank(p.b) - rank(q.b) || (p.part < q.part ? -1 : 1))
        .forEach((l) => { l.h = l.n * scale; l.y0 = l.a.y + l.a.out; l.a.out += l.h; });
      list.sort((p, q) => rank(p.b) - rank(q.b) || rank(p.a) - rank(q.a) || (p.part < q.part ? -1 : 1))
        .forEach((l) => { l.y1 = l.b.y + l.b.in; l.b.in += l.h; });
      links.push(...list);
    }
    return { nodes: nodes.flat(), links, height, bar };
  }

  function chart(model) {
    const narrow = model.cols.length === 2 && document.getElementById("bs-root").clientWidth < 600;
    const width = narrow ? 460 : 1000, L = layout(model, width, narrow ? { padLeft: 138, padRight: 165 } : {});
    const top = 26, last = model.cols.length - 1;
    const heads = state.level === "verse"
      ? [state.left === "these" ? "Schlussrede" : "Sprechende", state.book ? "Kapitel" : "Buch", "Vers"]
      : [state.left === "these" ? "Schlussrede" : "Sprechende", "Buch"];
    const xs = heads.map((_, i) => L.nodes.find((n) => n.col === i).x);
    let svg = `<svg class="bs-svg${narrow ? " narrow" : ""}" viewBox="0 0 ${width} ${Math.ceil(L.height + top + 6)}" role="group" aria-label="Sankey-Diagramm, von ${esc(heads.join(" zu "))}. Die Nachweise stehen in der Liste darunter.">`;
    heads.forEach((h, i) => { svg += `<text class="bs-head" x="${i === 0 ? xs[i] - 8 : i === last ? xs[i] + L.bar + 8 : xs[i] + L.bar / 2}" y="13" text-anchor="${i === 0 ? "end" : i === last ? "start" : "middle"}">${h}</text>`; });
    L.links.forEach((l) => {
      const x0 = l.a.x + L.bar, x1 = l.b.x, m = (x0 + x1) / 2, y0 = l.y0 + top, y1 = l.y1 + top;
      svg += `<path class="bs-link ${l.part}" data-a="${l.a.col}|${esc(l.a.key)}" data-b="${l.b.col}|${esc(l.b.key)}" d="M${x0},${y0} C${m},${y0} ${m},${y1} ${x1},${y1} v${l.h} C${m},${y1 + l.h} ${m},${y0 + l.h} ${x0},${y0 + l.h} z"><title>${esc(l.a.text)} – ${esc(l.b.text)}: ${l.n} ${l.n === 1 ? "Nennung" : "Nennungen"}</title></path>`;
    });
    L.nodes.forEach((n) => {
      const y = n.y + top, mid = y + n.h / 2 + 4;
      const anchor = n.col === 0 ? "end" : "start", tx = n.col === 0 ? n.x - 8 : n.x + L.bar + 6;
      svg += `<g class="bs-node${state.node === `${n.col}|${n.key}` ? " on" : ""}" data-node="${n.col}|${esc(n.key)}" tabindex="0" role="button" aria-label="${esc(n.text)}, ${n.n} Nennungen">
        <rect class="bs-hit" x="${n.col === 0 ? 0 : n.x}" y="${y - (n.slot - n.h) / 2}" width="${n.col === 0 ? n.x + L.bar : n.col === last ? width - n.x : 150}" height="${n.slot}"/>
        <rect class="bs-bar" x="${n.x}" y="${y}" width="${L.bar}" height="${n.h}"/>
        <text x="${tx}" y="${mid}" text-anchor="${anchor}">${esc(n.text)} <tspan class="bs-n">${n.n}</tspan></text></g>`;
    });
    return `${svg}</svg>`;
  }

  function evidence(e) {
    if (!e.k) return "";
    const names = (keys) => (keys || "").split("").filter(Boolean).map((k) => WITNESS[k]);
    const same = names(e.gleich), right = names(e.richtig);
    const other = Object.entries(e.anders || {}).map(([k, v]) => `${WITNESS[k]} (${v.join(", ")})`);
    const out = [];
    if (right.length) out.push(`Kapitel ${e.k}: ${right.join(", ")}`);
    if (same.length) out.push(`gleich: ${same.join(", ")}`);
    if (other.length) out.push(`andere Zahl: ${other.join(", ")}`);
    if (e.verlesen) out.push("Druck 1528: in unserer Transkription v statt x gelesen");
    return out.join(". ");
  }

  function rowsFor(model) {
    let list = model.entries;
    if (state.node) {
      const at = state.node.indexOf("|"), col = Number(state.node.slice(0, at)), key = state.node.slice(at + 1);
      if (model.cols[col]) list = list.filter((e) => model.cols[col].of(e) === key);
    }
    const q = state.query.trim().toLowerCase();
    if (q) {
      const name = Object.fromEntries(state.data.buecher.map((b) => [b[0], b[1]]));
      list = list.filter((e) => `${e.b} ${e.k || ""} ${name[e.b]} ${e.k || ""} ${e.wer} ${e.wort} ${e.zitat || ""}`.toLowerCase().includes(q));
    }
    return [...list].sort(byBible);
  }

  const reference = (e) => `${e.b}${e.k ? ` ${e.k}` : ""}${e.von ? `,${e.von}${e.bis > e.von ? `–${e.bis}` : ""}` : ""}`;

  function listHtml(model) {
    const rows = rowsFor(model);
    const shown = rows.slice(0, state.shown);
    let title = "Alle Nennungen";
    if (state.node) {
      const at = state.node.indexOf("|"), col = Number(state.node.slice(0, at));
      title = model.cols[col] ? model.cols[col].text(state.node.slice(at + 1)) : title;
    } else if (state.book) title = state.data.buecher.find((b) => b[0] === state.book)[1];
    return `<h3>${esc(title)} <span class="bs-n">${rows.length}</span>${state.node ? ' <button class="vg-toggle" id="bs-clear">Auswahl aufheben</button>' : ""}</h3>
      <div class="rd-scroll"><table class="rd-table bs-table"><thead><tr><th>Stelle</th><th>Im Text</th><th>Zitat (Anfang)</th><th>Votum</th><th>Seite</th><th>Kapitelzahl in den anderen Fassungen</th></tr></thead><tbody>${
      shown.map((e) => `<tr><td class="bs-ref">${esc(reference(e))}${e.art === "inhalt" ? '<span class="rd-note">Vers nach dem Inhalt</span>' : ""}${e.unsicher ? '<span class="rd-note">unsicher</span>' : ""}</td>
        <td>${esc(e.wort)}${e.kt ? `<span class="rd-note">im Text Kapitel ${e.kt}</span>` : e.erschlossen ? '<span class="rd-note">Kapitel erschlossen</span>' : ""}</td><td>${esc(e.zitat || "")}</td>
        <td><a href="#/vergleich/redaktionen/votum-${e.v}">${esc(e.wer)}</a><span class="rd-note">${thesisName(e.t)}</span></td>
        <td><a href="#/disputation/${VARIANT}/${e.s}">${e.s}</a></td>
        <td class="bs-ev">${esc(evidence(e))}${e.bem && !(e.erschlossen && e.bem === "Kapitel erschlossen") ? `<span class="rd-note">${esc(e.bem)}</span>` : ""}</td></tr>`).join("")}</tbody></table></div>
      ${rows.length > shown.length ? `<button class="vg-toggle" id="bs-more">weitere ${Math.min(200, rows.length - shown.length)} zeigen</button>` : ""}`;
  }

  function controls() {
    const button = (key, value, label) => `<button class="vg-toggle${state[key] === value ? " active" : ""}" data-set="${key}" data-value="${value}" aria-pressed="${state[key] === value}">${label}</button>`;
    const options = state.data.buecher.map((b) => `<option value="${b[0]}"${state.book === b[0] ? " selected" : ""}>${esc(b[1])}</option>`).join("");
    return `<div class="rd-filter"><span>Ebene ${button("level", "buecher", "Bücher")} ${button("level", "verse", "Verse")}</span>
      <span>Ausgehend von ${button("left", "these", "Schlussreden")} ${button("left", "wer", "Sprechenden")}</span>
      ${state.level === "verse" ? `<label>Buch <select id="bs-book"><option value="">alle Bücher</option>${options}</select></label>` : ""}</div>
      <p class="bs-legend"><span class="bs-sw A"></span>Altes Testament und Spätschriften <span class="bs-sw N"></span>Neues Testament</p>`;
  }

  function note() {
    const all = state.data.stellen, chapter = all.filter((e) => e.k).length, verse = all.filter((e) => e.von).length;
    const checked = all.filter((e) => e.gleich || e.anders || e.richtig).length, same = all.filter((e) => e.gleich).length;
    const fixed = all.filter((e) => e.richtig).length;
    return `${all.length} Nennungen biblischer Bücher in der Schlussredaktion, ${chapter} mit Kapitel. <strong>Verszahlen gab es 1528 noch nicht:</strong>
      Bei ${verse} Nennungen ist der Vers aus dem Wortlaut oder Inhalt des Zitats erschlossen, nach Luthers Zählung. Die übrigen erscheinen auf der Ebene der Verse
      als «Vers nicht bestimmbar». Bei ${same} von ${checked} Nennungen, die sich vergleichen lassen, steht dieselbe Kapitelzahl in mindestens einer anderen Fassung;
      ${fixed} falsche Zahlen der Schlussredaktion sind nach dem Zitat berichtigt und durch andere Fassungen gestützt. Die Stellen sind maschinell gelesen und nicht einzeln von Hand geprüft.`;
  }

  function writeUrl() {
    const hash = `#/ressourcen/bibelstellen${state.level === "verse" ? `/verse${state.book ? `/${state.book}` : ""}` : ""}`;
    if (root.location.hash !== hash) root.history.replaceState(null, "", hash);
  }

  function render() {
    const host = document.getElementById("bs-root");
    if (!host || !state.data) return;
    const model = columns(state.data, state.level, state.left, state.level === "verse" ? state.book : "");
    host.innerHTML = `${controls()}<div class="rd-scroll">${chart(model)}</div>
      <p class="rd-caption">Die Breite eines Bandes entspricht der Zahl der Nennungen. ${state.level === "verse"
        ? "Überlappende Versangaben sind zu einer Stelle zusammengefasst." : `Bücher mit weniger als ${TOP.bookMin} Nennungen sind zusammengefasst. Ein Klick auf ein Buch zeigt seine Kapitel und Verse.`} Ein Klick auf einen Eintrag filtert die Liste, sie folgt der Reihenfolge der Bibel.</p>
      <div id="bs-list">${listHtml(model)}</div>`;
    wire(host, model);
    writeUrl();
  }

  function wire(host, model) {
    const redraw = () => { document.getElementById("bs-list").innerHTML = listHtml(model); wireList(); };
    const wireList = () => {
      const more = document.getElementById("bs-more"), clear = document.getElementById("bs-clear");
      if (more) more.addEventListener("click", () => { state.shown += 200; redraw(); });
      if (clear) clear.addEventListener("click", () => { state.node = null; render(); });
    };
    state.redraw = redraw;
    host.querySelectorAll("[data-set]").forEach((b) => b.addEventListener("click", () => {
      state[b.dataset.set] = b.dataset.value;
      if (b.dataset.value === "buecher") state.book = "";
      state.node = null; state.shown = 60; render();
    }));
    const select = document.getElementById("bs-book");
    if (select) select.addEventListener("change", () => { state.book = select.value; state.node = null; state.shown = 60; render(); });
    const svg = host.querySelector("svg");
    const links = [...svg.querySelectorAll(".bs-link")];
    const mark = (key) => {
      svg.classList.toggle("dim", Boolean(key));
      links.forEach((l) => l.classList.toggle("on", Boolean(key) && (l.dataset.a === key || l.dataset.b === key)));
    };
    svg.querySelectorAll("[data-node]").forEach((g) => {
      const choose = () => {
        const [col, key] = [Number(g.dataset.node.split("|")[0]), g.dataset.node.slice(g.dataset.node.indexOf("|") + 1)];
        if (col === 1 && !state.book && key[0] !== "*") {
          Object.assign(state, { level: "verse", book: key, node: null, shown: 60 });
        } else {
          state.node = state.node === g.dataset.node ? null : g.dataset.node; state.shown = 60;
        }
        render();
      };
      g.addEventListener("mouseenter", () => mark(g.dataset.node));
      g.addEventListener("mouseleave", () => mark(state.node));
      g.addEventListener("click", choose);
      g.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); choose(); } });
    });
    mark(state.node);
    wireList();
  }

  async function show(view) {
    if (view) { state.level = view.level; state.book = view.book; state.node = null; }
    const host = document.getElementById("bs-root"), line = document.getElementById("reg-note");
    if (!state.data) {
      host.innerHTML = '<p class="vg-empty">Lade Bibelstellen…</p>';
      try {
        const response = await fetch(SOURCE);
        if (!response.ok) throw new Error(String(response.status));
        state.data = await response.json();
      } catch (error) {
        host.innerHTML = '<p class="vg-warn">Die Bibelstellen konnten nicht geladen werden.</p>';
        return;
      }
    }
    if (state.book && !state.data.buecher.some((b) => b[0] === state.book)) state.book = "";
    line.innerHTML = note();
    render();
  }

  function filter(query) {
    state.query = query; state.shown = 60;
    if (state.redraw) state.redraw();
  }

  root.Bibelstellen = { parseUrl, show, filter, canon, byBible, passages, columns, layout };
}(typeof window === "undefined" ? globalThis : window));
