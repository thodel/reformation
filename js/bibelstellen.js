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
 * Filter (Stelle, Votum, Seite, Kapitelzahl) wirken auf Diagramm und Liste und
 * stehen in der Adresse, damit sich eine Auswahl zitieren lässt.
 *
 * Adressen: #/ressourcen/bibelstellen[/verse[/<Buch>]][?kapitel=16&vers=18&votum=13&seite=40&fassung=H&zahl=anders&q=…]
 */
(function (root) {
  "use strict";

  const SOURCE = "data/register/bible_citations.json";
  const VARIANT = { S: "a-v-1447", H: "a-v-1443", C: "a-v-1444", O: "a-v-1445", R: "a-v-1446", D: "druck-1528" };
  const WITNESS = { H: "Hertwig", C: "Cyro", O: "Schöni", R: "Rümlang", D: "Druck 1528" };
  const PART = { A: "Altes Testament", S: "Spätschriften", N: "Neues Testament" };
  // Kanonische Reihenfolge, die Spätschriften zwischen den Testamenten.
  const CANON = ("Gen Ex Lev Num Dtn Jos Ri Rut 1Sam 2Sam 1Kön 2Kön 1Chr 2Chr Esra Neh Est Ijob Ps Spr Koh Hld Jes Jer Klgl "
    + "Ez Dan Hos Joel Am Obd Jona Mi Nah Hab Zef Hag Sach Mal Tob Jdt Weish Sir Bar 1Makk 2Makk Mt Mk Lk Joh Apg Röm 1Kor "
    + "2Kor Gal Eph Phil Kol 1Thess 2Thess 1Tim 2Tim Tit Phlm Hebr Jak 1Petr 2Petr 1Joh 2Joh 3Joh Jud Offb").split(" ");
  const TOP = { speakers: 12, verses: 30, bookMin: 4, rest: 10 };
  const FILTERS = { kapitel: "", vers: "", votum: "", seite: "", fassung: "S", zahl: "" };
  const NUMBERS = [["", "alle"], ["gleich", "in allen Fassungen gleich"], ["anders", "in einer Fassung anders"],
    ["berichtigt", "nach dem Zitat berichtigt"], ["offen", "nicht vergleichbar"]];
  const state = { data: null, level: "buecher", left: "these", book: "", node: null, query: "", shown: 60, filters: { ...FILTERS }, onchange: null };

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
    const m = String(extra || "").match(/^bibelstellen(?:\/(verse)(?:\/([0-9]?[A-Za-zö]+))?)?(?:\?(.*))?$/);
    if (!m) return null;
    const given = new URLSearchParams(m[3] || ""), filters = { ...FILTERS };
    Object.keys(FILTERS).forEach((k) => { if (given.get(k)) filters[k] = given.get(k); });
    if (!(filters.fassung in VARIANT)) filters.fassung = "S";
    if (!NUMBERS.some((x) => x[0] === filters.zahl)) filters.zahl = "";
    return { level: m[1] || "buecher", book: m[2] || "", filters, query: given.get("q") || "" };
  }

  function buildUrl(view) {
    const f = view.filters, out = [];
    Object.keys(FILTERS).forEach((k) => {
      if (k !== "fassung" && k !== "zahl" && parseRange(f[k]) === null) return;
      if (k === "fassung" ? f.seite && f.fassung !== "S" : f[k]) out.push(`${k}=${encodeURIComponent(f[k])}`);
    });
    const q = (view.query || "").replace(/[&#%+]/g, " ").trim();
    if (q) out.push(`q=${encodeURIComponent(q)}`);
    return `#/ressourcen/bibelstellen${view.level === "verse" ? `/verse${view.book ? `/${view.book}` : ""}` : ""}${out.length ? `?${out.join("&")}` : ""}`;
  }

  /* «13» oder «90–120»; leer heisst ohne Einschränkung, null heisst unlesbar. */
  function parseRange(text) {
    const t = String(text || "").trim();
    if (!t) return undefined;
    const m = t.match(/^(\d+)(?:\s*[-–—]\s*(\d+))?$/);
    if (!m) return null;
    const a = Number(m[1]), b = Number(m[2] || m[1]);
    return [Math.min(a, b), Math.max(a, b)];
  }

  /* Seiten, auf denen die Nennung in einer Fassung steht. */
  function pagesIn(e, witness) {
    if (witness === "S") return [e.s, e.s];
    const o = (e.orte || {})[witness];
    return o ? [o[0], o[2] || o[0]] : null;
  }

  function numberStatus(e) {
    if (e.richtig || (e.kt && e.b !== "Ps")) return "berichtigt";
    if (e.anders) return "anders";
    return e.gleich ? "gleich" : "offen";
  }

  /* «Mt 16», «1 Kor 10,16», «Matthäus 16» im Suchfeld: genau diese Stelle, nicht jede Zeichenfolge. */
  function parseReference(query, books) {
    const m = String(query || "").trim().toLowerCase().match(/^([1-3]?)[\s.]*([a-zäöü]+)\.?\s+(\d+)(?:\s*[,:]\s*(\d+))?$/);
    if (!m) return null;
    const plain = (x) => x.toLowerCase().replace(/[\s.]/g, "");
    const wanted = m[1] + m[2];
    const hit = books.find((b) => plain(b[0]) === wanted) || (m[2].length > 2 && books.find((b) => plain(b[1]).startsWith(wanted)));
    return hit ? { b: hit[0], k: Number(m[3]), v: m[4] ? Number(m[4]) : 0 } : null;
  }

  const reference = (e) => `${e.b}${e.k ? ` ${e.k}` : ""}${e.von ? `,${e.von}${e.bis > e.von ? `–${e.bis}` : ""}` : ""}`;

  function filterEntries(data, filters, query) {
    const within = (range, from, to) => !range || (from !== undefined && from <= range[1] && to >= range[0]);
    const [kapitel, vers, votum, seite] = ["kapitel", "vers", "votum", "seite"].map((k) => parseRange(filters[k]));
    const q = String(query || "").trim().toLowerCase(), place = parseReference(q, data.buecher);
    const name = Object.fromEntries(data.buecher.map((b) => [b[0], b[1]]));
    return data.stellen.filter((e) => {
      if (kapitel && !(within(kapitel, e.k, e.k) || within(kapitel, e.kt, e.kt))) return false;
      if (!within(vers, e.von, e.bis) || !within(votum, e.v, e.v)) return false;
      if (seite) { const p = pagesIn(e, filters.fassung); if (!p || !within(seite, p[0], p[1])) return false; }
      if (filters.zahl && numberStatus(e) !== filters.zahl) return false;
      if (place) return e.b === place.b && e.k === place.k && (!place.v || (e.von <= place.v && e.bis >= place.v));
      if (!q) return true;
      const said = Object.values(e.orte || {}).map((o) => o[1] || "").join(" ");
      return `${reference(e)} ${name[e.b]} ${e.k || ""} ${e.wer} ${e.wort} ${e.zitat || ""} ${said}`.toLowerCase().includes(q);
    });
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
    const fewest = entries.length > 200 ? TOP.bookMin : 1;
    const own = (b) => level === "verse" || books.get(b) >= fewest;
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
    const scale = Math.max(unit, Math.min(12, minHeight / Math.max(1, entries.length) * 0.8));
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

  /* Dieselbe Nennung in den anderen Fassungen: Seite, Wortlaut dort, abweichende Zahl. */
  function witnesses(e) {
    return Object.keys(WITNESS).map((k) => {
      const o = (e.orte || {})[k];
      if (!o) return `<li><span class="bs-w">${WITNESS[k]}</span> <span class="bs-n">Votum fehlt</span></li>`;
      const page = o[2] && o[2] !== o[0] ? `${o[0]}–${o[2]}` : o[0];
      const link = `<a href="#/disputation/${VARIANT[k]}/${o[0]}" title="${WITNESS[k]}, S. ${page} öffnen"><span class="bs-w">${WITNESS[k]}</span> S. ${page}</a>`;
      const text = o[1] === null ? '<span class="bs-n">Votum, Stelle nicht genau bestimmbar</span>'
        : o[1] ? `«${esc(o[1])}»` : '<span class="bs-n">Stelle hier nicht genannt</span>';
      const flag = (e.anders || {})[k] ? ' <span class="bs-flag">andere Zahl</span>'
        : (e.richtig || "").includes(k) ? ` <span class="bs-flag ok">Kapitel ${e.k}</span>`
          : (e.verlesen || "").includes(k) ? ' <span class="bs-flag">v statt x gelesen</span>' : "";
      return `<li>${link} ${text}${flag}</li>`;
    }).join("");
  }

  function rowsFor(model) {
    let list = model.entries;
    if (state.node) {
      const at = state.node.indexOf("|"), col = Number(state.node.slice(0, at)), key = state.node.slice(at + 1);
      if (model.cols[col]) list = list.filter((e) => model.cols[col].of(e) === key);
    }
    return [...list].sort(byBible);
  }

  function listHtml(model) {
    const rows = rowsFor(model);
    const shown = rows.slice(0, state.shown);
    let title = "Alle Nennungen";
    if (state.node) {
      const at = state.node.indexOf("|"), col = Number(state.node.slice(0, at));
      title = model.cols[col] ? model.cols[col].text(state.node.slice(at + 1)) : title;
    } else if (state.book) title = state.data.buecher.find((b) => b[0] === state.book)[1];
    return `<h3>${esc(title)} <span class="bs-n">${rows.length}</span>${state.node ? ' <button class="vg-toggle" id="bs-clear">Auswahl aufheben</button>' : ""}</h3>
      <div class="rd-scroll"><table class="rd-table bs-table"><thead><tr><th>Stelle</th><th>Im Text</th><th>Zitat (Anfang)</th><th>Votum</th><th>Seite</th><th>Dieselbe Stelle bei den anderen Schreibern und im Druck</th></tr></thead><tbody>${
      shown.map((e) => `<tr><td class="bs-ref">${esc(reference(e))}${e.art === "inhalt" ? '<span class="rd-note">Vers nach dem Inhalt</span>' : ""}${e.unsicher ? '<span class="rd-note">unsicher</span>' : ""}</td>
        <td>${esc(e.wort)}${e.kt ? `<span class="rd-note">im Text Kapitel ${e.kt}</span>` : e.erschlossen ? '<span class="rd-note">Kapitel erschlossen</span>' : ""}</td><td>${esc(e.zitat || "")}</td>
        <td><a href="#/vergleich/redaktionen/votum-${e.v}">Votum ${e.v}</a><span class="rd-note">${esc(e.wer)}</span><span class="rd-note">${thesisName(e.t)}</span></td>
        <td><a href="#/disputation/${VARIANT.S}/${e.s}" title="Schlussredaktion, S. ${e.s} öffnen">${e.s}</a></td>
        <td class="bs-ev"><ul>${witnesses(e)}</ul>${e.bem && !(e.erschlossen && e.bem === "Kapitel erschlossen") ? `<span class="rd-note">${esc(e.bem)}</span>` : ""}</td></tr>`).join("")}</tbody></table></div>
      ${rows.length > shown.length ? `<button class="vg-toggle" id="bs-more">weitere ${Math.min(200, rows.length - shown.length)} zeigen</button>` : ""}`;
  }

  function controls() {
    const button = (key, value, label) => `<button class="vg-toggle${state[key] === value ? " active" : ""}" data-set="${key}" data-value="${value}" aria-pressed="${state[key] === value}">${label}</button>`;
    return `<div class="rd-filter"><span>Ebene ${button("level", "buecher", "Bücher")} ${button("level", "verse", "Verse")}</span>
      <span>Ausgehend von ${button("left", "these", "Schlussreden")} ${button("left", "wer", "Sprechenden")}</span>
      </div>
      <p class="bs-legend"><span class="bs-sw A"></span>Altes Testament und Spätschriften <span class="bs-sw N"></span>Neues Testament</p>`;
  }

  function filterForm() {
    const f = state.filters;
    const options = (list, value) => list.map(([k, text]) => `<option value="${k}"${value === k ? " selected" : ""}>${esc(text)}</option>`).join("");
    const field = (key, label, hint, size) => `<label>${label} <input type="text" data-filter="${key}" value="${esc(f[key])}" placeholder="${hint}" size="${size}" autocomplete="off"></label>`;
    return `<form class="bs-filter" id="bs-filter" aria-label="Nennungen filtern">
      <fieldset><legend>Stelle</legend>
        <label>Buch <select id="bs-book">${options([["", "alle Bücher"], ...state.data.buecher], state.book)}</select></label>
        ${field("kapitel", "Kapitel", "16", 5)} ${field("vers", "Vers", "18", 5)}</fieldset>
      <fieldset><legend>Votum</legend>${field("votum", "Nummer", "13 oder 90–120", 12)}</fieldset>
      <fieldset><legend>Seite</legend>${field("seite", "Nummer", "45 oder 40–60", 12)}
        <label>in <select data-filter="fassung">${options([["S", "Schlussredaktion"], ...Object.entries(WITNESS)], f.fassung)}</select></label></fieldset>
      <fieldset><legend>Kapitelzahl im Vergleich</legend>
        <label><span class="bs-hidden">Kapitelzahl im Vergleich</span> <select data-filter="zahl">${options(NUMBERS, f.zahl)}</select></label></fieldset>
      </form><p class="bs-count" aria-live="polite"><span id="bs-count"></span> <button class="vg-toggle" type="button" id="bs-reset" hidden>Filter aufheben</button></p>`;
  }

  const isFiltered = () => Boolean(state.book || state.query.trim() || Object.keys(FILTERS).some((k) => k !== "fassung" && state.filters[k]));

  function note() {
    const all = state.data.stellen, chapter = all.filter((e) => e.k).length, verse = all.filter((e) => e.von).length;
    const checked = all.filter((e) => e.gleich || e.anders || e.richtig).length, same = all.filter((e) => e.gleich).length;
    const fixed = all.filter((e) => e.richtig).length;
    return `${all.length} Nennungen biblischer Bücher in der Schlussredaktion, ${chapter} mit Kapitel. <strong>Verszahlen gab es 1528 noch nicht:</strong>
      Bei ${verse} Nennungen ist der Vers aus dem Wortlaut oder Inhalt des Zitats erschlossen, nach Luthers Zählung. Die übrigen erscheinen auf der Ebene der Verse
      als «Vers nicht bestimmbar». Bei ${same} von ${checked} Nennungen, die sich vergleichen lassen, steht dieselbe Kapitelzahl in mindestens einer anderen Fassung;
      ${fixed} falsche Zahlen der Schlussredaktion sind nach dem Zitat berichtigt und durch andere Fassungen gestützt. Der Filter «Kapitel» findet die heutige Zählung
      und die Zahl im Text, wichtig bei den Psalmen. Seite und Wortlaut bei den anderen Schreibern stammen aus dem Wort-für-Wort-Abgleich der Fassungen.
      Die Stellen sind maschinell gelesen und nicht einzeln von Hand geprüft.`;
  }

  function writeUrl() {
    const hash = buildUrl(state);
    if (root.location.hash !== hash) root.history.replaceState(null, "", hash);
  }

  /* Filterzeile einmal, Diagramm und Liste bei jeder Eingabe: das Feld behält den Cursor. */
  function render() {
    const host = document.getElementById("bs-root");
    if (!host || !state.data) return;
    const focus = document.activeElement && document.activeElement.id;
    host.innerHTML = `${filterForm()}<div id="bs-view"></div>`;
    wireFilters(host);
    renderView();
    if (focus === "bs-book") document.getElementById("bs-book").focus();
  }

  function renderView() {
    const host = document.getElementById("bs-view");
    if (!host || !state.data) return;
    const picked = filterEntries(state.data, state.filters, state.query);
    const model = columns({ ...state.data, stellen: picked }, state.level, state.left, state.level === "verse" ? state.book : "");
    if (state.node) {
      const at = state.node.indexOf("|"), col = model.cols[Number(state.node.slice(0, at))];
      if (!col || !model.entries.some((e) => col.of(e) === state.node.slice(at + 1))) state.node = null;
    }
    const n = model.entries.length;
    document.getElementById("bs-count").textContent = isFiltered() ? `${n} von ${state.data.stellen.length} Nennungen` : `${n} Nennungen`;
    document.getElementById("bs-reset").hidden = !isFiltered();
    host.innerHTML = !n ? '<p class="ub-empty">Keine Nennung passt zu diesen Filtern.</p>' : `${controls()}<div class="rd-scroll">${chart(model)}</div>
      <p class="rd-caption">Die Breite eines Bandes entspricht der Zahl der Nennungen. ${state.level === "verse"
        ? "Überlappende Versangaben sind zu einer Stelle zusammengefasst." : `${n > 200 ? `Bücher mit weniger als ${TOP.bookMin} Nennungen sind zusammengefasst. ` : ""}Ein Klick auf ein Buch zeigt seine Kapitel und Verse.`} Ein Klick auf einen Eintrag filtert die Liste, sie folgt der Reihenfolge der Bibel.</p>
      <div id="bs-list">${listHtml(model)}</div>`;
    if (n) wire(host, model);
    writeUrl();
    if (state.onchange) state.onchange();
  }

  function wireFilters(host) {
    const form = document.getElementById("bs-filter");
    form.addEventListener("submit", (ev) => ev.preventDefault());
    const check = (input) => {
      const bad = input.tagName === "INPUT" && parseRange(input.value) === null;
      input.setAttribute("aria-invalid", String(bad));
      input.title = bad ? "Eine Zahl oder ein Bereich wie 40–60" : "";
    };
    form.querySelectorAll("[data-filter]").forEach((input) => {
      check(input);
      input.addEventListener("input", () => { state.filters[input.dataset.filter] = input.value.trim(); state.shown = 60; check(input); renderView(); });
    });
    document.getElementById("bs-book").addEventListener("change", (ev) => {
      Object.assign(state, { book: ev.target.value, level: "verse", node: null, shown: 60 });
      render();
    });
    document.getElementById("bs-reset").addEventListener("click", () => {
      if (state.book) state.level = "buecher";
      Object.assign(state, { book: "", node: null, query: "", shown: 60, filters: { ...FILTERS } });
      const search = document.getElementById("reg-filter");
      if (search) search.value = "";
      render();
    });
  }

  function wire(host, model) {
    const redraw = () => { document.getElementById("bs-list").innerHTML = listHtml(model); wireList(); };
    const wireList = () => {
      const more = document.getElementById("bs-more"), clear = document.getElementById("bs-clear");
      if (more) more.addEventListener("click", () => { state.shown += 200; redraw(); });
      if (clear) clear.addEventListener("click", () => { state.node = null; renderView(); });
    };
    host.querySelectorAll("[data-set]").forEach((b) => b.addEventListener("click", () => {
      state[b.dataset.set] = b.dataset.value;
      if (b.dataset.value === "buecher") state.book = "";
      state.node = null; state.shown = 60; render();
    }));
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
    if (view) Object.assign(state, { level: view.level, book: view.book, node: null, shown: 60, filters: { ...FILTERS, ...view.filters }, query: view.query || "" });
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

  /* Eingabe im Suchfeld über den Registern. */
  function filter(query) {
    if (query === state.query) return;
    state.query = query; state.shown = 60;
    renderView();
  }

  /* Gilt die Auswahl von Buch und Kapitel auch für eine Zeile der Liste aller Fassungen, «1 Kor 10»? */
  function covers(place) {
    const m = String(place).match(/^(.*?)\s*(\d+)$/), range = parseRange(state.filters.kapitel);
    if (!m) return !state.book && !range;
    return (!state.book || m[1].replace(/\s/g, "") === state.book) && (!range || (Number(m[2]) >= range[0] && Number(m[2]) <= range[1]));
  }

  const onchange = (f) => { state.onchange = f; };

  root.Bibelstellen = { parseUrl, buildUrl, parseRange, parseReference, filterEntries, numberStatus, covers, onchange,
    show, filter, canon, byBible, passages, columns, layout };
}(typeof window === "undefined" ? globalThis : window));
