import test from "node:test";
import assert from "node:assert/strict";
import { boardPapers } from "../../pixel_web/bulletin.js";

const notice = (id, postedAt, tag = "notice") => ({ id, postedAt, tag, from: "市长" });
test("the map and the board expose the same posted local and general papers", () => {
  const papers = [notice("c1"),notice("c2","中层换班板"),notice("c3","三层换班板")];
  assert.deepEqual(boardPapers(papers, 1, "routine").map(p=>p.id), ["c3","c1"]);
  assert.deepEqual(boardPapers(papers, 2, "routine").map(p=>p.id), ["c3","c2","c1"]);
});
test("the active petition remains tacked above the three latest other records", () => {
  const papers = [notice("p", undefined, "petition"), ...["a","b","c","d"].map(id=>notice(id))];
  assert.deepEqual(boardPapers(papers, 1, "petition").map(p=>p.id), ["p","d","c","b"]);
  assert.deepEqual(boardPapers(papers, 1, "routine").map(p=>p.id), ["d","c","b"]);
});
