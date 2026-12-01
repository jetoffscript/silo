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

test("displaying an heirloom can be seen only from the actual conversation at this place and time", () => {
  const show = {...talk("甲","乙"), keepsake:"ticket", keepsakeAction:"show"};
  const inspect = {...show, keepsakeAction:"inspect"};
  assert.equal(visiblePairs([show], people, 1, "20:00").get("乙").item,"ticket");
  assert.equal(visiblePairs([inspect], people, 1, "20:00").get("乙").gesture,"examine");
  for(const denied of [{...show,keepsakeAction:"decline"},{...show,kind:"letter"},
                       {...show,kind:"decision"},{...show,keepsake:"unknown"}])
    assert.equal(visiblePairs([denied],people,1,"20:00").get("乙")?.item,undefined);
  assert.equal(visiblePairs([show],people,1,"20:15").size,0);
  assert.equal(visiblePairs([{...show,to:"丙"}],people,1,"20:00").size,0);
});

test("a real object showing can be reconstructed only with its two recorded legal positions", async () => {
  const {witnessed}=await import('../../pixel_web/encounter.js');
  const map={floors:[{floor:2,tiles:["######","#....#","######"],obstacles:[]}]};
  const e={...talk("甲","乙"),keepsakeAction:"show",keepsake:"ruler",positions:[{floor:2,x:1,y:1},{floor:2,x:4,y:1}]};
  assert.equal(witnessed(e,map),true);
  assert.equal(witnessed({...e,positions:undefined},map),false);
  assert.equal(witnessed({...e,keepsakeAction:"decline"},map),false);
  assert.equal(witnessed({...e,kind:"letter"},map),false);
  assert.equal(witnessed({...e,positions:[e.positions[0],{floor:2,x:0,y:1}]},map),false);
  assert.equal(witnessed({...e,duringWalk:true,keepsakeAction:undefined},map),false);
});

test('object replay follows only the recorded walk of the person who approached', async () => {
  const {recordedApproach}=await import('../../pixel_web/encounter.js');
  const map={floors:[{floor:2,tiles:["#######","#.....#","#######"],obstacles:[]}]};
  const pos=x=>({floor:2,x,y:1});
  const e={...talk("甲","乙"),keepsakeAction:"show",keepsake:"ruler",positions:[pos(3),pos(4)],
    approach:[[pos(1),pos(2),pos(3)],[pos(4)]]};
  assert.deepEqual(recordedApproach(e,map),[e.approach[0],[pos(4),pos(4),pos(4)]]);
  assert.deepEqual(recordedApproach({...e,approach:[[pos(3)],[pos(4)]]},map),null);
  assert.deepEqual(recordedApproach({...e,approach:[[pos(1),pos(3)],[pos(4)]]},map),null);
  assert.deepEqual(recordedApproach({...e,approach:[[pos(1),pos(2),pos(3)],[pos(5),pos(4)]]},map),null);
  assert.deepEqual(recordedApproach({...e,positions:[pos(2),pos(4)]},map),null);
});
