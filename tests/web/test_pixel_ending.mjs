import test from 'node:test';
import assert from 'node:assert/strict';
import { closingAccounts } from '../../pixel_web/perspective.js';
test('the city can count signed promise outcomes without revealing or double-counting a private letter', () => {
  const mail=(id,from,extra)=>({id,from,to:'市长',kind:'letter',text:id,day:2,time:'18:00',...extra});
  const promise=mail('c2','阿岚',{promiseKept:true,promised:'rest'});
  const leak=mail('c3','唐梅',{facilityRecord:{kind:'harvest',count:2}});
  const fake=mail('c4','顾言',{to:'林禾',promiseKept:false});
  const state={inbox:[promise,leak], events:[promise,leak,fake], environment:{wilted:2}};
  const rows=closingAccounts(state);
  assert.match(rows.map(x=>x.line).join(''),/兑现1次/);
  assert.match(rows.map(x=>x.line).join(''),/失收2畦/);
  assert(!JSON.stringify(rows).includes('c4'));
});

test('a keepsake closes with the testimony and municipal documents the mayor actually holds', () => {
  const offer={id:'c1',kind:'letter',from:'苏牧',to:'市长',day:1,time:'15:00',keepsake:'ruler',keepsakeAction:'offer',itemName:'折叠铜尺',text:'原件记号'};
  const post={...offer,id:'c2',kind:'notice',from:'市长',to:'中层换班板',keepsakeAction:'post',because:'c1'};
  const secret={...offer,id:'c3',to:'林禾',keepsakeAction:'update',text:'私聊'};
  const update={...offer,id:'c4',keepsakeAction:'update',text:'亲眼复核'};
  const row=closingAccounts({inbox:[offer,update],events:[offer,post,secret,update]})[0];
  assert.deepEqual(row.papers.map(e=>e.id),['c1','c2','c4']);
  assert.match(row.line,/折叠铜尺/);assert.match(row.line,/中层换班板/);
});
