/*
 * Verlauf und Abweichungen eines Fassungspaars.
 *
 * Grundlage ist data/comparison/verlauf/<a>__<b>.json, gerechnet von
 * scripts/build_verlauf.py aus dem laufenden Wortlaut beider Fassungen. Je
 * Seite der ersten Fassung stehen dort die Wortzahlen je Merkmal, dazu jede
 * nennenswerte Stelle mit Wortlaut und der Angabe, welche weiteren Fassungen
 * mit der einen oder der anderen Seite gehen.
 *
 * Auswahl und angesteuerte Stelle stehen in der Adresse:
 * #/vergleich/<a>__<b>/typ?art=replaced&mm=verneinung&mit=b&kat=ersetzung&stelle=12
 */
(function (root) {
  "use strict";

  const BASE = "data/comparison/verlauf";
  // Reihenfolge und Farben fest; geprüft mit dem Palettentest (hell, #ffffff).
  // Rot und Grün liegen bei Rotgrünschwäche nahe beieinander: deshalb lässt
  // sich jede Art in der Legende einzeln einblenden, und jede Stelle nennt
  // ihre Art im Text.
  const KINDS = [
    { key: "replaced", name: "anders formuliert", colour: "#4a3aa7" },
    { key: "only_a", name: "nur in A", colour: "#e34948" },
    { key: "only_b", name: "nur in B", colour: "#008300" },
    { key: "moved", name: "umgestellt", colour: "#2a78d6" },
  ];
  const GAP = { key: "gap", name: "Lücke der maschinellen Lesung", colour: "#9a978f" };
  const TAGS = { verneinung: "Verneinung", verweis: "Querverweis", name: "Name", passage: "längere Passage" };
  const JUDGED = {
    echter_inhalt: "Sinn verändert", umformulierung: "Umformuliert", ersetzung: "Anderes Wort",
    zusatz_im_satz: "Zusatz im Satz", auslassung_im_satz: "Auslassung im Satz",
    paratext: "Sprecher, Titel, Rand", schreibung: "Nur Schreibung",
    erkennungsfehler: "Fehler der maschinellen Lesung", unklar: "Unklar",
  };
  // Keine Unterschiede der Fassungen; sichtbar nur auf Wunsch.
  const SET_ASIDE = new Set(["erkennungsfehler", "schreibung"]);
  const CEILING = 0.25;
  const FIELDS = ["art", "kat", "mm", "mit"];

  const cache = new Map();
  let segments = null;
  const filter = { art: null, kat: null, mm: null, mit: null, stelle: null };
  let ctx = null; // { data, segs, host, panel, open, page, label, short, changed }

  const esc = (v) => String(v).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pct = (v, d = 1) => `${(100 * v).toFixed(d).replace(".", ",")} %`;
  const num = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, "’");

  function load(a, b) {
    const get = (x, y) => fetch(`${BASE}/${x}__${y}.json`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    const key = [a, b].sort().join("__");
    if (!cache.has(key)) {
      const [x, y] = b === "druck_1528" ? [b, a] : [a, b];
      cache.set(key, get(x, y).then((d) => d || get(y, x)).then((d) => {
        if (!d) { cache.delete(key); return null; }
        d.rows = d.pages.map((row) => {
          const o = { page: row[0], first: row[1], last: row[2] };
          d.columns.slice(3).forEach((k, i) => { o[k] = row[i + 3]; });
          o.differ = KINDS.reduce((n, k) => n + o[k.key], 0);
          o.words = o.differ + o.same + o.form;
          return o;
        });
        d.places.forEach((p, i) => { p.i = i; });
        return d;
      }));
    }
    return cache.get(key);
  }

  function loadSegments() {
    if (!segments) {
      segments = fetch("data/segments/druck_1528_segments.json").then((r) => (r.ok ? r.json() : null))
        .then((d) => (d ? d.segments : [])).catch(() => []);
    }
    return segments;
  }

  // ------------------------------------------------------------ Gliederung
  function chapters(segs) {
    const first = Math.min(...segs.filter((s) => s.thesis).map((s) => s.first_page));
    const out = [];
    for (const s of segs) {
      const key = s.thesis ? `t${s.thesis}` : s.first_page < first ? "vor" : "nach";
      let c = out.find((x) => x.key === key);
      if (!c) {
        c = { key, from: s.first_page, segs: [], short: s.thesis ? String(s.thesis) : "",
          name: s.thesis ? `${s.thesis}. Schlussrede` : key === "vor" ? "Vorspann" : "Nach der zehnten Schlussrede" };
        out.push(c);
      }
      c.segs.push(s);
    }
    return out;
  }

  const printPage = (data, page) => {
    if (!data.chapter_page) return page;
    for (let p = page; p > 0; p--) if (data.chapter_page[p]) return data.chapter_page[p];
    return 1;
  };

  // ------------------------------------------------------------------ Auswahl
  function readHash(hash) {
    const q = hash.indexOf("?");
    const params = new URLSearchParams(q < 0 ? "" : hash.slice(q + 1));
    for (const f of FIELDS) filter[f] = params.get(f) || null;
    const at = params.get("stelle");
    filter.stelle = at && Number.isFinite(+at) ? +at : null;
  }

  function query() {
    const params = new URLSearchParams();
    for (const f of [...FIELDS, "stelle"]) if (filter[f] !== null) params.set(f, filter[f]);
    const s = params.toString();
    return s ? `?${s}` : "";
  }

  const side = (p) => {
    if (p.wa && !p.wb) return "b";
    if (p.wb && !p.wa) return "a";
    return p.wa && p.wb ? "beide" : "";
  };
  const aside = (p) => p.k === "gap" || SET_ASIDE.has(p.u);
  const chosen = () => FIELDS.some((f) => filter[f]);

  function matches(p) {
    if (filter.art && p.k !== filter.art) return false;
    if (filter.kat && p.u !== filter.kat) return false;
    if (filter.mm && !(p.m || []).includes(filter.mm)) return false;
    if (filter.mit && side(p) !== filter.mit) return false;
    return true;
  }

  function set(field, value) {
    filter[field] = filter[field] === value ? null : value;
    filter.stelle = null;
    refresh();
  }
  function reset() {
    for (const f of [...FIELDS, "stelle"]) filter[f] = null;
    refresh();
  }
  function refresh() {
    if (!ctx) return;
    ctx.changed();
    drawChart();
    if (ctx.host) drawPlaces();
  }

  // ------------------------------------------------------ Kennzahlen, Verlauf
  const kindName = (k) => (k.key === "only_a" ? `nur in ${ctx.short(ctx.data.a)}`
    : k.key === "only_b" ? `nur in ${ctx.short(ctx.data.b)}` : k.name);

  async function panel(host, a, b, options) {
    host.innerHTML = "";
    const [data, segs] = await Promise.all([load(a, b), loadSegments()]);
    if (!options.current()) return null;
    if (!data) return null;
    ctx = { ...options, data, segs, chapters: chapters(segs), panel: host, host: null };
    const c = data.counts;
    const total = c.same + c.form + KINDS.reduce((n, k) => n + c[k.key], 0);
    const tile = (label, value, sub) => `<div class="typ-tile"><div class="typ-label">${label}</div>
      <div class="typ-value">${value}</div><div class="typ-sub">${sub}</div></div>`;
    host.innerHTML = `<div class="vl-panel">
      <div class="typ-kpis">
        ${tile("Gleicher Wortlaut", pct(data.similarity), `von ${num(total)} verglichenen Wörtern`)}
        ${tile("davon nur anders geschrieben", pct(c.form / total), "Schreibung und Beugung")}
        ${KINDS.filter((k) => c[k.key]).map((k) => tile(esc(kindName(k)), pct(c[k.key] / total), `${num(c[k.key])} Wörter`)).join("")}
      </div>
      <div class="vl-legend" role="group" aria-label="Art der Abweichung"></div>
      <div class="vl-chart" tabindex="0" role="img"></div>
      <div class="vl-tip" hidden></div>
      <p class="vg-band-caption"></p></div>`;
    drawChart();
    return data;
  }

  function bins(width) {
    const { rows } = ctx.data;
    const n = Math.min(rows.length, Math.max(40, Math.floor(width / 5)));
    const out = [];
    for (let i = 0; i < n; i++) {
      const own = rows.slice(Math.round(i * rows.length / n), Math.round((i + 1) * rows.length / n));
      if (!own.length) continue;
      const sum = (k) => own.reduce((t, r) => t + r[k], 0);
      const bin = { own, words: sum("words"), gap: sum("gap") };
      for (const k of KINDS) bin[k.key] = sum(k.key);
      out.push(bin);
    }
    return out;
  }

  function drawChart() {
    const { data, panel: host } = ctx;
    if (!host.isConnected) return;
    const kinds = KINDS.filter((k) => data.counts[k.key]);
    const shown = kinds.filter((k) => !filter.art || filter.art === "gap" || k.key === filter.art);
    host.querySelector(".vl-legend").innerHTML = [...kinds, ...(data.counts.gap ? [GAP] : [])].map((k) =>
      `<button type="button" class="vl-key${filter.art === k.key ? " active" : ""}" data-kind="${k.key}"
        aria-pressed="${filter.art === k.key}" title="Nur diese Art zeigen">
        <span class="typ-swatch" style="background:${k.colour}"></span>${esc(kindName(k))}</button>`).join("");
    for (const b of host.querySelectorAll(".vl-key")) b.onclick = () => set("art", b.dataset.kind);

    const el = host.querySelector(".vl-chart");
    const W = Math.max(280, el.clientWidth || 900), left = 34, top = 6, H = 110, strip = 6, foot = 18;
    const all = bins(W - left);
    const step = (W - left) / all.length, bar = Math.max(1, step - 1);
    let svg = "";
    for (const t of [0, 0.1, 0.2]) {
      const y = top + H - (t / CEILING) * H;
      svg += `<line x1="${left}" x2="${W}" y1="${y}" y2="${y}" class="vl-grid"/>` +
        `<text x="${left - 5}" y="${y + 3.5}" text-anchor="end" class="vl-axis">${t * 100} %</text>`;
    }
    all.forEach((bin, i) => {
      const x = left + i * step;
      let y = top + H, over = false;
      for (const k of shown) {
        let h = bin.words ? (bin[k.key] / bin.words / CEILING) * H : 0;
        if (y - h < top) { h = y - top; over = true; }
        if (h > 0) svg += `<rect x="${x.toFixed(1)}" y="${(y - h).toFixed(1)}" width="${bar.toFixed(1)}" height="${h.toFixed(1)}" fill="${k.colour}"/>`;
        y -= h;
      }
      if (over) svg += `<path d="M${x.toFixed(1)} ${top} l${(bar / 2).toFixed(1)} -5 l${(bar / 2).toFixed(1)} 5 z" class="vl-over"/>`;
      if (bin.gap >= 0.03 * (bin.words + bin.gap)) svg += `<rect x="${x.toFixed(1)}" y="${top + H + 3}" width="${bar.toFixed(1)}" height="${strip - 2}" fill="${GAP.colour}"/>`;
    });
    const at = (print) => {
      const i = all.findIndex((bin) => printPage(data, bin.own[bin.own.length - 1].page) >= print);
      return left + (i < 0 ? all.length : i) * step;
    };
    let last = -99;
    for (const c of ctx.chapters.filter((x) => x.short)) {
      const x = at(c.from);
      svg += `<line x1="${x}" x2="${x}" y1="${top}" y2="${top + H + strip + 6}" class="vl-tick"/>`;
      if (x - last > 14) {
        svg += `<text x="${x + 3}" y="${top + H + strip + foot - 4}" class="vl-axis">${c.short}</text>`;
        last = x;
      }
    }
    svg += `<rect class="vl-cursor" x="-20" y="${top}" width="${step.toFixed(1)}" height="${H + strip}"/>`;
    el.innerHTML = `<svg viewBox="0 0 ${W} ${top + H + strip + foot}" width="${W}" height="${top + H + strip + foot}">${svg}</svg>`;
    el.setAttribute("aria-label", `Anteil abweichender Wörter je Seite, ${ctx.label(data.a)} gegen ${ctx.label(data.b)}. `
      + "Pfeiltasten wählen eine Stelle, Eingabe öffnet sie.");
    host.querySelector(".vg-band-caption").textContent =
      `Anteil abweichender Wörter je Seite von «${ctx.short(data.a)}»; Ziffern unten: Beginn der Schlussreden. `
      + "Pfeilspitzen: mehr als 25 %, meist eine Partie, die der anderen Fassung fehlt. Klick öffnet die Seite."
      + (data.counts.gap ? " Grau darunter: Hier fehlen der maschinellen Lesung mindestens 3 % der Wörter; sie zählen nicht als Unterschied." : "");
    hover(el, host.querySelector(".vl-tip"), all, left, step);
  }

  function hover(el, tip, all, left, step) {
    const { data } = ctx;
    let now = -1;
    const cursor = el.querySelector(".vl-cursor");
    const show = (i) => {
      now = Math.max(0, Math.min(all.length - 1, i));
      const bin = all[now], first = bin.own[0], end = bin.own[bin.own.length - 1];
      const span = (x, y) => (x === y || !y ? `S. ${x}` : `S. ${x}–${y}`);
      const there = bin.own.filter((r) => r.first);
      const rows = KINDS.filter((k) => bin[k.key]).map((k) =>
        `<div><span class="typ-swatch" style="background:${k.colour}"></span> ${esc(kindName(k))}: ${pct(bin[k.key] / bin.words)}</div>`);
      if (bin.gap) rows.push(`<div><span class="typ-swatch" style="background:${GAP.colour}"></span> ${GAP.name}: ${num(bin.gap)} Wörter</div>`);
      tip.innerHTML = `<strong>${esc(ctx.short(data.a))} ${span(first.page, end.page)}</strong><br>
        ${esc(ctx.short(data.b))} ${there.length ? span(Math.min(...there.map((r) => r.first)), Math.max(...there.map((r) => r.last))) : "ohne Entsprechung"}
        ${rows.join("") || "<div>keine Abweichung</div>"}`;
      tip.hidden = false;
      const x = left + now * step;
      cursor.setAttribute("x", x);
      tip.style.left = `${Math.max(0, Math.min(x + 12, el.clientWidth - tip.offsetWidth))}px`;
    };
    const hide = () => { tip.hidden = true; cursor.setAttribute("x", -20); };
    const at = (e) => Math.floor((e.clientX - el.getBoundingClientRect().left - left) / step);
    const open = () => {
      if (now < 0) return;
      const worst = all[now].own.reduce((x, y) => (y.differ / (y.words || 1) > x.differ / (x.words || 1) ? y : x));
      ctx.open(worst.page);
    };
    el.onpointermove = (e) => show(at(e));
    el.onpointerleave = hide;
    el.onblur = hide;
    el.onclick = (e) => { show(at(e)); open(); };
    el.onkeydown = (e) => {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); show(now + (e.key === "ArrowRight" ? 1 : -1)); }
      if (e.key === "Enter") open();
    };
  }

  // ------------------------------------------------------------------ Stellen
  // Die Notizen der Urteile sagen A und B; gezeigt werden die Namen.
  const named = (note) => note.replace(/(?<![\p{L}\d])A(?![\p{L}\d]| V )/gu, ctx.short(ctx.data.a))
    .replace(/(?<![\p{L}\d])B(?![\p{L}\d])/gu, ctx.short(ctx.data.b));

  function placeHtml(p, linked) {
    const { data } = ctx;
    const kind = KINDS.find((k) => k.key === p.k) || GAP;
    const words = (key, page, text) => `<p class="typ-quote"><a href="#" class="typ-side" data-open="${key}" data-page="${page}"
      title="Seite mit Faksimile öffnen">${esc(ctx.short(key))} S. ${page}</a> ${text
        ? `<span class="vl-before">… ${esc(p.v)}</span> <mark>${esc(text)}</mark>` : "<em>fehlt</em>"}</p>`;
    const list = (at) => at.map((i) => esc(ctx.short(data.others[i]))).join(", ");
    const support = [p.wa && `mit ${esc(ctx.short(data.a))}: ${list(p.wa)}`, p.wb && `mit ${esc(ctx.short(data.b))}: ${list(p.wb)}`]
      .filter(Boolean).join(" · ");
    return `<div class="typ-item${p.i === filter.stelle ? " typ-item-focus" : ""}" id="vl-stelle-${p.i}" style="border-left-color:${kind.colour}">
      <div class="typ-item-head">${p.u ? `<span class="typ-badge">${JUDGED[p.u] || esc(p.u)}</span>` : ""}
        <span${p.u ? "" : ' class="typ-badge"'}>${esc(kindName(kind))}</span>
        ${(p.m || []).map((m) => `<span>${TAGS[m]}</span>`).join("")}
        ${linked ? `<a href="#" class="typ-cite" data-cite="${p.i}">Stelle verlinken</a>` : ""}</div>
      ${words(data.a, p.p, p.a)}${words(data.b, p.q, p.b)}
      ${p.un ? `<p class="typ-reason">${esc(named(p.un))}</p>` : ""}
      ${support ? `<p class="vl-support">${support}</p>` : ""}</div>`;
  }

  function wire(host) {
    for (const a of host.querySelectorAll("[data-open]")) {
      a.onclick = (e) => { e.preventDefault(); ctx.page(a.dataset.open, Number(a.dataset.page), a.parentElement.querySelector("mark")?.textContent || ""); };
    }
    for (const a of host.querySelectorAll("[data-cite]")) {
      a.onclick = (e) => {
        e.preventDefault();
        host.querySelectorAll(".typ-item-focus").forEach((x) => x.classList.remove("typ-item-focus"));
        a.closest(".typ-item").classList.add("typ-item-focus");
        filter.stelle = Number(a.dataset.cite);
        ctx.changed();
      };
    }
  }

  // Die Stellen einer Seite, für Paare ohne Wortansicht.
  function pageHtml(host, page) {
    const own = ctx.data.places.filter((p) => p.p === page);
    host.innerHTML = own.length ? own.map((p) => placeHtml(p, false)).join("")
      : '<p class="vg-empty">Auf dieser Seite weichen die Fassungen nur in Schreibung oder einzelnen kleinen Wörtern voneinander ab.</p>';
    wire(host);
  }

  function chips(field, label, entries) {
    const buttons = entries.filter(([, , n]) => n).map(([key, name, n]) =>
      `<button type="button" class="typ-chip${filter[field] === key ? " active" : ""}" data-field="${field}" data-value="${key}"
        aria-pressed="${filter[field] === key}">${esc(name)} <span class="vl-n">${num(n)}</span></button>`).join("");
    return buttons ? `<div class="typ-filters"><span class="typ-flabel">${label}</span>${buttons}</div>` : "";
  }

  function drawPlaces() {
    const { data, host, chapters: list } = ctx;
    const places = data.places;
    const n = (f) => places.filter(f).length;
    const real = places.filter((p) => !aside(p));
    const A = ctx.short(data.a), B = ctx.short(data.b);
    let html = chips("kat", "Urteil", Object.keys(JUDGED).map((u) => [u, JUDGED[u], n((p) => p.u === u)]));
    html += chips("art", "Art", [...KINDS, GAP].map((k) => [k.key, kindName(k), n((p) => p.k === k.key)]));
    html += chips("mm", "Merkmal", Object.keys(TAGS).map((t) => [t, TAGS[t], n((p) => (p.m || []).includes(t) && !aside(p))]));
    html += chips("mit", "Übrige Fassungen", [
      ["b", `${B} liest allein anders`, real.filter((p) => side(p) === "b").length],
      ["a", `${A} liest allein anders`, real.filter((p) => side(p) === "a").length],
      ["beide", "Fassungen geteilt", real.filter((p) => side(p) === "beide").length]]);
    if (chosen()) html += '<div class="typ-filters"><button type="button" class="typ-chip typ-reset" data-reset="1">Auswahl aufheben</button></div>';

    // Ohne ausdrückliche Wahl bleiben Fehler der Lesung draussen.
    const wide = filter.art === "gap" || SET_ASIDE.has(filter.kat);
    const hits = (wide ? places : real).filter(matches);
    const left = places.length - real.length;
    html += `<h4 class="vl-head">${num(hits.length)} ${hits.length === 1 ? "Stelle" : "Stellen"}</h4><p class="typ-note">`
      + (places.some((p) => p.u) ? "Jede Stelle wurde einzeln beurteilt (KI-gestützt, nicht am Bild geprüft). "
        : "Für dieses Paar sind die Stellen nach festen Regeln bestimmt, nicht einzeln beurteilt; Lesefehler sind darunter. ")
      + (left && !wide ? `${num(left)} Stellen beruhen auf der maschinellen Lesung oder blosser Schreibung und sind ausgeblendet. ` : "")
      + "Gliederung nach dem Druck vom März 1528.</p>";
    const target = filter.stelle === null ? null : places[filter.stelle];
    const at = (p) => printPage(data, p.p);
    const inside = (p, s) => at(p) >= s.first_page && at(p) <= s.last_page;
    html += list.map((c) => {
      const own = hits.filter((p) => c.segs.some((s) => inside(p, s)));
      const end = Math.max(...c.segs.map((s) => s.last_page));
      return `<details class="typ-chapter${own.length ? "" : " typ-chapter-empty"}" data-chapter="${c.key}"><summary>
        <span class="typ-ch-name">${esc(c.name)}</span><span class="typ-ch-pages">Druck S. ${c.from}–${end}</span>
        <span class="typ-ch-count">${num(own.length)}</span></summary><div class="typ-ch-body"></div></details>`;
    }).join("");
    host.innerHTML = html;

    // Erst beim Aufklappen füllen: manche Paare haben zweitausend Stellen.
    const fill = (d) => {
      const body = d.querySelector(".typ-ch-body");
      if (body.dataset.done) return;
      body.dataset.done = "1";
      const c = list.find((x) => x.key === d.dataset.chapter);
      const taken = new Set();
      body.innerHTML = c.segs.map((s) => {
        const own = hits.filter((p) => !taken.has(p.i) && inside(p, s));
        own.forEach((p) => taken.add(p.i));
        return own.length ? `<p class="typ-seg-head">${esc(s.title)} · S. ${s.first_page}–${s.last_page} (${own.length})</p>`
          + own.map((p) => placeHtml(p, true)).join("") : "";
      }).join("") || '<p class="typ-empty-note">Keine Stelle dieser Auswahl.</p>';
      wire(body);
    };
    for (const d of host.querySelectorAll("details")) d.addEventListener("toggle", () => { if (d.open) fill(d); });
    for (const b of host.querySelectorAll("[data-field]")) b.onclick = () => set(b.dataset.field, b.dataset.value);
    const back = host.querySelector("[data-reset]");
    if (back) back.onclick = reset;

    if (target) {
      const c = list.find((x) => x.segs.some((s) => inside(target, s)));
      const d = c && host.querySelector(`[data-chapter="${c.key}"]`);
      if (d) { fill(d); d.open = true; }
      let el = host.querySelector(`#vl-stelle-${target.i}`);
      if (!el) { // von der Auswahl verdeckt: trotzdem zeigen, dafür kam der Link
        host.insertAdjacentHTML("afterbegin", placeHtml(target, true));
        el = host.firstElementChild;
        wire(el.parentElement);
      }
      el.scrollIntoView({ block: "center" });
    }
  }

  function places(host) {
    if (!ctx) { host.innerHTML = ""; return; }
    ctx.host = host;
    drawPlaces();
  }

  let timer = 0;
  if (root.addEventListener) {
    root.addEventListener("resize", () => {
      clearTimeout(timer);
      timer = setTimeout(() => { if (ctx && ctx.panel.offsetParent) drawChart(); }, 150);
    });
  }

  root.Verlauf = { load, panel, places, pageHtml, readHash, query, reset: () => { for (const f in filter) filter[f] = null; },
    leave: () => { if (ctx) ctx.host = null; }, clear: () => { ctx = null; }, _test: { chapters, side, printPage, matches, filter, pct } };
})(typeof window === "undefined" ? globalThis : window);
