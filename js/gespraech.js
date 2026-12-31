/*
 * Wer wie viel sprach, wer wem antwortete, und ob die Schlussredaktion kürzte.
 *
 *   data/analyse/analysen.json     gerechnet von scripts/build_analysen.py
 *   data/analyse/lager.tsv         Seite jedes Redners mit Beleg, von Hand gepflegt
 *   data/analyse/weggefallen.tsv   Stellen, die der Schlussredaktion fehlen, von Hand gepflegt
 *
 * Adresse: #/ressourcen/gespraech[?von=…&auf=…]
 */
(function (root) {
  "use strict";

  const BASE = "data/analyse/", FINAL = "a_v_1447_schlussredaktion";
  const SCRIBES = { H: "a_v_1443_hertwig", C: "a_v_1444_cyro", O: "a_v_1445_schoeni", R: "a_v_1446_ruemlang" };
  const PARTIES = { reformiert: "reformiert", altglaeubig: "altgläubig", gegen4: "nur gegen die 4. Schlussrede", leitung: "Gesprächsleitung" };
  const KINDS = { votum: "ganzes Votum", argument: "Argument", anknuepfung: "Anknüpfung" };
  const LISTED = 12, RANGE = [-40, 25];
  const state = { data: null, von: "", auf: "" };
  let pending = null;

  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const number = (n) => String(n).replace(/\B(?=(\d{3})+$)/g, " ");
  const signed = (x) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${String(Math.abs(x)).replace(".", ",")}`;
  const vote = (n, text) => `<a href="#/vergleich/redaktionen/votum-${n}">${text || `Votum ${n}`}</a>`;
  const label = (these) => (these === "0" ? "Eröffnung" : these === "Schluss" ? "Schluss" : `${these}. Schlussrede`);

  function parseUrl(extra) {
    const m = String(extra || "").match(/^gespraech(?:\?(.*))?$/);
    if (!m) return null;
    const given = new URLSearchParams(m[1] || "");
    return { von: given.get("von") || "", auf: given.get("auf") || "" };
  }

  function buildUrl(view) {
    return `#/ressourcen/gespraech${view.von && view.auf ? `?von=${encodeURIComponent(view.von)}&auf=${encodeURIComponent(view.auf)}` : ""}`;
  }

  const percent = (part, all) => (all ? Math.round((100 * part) / all) : 0);

  /* Redner nach Seite und Redemenge; Antworten als Tabelle Redner × Redner. */
  function matrix(speakers, pairs, most) {
    const order = Object.keys(PARTIES), used = new Set(pairs.flatMap((p) => [p.von, p.auf]));
    const names = speakers.filter((s) => used.has(s.name)).slice(0, most).sort((a, b) => order.indexOf(a.lager) - order.indexOf(b.lager) || b.woerter - a.woerter);
    const count = new Map(pairs.map((p) => [`${p.von}|${p.auf}`, p.stellen.length]));
    const cells = names.map((a) => names.map((b) => count.get(`${a.name}|${b.name}`) || 0));
    return { names, cells, inside: cells.flat().reduce((x, y) => x + y, 0), all: pairs.reduce((x, p) => x + p.stellen.length, 0) };
  }

  /* Punkte einer Zeile so stapeln, dass sie sich nicht verdecken. */
  function swarm(values, step) {
    const seen = new Map();
    return values.map((v) => {
      const bin = Math.round(v / step), n = seen.get(bin) || 0;
      seen.set(bin, n + 1);
      return [bin * step, n % 2 ? (n + 1) / 2 : -n / 2];
    });
  }

  async function get(path, kind) {
    const response = await fetch(BASE + path);
    if (!response.ok) throw new Error(`${path}: ${response.status}`);
    return kind === "json" ? response.json() : root.parseTsv(await response.text());
  }

  function load() {
    if (!pending) {
      pending = Promise.all([get("analysen.json", "json"), get("lager.tsv"), get("weggefallen.tsv")])
        .then(([numbers, parties, lost]) => { state.data = { numbers, parties, lost }; return state.data; })
        .catch((error) => { pending = null; throw error; });
    }
    return pending;
  }

  /* ---- Redeanteile ---- */

  const legend = (keys) => `<div class="us-legend">${keys.map((k) => `<span><span class="us-key ge-${k}"></span>${PARTIES[k]}</span>`).join("")}</div>`;

  function sharesHtml() {
    const { redner, thesen } = state.data.numbers.anteile, keys = Object.keys(PARTIES), all = redner.reduce((x, r) => x + r.woerter, 0);
    const party = (k) => percent(redner.filter((r) => r.lager === k).reduce((x, r) => x + r.woerter, 0), all);
    const top = redner.slice(0, LISTED), most = top[0].woerter;
    return `<h3>Redeanteile</h3>
      <p class="us-text">Die Schlussredaktion umfasst ${number(all)} Wörter. ${party("reformiert")} % davon sprechen die Reformierten, ${party("altglaeubig")} % die Altgläubigen. Ausgeglichen war das Gespräch bei der 2., 5. und 10. Schlussrede.
        Bei der 4., der zweitlängsten, schwiegen die Altgläubigen fast: Dort stritten die Reformierten mit Benedikt Burgauer, der sonst auf ihrer Seite stand.</p>
      ${legend(keys)}
      <div class="ge-two"><table class="us-bars"><caption>Nach Schlussrede</caption><thead><tr><th scope="col">Teil</th><th scope="col">Anteile</th><th scope="col">Wörter</th></tr></thead><tbody>${thesen.map((t) => {
        const sum = keys.reduce((x, k) => x + (t[k] || 0), 0);
        return `<tr><th scope="row">${label(t.these)}</th><td><div class="us-bar">${keys.filter((k) => t[k]).map((k) => `<span class="ge-${k}" style="flex:${t[k]}" title="${PARTIES[k]}: ${percent(t[k], sum)} %">${percent(t[k], sum) >= 12 ? `<i>${percent(t[k], sum)}</i>` : ""}</span>`).join("")}</div></td><td class="us-num">${number(sum)}</td></tr>`;
      }).join("")}</tbody></table>
      <table class="us-bars"><caption>Die zwölf meistsprechenden Redner</caption><thead><tr><th scope="col">Redner</th><th scope="col">Wörter</th><th scope="col">Anteil</th></tr></thead><tbody>${top.map((r) =>
        `<tr><th scope="row">${esc(r.name)}</th><td><div class="us-bar"><span class="ge-${r.lager}" style="flex:${r.woerter}" title="${number(r.woerter)} Wörter in ${r.voten} Voten"></span><b style="flex:${most - r.woerter}"></b></div></td><td class="us-num">${String((100 * r.woerter / all).toFixed(1)).replace(".", ",")} %</td></tr>`).join("")}</tbody></table></div>`;
  }

  /* ---- Antworten ---- */

  function answersHtml() {
    const a = state.data.numbers.antworten, m = matrix(state.data.numbers.anteile.redner, a.paare, LISTED), top = Math.max(...m.cells.flat());
    const crossed = a.lager.filter(([x, y]) => x !== y && x !== "leitung").reduce((x, r) => x + r[2], 0);
    const [openR, allR] = a.ohne_antwort.reformiert, [openA, allA] = a.ohne_antwort.altglaeubig;
    const partners = (name) => new Set(a.paare.flatMap((p) => (p.von === name ? [p.auf] : p.auf === name ? [p.von] : []))).size;
    const [midR, midAllR] = a.ohne_antwort_mitten.reformiert, [midA, midAllA] = a.ohne_antwort_mitten.altglaeubig;
    const pair = a.paare.find((p) => p.von === state.von && p.auf === state.auf);
    return `<h3>Wer antwortete wem?</h3>
      <p class="us-text">${m.all} Antworten lassen sich einem früheren Votum zuordnen, ${crossed} davon gehen von einer Seite zur anderen. Am dichtesten ist der Streit zwischen Zwingli und Burgauer über das Abendmahl.
        Zwingli antwortet am häufigsten und hat auch die meisten Gegenüber, ${partners("Huldrych Zwingli")} Personen. Eine vermittelnde Person gibt es in diesem Netz nicht. Burgauer steht zwar zwischen den Seiten, streitet aber nur mit den Reformierten.
        Zustimmung zur eigenen Seite ist hier nicht mitgezählt, sie steht unter den <a href="#/ressourcen/verweise?art=zustimmung">Verweisen</a>.</p>
      <div class="rd-scroll"><table class="ge-matrix"><caption>Zahl der Antworten. Zeile: wer antwortet. Spalte: wem. Ein Klick zeigt die Voten.</caption>
        <thead><tr><td></td>${m.names.map((n) => `<th scope="col"><span><span class="us-key ge-${n.lager}"></span>${esc(n.name.split(" ").pop())}</span></th>`).join("")}</tr></thead>
        <tbody>${m.names.map((from, i) => `<tr><th scope="row"><span class="us-key ge-${from.lager}"></span>${esc(from.name)}</th>${m.cells[i].map((n, j) => {
          const to = m.names[j], on = state.von === from.name && state.auf === to.name;
          return n ? `<td><button type="button" class="${on ? "ge-on" : ""}" data-von="${esc(from.name)}" data-auf="${esc(to.name)}" style="--n:${Math.round(100 * Math.sqrt(n / top))}%"${n / top > 0.3 ? ' data-dark=""' : ""} title="${esc(from.name)} antwortet ${esc(to.name)}: ${n}-mal">${n}</button></td>` : "<td></td>";
        }).join("")}</tr>`).join("")}</tbody></table></div>
      ${legend(["reformiert", "altglaeubig", "gegen4"])}
      <div id="ge-pair" aria-live="polite">${pair ? `<p class="us-text"><b>${esc(pair.von)} antwortet ${esc(pair.auf)}</b>, ${pair.stellen.length}-mal: ${pair.stellen.map(([x, y]) => `${vote(x, x)} auf ${vote(y, y)}`).join(" · ")}</p>` : ""}</div>
      <h4>Wessen Voten blieben ohne Antwort?</h4>
      <p class="us-text">Von ${allA} Voten der Altgläubigen blieben nur ${openA} ohne erkennbare Antwort (${percent(openA, allA)} %), von ${allR} der Reformierten ${openR} (${percent(openR, allR)} %). Die Reformierten behielten also meist das letzte Wort.
        Gezählt sind Voten ab 40 Wörtern. Ohne die eröffnenden und abschliessenden Voten jeder Schlussrede bleibt der Abstand gleich gross: ${percent(midA, midAllA)} gegen ${percent(midR, midAllR)} %. Eine Antwort zählt nur, wenn der Text selbst sie zu erkennen gibt.</p>
      <details class="ge-more"><summary>Die längsten Voten ohne erkennbare Antwort</summary><ol>${a.laengste_ohne_antwort.map(([n, who, these, words]) => `<li>${vote(n)}, ${esc(who)}, ${label(these)}, ${number(words)} Wörter</li>`).join("")}</ol></details>`;
  }

  /* ---- Kürzungen ---- */

  function plotHtml(k) {
    const speakers = new Map(state.data.numbers.anteile.redner.map((r) => [r.name, r.lager])), keys = ["reformiert", "altglaeubig", "gegen4"];
    const [lo, hi] = RANGE, W = 760, left = 24, x = (v) => left + ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * (W - 2 * left);
    const heights = { reformiert: 150, altglaeubig: 150, gegen4: 90 };
    let y = 0;
    const rows = keys.map((key) => {
      const own = k.voten.filter(([n]) => speakers.get(state.data.speaker(n)) === key), mid = y + 24 + (heights[key] - 24) / 2;
      const dots = swarm(own.map((v) => v[1]), 1).map(([v, n], i) => `<circle class="ge-dot ge-${key}" cx="${x(v).toFixed(1)}" cy="${(mid + n * Math.min(5, (heights[key] - 30) / 42)).toFixed(1)}" r="3.2"><title>Votum ${own[i][0]}, ${esc(state.data.speaker(own[i][0]))}: ${signed(own[i][1])} %</title></circle>`).join("");
      const out = `<text x="${left}" y="${y + 14}" class="ge-label">${PARTIES[key]}, ${own.length} Voten, Median ${signed(k.lager[key].median)} %, Mittel ${signed(k.lager[key].mittel)} %</text>${dots}`;
      y += heights[key];
      return out;
    }).join("");
    const ticks = [-40, -30, -20, -10, 0, 10, 20];
    return `<figure class="ge-plot"><div class="rd-scroll"><svg viewBox="0 0 ${W} ${y + 26}" role="img" aria-label="Länge jedes Votums in der Schlussredaktion gegenüber den vier Schreibern">
      ${ticks.map((t) => `<line x1="${x(t)}" x2="${x(t)}" y1="18" y2="${y}" class="${t ? "ge-grid" : "ge-zero"}"/><text x="${x(t)}" y="${y + 16}" text-anchor="middle" class="ge-tick">${signed(t)} %</text>`).join("")}${rows}</svg></div>
      <figcaption>Jeder Punkt ist ein Votum: links kürzer, rechts länger als der Median der vier Schreiber. Werte ausserhalb von −40 bis +25 % stehen am Rand.</figcaption></figure>`;
  }

  function lostHtml(l) {
    const page = (key, n) => root.Bezuege.pageAddress(key, n), scribe = SCRIBES[l.zeuge];
    return `<tr><td>${esc(l.sprecher)}<div class="us-soft">${vote(l.votum)}</div></td><td>${KINDS[l.art]}<div class="us-soft">rund ${esc(l.umfang)} Wörter</div></td>
      <td>${esc(l.erklaerung)}<div class="bz-quote">«${esc(l.wortlaut)} …»</div></td>
      <td><a href="${page(scribe, l.seite)}">${esc(root.witnessShort(scribe))}, S.&nbsp;${esc(l.seite)}</a><br><a href="${page(FINAL, l.seite_s)}">Schlussredaktion, S.&nbsp;${esc(l.seite_s)}</a></td></tr>`;
  }

  function cutsHtml() {
    const k = state.data.numbers.kuerzung, side = new Map(state.data.parties.map((p) => [p.sprecher, p.lager])), groups = ["altglaeubig", "reformiert", "gegen4"];
    const sum = (g) => state.data.lost.filter((l) => side.get(l.sprecher) === g).reduce((x, l) => x + Number(l.umfang), 0), decimal = (x) => String(x).replace(".", ",");
    return `<h3>Kürzte die Schlussredaktion die Altgläubigen?</h3>
      <p class="us-text"><b>Im Ganzen nein, an einzelnen Stellen fällt aber mehr von ihnen weg.</b> Für ${k.voten.length} Voten ist die Länge in der Schlussredaktion mit den vier Schreibern verglichen. Das mittlere Votum ist auf beiden Seiten gleich lang wie dort.
        Im Durchschnitt sind die Voten der Altgläubigen ${decimal(Math.abs(k.unterschied))} % kürzer als die der Reformierten. Das liegt an der Grenze des Zufalls (Vertauschen der Redner: p = ${decimal(k.p)}; ohne die stärksten Ausreisser p = ${decimal(k.ohne_ausreisser.p)}).</p>
      ${plotHtml(k)}
      <h4>Was wegfiel</h4>
      <p class="us-text">Diese Stellen haben mindestens drei der vier Schreiber, die Schlussredaktion hat sie nicht. Es sind rund ${sum("altglaeubig")} Wörter der Altgläubigen, ${sum("reformiert")} der Reformierten und ${sum("gegen4")} Burgauers.
        Das meiste geht auf einen Wortwechsel über die Messe zurück, der ganz fehlt: ein Votum Murers und Zwinglis Antwort. Auch der Druck von 1528 hat ihn darum nicht.
        Eine Absicht lässt sich daraus nicht ablesen. Murers, Zwinglis und das folgende Votum Mannbergers beginnen alle mit «Diewyl»; ein Schreiber kann beim Abschreiben von einem zum anderen gesprungen sein. Murers Beleg aus Baruch fehlt genau dort, wo in der Schlussredaktion eine neue Seite beginnt.</p>
      <div class="rd-scroll"><table class="rd-table ge-lost"><thead><tr><th>Redner</th><th>Art</th><th>Was fehlt</th><th>Seiten</th></tr></thead>
        ${groups.map((g) => `<tbody><tr class="ge-group"><th colspan="4"><span class="us-key ge-${g}"></span>${PARTIES[g]}</th></tr>${state.data.lost.filter((l) => side.get(l.sprecher) === g).map(lostHtml).join("")}</tbody>`).join("")}</table></div>
      <details class="ge-more"><summary>Wie die Redner den Seiten zugeordnet sind</summary><div class="rd-scroll"><table class="rd-table"><thead><tr><th>Redner</th><th>Seite</th><th>Beleg</th></tr></thead><tbody>${state.data.parties.map((p) =>
        `<tr><td>${esc(p.sprecher)}</td><td>${PARTIES[p.lager]}</td><td>${esc(p.beleg)}</td></tr>`).join("")}</tbody></table></div></details>`;
  }

  function note() {
    return `Drei Auswertungen der 629 Voten: Redeanteile, Antworten und Kürzungen. Grundlage sind die maschinellen Lesungen der Handschriften und die <a href="#/ressourcen/verweise">Verweise zwischen Voten</a>.
      Die Zuordnung der Redner zu einer Seite folgt ihrer Unterschrift am Ende der Disputation (<a href="#/ressourcen/unterschriften">Unterschriften</a>). Auswahl und Deutung stammen von einem Sprachmodell und sind nicht von Fachleuten geprüft.`;
  }

  function render() {
    const host = document.getElementById("ge-root");
    if (!host || !state.data) return;
    const hash = buildUrl(state);
    if (root.location.hash !== hash) root.history.replaceState(null, "", hash);
    host.innerHTML = sharesHtml() + answersHtml() + cutsHtml();
    host.querySelectorAll("[data-von]").forEach((b) => b.addEventListener("click", () => {
      const again = state.von === b.dataset.von && state.auf === b.dataset.auf;
      Object.assign(state, again ? { von: "", auf: "" } : { von: b.dataset.von, auf: b.dataset.auf });
      const at = root.scrollY;
      render();
      root.scrollTo(0, at);
    }));
  }

  async function show(view) {
    const host = document.getElementById("ge-root");
    if (view) Object.assign(state, view);
    if (!state.data) host.innerHTML = '<p class="vg-empty">Lade Auswertung…</p>';
    try {
      await load();
      if (!state.data.speaker) {
        const names = new Map((await (await fetch("data/comparison/redaktionen/index.json")).json()).voten.map((v) => [v.n, v.sprecher]));
        state.data.speaker = (n) => names.get(n);
      }
    } catch (error) {
      host.innerHTML = '<p class="vg-warn">Die Auswertung konnte nicht geladen werden.</p>';
      return;
    }
    if (host.style.display === "none") return;
    document.getElementById("reg-note").innerHTML = note();
    render();
  }

  root.Gespraech = { parseUrl, buildUrl, matrix, swarm, load, show };
}(typeof window === "undefined" ? globalThis : window));
