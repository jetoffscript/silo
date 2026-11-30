import test from 'node:test';
import assert from 'node:assert/strict';
import { appointment, eventKey, duePapers } from '../../pixel_web/reminders.js';

test('the same appointment stops only on reaching its time with its original visible', () => {
  const letter = {id:'c6',day:1,from:'周梨',text:'豆荚留给你', appointment:{day:1,minute:1200,place:'中层食堂'}};
  const state = {seed:7,opening:'routine',mode:'campaign',minute:1200,day:1,events:[letter]};
  const saved = new Set([eventKey(state,letter)]);
  assert.deepEqual(duePapers(state,1440+1080,saved),[letter]);
  assert.deepEqual(duePapers(state,1440+1200,saved),[]);
  assert.deepEqual(duePapers({...state,events:[]},1440+1080,saved),[]);
  assert.deepEqual(duePapers({...state,seed:8},1440+1080,saved),[]);
  assert.deepEqual(duePapers({...state,events:[{...letter,text:'另一份工作'}]},1440+1080,saved),[]);
  assert.deepEqual(appointment({gathering:{day:2,place:'上层资料室'}}),{day:2,minute:1140,place:'上层资料室'});
});

test('only visible evidence from this appointment and clock node appears at the room', async () => {
  const { appointmentResults } = await import('../../pixel_web/reminders.js');
  const paper = {id:'c8', appointment:{day:2,minute:1200,place:'下层工具间'}};
  const events = [
    paper,
    {id:'c20',day:2,time:'20:00',kind:'action',because:'c8',text:'到工具间',socialAction:'arrived'},
    {id:'c21',day:2,time:'20:00',kind:'action',because:'c8',text:'把手灯修亮了'},
    {id:'c22',day:2,time:'20:00',kind:'action',because:'c9',text:'晚饭吃完了'},
    {id:'c23',day:3,time:'20:00',kind:'action',because:'c8',text:'次日记录'}
  ];
  assert.deepEqual(appointmentResults(events,paper).map(e=>e.id),['c21']);
  assert.deepEqual(appointmentResults(events.slice(1),paper),[]);
});
