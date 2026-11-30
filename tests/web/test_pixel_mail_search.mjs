import test from 'node:test';
import assert from 'node:assert/strict';
import { mayorMail } from '../../pixel_web/mail-search.js';

test('search finds a dated mayor original without admitting other peoples correspondence', () => {
  const sent={id:'c1',from:'市长',to:'林禾',kind:'letter',text:'明天先给你补休。'};
  const privateMail={id:'c2',from:'顾言',to:'林禾',kind:'letter',text:'补休你自己决定。'};
  const reply={id:'c3',from:'林禾',to:'市长',kind:'letter',text:'谢谢，我等你的补休单。'};
  const state={inbox:[reply],events:[sent,privateMail,reply]};
  assert.deepEqual(mayorMail(state,''),[reply]);
  assert.deepEqual(mayorMail(state,'林禾 补休').map(e=>e.id),['c1','c3']);
  assert.deepEqual(mayorMail(state,'补休 自己'),[]);
});
