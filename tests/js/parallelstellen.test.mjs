import test from "node:test";
import assert from "node:assert/strict";
import "../../js/parallelstellen.js";

const { translate, common, missing } = globalThis.Parallelstellen;

test("Spalten gehen gemeinsam von Anfang bis Ende", () => {
  const points = common(new Map([[1, 0], [2, 100], [3, 300]]), new Map([[1, 0], [2, 200], [3, 250]]), [400, 500]);
  assert.deepEqual(points, [[0, 0], [0, 0], [100, 200], [300, 250], [400, 500]]);
  assert.equal(translate(points, 0), 0);
  assert.equal(translate(points, 100), 200);
  assert.equal(translate(points, 200), 225);
  assert.equal(translate(points, 400), 500);
});

test("fehlende und umgestellte Abschnitte werden übersprungen", () => {
  const points = common(new Map([[1, 0], [2, 100], [3, 200]]), new Map([[1, 50], [3, 20]]), [300, 300]);
  assert.deepEqual(points, [[0, 0], [0, 50], [300, 300]]);
});

test("fehlt und anderer Wortlaut, nur für gezeigte Fassungen", () => {
  const names = { H: "Hertwig", C: "Cyro", R: "Rümlang" };
  assert.equal(missing({ fehlt: "HR", anders: "C" }, names, ["H", "C"]), "fehlt: Hertwig; anderer Wortlaut: Cyro");
  assert.equal(missing({}, names, ["H"]), "");
});
