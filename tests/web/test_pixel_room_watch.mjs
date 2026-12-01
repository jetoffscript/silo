import test from "node:test";
import assert from "node:assert/strict";
import { roomPlan, residentsHere } from "../../pixel_web/room-watch.js";

test("a door and solid wall separate two rooms and a room includes its table", () => {
  const floor = {
    floor: 2,
    tiles: ["#########", "#...#...#", "#...+...#", "#...#...#", "#########"],
    sites: [
      { name: "中层食堂", x: 2, y: 1 },
      { name: "中层苗圃", x: 6, y: 2 },
    ],
    obstacles: [[2, 2]],
  };
  const plan = roomPlan(floor);
  assert.equal(plan.at(2, 2), "中层食堂");
  assert.equal(plan.at(4, 2), undefined);
  assert.equal(plan.at(4, 1), undefined);
  assert.equal(plan.at(6, 2), "中层苗圃");
  const walker = {
    p: { name: "甲", place: "中层食堂" },
    pose: { floor: 2, x: 4, y: 2 },
  };
  assert.deepEqual(residentsHere(plan, "中层食堂", [walker]), []);
  walker.pose.x = 3;
  assert.deepEqual(residentsHere(plan, "中层食堂", [walker]), ["甲"]);
  walker.pose.floor = 1;
  assert.deepEqual(residentsHere(plan, "中层食堂", [walker]), []);
});

test("a bulletin board on an open landing does not claim the stairs or the whole aisle", () => {
  const floor = {
    floor: 1,
    tiles: ["#############", "#.....=.....#", "#############"],
    sites: [
      { name: "下层换班板", x: 2, y: 1 },
      { name: "下层检修台", x: 10, y: 1 },
    ],
  };
  const plan = roomPlan(floor);
  assert.equal(plan.at(2, 1), "下层换班板");
  assert.equal(plan.at(10, 1), "下层检修台");
  assert.equal(plan.at(6, 1), undefined);
  assert.equal(plan.at(5, 1), undefined);
});

test("the room's journal contains only dated actions and conversations recorded at that site", async () => {
  const { roomJournal } = await import("../../pixel_web/room-watch.js");
  const at = (id, fields = {}) => ({id, day:2, time:"12:00", from:"苏牧", to:"柏宁", kind:"talk", place:"中层食堂", ...fields});
  const publicRecords = [at("a"), at("b",{day:1}), at("c",{time:"10:45",kind:"action",place:"下层工具间"}),
    at("d",{kind:"decision"}), at("e",{kind:"letter"}), at("f",{place:undefined}), at("g",{time:"12:30"}),at("h",{kind:"decision",keepsakeAction:"read",place:"下层工具间"})];
  const aliases = {"下层工具间":"机械部工具间"};
  assert.deepEqual(roomJournal(publicRecords,2,"中层食堂",aliases).map(e=>e.id), ["g","a"]);
  assert.deepEqual(roomJournal(publicRecords,2,"机械部工具间",aliases).map(e=>e.id), ["h","c"]);
  assert.deepEqual(roomJournal([],2,"中层食堂",aliases), []);
});
