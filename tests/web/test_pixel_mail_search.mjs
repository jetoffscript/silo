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

test('desk shows only letters a resident delivered to the mayor at the current stop', async () => {
  const {currentDeskLetters} = await import('../../pixel_web/desk-mail.js');
  const letter={id:'c5',day:2,time:'10:15',kind:'letter',from:'陈冬',to:'市长'};
  const other={...letter,id:'c6',from:'柏宁'};
  const records=[{...letter,id:'c1',time:'10:00'},{...letter,id:'c2',day:1},
    {...letter,id:'c3',kind:'report'},{...letter,id:'c4',from:'核对桌收件盘'},letter,other];
  const state={day:2,time:'10:15',inbox:records,people:[{name:'陈冬'},{name:'柏宁'}]};
  assert.deepEqual(currentDeskLetters(state),[letter,other]);
});

test('pending object choices attach only to the matching signed letter in the mayor’s inbox', async () => {
  const {pendingKeepsakes}=await import('../../pixel_web/desk-mail.js');
  const orders=['one','keepsake/ticket/post','keepsake/ruler/file','keepsake/ticket/file'].map(id=>({id}));
  const offer={kind:'letter',keepsake:'ticket',keepsakeAction:'offer',from:'甲',to:'市长',id:'c2'};
  const other={...offer,id:'c3',keepsake:'ruler',keepsakeAction:'keep',to:'乙'};
  const state={orders,inbox:[offer,other]};
  assert.deepEqual(pendingKeepsakes(state).map(({paper,choices})=>[paper.id,choices.map(e=>e.id)]),
    [['c2',['keepsake/ticket/post','keepsake/ticket/file']]]);
});

test('desk shortcuts favour today’s correspondents and unresolved signed offers without leaking bystanders', async () => {
  const {deskContacts}=await import('../../pixel_web/desk-mail.js');
  const people=['甲','乙','丙','丁','戊','己'].map((name,i)=>({name,role:i<3?'代表':'值班员',floor:i+1}));
  const offer={id:'c1',from:'戊',to:'市长',day:1,time:'15:00',kind:'letter',keepsake:'ticket',keepsakeAction:'offer'};
  const today={id:'c2',from:'丁',to:'市长',day:2,time:'10:15',kind:'letter'};
  const state={mode:'campaign',people,day:2,time:'10:15',inbox:[offer,today],orders:[{id:'keepsake/ticket/file'}],
    events:[{from:'己',to:'甲',kind:'letter',day:2,time:'10:15'}]};
  assert.deepEqual(deskContacts(state).map(p=>p.name),['丁','戊','丙']);
  assert.deepEqual(deskContacts({...state,inbox:[],orders:[]}).map(p=>p.name),['丙','乙','甲']);
});

test('letter drafts use only the subject on the mayor’s letter', async () => {
  const {letterOpenings}=await import('../../pixel_web/desk-mail.js');
  const paper={itemName:'折叠铜尺',keepsake:'ruler',keepsakeAction:'offer'};
  assert.match(letterOpenings('routine',paper)[0].text,/折叠铜尺/);
  assert.match(letterOpenings('photo')[0].text,/旧照片/);
  assert.match(letterOpenings('routine')[1].text,/跟哪些居民.*熟/);
  assert(!letterOpenings('routine').some(option => option.text.includes('铜尺')));
});

test("play stops on a new addressed question and leaves an ordinary meter reading alone", async () => {
  const {replyRequest}=await import('../../pixel_web/desk-mail.js');
  const make=(id,fields)=>({id,to:'市长',from:'陈冬',kind:'letter',text:'水表还剩3格。',...fields});
  const count=make('1',{}), old=make('2',{text:'能核一下吗？'}), ask=make('3',{photo:'enquiry',text:'请给我一份原文。'});
  const paperwork=make('4',{keepsakeAction:'offer',text:'这份目击可以登记。'});
  const other=make('5',{to:'雪莉',text:'找谁核对？'});
  const people=[{name:'陈冬'}];
  assert.equal(replyRequest({people, inbox:[count,old,other]},new Set(['2'])),undefined);
  assert.equal(replyRequest({people, inbox:[count,old,ask]},new Set(['2'])),ask);
  assert.equal(replyRequest({people, inbox:[paperwork]},new Set()),paperwork);
});

