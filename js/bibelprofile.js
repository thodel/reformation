/*
 * Aus welchen Teilen der Bibel die Redner schöpften und welche Kapitel beide Seiten beanspruchten.
 *
 *   data/analyse/bibelprofile.json           gerechnet von scripts/build_bibelprofile.py
 *   data/analyse/bibelstellen_streit.tsv     Lesarten der umstrittenen Kapitel, von Hand gepflegt
 *   data/register/bible_citations.json       die einzelnen Nennungen als Belege
 *
 * Adresse: #/ressourcen/bibelprofile[?redner=…&gruppe=…]
 */
(function (root) {
  "use strict";

  const SOURCES = ["data/analyse/bibelprofile.json", "data/analyse/bibelstellen_streit.tsv", "data/register/bible_citations.json"];
  const PARTIES = { reformiert: "reformiert", altglaeubig: "altgläubig", gegen4: "nur gegen die 4. Schlussrede" };
  const CHAPTERS = 12;
  const state = { data: null, redner: "", gruppe: "" };
  let pending = null;

  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const decimal = (x) => String(x).replace(".", ",");
  const percent = (part, all) => (all ? Math.round((100 * part) / all) : 0);
  const spaced = (book) => String(book).replace(/^(\d)/, "$1 ");
  const vote = (n, text) => `<a href="#/vergleich/redaktionen/votum-${n}">${text || `Votum ${n}`}</a>`;
  const passage = (text) => `<a href="#/ressourcen/bibelstellen?q=${encodeURIComponent(text)}">${esc(text)}</a>`;
  const last = (name) => name.split(" ").pop();

  function parseUrl(extra) {
    const m = String(extra || "").match(/^bibelprofile(?:\?(.*))?$/);
    if (!m) return null;
    const given = new URLSearchParams(m[1] || "");
    return { redner: given.get("redner") || "", gruppe: given.get("gruppe") || "" };
  }

  function buildUrl(view) {
    const given = ["redner", "gruppe"].filter((k) => view[k]).map((k) => `${k}=${encodeURIComponent(view[k])}`);
    return `#/ressourcen/bibelprofile${given.length ? `?${given.join("&")}` : ""}`;
  }

  /* Kapitel, die beide Seiten oft nennen: geordnet nach der schwächeren Seite, dann nach allen Nennungen. */
  function disputed(chapters, most) {
    const other = (c) => c[3] + c[4], all = (c) => c[2] + other(c);
    return chapters.filter((c) => c[2] && other(c))
      .sort((a, b) => Math.min(b[2], other(b)) - Math.min(a[2], other(a)) || all(b) - all(a)).slice(0, most);
  }

  /* Anteil der Nennungen in Kapiteln, die Reformierte und Altgläubige beide nennen. */
  function shared(chapters) {
    const both = chapters.filter((c) => c[2] && c[3]), sum = (list, i) => list.reduce((x, c) => x + c[i], 0);
    return { both: both.length, all: chapters.length, reformiert: percent(sum(both, 2), sum(chapters, 2)), altglaeubig: percent(sum(both, 3), sum(chapters, 3)) };
  }

  /* Die häufigsten Werte eines Redners, Gleiches in der Reihenfolge des ersten Auftretens. */
  function ranking(entries, key, most) {
    const count = new Map();
    entries.forEach((e) => { const k = key(e); if (k) count.set(k, (count.get(k) || 0) + 1); });
    return [...count].sort((a, b) => b[1] - a[1]).slice(0, most);
  }

  async function get(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error(`${path}: ${response.status}`);
    return path.endsWith(".json") ? response.json() : root.parseTsv(await response.text());
  }

  function load() {
    if (!pending) {
      pending = Promise.all(SOURCES.map(get)).then(([numbers, readings, citations]) => {
        state.data = { numbers, readings, citations: citations.stellen };
        return state.data;
      }).catch((error) => { pending = null; throw error; });
    }
    return pending;
  }

  const chip = (party) => `<span class="us-key ge-${party}" title="${PARTIES[party]}"></span>`;
  const firm = (r) => r.fest.map((i) => ({ group: state.data.numbers.gruppen[i].name, seen: r.gruppen[i], expected: r.erwartet[i] }));

  /* ---- Übersicht: Redner × Gruppe ---- */

  function overviewHtml() {
    const { redner, gruppen, alle, vergleiche, uebrige } = state.data.numbers, total = alle.reduce((x, n) => x + n, 0);
    const top = Math.max(...redner.flatMap((r) => r.gruppen.map((n) => n / r.nennungen)));
    const density = (r) => (1000 * r.nennungen) / r.woerter, five = redner.slice(0, 5).sort((a, b) => density(b) - density(a));
    const found = redner.flatMap((r) => firm(r).map((f) => `<b>${esc(r.name)}</b> nennt ${f.seen}-mal die Gruppe «${f.group}», zu erwarten wären ${Math.round(f.expected)}`));
    return `<h3>Bibelprofile der Redner</h3>
      <p class="us-text">Was jemand zitiert, hängt zuerst vom Thema ab: Wer zur 4. Schlussrede spricht, nennt das Abendmahl. Jede Zahl steht deshalb neben einer erwarteten: So oft müsste der Redner diese Bücher nennen, wenn er zitierte wie die anderen zu denselben Schlussreden.</p>
      <p class="us-text">${found.length ? `<b>Ein eigenes Profil ist nur vereinzelt sicher nachweisbar.</b> ${found.join("; ")}.` : "<b>Kein Redner weicht so stark ab, dass der Zufall ausgeschlossen ist.</b>"} Alle anderen Abweichungen sind so klein oder beruhen auf so wenigen Voten, dass sie auch Zufall sein können.
        Deutlich verschieden ist die Dichte: Von den fünf mit den meisten Nennungen zitiert ${esc(five[0].name)} am dichtesten (${decimal(density(five[0]).toFixed(1))} Nennungen auf 1000 Wörter), ${esc(five[4].name)} am sparsamsten (${decimal(density(five[4]).toFixed(1))}).</p>
      <div class="rd-scroll"><table class="ge-matrix bp-matrix"><caption>Anteil der Büchergruppen an allen Nennungen eines Redners, in Prozent. ▲ mehr, ▼ weniger als erwartet und nicht durch Zufall erklärbar. Ein Klick zeigt die Belege.</caption>
        <thead><tr><td></td>${gruppen.map((g) => `<th scope="col"><span>${esc(g.name)}</span></th>`).join("")}<th scope="col"><span>Nennungen</span></th><th scope="col"><span>auf 1000 Wörter</span></th></tr></thead>
        <tbody>${redner.map((r) => `<tr${r.name === state.redner ? ' class="bp-row"' : ""}><th scope="row">${chip(r.lager)}<button type="button" class="bp-name" data-redner="${esc(r.name)}" aria-pressed="${r.name === state.redner}">${esc(r.name)}</button></th>${r.gruppen.map((n, i) => {
          const share = n / r.nennungen, mark = r.fest.includes(i) ? (n > r.erwartet[i] ? " ▲" : " ▼") : "", on = r.name === state.redner && gruppen[i].id === state.gruppe;
          return n ? `<td><button type="button"${on ? ' class="ge-on"' : ""} data-redner="${esc(r.name)}" data-gruppe="${gruppen[i].id}" style="--n:${Math.round((100 * share) / top)}%"${share / top > 0.75 ? ' data-dark=""' : ""} title="${esc(r.name)}, ${esc(gruppen[i].name)}: ${n} von ${r.nennungen} Nennungen, erwartet ${decimal(r.erwartet[i])}">${percent(n, r.nennungen)}${mark}</button></td>` : "<td></td>";
        }).join("")}<td class="bp-num">${r.nennungen}</td><td class="bp-num">${decimal(density(r).toFixed(1))}</td></tr>`).join("")}
        <tr class="bp-all"><th scope="row">alle Redner</th>${alle.map((n) => `<td class="bp-num">${percent(n, total)}</td>`).join("")}<td class="bp-num">${total}</td><td></td></tr></tbody></table></div>
      <div class="us-legend">${Object.keys(PARTIES).map((k) => `<span>${chip(k)}${PARTIES[k]}</span>`).join("")}</div>
      <details class="ge-more"><summary>Wie gerechnet wurde</summary>
        <p class="us-text">Gezählt ist jede Nennung eines biblischen Buchs in der Schlussredaktion. Ein Profil haben die ${redner.length} Redner mit mindestens 30 Nennungen; ${uebrige.redner} weitere kommen zusammen auf ${uebrige.nennungen}.
          Ein Votum nennt oft mehrere Stellen hintereinander. Der Test vertauscht deshalb ganze Voten zwischen den Rednern derselben Schlussrede, 10 000-mal. Bei ${vergleiche} Vergleichen weichen einige immer zufällig ab; ein Pfeil steht nur, wo der Befund auch danach gilt (Bonferroni, 5 %).
          Die Gruppen folgen der heutigen Einteilung. 1528 galt der Hebräerbrief als Brief des Paulus; auch so gerechnet bleibt Bucers Vorliebe für Paulus bestehen.</p></details>`;
  }

  /* ---- Ein Redner ---- */

  function speakerHtml() {
    const { redner, gruppen } = state.data.numbers, r = redner.find((x) => x.name === state.redner);
    const own = state.data.citations.filter((e) => e.wer === r.name), group = gruppen.find((g) => g.id === state.gruppe);
    const top = Math.max(...r.gruppen, ...r.erwartet), at = (n) => `${((100 * n) / top).toFixed(1)}%`;
    const books = ranking(own, (e) => e.b, 6), chapters = ranking(own, (e) => e.k && `${spaced(e.b)} ${e.k}`, 8).filter((x) => x[1] > 1);
    const evidence = group ? own.filter((e) => group.buecher.includes(e.b)) : [];
    return `<h3 id="bp-speaker">${esc(r.name)} <span class="us-soft">${chip(r.lager)}${PARTIES[r.lager]}</span></h3>
      <p class="us-text">${r.nennungen} Nennungen in ${r.voten_mit} von ${r.voten} Voten. ${firm(r).length ? firm(r).map((f) => `Auffällig ist die Gruppe «${f.group}»: ${f.seen} Nennungen statt der erwarteten ${Math.round(f.expected)}.`).join(" ") : "Keine Abweichung ist gross genug, um den Zufall auszuschliessen."}</p>
      <div class="ge-two"><table class="us-bars bp-bars"><caption>Nennungen; der Strich zeigt die erwartete Zahl</caption><thead><tr><th scope="col">Bücher</th><th scope="col">Nennungen</th><th scope="col">gezählt / erwartet</th></tr></thead><tbody>${gruppen.map((g, i) =>
        `<tr${g.id === state.gruppe ? ' class="bp-on"' : ""}><th scope="row">${r.gruppen[i] ? `<button type="button" data-redner="${esc(r.name)}" data-gruppe="${g.id}">${esc(g.name)}</button>` : esc(g.name)}</th><td><div class="bp-track"><span class="bp-fill" style="width:${at(r.gruppen[i])}"></span><b style="left:${at(r.erwartet[i])}"></b></div></td><td class="us-num">${r.gruppen[i]} / ${decimal(r.erwartet[i])}</td></tr>`).join("")}</tbody></table>
      <div><h4>Am häufigsten genannt</h4><p class="us-text"><b>Bücher:</b> ${books.map(([b, n]) => `${esc(spaced(b))} (${n})`).join(", ")}</p>
        ${chapters.length ? `<p class="us-text"><b>Kapitel:</b> ${chapters.map(([c, n]) => `${passage(c)} (${n})`).join(", ")}</p>` : ""}
        <p class="us-text"><a href="#/ressourcen/bibelstellen?q=${encodeURIComponent(r.name)}">Alle Nennungen von ${esc(last(r.name))} in den Bibelstellen</a></p></div></div>
      <div id="bp-evidence" aria-live="polite">${group ? `<h4>${esc(r.name)}, ${esc(group.name)}: ${evidence.length} ${evidence.length === 1 ? "Nennung" : "Nennungen"}</h4>
        <div class="rd-scroll"><table class="rd-table"><thead><tr><th>Stelle</th><th>Votum</th><th>Schlussredaktion</th><th>Wortlaut</th></tr></thead><tbody>${evidence.map((e) =>
          `<tr><td>${esc(spaced(e.b))}${e.k ? ` ${e.k}` : ""}${e.von ? `,${e.von}${e.bis > e.von ? `–${e.bis}` : ""}` : ""}</td><td>${vote(e.v, e.v)}</td><td><a href="#/disputation/a-v-1447/${e.s}">S.&nbsp;${e.s}</a></td><td>${e.zitat ? `«${esc(e.zitat)}»` : `<span class="us-soft">nur genannt: «${esc(e.wort)}»</span>`}</td></tr>`).join("")}</tbody></table></div>` : ""}</div>`;
  }

  /* ---- Umstrittene Kapitel ---- */

  function disputedHtml() {
    const { kapitel } = state.data.numbers, s = shared(kapitel), rows = disputed(kapitel, CHAPTERS), keys = Object.keys(PARTIES);
    const most = Math.max(...rows.map((c) => c[2] + c[3] + c[4])), reading = new Map(state.data.readings.map((r) => [`${r.buch} ${r.kapitel}`, r]));
    return `<h3>Dieselben Kapitel, verschieden gelesen</h3>
      <p class="us-text">Meist führen beide Seiten dieselben Kapitel an. Von ${s.all} genannten Kapiteln nennen Reformierte und Altgläubige ${s.both} gemeinsam; in diese fallen ${s.altglaeubig} % der Nennungen der Altgläubigen und ${s.reformiert} % der Reformierten. Bei den häufigsten stritten sie darum, was die Stelle heisst.</p>
      <div class="us-legend">${keys.map((k) => `<span>${chip(k)}${PARTIES[k]}</span>`).join("")}</div>
      <div class="rd-scroll"><table class="rd-table bp-dispute"><caption class="us-soft">Die ${rows.length} Kapitel, die beide Seiten am häufigsten nennen. Zahlen in der Reihenfolge der Legende. Burgauer und Althamer zählen hier zur Gegenseite der Reformierten.</caption><thead><tr><th>Kapitel</th><th>Nennungen</th><th>Worum es ging</th></tr></thead><tbody>${rows.map((c) => {
        const r = reading.get(`${c[0]} ${c[1]}`), sum = c[2] + c[3] + c[4];
        return `<tr><td><b>${passage(`${spaced(c[0])} ${c[1]}`)}</b></td><td><div class="us-bar">${keys.map((k, i) => (c[i + 2] ? `<span class="ge-${k}" style="flex:${c[i + 2]}" title="${PARTIES[k]}: ${c[i + 2]}"></span>` : "")).join("")}${most > sum ? `<b style="flex:${most - sum}"></b>` : ""}</div><span class="us-soft">${keys.map((k, i) => `<span title="${PARTIES[k]}">${c[i + 2]}</span>`).join(" / ")}</span></td>
          <td>${r ? `<b>${esc(r.frage)}</b> <span class="us-soft">Vers ${esc(r.verse)}</span><ul><li>${esc(r.reformiert)}</li><li>${esc(r.gegenseite)}</li></ul><div class="us-soft">Voten ${r.voten.split(" ").map((n) => vote(n, n)).join(", ")}</div>` : '<span class="us-soft">nicht einzeln ausgewertet</span>'}</td></tr>`;
      }).join("")}</tbody></table></div>`;
  }

  function note() {
    return `Grundlage sind die ${state.data.citations.length} <a href="#/ressourcen/bibelstellen">Bibelstellen</a>, die die Redner in der Schlussredaktion nennen, und die Zuordnung der Redner zu einer Seite wie bei den <a href="#/ressourcen/gespraech">Redeanteilen</a>.
      Stellen, Lesarten und Deutung stammen von einem Sprachmodell und sind nicht von Fachleuten geprüft.`;
  }

  function render() {
    const host = document.getElementById("bp-root"), { redner, gruppen } = state.data.numbers;
    if (!host) return;
    const known = redner.some((r) => r.name === state.redner);
    if (!gruppen.some((g) => g.id === state.gruppe) || !known) state.gruppe = "";
    const hash = buildUrl(known ? state : { redner: "", gruppe: "" });
    if (!known) state.redner = (redner.find((r) => r.fest.length) || redner[0]).name;
    if (root.location.hash !== hash) root.history.replaceState(null, "", hash);
    host.innerHTML = overviewHtml() + speakerHtml() + disputedHtml();
    host.querySelectorAll("button[data-redner]").forEach((b) => b.addEventListener("click", () => {
      const inTable = Boolean(b.closest(".bp-matrix")), selector = b.dataset.gruppe ? `[data-redner="${b.dataset.redner}"][data-gruppe="${b.dataset.gruppe}"]` : `.bp-name[data-redner="${b.dataset.redner}"]`;
      const again = b.dataset.gruppe && state.redner === b.dataset.redner && state.gruppe === b.dataset.gruppe;
      Object.assign(state, { redner: b.dataset.redner, gruppe: again ? "" : b.dataset.gruppe || "" });
      const y = root.scrollY;
      render();
      root.scrollTo(0, y);
      const same = host.querySelector(`${inTable ? ".bp-matrix" : ".bp-bars"} ${selector}`);
      if (same) same.focus({ preventScroll: true });
      const target = document.getElementById(state.gruppe ? "bp-evidence" : "bp-speaker");
      if (!again && target.getBoundingClientRect().top > root.innerHeight - 120) target.scrollIntoView({ block: inTable ? "start" : "nearest" });
    }));
  }

  async function show(view) {
    const host = document.getElementById("bp-root");
    if (view) Object.assign(state, view);
    if (!state.data) host.innerHTML = '<p class="vg-empty">Lade Auswertung…</p>';
    try {
      await load();
    } catch (error) {
      host.innerHTML = '<p class="vg-warn">Die Auswertung konnte nicht geladen werden.</p>';
      return;
    }
    if (host.style.display === "none") return;
    document.getElementById("reg-note").innerHTML = note();
    render();
  }

  root.Bibelprofile = { parseUrl, buildUrl, disputed, shared, ranking, load, show };
}(typeof window === "undefined" ? globalThis : window));
