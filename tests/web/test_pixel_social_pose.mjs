import test from "node:test";
import assert from "node:assert/strict";
import { visiblePairs } from "../../pixel_web/interactions.js";

const people = ["甲", "乙", "丙"].map((name, i) => ({
  name, place: "中层食堂", position: {floor: 2, x: i, y: 3}
}));
function talk(from, to) {
  return {kind: "talk", day: 1, time: "20:00", from, to, place: "中层食堂"};
}

test("a resident turns to the latest recorded partner without leaving the previous listener posed", () => {
  const poses = visiblePairs([talk("甲","乙"),talk("乙","丙")], people, 1, "20:00");
  assert.deepEqual([...poses.keys()].sort(), ["丙","乙"].sort());
  assert.equal(poses.get("乙").partner, "丙");
  assert.equal(poses.get("丙").partner, "乙");
});

test("carries a recorded handover pose through a later conversation", () => {
  const receipt = {...talk("乙",""), kind:"action", text:"到中层食堂赴约，亲手接过甲递来的一册手抄本。"};
  const poses = visiblePairs([talk("乙","丙"), receipt, talk("丙","乙")], people, 1, "20:00");
  assert.equal(poses.get("乙").gesture, "receive");
  assert.equal(poses.get("甲").gesture, "offer");
  assert(!poses.has("丙"));
});
