import test from "node:test";
import assert from "node:assert/strict";
import * as book from "../../pixel_web/desk-mail.js";
test('the custody summary uses pickup and return receipts rather than accepted promises',()=>{
  assert.equal(typeof book.custodySummary, "function");
  const events=[{archiveAct:"accepted", sender:"乙", day:1,time:"12:30"}];
  assert.match(book.custodySummary(events),/尚无原件离柜记录/);
  events.push({archiveAct:"pickup",sender:"甲",recipient:"乙",day:1,time:"13:15"});
  assert.match(book.custodySummary(events),/13:15.*乙.*尚无归还记录/);
  events.push({archiveAct:"return",sender:"乙",day:1,time:"16:30"});
  const note=book.custodySummary(events);
  assert.match(note,/13:15.*乙.*16:30.*归还/);
});

test('fast forward in a full term stops at a new photo request once',()=>{
  assert.equal(typeof book.archiveInterruption,'function');
  const opening={id:'a',archiveAct:'opening',to:'市长',from:'档案值班员'};
  const s={startingOpening:'formal',inbox:[opening]};
  assert.equal(book.archiveInterruption(s,new Set()),opening);
  assert.equal(book.archiveInterruption(s,new Set(['a'])),undefined);
  assert.equal(book.archiveInterruption({...s,startingOpening:'archive'},new Set()),undefined);
});

test('the mayors own request for verification pauses either campaign and offers an editable answer to the sender',()=>{
  const request={id:'c1',day:1,archiveAct:'verify',kind:'letter',to:'市长',from:'林禾'};
  for(const opening of ['archive','formal']){
    const state={day:1,minute:765,startingOpening:opening,inbox:[request]};
    assert.equal(book.archiveInterruption(state,new Set()),request);
    const starters=book.archiveLetterOpenings(state,request);
    assert.equal(starters.length,2);
    assert.match(starters[0].text,/允许.*原件/);
    assert.match(starters[1].text,/原件.*留/);
    assert.equal(book.archiveInterruption(state,new Set(['c1'])),undefined);
  }
  assert.equal(book.archiveInterruption({startingOpening:'formal',inbox:[{...request,to:'档案值班员'}]},new Set()),undefined);
});

test('the closed-cabinet ending distinguishes an invitation from an actual face-to-face viewing',()=>{
 const invite={archiveAct:'invite',sender:'档案值班员',recipient:'卢青',day:1,time:'12:00'};
 const impression=book.custodySummary([invite]);
 assert.match(impression,/邀请卢青/);
 assert.doesNotMatch(impression,/当面辨认/);
 const viewed={archiveAct:'view',sender:'卢青',recipient:'档案值班员',place:'上层档案室',day:1,time:'13:15'};
 const summary=book.custodySummary([invite,viewed]);
 assert.match(summary,/尚无原件离柜记录/);
 assert.match(summary,/13:15.*卢青.*上层档案室.*当面辨认.*档案值班员在场/);
});
