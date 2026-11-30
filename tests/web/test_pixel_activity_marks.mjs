import test from "node:test";
import assert from "node:assert/strict";
import { fitActivityMark } from "../../pixel_web/crowd.js";

const body = {x:38,y:38,w:16,h:25}, viewport={left:0,right:120,height:100};
const mark = {w:15,h:15};
test("activity marks use clear space when the heads either side are occupied", () => {
  const left={x:17,y:21,w:20,h:24}, above={x:40,y:12,w:15,h:20};
  const box=fitActivityMark(body,mark,[left,above,body],viewport);
  assert(box);
  for(const other of [left,above,body])
    assert(box.x+box.w<=other.x||box.x>=other.x+other.w||box.y+box.h<=other.y||box.y>=other.y+other.h);
});
test("an unplaceable mark is omitted and stays inside a horizontal camera", () => {
  assert.equal(fitActivityMark(body,mark,[{x:0,y:0,w:120,h:100}],viewport),undefined);
  const box=fitActivityMark(body,mark,[body],{left:40,right:90,height:100});
  assert(box.x>=40 && box.x+box.w<=90);
});
