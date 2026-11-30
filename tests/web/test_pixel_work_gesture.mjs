import test from "node:test";
import assert from "node:assert/strict";
import { documentGesture } from "../../pixel_web/interactions.js";

test("a signed pressure retest is visible only as an action at its workstation", () => {
  const record = {kind: "action", place: "下层泵房", trainingAction: "verified"};
  assert.equal(documentGesture(record), "sign");
  assert.equal(documentGesture({...record, kind: "letter"}), "");
  assert.equal(documentGesture({...record, place: ""}), "");
  assert.equal(documentGesture({...record, trainingAction: "qualify"}), "");
});
