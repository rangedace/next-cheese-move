import test from "node:test";
import assert from "node:assert/strict";
import { cells, placement, square, score } from "../components/model.ts";
test("Reconstruit une position corrigée et ses coordonnées", () => {
  const fen = "4k3/8/8/8/4P3/8/8/4K3";
  const grid = cells(fen);
  assert.equal(grid.length, 64);
  assert.equal(square(grid.indexOf("P")), "e4");
  assert.equal(placement(grid), fen);
});
test("Scores blancs en pions et mat signé", () => {
  assert.equal(score({ cp: -32, mate: null }), "-0.32");
  assert.equal(score({ cp: null, mate: -3 }), "M-3");
  assert.equal(score({ cp: null, mate: 3 }), "M+3");
});
