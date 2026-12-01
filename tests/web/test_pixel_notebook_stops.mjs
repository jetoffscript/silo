import test from "node:test";
import assert from "node:assert/strict";
import { notebookStops } from "../../pixel_web/notebook.js";

test("a continuous quarterly observation of the same work collapses into its real time span", () => {
  const row=(hour,minute,place,activity)=>({day:2,hour,minute,place,activity,shift:"",assignment:""});
  const stops=[row(12,undefined,"食堂","午饭"),row(11,0,"夜班室","回岗"),row(10,45,"换班板","读板"),
    row(10,30,"夜班室","值班"),row(10,15,"夜班室","值班"),row(10,0,"夜班室","值班"),
    row(9,0,"夜班室","值班"),{...row(10,0,"夜班室","值班"),day:1}];
  assert.deepEqual(notebookStops(stops,2).map(s=>[s.time,s.place]),
    [["09:00","夜班室"],["10:00–10:30","夜班室"],["10:45","换班板"],["11:00","夜班室"],["12:00","食堂"]]);
});
