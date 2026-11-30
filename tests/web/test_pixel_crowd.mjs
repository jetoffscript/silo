import assert from "node:assert/strict";
import test from "node:test";
import { arrangeFeet, stairStep, tappedPeople } from "../../pixel_web/crowd.js";

const landing = {
  tiles: ["#####", "#...#", "#+=.#", "#...#", "#####"],
  blocked: new Set(),
};
function actor(name, x, y, moving, stepX = 0, stepY = 0) {
  return {
    p: { name },
    footX: x,
    footY: y,
    pose: { moving, stepX, stepY, facing: stepX ? "east" : "south" },
  };
}

test("walking abreast leaves their actual order intact and a parked resident stays put", () => {
  const people = [
    actor("甲", 50, 52, true, 1),
    actor("乙", 50, 52, true, 1),
    actor("丙", 50, 52, false),
  ];
  arrangeFeet(people, landing, 20);
  assert.deepEqual(
    people.map((o) => o.footX),
    [50, 50, 50],
  );
  const parked = people.find((o) => o.p.name === "丙");
  assert.equal(parked.footY, 52);
  assert.equal(new Set(people.map((o) => o.footY)).size, 3);
  assert(people.every((o) => o.footY >= 43 && o.footY <= 57));
  assert.deepEqual(
    people.map((o) => o.footY),
    people.map((o) => o.footY).sort((a, b) => a - b),
  );
});

test("a door never pulls a lone visitor ahead, and a solid neighboring cell cannot receive a foot", () => {
  const traveler = actor("甲", 21, 53, true, 1);
  arrangeFeet([traveler], landing, 20);
  assert.deepEqual([traveler.footX, traveler.footY], [21, 53]);
  const room = {
    tiles: ["#####", "#...#", "#...#", "#####"],
    blocked: new Set(["2,1", "2,2"]),
  };
  const pair = [
    actor("甲", 37, 34, true, 0, 1),
    actor("乙", 37, 34, true, 0, 1),
  ];
  arrangeFeet(pair, room, 20);
  assert(pair.every((o) => Math.floor(o.footX / 20) === 1));
});

test("a real floor change is required for stair treads; arrivals settle on their standing tile", () => {
  const path = [
    { floor: 1, x: 14, y: 9 },
    { floor: 2, x: 14, y: 9 },
    { floor: 2, x: 15, y: 9 },
  ];
  assert(stairStep(path, 0.75) < 0);
  assert(stairStep(path, 1) > 0);
  assert.equal(stairStep(path, 1.6), 0);
  assert.equal(stairStep(path, 2), 0);
  assert.equal(stairStep(path, Infinity), 0);
  assert.equal(stairStep(path.slice(1), 0.5), 0);
});

test("an ambiguous tap offers only people in the painted area", () => {
  const p = [
    actor("甲", 30, 31, false),
    actor("乙", 30, 34, true),
    actor("丙", 56, 78, false),
  ];
  assert.deepEqual(
    new Set(tappedPeople(p, { x: 30, y: 22 }, 1)),
    new Set(["甲", "乙"]),
  );
  assert.deepEqual(tappedPeople(p, { x: 56, y: 68 }, 1), ["丙"]);
  assert.deepEqual(tappedPeople(p, { x: 90, y: 60 }, 1), []);
});
