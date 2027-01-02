import assert from "node:assert/strict";
import { test } from "node:test";
import { createRequire } from "node:module";

createRequire(import.meta.url)("../../js/bibelprofile.js");
const { Bibelprofile: B } = globalThis;

test("Bibelprofile: Adresse hin und zurück", () => {
  assert.equal(B.parseUrl("bibelstellen"), null);
  const view = { redner: "Martin Bucer", gruppe: "paulus" };
  assert.deepEqual(B.parseUrl(B.buildUrl(view).replace("#/ressourcen/", "")), view);
  assert.equal(B.buildUrl({ redner: "", gruppe: "" }), "#/ressourcen/bibelprofile");
});

test("Umstrittene Kapitel: die schwächere Seite zählt", () => {
  const chapters = [["Joh", 6, 9, 2, 3], ["Mt", 16, 6, 6, 0], ["Röm", 8, 20, 0, 0], ["Eph", 5, 1, 30, 0]];
  assert.deepEqual(B.disputed(chapters, 5).map((c) => c[0]), ["Mt", "Joh", "Eph"]);
  assert.equal(B.disputed(chapters, 1).length, 1);
  assert.deepEqual(B.shared(chapters), { both: 3, all: 4, reformiert: 44, altglaeubig: 100 });
});

test("Häufigste Werte eines Redners", () => {
  const entries = [{ b: "Mt" }, { b: "Joh" }, { b: "Joh" }, { b: "" }];
  assert.deepEqual(B.ranking(entries, (e) => e.b, 2), [["Joh", 2], ["Mt", 1]]);
});
