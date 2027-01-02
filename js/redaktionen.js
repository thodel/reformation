/*
 * Ansicht «Redaktionen» im Vergleich: welchem Protokoll folgt die
 * Schlussredaktion, und wo?
 *
 * Die Zahlen und Texte rechnet scripts/build_redaktionen.py vor
 * (data/comparison/redaktionen/). Die am Bild geprüften Belege stehen von Hand
 * in data/segments/redaktionen_befunde.json. Diese Datei zeichnet nur.
 *
 * Adressen: #/vergleich/redaktionen[/these-4 | /voten | /belege | /votum-<n>]
 */
(function (root) {
  "use strict";

  const DATA = "data/comparison/redaktionen";
  const FINDINGS = "data/segments/redaktionen_befunde.json";
  const ORDER = ["S", "H", "C", "O", "R", "D"];
  const PROTOCOLS = ["H", "C", "O", "R"];
  const NAME = { S: "Schlussredaktion", H: "Hertwig", C: "Cyro", O: "Schöni", R: "Rümlang", D: "Druck 1528" };
  const VARIANT = { S: "a-v-1447", H: "a-v-1443", C: "a-v-1444", O: "a-v-1445", R: "a-v-1446", D: "druck-1528" };
  const DAYS = { 7: "Dienstag", 8: "Mittwoch", 9: "Donnerstag", 10: "Freitag", 11: "Samstag", 12: "Sonntag",
    13: "Montag", 14: "Dienstag", 15: "Mittwoch", 16: "Donnerstag", 17: "Freitag", 18: "Samstag", 19: "Sonntag",
    20: "Montag", 21: "Dienstag", 23: "Donnerstag", 24: "Freitag", 25: "Samstag", 26: "Sonntag" };
  const TABS = [["", "Stemma und Verlauf"], ["these-4", "4. Schlussrede"], ["voten", "Alle Voten"], ["belege", "Belege"]];

  const state = { index: null, findings: null, view: "", hidden: new Set(), onlyShared: true, thesis: "1", token: 0, passage: null };

  const esc = (v) => String(v).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function parseUrl(hash) {
    const m = String(hash).match(/^#\/vergleich\/redaktionen(?:\/([a-z]+(?:-\d+)?))?$/);
    if (!m) return null;
    const view = m[1] || "";
    return /^(|these-4|voten|belege|votum-\d+)$/.test(view) ? view : "";
  }

  const share = ([mit, gegen]) => (mit + gegen ? mit / (mit + gegen) : null);
  const percent = (value) => (value === null ? "–" : `${Math.round(100 * value)} %`);
  const range = (p) => (p[0] === p[1] ? `${p[0]}` : `${p[0]}–${p[1]}`);
  const pageLink = (k, page, text) =>
    `<a href="#/disputation/${VARIANT[k]}/${page}" title="${esc(NAME[k])}, S. ${page} öffnen">${text || page}</a>`;
  const thesisName = (t) => (t === "0" ? "Eröffnung" : t === "Schluss" ? "Beschluss" : `${t}. Schlussrede`);

  /* The protocols a vote goes with: singular readings shared, most first. */
  function follows(vote) {
    return PROTOCOLS.map((k) => [k, vote.zahl[k][0]]).filter((x) => x[1] > 0).sort((a, b) => b[1] - a[1]);
  }

  function followCell(vote) {
    const list = follows(vote);
    if (!list.length) return '<span class="rd-none">keine</span>';
    return list.map(([k, n]) => `<span class="rd-key rd-${k}">${NAME[k]}&nbsp;${n}</span>`).join(" ");
  }

  function pageCell(vote, k) {
    if ((vote.fehlt || []).includes(k)) return '<td class="rd-miss">fehlt</td>';
    const p = vote.seiten[k];
    if (!p) return "<td>–</td>";
    const moved = vote.umgestellt && vote.umgestellt[k] !== undefined;
    const weak = !moved && k !== "S" && vote.deckung[k] < 35;
    return `<td class="${moved ? "rd-moved" : ""}">${pageLink(k, p[0], range(p))}${
      moved ? '<span class="rd-note">andere Stelle</span>' : ""}${weak ? '<span class="rd-note">nur teilweise</span>' : ""}</td>`;
  }

  function voteTable(votes) {
    let day = null;
    const rows = votes.map((v) => {
      let head = "";
      if (v.tag !== day) {
        day = v.tag;
        head = `<tr class="rd-day"><th colspan="9" scope="rowgroup">${DAYS[day]}, ${day}. Januar 1528</th></tr>`;
      }
      return `${head}<tr>
        <td class="rd-num">${v.n}</td>
        <td><a href="#/vergleich/redaktionen/votum-${v.n}">${esc(v.sprecher)}</a>${
          v.bemerkung ? `<span class="rd-note">${esc(v.bemerkung)}</span>` : ""}</td>
        ${ORDER.map((k) => pageCell(v, k)).join("")}
        <td>${followCell(v)}</td></tr>`;
    }).join("");
    return `<div class="rd-scroll"><table class="rd-table">
      <thead><tr><th>Nr.</th><th>Votum</th>${ORDER.map((k) => `<th>${NAME[k]}</th>`).join("")}
      <th>Sonderlesarten gemeinsam mit</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  const partOf = (page) => state.index.teile.find((t) => page >= t.seiten[0] && page <= t.seiten[1]);

  // ------------------------------------------------------------------ stemma

  function stemma() {
    const parts = state.index.teile;
    const box = (x, y, w, h, cls, title, sub) => `<rect class="rd-box ${cls}" x="${x}" y="${y}" width="${w}" height="${h}" rx="5"/>
      <text class="rd-t" x="${x + w / 2}" y="${y + (sub ? h / 2 - 4 : h / 2 + 5)}">${title}</text>
      ${sub ? `<text class="rd-s" x="${x + w / 2}" y="${y + h / 2 + 14}">${sub}</text>` : ""}`;
    const line = (x1, y1, x2, y2, cls) => {
      const mid = (y1 + y2) / 2;
      return `<path class="rd-edge ${cls || ""}" d="M${x1},${y1} C${x1},${mid} ${x2},${mid} ${x2},${y2 - 7}" marker-end="url(#rd-arrow${cls ? "-" + cls : ""})"/>`;
    };
    const names = { A1: ["1.", "S. 16–270"], B1: ["2.–3.", "S. 276–348"], A2: ["4.", "S. 354–561"], B2: ["5.–10.", "S. 566–750"], A3: ["Schluss", "S. 751 f."] };
    const widths = { A1: 230, B1: 130, A2: 210, B2: 200, A3: 90 };
    let x = 50;
    const segments = parts.map((p) => {
      const seg = { ...p, x, w: widths[p.teil] };
      x += seg.w;
      return seg;
    });
    const centre = { C: 170, H: 390, O: 610, R: 810 };
    const y = { top: 14, prot: 150, s: 330, d: 480 };
    let svg = `<svg class="rd-stemma" viewBox="0 0 960 545" role="img" aria-labelledby="rd-stemma-t">
      <title id="rd-stemma-t">Vorschlag für ein Stemma: Cyro ist Vorlage der 1. und 4. Schlussrede und des Schlussworts, Hertwig der 2., 3. und 5. bis 10. Schlussrede; die Schlussredaktion ist Druckvorlage von 1528.</title>
      <defs>${["", "C", "H"].map((k) => `<marker id="rd-arrow${k ? "-" + k : ""}" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto"><path class="rd-head ${k}" d="M0,0 L10,5 L0,10 z"/></marker>`).join("")}</defs>`;
    for (const k of ["C", "H", "O", "R"]) svg += line(380, y.top + 48, centre[k], y.prot, "");
    for (const k of ["C", "H", "O", "R"]) svg += line(745, y.top + 48, centre[k] + 26, y.prot, "");
    svg += box(240, y.top, 280, 48, "", "Mündliche Disputation", "7. bis 26. Januar 1528");
    svg += box(610, y.top, 270, 48, "", "Eingereichte Schriften", "in die Akten aufgenommen");
    svg += `<rect class="rd-group" x="50" y="${y.prot - 12}" width="860" height="104" rx="8"/>
      <text class="rd-s" x="480" y="${y.prot + 80}">vier Protokolle, miteinander verglichen und ergänzt</text>`;
    svg += box(centre.C - 85, y.prot, 170, 56, "C", "Cyro", "A V 1444") + box(centre.H - 85, y.prot, 170, 56, "H", "Hertwig", "A V 1443")
      + box(centre.O - 85, y.prot, 170, 56, "", "Schöni", "A V 1445") + box(centre.R - 75, y.prot, 150, 56, "", "Rümlang", "A V 1446");
    for (const seg of segments) svg += line(centre[seg.leitet], y.prot + 92, seg.x + seg.w / 2, y.s, seg.leitet);
    for (const seg of segments) {
      svg += `<rect class="rd-seg ${seg.leitet}" x="${seg.x + 1}" y="${y.s}" width="${seg.w - 2}" height="70" rx="4"/>
        <text class="rd-t" x="${seg.x + seg.w / 2}" y="${y.s + 22}">${names[seg.teil][0]}</text>
        <text class="rd-s" x="${seg.x + seg.w / 2}" y="${y.s + 41}">Hand ${seg.hand}</text>
        <text class="rd-s" x="${seg.x + seg.w / 2}" y="${y.s + 58}">${names[seg.teil][1]}</text>`;
    }
    svg += `<text class="rd-s" x="480" y="${y.s + 92}">Schlussredaktion, A V 1447, nach Schlussreden</text>`;
    svg += line(480, y.s + 100, 480, y.d, "") + box(340, y.d, 280, 54, "", "Druck, Zürich, 23. März 1528", "gesetzt nach der Schlussredaktion");
    return `${svg}</svg>`;
  }

  // ----------------------------------------------------------------- profile

  function profile() {
    const rows = [];
    // Two steps of ten pages together: single tens hold too few cases.
    for (let start = 10; start < 760; start += 20) {
      const sum = Object.fromEntries(PROTOCOLS.map((k) => [k, [0, 0]]));
      let any = false;
      for (const p of state.index.profil) {
        if (p.von < start || p.von >= start + 20) continue;
        any = true;
        for (const k of PROTOCOLS) { sum[k][0] += p.zahl[k][0]; sum[k][1] += p.zahl[k][1]; }
      }
      if (any) rows.push({ von: start, bis: start + 19, sum });
    }
    const left = 112, width = 840, height = 58, gap = 20, top = 34;
    const px = (page) => left + ((page - 10) / 760) * width;
    const total = top + PROTOCOLS.length * (height + gap);
    let svg = `<svg class="rd-profile" viewBox="0 0 960 ${total + 22}" role="img" aria-label="Anteil der Sonderlesarten jedes Protokolls, die in der Schlussredaktion wiederkehren, je 20 Seiten. Dieselben Zahlen stehen in der Tabelle darunter.">`;
    for (const part of state.index.teile.slice(0, 4)) {
      const a = px(part.seiten[0]), b = px(part.seiten[1] + 1);
      svg += `<rect class="rd-band" x="${a}" y="18" width="${b - a}" height="${total - 34}"/>
        <text class="rd-s" x="${(a + b) / 2}" y="12">${part.teil === "B1" ? "2.–3." : part.inhalt.replace(" bis ", "–").replace(" Schlussrede", "")}</text>`;
    }
    ["C", "H", "O", "R"].forEach((k, i) => {
      const base = top + i * (height + gap) + height;
      svg += `<text class="rd-t rd-left" x="0" y="${base - height / 2 + 5}">${NAME[k]}</text>
        <line class="rd-axis" x1="${left}" x2="${left + width}" y1="${base}" y2="${base}"/>
        <line class="rd-grid" x1="${left}" x2="${left + width}" y1="${base - height * 0.625}" y2="${base - height * 0.625}"/>
        <text class="rd-s rd-right" x="${left - 5}" y="${base - height * 0.625 + 4}">50&nbsp;%</text>`;
      for (const r of rows) {
        // A share out of two or three cases says nothing.
        const few = r.sum[k][0] + r.sum[k][1] < 5;
        const value = few ? null : share(r.sum[k]);
        const w = ((Math.min(r.bis, 769) + 1 - r.von) / 760) * width - 2, h = Math.min(height, (value || 0) * height * 1.25), a = px(r.von) + 1;
        const tip = `${NAME[k]}, Schlussredaktion S. ${r.von}–${r.bis}: ${r.sum[k][0]} von ${r.sum[k][0] + r.sum[k][1]} Sonderlesarten${few ? ", zu wenige für einen Balken" : ` (${percent(value)})`}`;
        const c = Math.min(3, h);
        if (h > 0) svg += `<path class="rd-bar ${k}" d="M${a},${base} v${-(h - c)} q0,${-c} 3,${-c} h${w - 6} q3,0 3,${c} v${h - c} z"/>`;
        svg += `<rect class="rd-hit" x="${a - 1}" y="${base - height}" width="${w + 2}" height="${height}"><title>${tip}</title></rect>`;
      }
    });
    for (let page = 100; page <= 700; page += 100) svg += `<text class="rd-s" x="${px(page)}" y="${total + 6}">S. ${page}</text>`;
    svg += "</svg>";
    const table = `<div class="rd-scroll"><table class="rd-table rd-small"><thead><tr><th>Seiten</th>${["C", "H", "O", "R"].map((k) => `<th>${NAME[k]}</th>`).join("")}</tr></thead><tbody>${
      rows.map((r) => `<tr><td>${r.von}–${r.bis}</td>${["C", "H", "O", "R"].map((k) =>
        `<td>${r.sum[k][0]} von ${r.sum[k][0] + r.sum[k][1]} (${percent(share(r.sum[k]))})</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    return `<div class="rd-scroll">${svg}</div><details class="rd-details"><summary>Zahlen als Tabelle</summary>${table}</details>`;
  }

  function partTable() {
    return `<div class="rd-scroll"><table class="rd-table"><thead><tr><th>Schlussredaktion</th><th>Hand</th><th>Folgt</th>${
      PROTOCOLS.map((k) => `<th>${NAME[k]}</th>`).join("")}</tr></thead><tbody>${state.index.teile.map((t) => `<tr>
        <td>${esc(t.inhalt)}<span class="rd-note">S. ${t.seiten[0]}–${t.seiten[1]}</span></td><td>${t.hand}</td>
        <td><span class="rd-key rd-${t.leitet}">${NAME[t.leitet]}</span></td>
        ${PROTOCOLS.map((k) => `<td class="${k === t.leitet ? "rd-lead" : ""}">${t.zahl[k][0]} von ${t.zahl[k][0] + t.zahl[k][1]}<span class="rd-note">${percent(share(t.zahl[k]))}</span></td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  }

  function overview() {
    return `
      <p class="rd-lead-text">Die Schlussredaktion folgt nicht einem Protokoll, sondern zweien, abschnittsweise: <strong>Cyro</strong> in der
      1. und 4. Schlussrede und im Schlusswort, <strong>Hertwig</strong> in der 2., 3. und 5. bis 10. Schlussrede. Mit der Vorlage wechselt auch die Schreiberhand.
      Für Schöni und Rümlang ist keine Stelle nachgewiesen, an der sie als Vorlage nötig wären.</p>
      <h3>Vorschlag für ein Stemma</h3>
      <div class="rd-scroll">${stemma()}</div>
      <p class="rd-caption">Farbige Pfeile: Hauptvorlage je Abschnitt. Die Breite der Abschnitte ist nicht massstäblich.</p>
      <ul class="rd-list">
        <li><strong>Gut belegt:</strong> der Wechsel der Hauptvorlage, der gleichzeitige Wechsel der Hand und die Schlussredaktion als Druckvorlage.</li>
        <li><strong>Gut belegt:</strong> Die Vorlagen waren die korrigierten Protokolle. Streichungen, Nachträge und Umstellungszeichen sind ausgeführt.</li>
        <li><strong>Offen:</strong> ob Cyro und Hertwig die Schlussredaktion selbst geschrieben haben (Hand A und Hand B). Das müsste an der Schrift geprüft werden.</li>
        <li><strong>Offen:</strong> ob es zwischen Cyro und der Schlussredaktion eine Zwischenstufe gab. Die Bindung an Cyro ist schwächer als die an Hertwig.</li>
      </ul>
      <p><a href="#/vergleich/redaktionen/belege">Zu den Belegen mit Seitenangaben</a></p>
      <h3>Wo die Schlussredaktion mit wem geht</h3>
      <p>Gezählt sind Stellen, an denen ein Protokoll allein steht und die drei anderen übereinstimmen. Der Balken zeigt, in wie vielen dieser Fälle
      die Schlussredaktion die Sonderlesart hat. Je höher, desto enger folgt sie diesem Protokoll. Bei Protokollen, denen sie im Abschnitt nicht folgt, sind es 1 bis 5 %. Unter fünf Fällen steht kein Balken.</p>
      ${profile()}
      <h3>Zusammengefasst nach Abschnitten</h3>
      ${partTable()}
      <details class="rd-details"><summary>Wie gezählt wurde und was die Zahlen nicht können</summary>
        <p>Alle Fassungen wurden Wort für Wort aneinander ausgerichtet. Schreibweisen, Abkürzungen und Bibelstellen zählen nicht als Unterschied.
        Stimmen alle vier Protokolle überein, sagt die Stelle nichts und wird nicht gezählt.</p>
        <p>Die Texte sind grösstenteils maschinell gelesen und nicht durchgesehen. Gestrichene Wörter stehen in den Transkriptionen mit. Dadurch wirkt
        eine Vorlage, besonders der stark korrigierte Cyro, weniger genau befolgt, als sie es war. Einzelne Stellen gehören am Bild geprüft; bei den Belegen
        steht, wo das geschehen ist.</p></details>`;
  }

  // -------------------------------------------------------------- 4. thesis

  function thesisFour() {
    const votes = state.index.voten.filter((v) => v.these === "4");
    const part = state.index.teile.find((t) => t.teil === "A2");
    const firstLast = (k) => {
      const inPlace = votes.filter((v) => v.seiten[k] && !(v.umgestellt && v.umgestellt[k] !== undefined));
      return [Math.min(...inPlace.map((v) => v.seiten[k][0])), Math.max(...inPlace.map((v) => v.seiten[k][1]))];
    };
    const opening = votes[0];
    const second = votes[1];
    const count = (k) => votes.filter((v) => follows(v).length && follows(v)[0][0] === k).length;
    const findings = state.findings.befunde.filter((b) => b.these === "4");
    return `
      <p class="rd-lead-text">In der 4. Schlussrede (Abendmahl, 14. bis 19. Januar) ist <strong>Cyro</strong> die Hauptvorlage. Wo Cyro allein steht, hat die Schlussredaktion
      in ${percent(share(part.zahl.C))} der Fälle seine Lesart (${part.zahl.C[0]} von ${part.zahl.C[0] + part.zahl.C[1]}).
      Bei Hertwig, Schöni und Rümlang sind es je ${percent(Math.min(...["H", "O", "R"].map((k) => share(part.zahl[k])))).replace(" %", "")} bis ${percent(Math.max(...["H", "O", "R"].map((k) => share(part.zahl[k]))))}.</p>
      <div class="rd-scroll"><table class="rd-table"><thead><tr><th></th>${ORDER.map((k) => `<th>${NAME[k]}</th>`).join("")}</tr></thead><tbody>
        <tr><th scope="row">Beginn (Kolb)</th>${ORDER.map((k) => `<td>${pageLink(k, opening.seiten[k][0])}</td>`).join("")}</tr>
        <tr><th scope="row">Burgauer, Pfarrer von St. Gallen</th>${ORDER.map((k) => `<td>${pageLink(k, second.seiten[k][0])}</td>`).join("")}</tr>
        <tr><th scope="row">Ende (Som)</th>${ORDER.map((k) => `<td>${pageLink(k, firstLast(k)[1])}</td>`).join("")}</tr>
        </tbody></table></div>
      <h3>Was hier besonders ist</h3>
      <ul class="rd-list">${findings.map((b) => `<li><a href="#/vergleich/redaktionen/belege" data-befund="${b.id}">${esc(b.titel)}</a></li>`).join("")}</ul>
      <h3>Alle ${votes.length} Voten nach Tagen</h3>
      <p>Die Seitenzahlen führen zum Digitalisat, der Name zur Synopse aller sechs Fassungen. Die letzte Spalte nennt, mit welchem Protokoll die Schlussredaktion
      Sonderlesarten teilt und wie viele. In ${count("C")} Voten steht Cyro dabei vorn, in ${count("H")} Hertwig, in ${count("O")} Schöni, in ${count("R")} Rümlang; bei kurzen Voten
      sind das einzelne, oft belanglose Wörter. «Andere Stelle» heisst, dass das Votum in dieser Fassung woanders steht.</p>
      ${voteTable(votes)}`;
  }

  function allVotes() {
    const theses = [...new Set(state.index.voten.map((v) => v.these))];
    if (!theses.includes(state.thesis)) state.thesis = theses[0];
    const votes = state.index.voten.filter((v) => v.these === state.thesis);
    const byHand = votes.filter((v) => v.hand).length;
    return `<div class="rd-filter"><label>Abschnitt <select id="rd-thesis">${theses.map((t) =>
      `<option value="${t}"${t === state.thesis ? " selected" : ""}>${thesisName(t)}</option>`).join("")}</select></label>
      <span>${votes.length} Voten, ${byHand} von Hand festgelegt, die übrigen an den Überschriften der Schlussredaktion erkannt</span></div>
      ${voteTable(votes)}`;
  }

  // --------------------------------------------------------------- findings

  const TOPICS = [["vorlage", "Welche Vorlage"], ["kollation", "Vergleich der Protokolle untereinander"],
    ["umstellung", "Umgestellte Stücke"], ["druck", "Von der Schlussredaktion zum Druck"]];

  function evidence() {
    return `<p>Diese Belege sind einzeln ausgesucht. «Am Bild geprüft» heisst, dass die entscheidenden Stellen am Digitalisat angesehen wurden;
      «am Text» stützt sich nur auf die Transkription.</p>${TOPICS.map(([key, title]) => `<h3>${title}</h3>${
      state.findings.befunde.filter((b) => b.thema === key).map((b) => `<section class="rd-finding" id="rd-befund-${b.id}">
        <h4>${esc(b.titel)}</h4>
        <p class="rd-check">${b.pruefung === "bild" ? "Am Bild geprüft" : "Am Text"}${b.these ? `, ${thesisName(b.these)}` : ""}</p>
        <p>${esc(b.text)}</p>
        <table class="rd-table"><tbody>${b.stellen.map((s) => `<tr><td>${pageLink(s.z, s.seite, `${NAME[s.z]}, S. ${s.seite}`)}</td><td>${esc(s.wort)}</td></tr>`).join("")}</tbody></table>
      </section>`).join("")}`).join("")}`;
  }

  // ----------------------------------------------------------------- one vote

  function witnessText(vote, k) {
    const pages = vote.text[k];
    if (!pages) return '<p class="vg-empty">In dieser Fassung nicht gefunden.</p>';
    return pages.map((p) => `<p class="rd-page">${pageLink(k, p.seite, `S. ${p.seite}`)}</p><div class="rd-text">${passages(p.text)}</div>`).join("");
  }

  /* Aufeinanderfolgende Stücke desselben Abschnitts in einer Klammer, damit sie zusammen leuchten. */
  function passages(list) {
    const groups = [];
    list.forEach(([text, mark, number]) => {
      const last = groups[groups.length - 1], html = mark ? `<mark class="rd-m-${mark === "-" ? "own" : mark}">${esc(text)}</mark>` : esc(text);
      if (last && last.number === number) last.html += html; else groups.push({ number, html });
    });
    return groups.map((g) => (g.number ? `<span data-seg="${g.number}">${g.html}</span>` : g.html)).join("");
  }

  function readings(vote) {
    const list = vote.lesarten.filter((r) => !state.onlyShared || r.art === "mit");
    if (!list.length) return '<p class="vg-empty">Keine Stelle dieser Art in diesem Votum.</p>';
    return `<div class="rd-scroll rd-readings" tabindex="0" role="region" aria-label="Lesarten"><table class="rd-table rd-small"><thead><tr><th>S.</th><th>Umgebung</th>${ORDER.map((k) => `<th>${NAME[k]}</th>`).join("")}</tr></thead><tbody>${
      list.map((r) => `<tr><td>${r.seite}</td><td>${esc(r.vor)} … ${esc(r.nach)}</td>${ORDER.map((k) => {
        const lead = r.art === "mit" ? (k === "S" || k === r.zeuge) : k === r.zeuge;
        const text = r.text[k] === undefined ? "?" : r.text[k] || "–";
        return `<td class="${lead ? `rd-lead rd-c-${r.art === "mit" ? r.zeuge : "x"}` : ""}">${esc(text)}</td>`;
      }).join("")}</tr>`).join("")}</tbody></table></div>`;
  }

  function votePage(vote) {
    const total = state.index.voten.length;
    const part = partOf(vote.seiten.S[0]);
    const shown = ORDER.filter((k) => !state.hidden.has(k));
    const step = (n, label) => (n < 1 || n > total ? "" : `<a href="#/vergleich/redaktionen/votum-${n}">${label}</a>`);
    return `<p class="rd-steps">${step(vote.n - 1, "← Votum davor")} <a href="#/vergleich/redaktionen/${vote.these === "4" ? "these-4" : "voten"}">zur Liste</a> ${step(vote.n + 1, "Votum danach →")}</p>
      <h3>${esc(vote.sprecher)}, ${thesisName(vote.these)}</h3>
      <p>${DAYS[vote.tag]}, ${vote.tag}. Januar 1528${vote.bemerkung ? `. ${esc(vote.bemerkung)}` : ""}. Sonderlesarten der Schlussredaktion gemeinsam mit: ${followCell(vote)}</p>
      ${part ? `<p>Hauptvorlage dieses Abschnitts: ${NAME[part.leitet]}.</p>` : ""}
      <div class="rd-filter">${ORDER.map((k) => `<label><input type="checkbox" data-witness="${k}"${state.hidden.has(k) ? "" : " checked"}> ${NAME[k]}</label>`).join("")}</div>
      <p class="rd-caption">In der Schlussredaktion: <mark class="rd-m-C">nur mit Cyro gemeinsam</mark> <mark class="rd-m-H">nur mit Hertwig</mark>
        <mark class="rd-m-O">nur mit Schöni oder Rümlang</mark>. Unterstrichen: <mark class="rd-m-own">ohne Gegenstück</mark> (in der Schlussredaktion: in keinem Protokoll; sonst: nicht in der Schlussredaktion).</p>
      <p class="rd-caption">Fährt man über einen Abschnitt, leuchtet er in allen Fassungen auf. Ein Klick hält ihn fest und bringt ihn überall auf dieselbe Höhe. Beim Rollen einer Spalte folgen die anderen.</p>
      ${root.Parallelstellen.barHtml()}
      <div class="rd-scroll"><div class="rd-synopsis" style="grid-template-columns:repeat(${Math.max(1, shown.length)},minmax(13.5rem,1fr))">${
        shown.map((k) => `<div class="rd-col"><h4>${NAME[k]} <span class="ps-state" data-witness="${k}"></span>${vote.umgestellt ? `<span class="rd-note">${vote.umgestellt[k] !== undefined ? "an anderer Stelle" : "&nbsp;"}</span>` : ""}</h4><div class="rd-body" data-witness="${k}" tabindex="0" role="region" aria-label="Wortlaut ${NAME[k]}">${witnessText(vote, k)}</div></div>`).join("")}</div></div>
      <h3>Lesarten</h3>
      <div class="rd-filter"><label><input type="checkbox" id="rd-shared"${state.onlyShared ? " checked" : ""}> nur Stellen, an denen die Schlussredaktion mit einem Protokoll allein geht</label></div>
      ${readings(vote)}`;
  }

  // ------------------------------------------------------------------- frame

  async function getJson(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${url}: ${response.status}`);
    return response.json();
  }

  async function render() {
    const host = document.getElementById("rd-view");
    if (!host) return;
    const token = ++state.token;
    const active = state.view.startsWith("votum-") ? null : state.view;
    document.getElementById("rd-tabs").innerHTML = TABS.map(([view, label]) =>
      `<a class="vg-toggle${view === active ? " active" : ""}" href="#/vergleich/redaktionen${view ? `/${view}` : ""}"${view === active ? ' aria-current="page"' : ""}>${label}</a>`).join("");
    try {
      if (!state.index) {
        host.innerHTML = '<p class="vg-empty">Lade Daten…</p>';
        [state.index, state.findings] = await Promise.all([getJson(`${DATA}/index.json`), getJson(FINDINGS)]);
      }
      let html;
      if (state.view.startsWith("votum-")) {
        const vote = await getJson(`${DATA}/votum_${state.view.slice(6)}.json`);
        html = votePage(vote);
        if (token !== state.token) return;
        host.innerHTML = html;
        wireVote(host, vote);
        return;
      }
      if (token !== state.token) return;
      html = { "": overview, "these-4": thesisFour, voten: allVotes, belege: evidence }[state.view]();
      host.innerHTML = html;
      const select = document.getElementById("rd-thesis");
      if (select) select.addEventListener("change", () => { state.thesis = select.value; render(); });
      host.querySelectorAll("[data-befund]").forEach((a) => a.addEventListener("click", () => { state.target = a.dataset.befund; }));
      if (state.view === "belege" && state.target) {
        const section = document.getElementById(`rd-befund-${state.target}`);
        state.target = null;
        if (section) section.scrollIntoView({ block: "center" });
      }
    } catch (error) {
      if (token === state.token) host.innerHTML = '<p class="vg-warn">Die Daten zu den Redaktionen konnten nicht geladen werden.</p>';
    }
  }

  /* Die Namen haften oben im Textfeld; ragt es unter die Menüleiste, rücken sie um so viel nach. */
  function nameOffset(top, height, menu, head) {
    return Math.round(Math.max(0, Math.min(menu - top, height - head)));
  }

  function keepNames() {
    const menu = document.querySelector("nav").getBoundingClientRect().bottom;
    document.querySelectorAll("#rd-view .rd-synopsis, #rd-view .rd-readings").forEach((box) => {
      const at = box.getBoundingClientRect(), head = box.querySelector("h4, thead");
      if (head) box.style.setProperty("--rd-top", `${nameOffset(at.top, at.height, menu, head.offsetHeight)}px`);
    });
  }

  function wireVote(host, vote) {
    if (!state.passage || state.passage.vote !== vote.n) state.passage = { vote: vote.n, n: 0 };
    root.Parallelstellen.wire(host, vote, { names: NAME, fixed: state.passage.n, onfix: (n) => { state.passage.n = n; } });
    const again = () => { host.innerHTML = votePage(vote); wireVote(host, vote); };
    host.querySelectorAll(".rd-filter [data-witness]").forEach((box) => box.addEventListener("change", () => {
      if (box.checked) state.hidden.delete(box.dataset.witness); else state.hidden.add(box.dataset.witness);
      again();
    }));
    keepNames();
    host.querySelector("#rd-shared").addEventListener("change", (event) => { state.onlyShared = event.target.checked; again(); });
  }

  function show(view) {
    state.view = view;
    return render();
  }

  if (root.document) ["scroll", "resize"].forEach((name) => root.addEventListener(name, keepNames, { passive: true }));

  root.Redaktionen = { parseUrl, show, follows, share, range, nameOffset };
}(typeof window === "undefined" ? globalThis : window));
