import assert from "node:assert/strict";
import { test } from "node:test";
import { createRequire } from "node:module";

createRequire(import.meta.url)("../../js/redaktionen.js");
const { Redaktionen: R } = globalThis;

test("Namen der Schreiber rücken unter die Menüleiste nach", () => {
  assert.equal(R.nameOffset(300, 600, 50, 30), 0);   // Textfeld ganz sichtbar
  assert.equal(R.nameOffset(-200, 600, 50, 30), 250);
  assert.equal(R.nameOffset(-900, 600, 50, 30), 570); // Textfeld vorbei: nicht darüber hinaus
});
