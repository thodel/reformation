import assert from "node:assert/strict";
import { test } from "node:test";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
require("../../js/unterschriften.js");
require("../../js/gespraech.js");
const { Unterschriften: U, Gespraech: G } = globalThis;

test("Unterschriften: Adresse hin und zurück", () => {
  assert.equal(U.parseUrl("rechtsquellen"), null);
  const view = U.parseUrl("unterschriften?haltung=gegen&region=Berner%20Aargau&amt=pfarrer&q=Seon");
  assert.deepEqual(view, { filters: { haltung: "gegen", region: "Berner Aargau", amt: "pfarrer" }, query: "Seon" });
  assert.deepEqual(U.parseUrl(U.buildUrl(view).replace("#/ressourcen/", "")), view);
  assert.deepEqual(U.parseUrl("unterschriften?haltung=toString&region=Mars").filters, { haltung: "", region: "", amt: "" });
});

test("Unterschriften: Zählung ohne die, die sich nicht erklären", () => {
  const rows = [["z", "A"], ["g", "A"], ["w", "A"], ["t", "B"], ["k", "A"]].map(([haltung, region], i) => ({ id: `${i}`, haltung, region, amtsgruppe: "pfarrer" }));
  assert.deepEqual(U.tally(rows, "region", ["A", "B", "C"]), [
    { name: "A", zu: 1, vorbehalt: 1, gegen: 1, alle: 3 }, { name: "B", zu: 0, vorbehalt: 1, gegen: 0, alle: 1 }]);
  assert.equal(U.select(rows, { haltung: "vorbehalt", region: "", amt: "" }).length, 2);
});

test("Unterschriften: nur sichere Spuren zählen", () => {
  assert.equal(U.outcome([{ folge: "im_dienst", sicher: "ja" }, { folge: "verlor", sicher: "nein" }]), "im_dienst");
  assert.equal(U.outcome([{ folge: "im_dienst", sicher: "ja" }, { folge: "verlor", sicher: "ja" }]), "verlor");
  assert.equal(U.outcome([{ folge: "erklaerung", sicher: "ja" }]), "");
});

test("Punkte eines Orts verdecken sich nicht", () => {
  const points = U.spiral(40, 2);
  points.forEach(([x, y], i) => points.slice(i + 1).forEach(([a, b]) => assert.ok(Math.hypot(x - a, y - b) > 1.9)));
});

test("Gespräch: Adresse und Tabelle der Antworten", () => {
  assert.equal(G.parseUrl("verweise"), null);
  const view = { von: "Huldrych Zwingli", auf: "Gilg Murer" };
  assert.deepEqual(G.parseUrl(G.buildUrl(view).replace("#/ressourcen/", "")), view);
  assert.equal(G.buildUrl({ von: "", auf: "" }), "#/ressourcen/gespraech");
  const speakers = [{ name: "b", lager: "altglaeubig", woerter: 9 }, { name: "a", lager: "reformiert", woerter: 5 }, { name: "x", lager: "reformiert", woerter: 1 }];
  const m = G.matrix(speakers, [{ von: "a", auf: "b", stellen: [[2, 1], [4, 3]] }], 12);
  assert.deepEqual(m.names.map((n) => n.name), ["a", "b"]);
  assert.deepEqual(m.cells, [[0, 2], [0, 0]]);
  assert.equal(m.inside, m.all);
});

test("Punktwolke stapelt gleiche Werte", () => {
  assert.deepEqual(G.swarm([0, 0.2, -0.2, 5], 1).map((p) => p[1] + 0), [0, 1, -1, 0]);
});
