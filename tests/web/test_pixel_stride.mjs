import test from "node:test";
import assert from "node:assert/strict";
import { walkFrame } from "../../pixel_web/stride.js";
test("weight transfers through both planted and passing feet on each tile", () => {
  assert.deepEqual(
    [0, 0.25, 0.5, 0.75, 1].map((t) =>
      walkFrame(t, { floor: 2, x: 8, y: 4 }, { floor: 2, x: 9, y: 4 }),
    ),
    [1, 4, 2, 5, 1],
  );
});
test("standing or waiting for a stair change keeps both feet planted", () => {
  const p = { floor: 2, x: 14, y: 9 };
  assert.equal(walkFrame(0.5, p, p), 0);
  assert.equal(walkFrame(0.5, p, { ...p, floor: 1 }), 0);
});