test('desk puts a fresh resident answer above the request the mayor just answered', async () => {
  const {deskLetter} = await import('../../pixel_web/desk-mail.js');
  const request = {id:'c11',kind:'letter',from:'柏宁',to:'市长',photo:'enquiry',text:'能看看原话吗？'};
  const answer = {...request,id:'c13',photo:undefined,text:'是苏牧告诉我的。',replyTo:'c12'};
  const meter = {...request,id:'c14',photo:undefined,text:'今天水位3格。'};
  assert.equal(deskLetter([request,answer]),answer);
  assert.equal(deskLetter([request,meter]),request);
  assert.equal(deskLetter([meter]),meter);
});

test('automatic play grants a reading stop when a resident returns the mayor’s own inquiry', async () => {
  const {replyRequest}=await import('../../pixel_web/desk-mail.js');
  const q={id:'c21',from:'市长',to:'周梨',kind:'letter',text:'你惯常找哪几位熟人？'};
  const a={id:'c23',from:'周梨',to:'市长',kind:'letter',text:'我和秦音熟。',replyTo:q.id};
  const state={people:[{name:'周梨'}],inbox:[a],events:[q,a]};
  assert.equal(replyRequest(state,new Set()),a);
  assert.equal(replyRequest({...state,events:[{...q,to:'柏宁'},a]},new Set()),undefined);
});

test('only names explicitly introduced as contacts or speakers become writable contacts', async () => {
  const {namedContacts}=await import('../../pixel_web/desk-mail.js');
  const people=['周梨','何晓','苏牧','阿岚','农场值班员','农场'].map(name=>({name}));
  function linked(text) {
    const spans=namedContacts(text,people);
    return spans.map(({start,name})=>{assert.equal(text.slice(start,start+name.length),name);return name;});
  }
  assert.deepEqual(linked('平常我跟农场值班员、何晓、阿岚有来往。'),['农场值班员','何晓','阿岚']);
  assert.deepEqual(linked('我没亲眼看过，是苏牧告诉我的。'),['苏牧']);
  assert.deepEqual(linked('抄给你我亲眼见的签到页：何晓、农场值班员、苏牧。'),['何晓','农场值班员','苏牧']);
  assert.deepEqual(linked('签到页：何晓路施工。'),[]);
  assert.deepEqual(linked('我记得这张邀请：苏牧写来：今晚去食堂吗？'),['苏牧']);
  assert.deepEqual(linked('晚桌签到：何晓、苏牧。'),['何晓','苏牧']);
  assert.deepEqual(linked('苏牧告诉我：“何晓先回去，下午再说。”'),['苏牧']);
  assert.deepEqual(linked('不知何晓得，新阿岚路塌了，农场值班员门口的排水沟堵了。'),[]);
});

test('outside-world drafts name a signed object that has reached this mayor', async () => {
  const {letterOpenings}=await import('../../pixel_web/desk-mail.js');
  const ruler={id:'r',to:'市长',kind:'letter',keepsake:'ruler',itemName:'折叠铜尺',keepsakeAction:'offer'};
  const ticket={...ruler,id:'t',keepsake:'ticket',itemName:'穿孔纸票'};
  const privateSlip={...ticket,to:'雪莉'};
  const hint=(paper,inbox)=>letterOpenings('routine',paper,inbox).filter(o=>o.label==='问外面');
  assert.deepEqual(hint(undefined,[privateSlip]),[]);
  assert.equal(hint(undefined,[ruler,ticket]).length,1);
  assert.match(hint(undefined,[ruler,ticket])[0].text,/穿孔纸票.*外面的世界/);
  assert.match(hint(ruler,[ruler,ticket])[0].text,/折叠铜尺/);
  assert.match(hint({...ruler,id:'u',itemName:undefined,keepsakeAction:'update'},[ruler,ticket])[0].text,/折叠铜尺/);
});

test('the two residents named in the deposit letter can be contacted from the desk',async()=>{
  const {deskContacts,namedContacts}=await import('../../pixel_web/desk-mail.js');
  const people=['陈冬','唐梅','卢青','档案值班员'].map(name=>({name,role:'巡检',floor:1}));
  const opening={from:'档案值班员',to:'市长',kind:'letter',day:1,time:'08:00',archiveAct:'opening',
    text:'唐梅把合影存在档案室。卢青可能认得照片里的人。',mentionedResidents:['唐梅','卢青']};
  const state={people,day:1,time:'08:00',startingOpening:'archive',orders:[],inbox:[opening]};
  assert.deepEqual(deskContacts(state).map(p=>p.name),['档案值班员','唐梅','卢青']);
  assert.deepEqual(namedContacts(opening.text,people,opening.mentionedResidents).map(p=>p.name),['唐梅','卢青']);
});
