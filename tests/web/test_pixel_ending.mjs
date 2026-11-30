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
