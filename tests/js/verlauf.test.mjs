import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const source = readFileSync(new URL("../../js/verlauf.js", import.meta.url), "utf8");
new Function(source).call(globalThis);
const { side, matches, filter, printPage } = globalThis.Verlauf._test;

test("the version that stands alone is named by the others", () => {
  assert.equal(side({ wa: [1, 2] }), "b");
  assert.equal(side({ wb: [1, 2] }), "a");
  assert.equal(side({ wa: [1], wb: [2] }), "beide");
});

test("kind and feature are filtered together", () => {
  const place = { k: "replaced", m: ["verneinung"], u: "ersetzung" };
  Object.assign(filter, { art: "replaced", mm: "verneinung", kat: null, mit: null });
  assert.ok(matches(place));
  filter.mm = "name";
  assert.ok(!matches(place));
  globalThis.Verlauf.reset();
  assert.ok(matches(place));
});

test("pages of another base are carried over to the print", () => {
  assert.equal(printPage({ a: "druck_1528" }, 12), 12);
  assert.equal(printPage({ a: "a_v_1443_hertwig", chapter_page: { 3: 13 } }, 3), 13);
});
