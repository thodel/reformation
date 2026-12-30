import assert from "node:assert/strict";
import { test } from "node:test";
import { createRequire } from "node:module";

createRequire(import.meta.url)("../../js/bezuege.js");
const { parseUrl, buildUrl, theses, ranges, parallels, filterPieces } = globalThis.Bezuege;

test("Adresse: hin und zurück", () => {
  assert.equal(parseUrl("bibelstellen"), null);
  const view = parseUrl("rechtsquellen?these=5&abschnitt=lehre&q=messe%20altar");
  assert.deepEqual(view, { filters: { these: "5", abschnitt: "lehre" }, query: "messe altar" });
  assert.deepEqual(parseUrl(buildUrl(view).replace("#/ressourcen/", "")), view);
  assert.deepEqual(parseUrl("rechtsquellen?these=11&abschnitt=toString").filters, { these: "", abschnitt: "" });
});

test("Schlussreden und Seiten", () => {
  assert.deepEqual(theses("5,7"), [5, 7]);
  assert.equal(theses("1-10").length, 10);
  assert.deepEqual(theses(""), []);
  assert.equal(ranges([1246, 1247, 1248, 1254]), "1246–1248, 1254");
});

test("Parallelstellen sammeln die Seiten je Stück", () => {
  const row = (seite, nummer, seite_dort) => ({ witness: "d", seite, werk: "EA", nummer, seite_dort, url: "u" });
  const rows = [row("9", "503", "1247"), row("10", "503", "1246"), row("10", "503", "1247"), row("10", "487", "1188")];
  assert.deepEqual(parallels(rows, "d", 9, 10).map((p) => [p.nummer, p.seiten]), [["503", [1246, 1247]], ["487", [1188]]]);
  assert.deepEqual(parallels(rows, "x", 9, 10), []);
});

test("Filter nach Schlussrede schliesst Stücke zu allen zehn ein", () => {
  const pieces = [{ id: "a", phase: "lehre", thesen: "1-10" }, { id: "b", phase: "lehre", thesen: "5,7" }, { id: "c", phase: "umsetzung", thesen: "" }];
  assert.deepEqual(filterPieces(pieces, { these: "7", abschnitt: "" }).map((p) => p.id), ["a", "b"]);
  assert.deepEqual(filterPieces(pieces, { these: "", abschnitt: "umsetzung" }).map((p) => p.id), ["c"]);
});
