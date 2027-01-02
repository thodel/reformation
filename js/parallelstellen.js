/*
 * Parallelstellen eines Votums: Abschnitte anleuchten, festhalten, Spalten mitführen.
 *
 * Jede Spalte ist ein eigener Rollbereich (.rd-body) mit Abschnitten
 * ([data-seg]). Die Nummern kommen aus data/comparison/redaktionen/votum_<n>.json
 * (scripts/passages.py); gleiche Nummer heisst gleiche Stelle.
 *
 * Rollt man eine Spalte, folgen die anderen: Zwischen zwei Abschnittsanfängen
 * wird gleichmässig umgerechnet. Die Leselinie wandert dabei vom oberen zum
 * unteren Rand, damit alle Spalten gemeinsam anfangen und aufhören.
 */
(function (root) {
  "use strict";

  /* Stelle in einer anderen Spalte; points: [hier, dort] aufsteigend, mit Anfang und Ende. */
  function translate(points, y) {
    let i = 1;
    while (i < points.length - 1 && points[i][0] < y) i += 1;
    const [a, b] = [points[i - 1], points[i]], span = b[0] - a[0];
    return span > 0 ? a[1] + ((y - a[0]) / span) * (b[1] - a[1]) : b[1];
  }

  /* Gemeinsame Abschnittsanfänge zweier Spalten; was rückwärts liefe (umgestellt), fällt weg. */
  function common(here, there, heights) {
    const points = [[0, 0]];
    [...here].sort((p, q) => p[1] - q[1]).forEach(([n, y]) => {
      const last = points[points.length - 1];
      if (there.has(n) && there.get(n) >= last[1] && y >= last[0]) points.push([y, there.get(n)]);
    });
    points.push([Math.max(heights[0], points[points.length - 1][0]), Math.max(heights[1], points[points.length - 1][1])]);
    return points;
  }

  /* «fehlt in Cyro; anderer Wortlaut in Rümlang und im Druck» */
  function missing(passage, names, shown) {
    const list = (keys) => [...(keys || "")].filter((k) => shown.includes(k)).map((k) => names[k]).join(", ");
    const gone = list(passage.fehlt), other = list(passage.anders);
    return [gone && `fehlt: ${gone}`, other && `anderer Wortlaut: ${other}`].filter(Boolean).join("; ");
  }

  function wire(host, vote, options) {
    const box = host.querySelector(".rd-synopsis"), bar = host.querySelector(".ps-bar");
    const bodies = [...box.querySelectorAll(".rd-body")], count = vote.abschnitte.length;
    const shown = bodies.map((b) => b.dataset.witness);
    const passages = vote.abschnitte.map((p) => ({ fehlt: (p.fehlt || "") + (vote.fehlt || []).join(""), anders: p.anders || "" }));
    let hover = 0, fixed = Math.min(options.fixed || 0, count), driver = null, starts = null, waiting = false;

    const parts = (n) => box.querySelectorAll(`[data-seg="${n}"]`);

    function paint() {
      const now = hover || fixed;
      box.querySelectorAll(".ps-on, .ps-fixed").forEach((e) => e.classList.remove("ps-on", "ps-fixed"));
      if (fixed) parts(fixed).forEach((e) => e.classList.add("ps-fixed"));
      if (hover) parts(hover).forEach((e) => e.classList.add("ps-on"));
      box.querySelectorAll(".ps-state").forEach((e) => {
        const p = now ? passages[now - 1] : null, k = e.dataset.witness;
        e.textContent = !p ? "" : p.fehlt.includes(k) ? "fehlt hier" : p.anders.includes(k) ? "anderer Wortlaut" : "";
      });
      bar.querySelector(".ps-place").textContent = now ? `Abschnitt ${now} von ${count}` : `${count} ${count === 1 ? "Abschnitt" : "Abschnitte"}`;
      const note = fixed ? missing(passages[fixed - 1], options.names, shown) : "";
      bar.querySelector(".ps-note").textContent = note;
      bar.querySelector("[data-step='-1']").disabled = fixed === 1;
      bar.querySelector("[data-step='1']").disabled = fixed === count;
      bar.querySelector("[data-clear]").hidden = !fixed;
    }

    /* Anfang jedes Abschnitts je Spalte; neu gemessen, wenn sich die Breite ändert. */
    function measure() {
      starts = new Map(bodies.map((b) => {
        const top = b.getBoundingClientRect().top - b.scrollTop, found = new Map();
        b.querySelectorAll("[data-seg]").forEach((e) => {
          if (!found.has(Number(e.dataset.seg))) found.set(Number(e.dataset.seg), e.getClientRects()[0].top - top);
        });
        return [b, found];
      }));
    }

    function follow() {
      waiting = false;
      if (!driver || !driver.isConnected) return;
      if (!starts) measure();
      const room = driver.scrollHeight - driver.clientHeight;
      const line = room > 0 ? driver.clientHeight * (driver.scrollTop / room) : 0;
      bodies.filter((b) => b !== driver).forEach((b) => {
        const points = common(starts.get(driver), starts.get(b), [driver.scrollHeight, b.scrollHeight]);
        b.scrollTop = translate(points, driver.scrollTop + line) - line;
      });
    }

    /* Den Abschnitt in allen Spalten auf dieselbe Höhe bringen; fehlt er, den nächsten davor. */
    function align(n, y, except) {
      if (!starts) measure();
      driver = null;
      bodies.filter((b) => b !== except).forEach((b) => {
        let at = n;
        while (at > 1 && !starts.get(b).has(at)) at -= 1;
        if (starts.get(b).has(at)) b.scrollTop = starts.get(b).get(at) - y;
      });
    }

    function fix(n) {
      fixed = n;
      options.onfix(n);
      paint();
    }

    const segment = (event) => { const e = event.target.closest("[data-seg]"); return e ? Number(e.dataset.seg) : 0; };
    const light = (n) => { if (n !== hover) { hover = n; paint(); } };
    box.addEventListener("pointerover", (event) => { if (event.pointerType === "mouse") light(segment(event)); });
    box.addEventListener("pointerleave", () => light(0));
    box.addEventListener("click", (event) => {
      const n = segment(event), selected = root.getSelection();
      if (!n || event.target.closest("a") || (selected && !selected.isCollapsed)) return;
      if (n === fixed) { hover = 0; fix(0); return; }
      const body = event.target.closest(".rd-body");
      fix(n);
      align(n, starts ? starts.get(body).get(n) - body.scrollTop : (measure(), starts.get(body).get(n) - body.scrollTop), body);
    });
    bar.addEventListener("click", (event) => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.dataset.clear !== undefined) { fix(0); bar.querySelector("[data-step='1']").focus(); return; }
      const step = Number(button.dataset.step);
      fix(fixed ? Math.max(1, Math.min(count, fixed + step)) : step > 0 ? 1 : count);
      align(fixed, 24);
    });
    bodies.forEach((b) => {
      ["pointerenter", "pointerdown", "wheel", "touchstart", "focusin", "keydown"].forEach((name) =>
        b.addEventListener(name, () => { driver = b; }, { passive: true }));
      b.addEventListener("scroll", () => {
        if (b !== driver || waiting) return;
        waiting = true;
        root.requestAnimationFrame(follow);
      }, { passive: true });
    });
    if (root.ResizeObserver) new root.ResizeObserver(() => { starts = null; }).observe(box);
    paint();
    if (fixed) align(fixed, 24);
  }

  function barHtml() {
    return `<div class="ps-bar"><button type="button" class="vg-toggle" data-step="-1" aria-label="Abschnitt davor">←</button><span class="ps-place" role="status"></span><button type="button" class="vg-toggle" data-step="1" aria-label="Abschnitt danach">→</button>
      <button type="button" class="vg-toggle" data-clear hidden>Auswahl aufheben</button><span class="ps-note" role="status"></span></div>`;
  }

  root.Parallelstellen = { translate, common, missing, wire, barHtml };
}(typeof window === "undefined" ? globalThis : window));
