import { installFieldGuide } from "./field-guide.js";
import { mayorLesson } from "./tutorial.js?v=modal";
import { notebookStops } from "./notebook.js";
import { mayorMail } from "./mail-search.js";
import { archiveInterruption, archiveLetterOpenings, custodySummary, currentDeskLetters, deskLetter, pendingKeepsakes, deskContacts, namedContacts, letterOpenings, replyRequest } from "./desk-mail.js";
import { appointment, eventKey, duePapers, appointmentResults } from "./reminders.js";
import { lampBench, lampRack, publicLamps } from "./workshop.js";
import { boardPapers } from "./bulletin.js";
import {EncounterView,witnessed} from "./encounter.js";
import { updatePerspective, showSource, termDocuments, closingAccounts } from "./perspective.js";
import { SiloMap, portrait } from "./art.js";
import { glyph, icon } from "./icons.js";
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};
function button(text, cls, handler, symbol) {
  const b = el("button", cls);
  b.type = "button";
  if (symbol) b.append(glyph(symbol));
  b.append(document.createTextNode(text));
  b.addEventListener("click", handler);
  return b;
}
for (const n of document.querySelectorAll("[data-icon]"))
  n.append(icon(n.dataset.icon));
const lesson = mayorLesson();
const scene = new SiloMap($("map"), $("residents"), $("floor-tags"), follow);
const encounters=new EncounterView(document.querySelector(".map-scroll"),document.querySelector(".floor-controls"),returnToPresent);
let encounterTrigger=null;
function returnToPresent(){if(!encounters.event)return;const id=encounters.event.id;encounters.close();scene.draw();const trigger=encounterTrigger?.isConnected?encounterTrigger:[...document.querySelectorAll(".encounter-link")].find(b=>b.dataset.event===String(id));encounterTrigger=null;if(trigger)trigger.focus({preventScroll:true});}
function inspectEncounter(id,trigger){
  const event=state.events.find(e=>e.id===id);if(!event||!witnessed(event,state.map))return;
  stop();encounterTrigger=trigger;encounters.open(event,state.map,scene.frames);
  if (event.duringWalk) {
    const participants = new Set([event.from,event.to]);
    const lines = state.events.filter(e => e.duringWalk && e.day === event.day && e.time === event.time &&
      e.place === event.place && participants.has(e.from) && participants.has(e.to));
    encounters.quote.textContent = lines.map(e => e.from + "：“" + e.text + "”").join("\n");
    encounters.quote.style.whiteSpace = "pre-line";
  }
}
const dialog = $("dialog"),
  body = $("dialog-body"),
  conn = $("connection");
const types = {
  action: ["现场动作", "action"],
  decision: ["个人决定", "log"],
  talk: ["当面交谈", "talk"],
  report: ["送达报告", "file"],
  letter: ["私信", "mail"],
  notice: ["公开通告", "broadcast"],
};
let state = null,
  selected = "",
  tab = "live",
  limit = 5,
  recordDay = 0,
  pending = false,
  queuedEditor = null,
  run = null,
  timer = 0,
  toastTimer = 0;
const ended = () => Boolean(state?.outcome || state?.shiftComplete);
const stamp = (s) => s.day * 1440 + s.minute;
function toast(text) {
  clearTimeout(toastTimer);
  $("toast").textContent = text;
  $("toast").classList.add("visible");
  toastTimer = setTimeout(() => $("toast").classList.remove("visible"), 3200);
}
function showDialog(title) {
  returnToPresent();
  stop();
  $("dialog-title").textContent = title;
  body.replaceChildren();
  if (!dialog.open) dialog.showModal();
}
$("dialog-close").addEventListener("click", () => dialog.close());
dialog.addEventListener("click", (e) => {
  if (e.target !== dialog) return;
  const r = dialog.getBoundingClientRect();
  if (
    e.clientX < r.left ||
    e.clientX > r.right ||
    e.clientY < r.top ||
    e.clientY > r.bottom
  )
    dialog.close();
});
const guide = installFieldGuide(scene, {
  pause: stop,
  floor(number) {
    returnToPresent();
    if (selected) unfollow();
    scene.setFloor(number, true);
    scene.draw();
  },
  enterDesk: dismissEntry,
  state: () => state,

});
function showConnection(message) {
  conn.hidden = false;
  conn.replaceChildren(
    document.createTextNode(message),
    button("重新连接", "secondary", connect),
  );
}
async function connect() {
  try {
    const res = await fetch("/api/state", { cache: "no-store" });
    if (!res.ok) throw Error("地堡服务暂时无法连接。");
    const data = await res.json();
    apply(data, true);
    conn.hidden = true;
    $("workspace").hidden = false;
    offerEntry();
  } catch {
    showConnection("无法读取地堡时钟。确认本机试玩服务已启动后重新连接。");
  }
}
let savedAppointments;
try {savedAppointments = new Set(JSON.parse(localStorage.getItem("silo-watched-appointments") || "[]"));}
catch {savedAppointments = new Set();}
function persistAppointments() {
  try {localStorage.setItem("silo-watched-appointments", JSON.stringify([...savedAppointments].slice(-60)));} catch {}
}
function reminderButton(paper) {
  const date = appointment(paper);
  if (!date || stamp(state) >= stamp(date) || ended()) return null;
  const key = eventKey(state,paper);
  const b = button("", "small-quiet", () => {
    if (savedAppointments.has(key)) savedAppointments.delete(key);
    else savedAppointments.add(key);
    persistAppointments();
    label();
  });
  const label = () => {
    const saved = savedAppointments.has(key);
    b.textContent = (saved ? "已设停表" : "到时停表") + " · " + Math.floor(date.minute / 60) + ":00";
    b.setAttribute("aria-pressed", String(saved));
  };
  label();
  return b;
}
let entryChecked=false;
function dismissEntry(){
  $("entry").hidden=true;
  document.body.classList.remove("at-title");
}
// Opening the page always offers the two game modes. Returning to the current
// world only closes this panel and never issues a simulation command.
function offerEntry(force=false){
  if(entryChecked && !force)return;
  entryChecked=true;
  stop();
  $("entry-load").hidden=!state.canLoad;
  const sceneLink = new URLSearchParams(location.search).get("scene") === "archive";
  $("entry-scenes").hidden = !(force || sceneLink);
  $("entry-scenes").open = sceneLink && !force;
  $("entry-archive").hidden = !state.sceneOpenings?.includes("archive");
  $("entry-skip").hidden=!(force || state.resumed || sessionStorage.getItem("entered-term"));

  $("entry-shift").hidden=!state.liveModel;
  $("entry").hidden=false;
  document.body.classList.add("at-title");
}
$("entry-skip").onclick=dismissEntry;
$("entry-archive").onclick=()=>act({type:"new",mode:"campaign",opening:"archive",seed:52,profiles:"varied"});
$("entry-photo").onclick=()=>act({type:"new",mode:"campaign",opening:"photo",seed:2,profiles:"classic"});
$("entry-photo-random").onclick=()=>act({type:"new",mode:"campaign",opening:"photo",profiles:"varied"});
$("entry-shift").onclick=()=>state.mode==="shift" ? dismissEntry() : act({type:"new",mode:"shift",seed:2010});
$("entry-tutorial").onclick=()=>act({type:"new",mode:"campaign",opening:"tutorial",seed:18,profiles:"varied"});
$("entry-campaign").onclick=()=>act({type:"new",mode:"campaign",opening:"formal",profiles:"varied"});
$("entry-load").onclick=()=>act({type:"load"},{message:"已恢复上次存档。"});
$("first-rollcall").onclick=()=>act({type:"advance",target:"step"});
function letterText(paper, className = "") {
  const paragraph = el("p", className);
  const contacts = state.mode === "campaign" && !ended() && paper.kind === "letter" && paper.to === "市长"
    ? namedContacts(paper.text, state.people, paper.mentionedResidents) : [];
  let start = 0;
  for (const contact of contacts) {
    paragraph.append(paper.text.slice(start, contact.start));
    const link = button(contact.name, "letter-contact", () => compose("letter", contact.name));
    link.title = "写信给" + contact.name;
    link.setAttribute("aria-label", link.title);
    paragraph.append(link);
    start = contact.start + contact.name.length;
  }
  paragraph.append(paper.text.slice(start));
  return paragraph;
}
function drawDeskLetters() {
  const campaign = state.mode === "campaign" && !ended();
  const firstMorning = state.day === 1 && state.minute === 480;
  const photoRequests = state.opening === "photo" && firstMorning;
  const archive = state.startingOpening === "archive";
  const letters = archive && campaign ? state.inbox.filter(e => e.archiveAct).slice(-1) : campaign ? currentDeskLetters(state).filter(e => !photoRequests || e.photo !== "request") : [];
  const quote = $("first-letter");
  quote.replaceChildren();
  quote.hidden = !letters.length;
  $("first-rollcall").hidden = !(campaign && firstMorning && !photoRequests && !archive);
  $("rollcall-label").textContent = state.startingOpening === "seed" ? "等来信或 09:00 点名" : "到 09:00 看点名";
  if (!letters.length) return;
  const note = deskLetter(letters);
  const reply = button("回信", "paper-link", () => compose("letter", note.from, note));
  reply.setAttribute("aria-label", "回复" + note.from + "的来信");
  reply.dataset.busy = "";
  const footer = el("footer");
  footer.append(el("span", "", note.from + "　" + note.time), reply);
  if (letters.length > 1) footer.append(button("本刻 " + letters.length + " 封", "paper-link", () => {
    showDialog("第 " + state.day + " 天 " + state.time + " 的来信");
    for (const paper of letters) {
      body.append(objectRecord(paper), button("回复" + paper.from, "small-quiet", () => compose("letter", paper.from, paper)));
    }
  }));
  quote.append(letterText(note), footer);
}
function reportError(message) {
  stop();
  if (dialog.open) {
    let err = body.querySelector(".form-error");
    if (!err) {
      err = el("p", "form-error");
      err.setAttribute("role", "alert");
      body.prepend(err);
    }
    err.textContent = message;
  } else {
    conn.hidden = false;
    conn.className = "connection game-error";
    conn.replaceChildren(
      document.createTextNode(message),
      button("关闭", "small-quiet", () => (conn.hidden = true)),
    );
  }
}
async function act(cmd, opts = {}) {
  if (pending || !state) return false;
  if(!opts.continuous)returnToPresent();
  if (!opts.continuous) stop();
  const initialFocus = document.activeElement;
  pending = true;
  controls();
  let ok = false;
  try {
    const res = await fetch("/api/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...cmd,
        expectedRevision: state.revision,
        requestId: crypto.randomUUID(),
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      if (res.status === 409) {
        stop();
        await connect();
      }
      throw Error(data.error || "操作未完成。");
    }
    conn.hidden = true;
    if (["new","retry"].includes(cmd.type)) {
      savedAppointments.clear();
      persistAppointments();
    }
    if (cmd.type === "advance") {
      clearTimeout(toastTimer);
      $("toast").classList.remove("visible");
    }
    if (opts.close && dialog.open) dialog.close();
    apply(data, ["new", "load", "retry", "revisit", "rewind"].includes(cmd.type));
    if (opts.message) toast(opts.message);
    guide.committed(cmd);
    lesson.update(state);
    if (cmd.type === "new" && cmd.opening === "tutorial") lesson.begin(state);
    else if (cmd.type === "order" && cmd.id === "one") lesson.did("signed");
    else if (cmd.type === "advance") lesson.did({step:"roll",shift:"handoff",day:"morning"}[cmd.target]);
    ok = true;
  } catch (e) {
    reportError(
      e instanceof TypeError
        ? "连接中断，请重新连接以核对当前时钟。"
        : e.message,
    );
    if (e instanceof TypeError) {
      conn.hidden = false;
      conn.replaceChildren(
        document.createTextNode("连接中断，请重新读取当前世界。"),
        button("重新连接", "secondary", connect),
      );
    }
  } finally {
    pending = false;
    const editor = queuedEditor;
    queuedEditor = null;
    controls();
    if (editor && ok && !ended()) compose(editor.kind, editor.recipient, editor.original);
    else if (!dialog.open && document.activeElement === document.body &&
             initialFocus?.matches("button") && initialFocus.isConnected && !initialFocus.disabled) {
      initialFocus.focus({preventScroll:true});
    }
  }
  return ok;
}
function rememberReadingPosition() {
  if (!state) return;
  const reading = {mode:state.mode, seed:state.seed, revision:state.revision,
    name:selected, floor:scene.floor, tab, day:recordDay, limit, mailQuery:$("mail-query").value};
  try {localStorage.setItem("silo-reading", JSON.stringify(reading));} catch {}
}
function previousReading(data) {
  try {
    const saved = JSON.parse(localStorage.getItem("silo-reading"));
    if (saved && saved.mode === data.mode && saved.seed === data.seed &&
        saved.revision === data.revision) return saved;
  } catch {}
  return null;
}
window.addEventListener("pagehide", rememberReadingPosition);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) rememberReadingPosition();
});
function setArchiveMap(expanded) {
  document.body.classList.toggle("full-archive-map", expanded);
  $("archive-map-size").setAttribute("aria-expanded", String(expanded));
  $("archive-map-size").textContent = expanded ? "收起地图" : "展开地图";
}
$("archive-map-size").onclick = () => setArchiveMap(!document.body.classList.contains("full-archive-map"));

function apply(data, reset) {
  const old = state;
  const reading = !old ? previousReading(data) : null;
  state = data;
  document.body.classList.toggle("archive-scene", data.startingOpening === "archive");
  if (reset) setArchiveMap(false);
  if (reset && old) guide.close();
  scene.roomWatch.clearReceipt();
  if(encounters.event&&(reset||!data.events.some(e=>e.id===encounters.event.id&&witnessed(e,data.map))))returnToPresent();
  if(!$("entry").hidden && reset && old){ dismissEntry(); sessionStorage.setItem("entered-term","1"); }
  updatePerspective(state, (value) => act({type: "perspective", value}));
  if (reset) {
    stop();
    selected = "";
    tab = data.opening === "photo" ? "inbox" : "live";
    recordDay = 0;
    limit = 5;
    scene.select("");
    $("journal").replaceChildren();
    $("mail-query").value = "";
    $("mail-search").open = false;
  }
  $("people-count").textContent = `${state.people.length} 位居民`;
  const modeTitle = state.startingOpening === "archive" ? "档案室的合影" : state.opening === "photo" ? "旧照片" : state.mode === "shift" ? "接手排班" : (state.termDays === 12 ? "十二天市长任期" : "市长任期");
  $("mode-title").textContent = modeTitle;
  document.title = "18 号地堡 · " + modeTitle;
  $("day").textContent = `第 ${state.day} 天`;
  $("clock").textContent = state.time;
  $("brief").textContent = state.briefing;
  const lastInstruction = state.events.findLast(e => e.archiveAct === "instruction" && e.from === "市长");
  const sent = $("archive-instruction");
  sent.hidden = !lastInstruction;
  if (lastInstruction) sent.textContent = "已私下寄给" + lastInstruction.to + " · " + lastInstruction.time + "　" + lastInstruction.text;
  const morning = $("morning-lead");
  const lead = state.deskLead;
  const original = lead && state.events.find(e => e.id === lead.source);
  morning.hidden = !original;
  morning.replaceChildren();
  if (state.opening === "photo" && state.day === 1 && state.minute === 480) {
    morning.hidden = false;
    for (const paper of state.inbox.filter(e => e.photo === "request")) {
      morning.append(objectRecord(paper), button("问" + paper.from, "small-quiet", () => compose("letter", paper.from, paper)));
    }
  }
  if (original) {
    morning.append(el("p", "", lead.text), button(lead.label, "small-quiet", () => {
      if (lead.object) {
        locateLamp(lead.object, lead.slip);
        inspectLamps(lead.object);
      } else {
        showDialog(lead.label);
        body.append(objectRecord(original));
        showSource(body, original, state.events);
      }
    }));
  }
  const title = document.querySelector(".paper-title h3");
  title.textContent = state.shiftComplete
    ? "检修台到岗报告"
    : state.outcome
      ? (state.startingOpening === "archive" ? "合影结案" : "任期结算")
      : "交接备忘";
  scene.update(state.people, reset, state.map, state.day + "/" + state.time, Boolean(run && run.mode !== "play"));
  if (reset && !reading && state.startingOpening === "archive") scene.setFloor(3, true);
  scene.setEnvironment(state.environment, state.board);
  scene.observe(state.events, state.day, state.time);
  scene.roomWatch.observe(state.events, state.day, state.placeAliases);
  if (reading) {
    if (data.people.some((p) => p.name === reading.name)) {
      selected = reading.name;
      scene.select(selected);
    } else if ([1, 2, 3].includes(reading.floor)) {
      scene.setFloor(reading.floor);
      scene.draw();
    }
    if (["live", "inbox", "board", ...(selected ? ["follow"] : [])].includes(reading.tab)) {
      tab = reading.tab;
    }
    if (typeof reading.mailQuery === "string" && reading.mailQuery) {
      $("mail-query").value = reading.mailQuery;
      $("mail-search").open = true;
    }
    recordDay = Number(reading.day) || 0;
    limit = Math.max(5, Math.min(Number(reading.limit) || 5, data.events.length));
  }
  drawShortcuts();
  drawOrders();
  drawDeskLetters();
  drawFollow();
  drawRecords();
  finishStrip();
  controls();
  if (ended()) stop();
  if (state.outcome && (!old?.outcome || reset) && state.mode === "campaign")
    showOutcome();
  else if (state.shiftComplete && !old?.shiftComplete && !reset) {
    toast("本班点名已完成。");
    tab = "inbox";
    drawRecords();
  }
}
function drawShortcuts() {
  const root = $("people-shortcuts");
  const contacts = deskContacts(state);
  const key = contacts.map(p => p.name).join("|");
  if (root.dataset.contacts === key) return;
  const focused = root.contains(document.activeElement) && document.activeElement.dataset.resident;
  root.dataset.contacts = key;
  root.replaceChildren();
  for (const p of contacts) {
    const b = button("", "resident-card", () => follow(p.name));
    b.dataset.resident = p.name;
    b.title = `跟随${p.name}，${p.role}`;
    b.append(portrait(p.name), el("strong", "", p.name));
    root.append(b);
    if (p.name === focused) b.focus({preventScroll:true});
  }
}
$("more-people").onclick = () => $("roster").click();
function openProposal(proposal) {
  showDialog("居民提案");
  const source = state.inbox.find((item) => item.id === proposal.source);
  body.append(el("h3", "", proposal.from + " 致市长"));
  body.append(el("p", "outcome-copy", source?.text || proposal.text));
  const actions = el("div", "dialog-actions");
  for (const choice of proposal.choices || []) {
    if (!state.orders.some((order) => order.id === choice.id)) continue;
    actions.append(button(choice.label, "secondary", () => act(
      {type: "order", id: choice.id}, {close: true, message: "已将答复送出。"}
    )));
  }
  body.append(actions);
}
function reviewKeepsake({paper, choices}) {
  showDialog(paper.itemName || paper.from + "的署名记录");
  body.append(objectRecord(paper));
  const actions = el("div", "dialog-actions");
  for (const choice of choices) {
    const publish = choice.id.endsWith("/post");
    const b = button(publish ? "本层张贴" : "封存记录", "secondary", () =>
      act({type:"order", id:choice.id}, {close:true, message:publish ? "署名记录已张贴。" : "署名记录已存入私档。"}));
    b.dataset.order = choice.id;
    b.dataset.busy = "";
    actions.append(b);
  }
  body.append(actions);
}
function drawOrders() {
  const root = $("orders");
  root.replaceChildren();
  const signed =
    state.mode === "campaign"
      ? state.board.filter((e) => e.day === state.day && e.tag === "order")
      : [];
  const priority = state.environment?.workPriority;
  if (state.startingOpening !== "archive" && priority?.eligible?.length) {
    const when = priority.forDay > state.day ? "明早" : "今早";
    root.append(button("安排" + when + "检修次序", "order-choice", () => inspectStock("backlog", state.environment), "file"));
  }
  const proposalChoices = new Set();
  for (const entry of state.startingOpening === "archive" ? [] : pendingKeepsakes(state)) {
    for (const choice of entry.choices) proposalChoices.add(choice.id);
    const label = "核阅" + (entry.paper.itemName || entry.paper.from + "的署名记录");
    const review = button(label, "order-choice", () => reviewKeepsake(entry), "file");
    review.dataset.keepsakeOffer = entry.paper.keepsake;
    root.append(review);
  }
  for (const proposal of state.proposals || []) {
    const actionable = (proposal.choices || []).filter((choice) => state.orders.some((order) => order.id === choice.id));
    if (!actionable.length) continue;
    for (const choice of actionable) proposalChoices.add(choice.id);
    root.append(button("办理" + proposal.from + "的提案", "order-choice", () => openProposal(proposal), "mail"));
  }
  for (const order of state.orders) {
    if (proposalChoices.has(order.id)) continue;
    const isLoan = ["one", "extend", "cancel_loan"].includes(order.id);
    const revising = state.opening === "photo"
      ? signed.length > 0 && ["photo/canteen", "photo/archive"].includes(order.id)
      : signed.some(e => isLoan === Boolean(e.loanMode || e.text.includes("借至第")));
    const b = button(
      (revising ? "更正为：" : "") + order.label,
      "order-choice",
      () =>
        act({ type: "order", id: order.id }, { message: order.id.startsWith("photo/send/") ? "回执副本已寄出。" : "正式指令已签发。" }),
    );
    b.dataset.order = order.id;
    b.append(glyph("chevron"));
    root.append(b);
  }
  if (!root.children.length) {
    let text = state.mode === "shift" && state.liveModel === false
      ? "本机模型未启用，可查阅本班记录，或新开市长任期。" : "当前没有待签指令。";
    if (state.mode === "campaign" && state.minute >= 18 * 60)
      text = "本日交班已结算。可查阅值班记录，或推进至次日。";
    if (state.mode === "shift" && state.nextShift && !ended()) {
      const m = state.nextShift.minute;
      text = `${state.nextShift.shifts === 3 ? "连续三班" : "试行一班"}已签发，${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")} 点名。`;
    }
    if (ended())
      text = state.shiftComplete ? "本班已经点名。" : "本次任期已结束。";
    root.append(el("p", "order-empty", text));
  }
}
function finishStrip() {
  const monitor = document.querySelector(".monitor");
  monitor.querySelector(".finish-note")?.remove();
  if (!ended()) return;
  const strip = el("div", "finish-note");
  strip.append(
    el(
      "strong",
      "",
      state.shiftComplete ? "本班点名已完成" : state.outcome.title,
    ),
    button(
      state.shiftComplete ? "从第一天上任" : "查看结算",
      "secondary",
      state.shiftComplete ? () => newGame("campaign") : showOutcome,
      "flag",
    ),
  );
  monitor.append(strip);
}
function showOutcome() {
  showDialog(state.startingOpening === "archive" ? "合影结案" : state.opening === "photo" ? "旧照片结案" : "任期结算");
  const out = state.outcome;
  if (!out) return;
  const title = el("h3", "outcome-title");
  title.append(glyph("flag"), document.createTextNode(out.title));
  body.append(title, el("p", "outcome-copy", out.text));
  const documents = state.startingOpening === "archive"
    ? state.inbox.filter(e => e.archiveAct && ["inventory","followup","answer"].includes(e.archiveAct)).reverse()
    : state.opening === "photo"
    ? state.inbox.filter(e => e.photo === "enquiry" || e.photo === "receipt").reverse()
    : termDocuments(state);
  const [latest, ...related] = documents;
  if (latest) body.append(objectRecord(latest));
  for (const account of state.startingOpening === "archive" ? [] : closingAccounts(state)) {
    const item = el("details","closing-documents account-slip");
    item.append(el("summary","",account.line));
    for (const paper of account.papers) item.append(objectRecord(paper));
    body.append(item);
  }
  if (related.length) {
    const file = el("details", "closing-documents");
    file.append(el("summary", "", "翻阅本届留档"));
    for (const item of related) {
      const record = objectRecord(item);
      showSource(record, item, state.events);
      file.append(record);
    }
    body.append(file);
  }
  const actions = el("div", "dialog-actions");
  actions.append(button("翻开地堡秘闻", "secondary", showSecrets));
  if (state.rewindDays?.length) actions.append(button("回溯", "secondary", showRewind));
  const fork = state.crossroad;
  if (fork) {
    const label = "回到第" + fork.day + "天 " + String(fork.hour).padStart(2,"0") + ":00";
    const revisit = button(label, "secondary", () => act({type:"revisit"}, {close:true, message:fork.label + "，已停表。"}));
    revisit.title = fork.label;
    actions.append(revisit);
  }
  actions.append(
    button("同一开局再试", "secondary", () =>
      act({type: "retry"}, {close: true, message: "同一开局的第一天已打开。"})
    ),
    button("查看值班记录", "secondary", () => {
      dialog.close();
      chooseTab("live");
    }),
    button("新开局", "form-button primary", () => newGame("campaign")),
  );
  body.append(actions);
}
async function showSecrets() {
  showDialog("地堡秘闻");
  const mount = el("section", "secret-book");
  body.append(mount);
  try {
    const res = await fetch("/api/secrets?revision=" + state.revision, {cache:"no-store"});
    const events = await res.json();
    if (!res.ok) throw Error(events.error);
    if (!mount.isConnected) return;
    const sources = new Map(events.map(e => [e.id, {...e, from:e.sender, to:e.recipient}]));
    const toolbar = el("div", "secret-filters");
    const topic = el("select"), day = el("select");
    topic.setAttribute("aria-label", "秘闻范围");
    if (events.some(e => e.archiveAct)) topic.add(new Option("档案室的合影", "archive"));
    topic.add(new Option("所有居民", "all"));
    day.setAttribute("aria-label", "秘闻日期");
    if (topic.value === "archive") day.add(new Option("全部日期", "all"));
    for (const n of [...new Set(events.map(e => e.day))].reverse()) day.add(new Option("第 " + n + " 天", n));
    const summary = el("p", "custody-summary");
    const detailLabel = el("label", "secret-detail-toggle"), detail = el("input");
    detail.type = "checkbox";
    detailLabel.append(detail, document.createTextNode("包括路上足迹"));
    const list = el("ol", "secret-entries");
    function draw() {
      const archive = topic.value === "archive";
      detailLabel.hidden = !archive;
      summary.hidden = !archive;
      const cutoff = day.value === "all" ? Infinity : Number(day.value);
      summary.textContent = archive ? custodySummary(events.filter(e => e.day <= cutoff)) : "";

      list.replaceChildren();
      for (const e of events.filter(e => (day.value === "all" || e.day === Number(day.value)) && (topic.value === "all" || e.archiveAct))) {
        if (archive && !detail.checked && ["depart","arrive"].includes(e.archiveAct)) continue;
        const row = el("li", e.mayorSaw ? "public-entry" : "private-entry");
        const heading = el("header");
        heading.append(el("time", "", day.value === "all" ? "第" + e.day + "天 " + e.time : e.time), el("small", "", e.mayorSaw ? "市长可见" : "居民私下"));
        row.append(heading, el("strong", "", e.sender + (e.recipient && e.recipient !== e.sender ? " → " + e.recipient : "")), el("p", "", e.text));
        if (archive) showSource(row, e, sources);
        if (e.choiceRoute || e.decisionMail?.length) {
          const letters = el("details", "secret-basis");
          letters.append(el("summary", "", "当时怎样选的"));
          if (e.choiceRoute) letters.append(el("p", "", e.choiceRoute + " · " + (e.options || []).join(" / ")));
          if (e.modelAnswer) letters.append(el("p", "", "模型原答：“" + e.modelAnswer + "”"));
          for (const letter of e.decisionMail || []) letters.append(el("p", "", letter.谁写的 + "：“" + letter.原话 + "”"));
          row.append(letters);
        }
        if (!ended() && !e.mayorSaw && state.people.some(p => p.name === e.sender)) {
          row.append(button("写信问" + e.sender, "small-quiet", () => compose("letter", e.sender)));
        }
        list.append(row);
      }
      if (!list.children.length) list.append(el("li", "", "这天还没有相关记录。"));
    }
    detail.onchange = day.onchange = topic.onchange = draw;
    toolbar.append(topic, day, detailLabel);
    mount.append(toolbar, summary, list);
    draw();
  } catch (error) {
    mount.textContent = error.message || "暂时无法翻阅。";
  }
}
$("secrets").onclick = showSecrets;
function showRewind() {
  showDialog("回溯");
  body.append(el("p", "dialog-hint", "点一条决定，回到发出之前；也可从早晨重来。此后的信件、行动和记忆会撤回。"));
  const actions = el("div", "dialog-actions");
  for (const mark of state.rewindDecisions || []) {
    const label = "第" + mark.day + "天 " + mark.time + " · " + mark.label;
    actions.append(button(label, "secondary rewind-choice", () => act(
      {type:"rewind", decision:mark.id}, {close:true, message:"已回到这条决定发出之前。"}
    )));
  }
  for (const day of state.rewindDays) {
    const label = (day === state.day ? "今天" : "昨天") + " · 第 " + day + " 天 08:00";
    const choice = button(label, "secondary", () => act(
      {type: "rewind", day}, {close: true, message: "已回到第 " + day + " 天早上，时钟已暂停。"}
    ));
    choice.setAttribute("data-busy", "");
    actions.append(choice);
  }
  body.append(actions);
}
function controls() {
  if (!state) return;
  $("secrets").hidden = state.mode !== "campaign";
  $("secrets").disabled = pending || lesson.active;
  const over = ended() || (state.mode === "shift" && state.liveModel === false);
  $("open-guide").disabled = pending;
  $("save").disabled = pending;
  $("rewind").hidden = state.mode !== "campaign" || !state.rewindDays;
  $("rewind").disabled = pending || !state.rewindDays?.length;
  $("rewind").title = state.rewindDays?.length ? "重做今天或昨天的决定" : "从下一个早晨开始记录";
  $("first-rollcall").disabled=pending||over;
  $("entry-skip").disabled=pending;
  $("load").disabled = pending || !state.canLoad;
  $("new").disabled = pending;
  $("load").title = state.canLoad ? "恢复已保存的进度" : "还没有存档";
  for (const id of ["notice", "letter"])
    $(id).disabled = over || (pending && !run);
  for (const id of ["step", "fast", "fast-day"])
    $(id).disabled = pending || over || state.awaitingPhotoChoice;
  for (const b of document.querySelectorAll(
    "#orders button,button[data-busy],#dialog-body button[type=submit]",
  ))
    b.disabled = pending || (b.hasAttribute("data-world") && over);
  $("fast-incident").hidden = !["formal","tutorial"].includes(state.startingOpening);
  $("fast-incident").disabled = pending || over;
  $("fast-day").hidden = state.mode === "shift" || state.opening === "photo";
  $("play").disabled = over || (!run && $("step").disabled);
  $("play").setAttribute("aria-label", run ? "暂停" : "运行");
  $("play").title = run ? "暂停（空格）" : "运行（空格）";
  $("play").replaceChildren(glyph(run ? "pause" : "play"));
  $("clock-state").className = run ? "" : "paused";
  $("clock-state").textContent = run
    ? run.mode === "play"
      ? "运行中"
      : "快进中"
    : pending
      ? "办理中"
      : "已暂停";
  $("fast").classList.toggle("active", run?.mode === "shift");
  $("fast-day").classList.toggle("active", run?.mode === "day");
}
function stop() {
  clearTimeout(timer);
  run = null;
  scene.running = false;
  if (state) {
    controls();
    scene.draw();
  }
}
function start(mode) {
  returnToPresent();
  if (run) {
    stop();
    if (mode === "play") return;
  }
  if (ended() || pending || (state.opening === "photo" && $("step").disabled)) return;
  if (state.mode === "shift" && mode === "shift" && !state.nextShift) {
    toast("班表仍待签发。请签发正式排班，或点“一步”继续观察。");
    return;
  }
  if (state.opening === "photo" && mode === "shift") {
    return act({ type: "advance", target: "shift" });
  }
  const next = state.nextShift;
  const target = mode === "shift" && next ? stamp(next) : null;
  const token = (run = { mode, target, day: state.day });
  scene.running = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  scene.draw();
  controls();
  const quarterClock = ["formal","tutorial","photo","archive"].includes(state.startingOpening);
  async function tick() {
    if (run !== token) return;
    const prev = stamp(state);
    const previousMail = new Set(state.inbox.map(e => e.id));
    const previousBulletins = new Set(state.board.map((item) => item.id));
    const previousChoices = new Set((state.proposals || []).flatMap((p) => p.choices?.length ? [p.source] : []));
    if (!(await act({ type: "advance", target: quarterClock ? "quarter" : "step" }, { continuous: true })))
      return;
    if (run !== token) return;
    const t = stamp(state);
    const urgent = state.board.find((item) =>
      !previousBulletins.has(item.id) && ["petition", "resolution"].includes(item.tag)
    );
    if (urgent && !ended()) {
      stop();
      chooseTab("board");
      toast(urgent.tag === "resolution"
        ? "换班板刚贴出接管决议。已暂停，交钥匙前仍可处理。"
        : "居民送来了跨层联名。已暂停，可以先读原文或继续。");
      return;
    }
    const incoming = state.proposals?.find((p) => p.choices?.length && !previousChoices.has(p.source));
    if (incoming && !ended()) {
      stop();
      chooseTab("inbox");
      toast(incoming.from + "有一份提案等你答复。也可以继续推进。");
      return;
    }
    const archiveRequest = archiveInterruption(state, previousMail);
    if (archiveRequest && !ended()) {
      stop();
      chooseTab("inbox");
      toast(archiveRequest.from + "来信询问照片保管办法，时钟已暂停。");
      return;
    }
    const request = mode === "play" && replyRequest(state, previousMail);
    if (request && !ended()) {
      stop();
      chooseTab("inbox");
      toast(request.from + "写来一封信。已暂停。");
      return;
    }
    if (run !== token) return;
    const watched = duePapers(state,prev,savedAppointments);
    if (watched.length && !ended()) {
      stop();
      const date = appointment(watched[0]);
      const place = state.placeAliases?.[date.place] || date.place;
      const floor = state.map.floors.find(level => level.sites.some(site => site.name === place));
      if (floor) {
        if (selected) unfollow();
        scene.setFloor(floor.floor, true);
        scene.draw();
        scene.inspectRoom(place);
        const receipts = watched.filter(p => appointment(p).place === date.place)
          .flatMap(p => appointmentResults(state.events, p));
        scene.roomWatch.showReceipt(receipts);
      }
      toast("你关注的约定到了时间 · " + date.place + "。");
      return;
    }
    const appointments = state.board.filter((paper) =>
      paper.from === "市长" && paper.gathering?.day === state.day
    );
    if (!ended() && state.minute === 19 * 60 && appointments.length) {
      stop();
      const places = [...new Set(appointments.map((paper) => paper.gathering.place))];
      const floor = state.map.floors.find((level) => level.sites.some((site) => site.name === places[0]));
      if (!selected && floor) scene.setFloor(floor.floor);
      toast("19时到了，你约的晚桌在" + places.join("、") + "。看完可继续推进。");
      return;
    }
    if (
      ended() || state.awaitingPhotoChoice ||
      t <= prev ||
      (mode === "day" && state.day > token.day) ||
      (mode === "shift" &&
        (target !== null
          ? t >= target
          : state.day > token.day || state.minute >= 18 * 60))
    ) {
      stop();
      return;
    }
    timer = setTimeout(tick, Math.max(scene.remaining(),mode === "play" ? (quarterClock ? 5000 : 1200) : 260));
  }
  timer = setTimeout(tick, mode === "play" ? (quarterClock ? 5000 : 400) : 150);
}
$("play").addEventListener("click", () => (run ? stop() : start("play")));
$("step").addEventListener("click", () =>
  act({ type: "advance", target: "step", follow: selected || undefined }),
);
$("fast").addEventListener("click", () => lesson.active ? act({type:"advance",target:"shift"}) : start("shift"));
$("fast-incident").onclick=()=>act({type:"advance",target:"incident"});
$("fast-day").addEventListener("click", () => lesson.active ? act({type:"advance",target:"day"}) : start("day"));
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop();
});
window.addEventListener("pagehide", stop);
document.addEventListener("keydown", (e) => {
  if(lesson.active || document.body.classList.contains("at-title"))return;
  if (
    e.code === "Space" &&
    !e.repeat &&
    !dialog.open &&
    $("field-guide").hidden &&
    !e.altKey &&
    !e.metaKey &&
    !e.ctrlKey &&
    !e.defaultPrevented && !e.isComposing &&
    !e.target.closest("button,input,select,textarea,summary,a[href],[role=button],[contenteditable]") &&
    state
  ) {
    e.preventDefault();
    if (run) stop();
    else start("play");
  }
});
scene.onManualFloor = unfollow;
scene.onReplay = stop;
function follow(name) {
  returnToPresent();
  if (!state.people.some((p) => p.name === name)) return;
  selected = name;
  scene.select(name);
  scene.reveal(name);
  tab = "follow";
  recordDay = 0;
  limit = 5;
  drawFollow();
  drawRecords();
  if (dialog.open) dialog.close();
  if(name==="林禾") lesson.did("resident");
}
function unfollow() {
  selected = "";
  scene.select("");
  if (tab === "follow") tab = "live";
  limit = 5;
  drawFollow();
  drawRecords();
}
function decisionSlip(decision) {
  const slip = el("details", "decision-slip");
  slip.append(el("summary", "", "当时怎样选的"));
  const inputs = decision.inputs;
  slip.append(el("p", "", inputs["当前"] + "。当时精力 " + inputs["精力"] + "，欠休 " + inputs["欠休班数"] + " 班。"));
  slip.append(el("p", "", "对市长的信任 " + inputs["对市长的信任"] + "，对" + inputs["收件人"] + "的信任 " + inputs["对收件人的信任"] + "。"));
  const menu = el("ul", "");
  for (const option of inputs["可选行动"]) {
    const time = inputs["投信时间"][option];
    const line = el("li", "", option + (time ? " · " + time : ""));
    if (option === decision.selected) line.prepend(el("b", "", "已选　"));
    menu.append(line);
  }
  const route = {"离线规则":"离线规则作出选择", "模型选定":"居民模型作出选择", "模型选择无效":"模型给出的行动无法执行，按居民规则选择", "模型未能应答":"模型未能应答，按居民规则选择"};
  slip.append(menu, el("small", "", route[decision.route] || decision.route));
  return slip;
}
async function openNotebook(name) {
  showDialog(name + "的随身簿");
  const page = el("section", "resident-notebook");
  const pendingText = el("p", "", "正在翻阅……");
  page.append(pendingText);
  body.append(page);
  try {
    const query = new URLSearchParams({name, revision: String(state.revision)});
    const response = await fetch("/api/notebook?" + query, {cache:"no-store"});
    const book = await response.json();
    if (!response.ok) throw Error(book.error || "随身簿暂时打不开。");
    const facts = ["精力 " + book.energy];
    if (book.debt !== null) facts.push("欠休 " + book.debt + " 班");
    page.replaceChildren();
    if (book.priority) page.append(el("p", "book-priority", book.priority));
    page.append(el("p", "book-facts", facts.join("　")));
    if (book.stops?.length) {
      const diary = el("details", "decision-slip");
      diary.append(el("summary", "", "各班人在何处"));
      const picker = el("select");
      picker.setAttribute("aria-label", "在岗簿日期");
      for (const day of new Set(book.stops.map(stop => stop.day))) picker.add(new Option("第 " + day + " 天", day));
      const entries = el("div", "book-entries");
      const show = () => {
        entries.replaceChildren();
        for (const stop of notebookStops(book.stops, Number(picker.value))) {
          entries.append(el("p", "", stop.time + "　" + stop.place + " · " + stop.activity));
        }
      };
      picker.onchange = show;
      show();
      diary.append(picker, entries);
      page.append(diary);
    }
    const list = el("div", "book-entries");
    page.append(list);
    if (!book.entries.length) list.append(el("p", "empty", "这本簿子还没有记下事情。"));
    let count = 0;
    function more() {
      const rows = book.entries.slice(count, count + 8);
      for (const row of rows) {
        const article = el("article", "book-entry");
        article.append(el("small", "", `第${row.day}天 ${row.time}　${row.basis}`), el("p", "", row.text));
        if (row.decision) article.append(decisionSlip(row.decision));
        list.append(article);
      }
      count += rows.length;
      loadOlder.hidden = count >= book.entries.length;
    }
    const loadOlder = button("翻到前页", "small-quiet", more);
    page.append(loadOlder);
    more();
  } catch (err) {pendingText.textContent = err.message;}
}
function drawFollow() {
  const monitor = document.querySelector(".monitor");
  monitor.querySelector(".follow-bar")?.remove();
  if (!selected) return;
  const p = state.people.find((p) => p.name === selected);
  if (!p) {
    unfollow();
    return;
  }
  const row = el("div", "follow-bar"),
    details = el("div", "follow-details");
  details.append(
    el("h3", "", `${p.name} · ${p.role}`),
    el("p", "", `${p.place}　${p.activity}`),
  );
  const mail = button(
    "写私信",
    "secondary",
    () => compose("letter", p.name),
    "mail",
  );
  mail.setAttribute("data-busy", "");
  mail.setAttribute("data-world", "");
  mail.disabled = pending || ended();
  const close = button("结束跟随", "small-quiet", unfollow);
  row.append(portrait(p.name), details);
  if (state.perspective === "observer") {
    const notebook = button("随身簿", "small-quiet", () => openNotebook(p.name));
    notebook.setAttribute("data-busy", "");
    notebook.disabled = pending;
    row.append(notebook);
  }
  row.append(mail, close);
  monitor.querySelector(".timebar").after(row);
}
$("roster").addEventListener("click", () => {
  showDialog("居民名册");
  const dir = el("div", "directory");
  for (const [f, title] of [
    [3, "上层 · IT 部"],
    [2, "中层 · 农场"],
    [1, "下层 · 机械部"],
  ]) {
    const people = state.people.filter((p) => Number(p.floor) === f);
    dir.append(el("h3", "", `${title}（${people.length}）`));
    const grid = el("div", "person-grid");
    for (const p of people) {
      const b = button(p.name, "", () => follow(p.name));
      b.prepend(portrait(p.name));
      b.title = `${p.role} · ${p.place}`;
      grid.append(b);
    }
    dir.append(grid);
  }
  body.append(dir);
});
$("names").addEventListener("click", () => {
  const on = $("residents").classList.toggle("show-names");
  $("names").setAttribute("aria-pressed", String(on));
  $("names").title = on ? "隐藏居民姓名" : "显示居民姓名";
  $("names").setAttribute("aria-label", $("names").title);
});
function chooseTab(value) {
  tab = value;
  recordDay = 0;
  limit = 5;
  drawRecords();
  lesson.did(value);
}
$("record-day").onchange = () => {
  recordDay = Number($("record-day").value);
  limit = 5;
  drawRecords();
};
$("mail-query").oninput = () => {
  recordDay = 0;
  limit = 5;
  drawRecords();
};
$("mail-search").ontoggle = () => {
  if (!$("mail-search").open && $("mail-query").value) {
    $("mail-query").value = "";
    recordDay = 0;
    limit = 5;
    drawRecords();
  }
};
function followed(e) {
  const list = (v) =>
    Array.isArray(v)
      ? v.map(String)
      : String(v || "")
          .split(/[、，,；;]/)
          .map((s) => s.trim());
  return [e.from, e.to, e.audience, e.signers].some((group) => list(group).includes(selected));
}
function drawRecords() {
  const talk = selected && state.events.findLast(e => e.day === state.day && followed(e) && witnessed(e, state.map));
  const listen = $("follow-talk");
  listen.hidden = !talk;
  if (talk) {
    listen.textContent = talk.time + " · 听" + selected + "的交谈";
    listen.onclick = () => inspectEncounter(talk.id, listen);
  }
  const stepLabel = $("step").querySelector("span:last-child");
  const waitForMail = state.startingOpening === "archive" && state.perspective === "mayor";
  stepLabel.textContent = selected ? "看" + selected + "下一步" : waitForMail ? "等消息" : "一步";
  $("step").title = selected ? "推进到" + selected + "的下一条可见记录或次日"
    : waitForMail ? "等合影来信，或停在仍来得及改决定的时刻" : state.opening === "photo" ? "推进到下一件市长能看见的事"
    : state.mode === "campaign" ? "推进到下一件可见事件或值班节点" : "推进一个时段";
  const tabs = $("tabs");
  const activeTab = document.activeElement?.dataset.recordTab;
  tabs.replaceChildren();
  const choices = [
    ["live", "现场"],
    ["inbox", "来信"],
    ["board", "公告栏"],
  ];
  if (selected) choices.unshift(["follow", `跟随${selected}`]);
  for (const [id, label] of choices) {
    const b = button(label, "tab", () => chooseTab(id));
    b.dataset.recordTab = id;
    b.setAttribute("aria-pressed", String(id === tab));
    if (id === "inbox" && state.inbox.length)
      b.append(el("small", "", state.inbox.length));
    tabs.append(b);
    if (id === activeTab) b.focus({preventScroll:true});
  }
  $("mail-search").hidden = tab !== "inbox";
  const search = tab === "inbox" ? $("mail-query").value.trim() : "";
  let list;
  if (tab === "board") list = state.board;
  else if (tab === "inbox") list = mayorMail(state, search);
  else if (tab === "follow") list = state.events.filter(followed);
  else
    list = state.events.filter(
      (x) =>
        x.kind === "action" ||
        x.kind === "talk" ||
        x.kind === "notice" ||
        (x.kind === "report" && x.to === "市长"),
    );
  const root = $("journal");
  const scope = [state.perspective, tab, tab === "follow" ? selected : "", recordDay, search].join("|");
  const previous = scope === root.dataset.scope ? [...root.querySelectorAll("details[open]")] : [];
  const opened = new Map();
  let focusedSummary, oldTop, readingId;
  for (const item of previous) {
    const row = item.closest("[data-record]");
    if (!row || !item.dataset.evidence) continue;
    const id = row.dataset.record;
    if (!opened.has(id)) opened.set(id, new Set());
    opened.get(id).add(item.dataset.evidence);
    if (item === document.activeElement?.closest("details")) focusedSummary = [id, item.dataset.evidence];
    const bounds = row.getBoundingClientRect();
    if (!readingId && bounds.bottom > 0 && bounds.top < innerHeight) {
      readingId = id;
      oldTop = bounds.top;
    }
  }
  root.dataset.scope = scope;
  root.replaceChildren();
  const picker = $("record-day");
  const days = [...new Set(list.map((e) => e.day))].sort((a, b) => b - a);
  if (!days.includes(recordDay)) recordDay = 0;
  const dayKey = days.join(",");
  if (picker.dataset.days !== dayKey) {
    picker.replaceChildren(new Option("全部日期", "0"));
    for (const day of days) picker.add(new Option("第 " + day + " 天", String(day)));
    picker.dataset.days = dayKey;
  }
  picker.value = String(recordDay);
  picker.hidden = days.length < 2;
  rememberReadingPosition();
  // A walk may be reconstructed and logged after later events at the same stop.
  const newest = list.filter((e) => !recordDay || e.day === recordDay)
    .reverse().sort((a, b) => b.day - a.day || b.time.localeCompare(a.time));
  if (!newest.length) {
    root.append(
      el(
        "p",
        "empty",
        {
          follow: `还没有记录到${selected}参与的交谈、信件或动作。`,
          live: "这里还没有现场记录。",
          inbox: search ? "没有找到相符的往来信。" : "市长桌上还没有来信。",
          board: "公告栏上还没有张贴通告。",
        }[tab],
      ),
    );
    return;
  }
  const sources = new Map(state.events.map((e) => [e.id, e]));
  for (const id of opened.keys()) limit = Math.max(limit, newest.findIndex((e) => String(e.id) === id) + 1);
  const objectOffers = new Map(pendingKeepsakes(state).map(entry => [entry.paper.id, entry]));
  for (const e of newest.slice(0, limit)) {
    const row = el("article", "log-row");
    row.dataset.record = String(e.id);
    const [label, symbol] = types[e.kind] || ["记录", "log"];
    const kind = el("span", "log-kind " + e.kind);
    kind.append(glyph(symbol), document.createTextNode(label));
    const content = el("div", "log-content");
    const where = e.place && e.kind === "talk" ? ` · ${e.place}` : "";
    const party = el("span", "log-party");
    const participants = (names) => {
      for (const part of String(names || "").split(/([、，,；;])/)) {
        if (state.people.some((p) => p.name === part)) {
          const link = button(part, "resident-link", () => follow(part));
          link.title = "跟随" + part;
          party.append(link);
        } else {
          party.append(part);
        }
      }
    };
    participants(e.from);
    if (e.to) {
      party.append(" → ");
      participants(e.to);
    }
    party.append(where);
    content.append(party);
    content.append(letterText(e, "log-text"));
    if (e.gathering) {
      content.append(el("p", "proposal-result", `已留桌 · 第${e.gathering.day}天 19:00　${e.gathering.place}`));
    }
    const reminder = reminderButton(e);
    if (reminder) content.append(reminder);
    showSource(content, e, sources);
    const entry = objectOffers.get(e.id);
    if (entry) content.append(button("核阅署名记录", "small-quiet", () => reviewKeepsake(entry)));
    const proposal = state.proposals?.find((item) => item.source === e.id);
    if (proposal?.choices?.some((choice) => state.orders.some((order) => order.id === choice.id))) {
      content.append(button("签批提案", "small-quiet", () => openProposal(proposal)));
    }
    if (state.mode === "campaign" && !ended() && e.kind === "letter" && e.to === "市长" &&
        state.people.some((p) => p.name === e.from)) {
      const reply = button(entry || proposal?.choices?.length ? "另写私信" : "回信", "small-quiet", () => compose("letter", e.from, e), "mail");
      reply.dataset.reply = String(e.id);
      reply.setAttribute("data-busy", "");
      content.append(reply);
    }
    if (proposal && !proposal.choices?.length) {
      const status = {
        approved: "已批准，等" + proposal.deadline + "核对现场交接。",
        working: "两人已在渠口交单，正清滤，等一小时后复测。",
        declined: "市长已答复，保留原工位。",
        deferred: "暂缓至16时再议。",
        completed: proposal.helper + (proposal.kind === "filter" ? "已交单清滤，水表已复测。" : "已实际签簿替班。"),
        failed: "已批准，但交班未能落实。",
        expired: proposal.deadline + " 已过，市长未签发批准。",
      }[proposal.status];
      if (status) content.append(el("p", "proposal-result", status));
    }
    if(witnessed(e,state.map)){
      const label = e.duringWalk ? "路遇" : e.keepsakeAction === "inspect" ? "翻看旧物" : "出示旧物";
      const b = button("回看" + label, "encounter-link small-quiet", () => inspectEncounter(e.id, b), "eye");
      b.dataset.event = String(e.id);
      b.setAttribute("aria-label", "回看第" + e.day + "天 " + e.time + " " + e.from + "与" + e.to + "的" + label);
      content.append(b);
    }
    row.append(
      el("time", "log-time", `D${String(e.day).padStart(2, "0")} ${e.time}`),
      kind,
      content,
    );
    root.append(row);
    for (const detail of row.querySelectorAll("details[data-evidence]")) {
      if (opened.get(row.dataset.record)?.has(detail.dataset.evidence)) detail.open = true;
      if (focusedSummary?.[0] === row.dataset.record && focusedSummary[1] === detail.dataset.evidence)
        detail.querySelector("summary").focus({preventScroll:true});
    }
  }
  if (readingId) {
    const row = [...root.children].find((item) => item.dataset.record === readingId);
    if (row) window.scrollBy(0, row.getBoundingClientRect().top - oldTop);
  }
  if (newest.length > limit)
    root.append(
      button(`更早记录（${newest.length - limit}）`, "small-quiet more", () => {
        limit += 15;
        drawRecords();
      }),
    );
}
function label(text, input) {
  const n = el("label", "", text);
  input.setAttribute("aria-label", text);
  n.append(input);
  return n;
}
function compose(kind, recipient = "", original = null) {
  if (ended()) return;
  if (pending) {
    if (run && !queuedEditor) {
      queuedEditor = {kind, recipient, original};
      stop();
      toast("当前一步结算后打开" + (kind === "letter" ? "信纸。" : "通告。"));
    }
    return;
  }
  const isMail = kind === "letter";
  const rowTop = original ? document.querySelector(`[data-record="${original.id}"]`)?.getBoundingClientRect().top : null;
  showDialog(original ? "回复" + original.from : isMail ? "写私信" : "发布公开通告");
  const f = el("form");
  let select;
  if (isMail) {
    select = el("select");
    for (const p of state.people) {
      const opt = el("option", "", `${p.name} · ${p.role}`);
      opt.value = p.name;
      select.append(opt);
    }
    if (recipient || selected) select.value = recipient || selected;
    if (original) {
      select.disabled = true;
      f.append(el("blockquote", "reply-quote", `第${original.day}天 ${original.time} · ${original.from}　${original.text}`));
    }
    f.append(label("收件人", select));
  } else {
    f.append(
      el(
        "p",
        "dialog-hint",
        state.mode === "shift"
          ? "通告将以市长名义贴在中层农场门口。排班须在办公桌单独签发。"
          : state.startingOpening === "archive"
            ? "通告会署上你的名字。走到所选楼层换班板的居民才会亲自读到。"
            : "通告由市长署名张贴。排班须在办公桌单独签发。",
      ),
    );
  }
  let boardSite, tablePlace, tableDay, tableFold;
  if (!isMail && state.mode === "campaign") {
    boardSite = el("select");
    for (const place of ["三层换班板", "下层换班板", "中层换班板", "上层换班板"]) {
      boardSite.add(new Option(place, place));
    }
    f.append(label("张贴地点", boardSite));
    const lastEvening = state.termDays - 1;
    if (state.startingOpening !== "archive" && state.opening !== "photo" && (state.day < lastEvening || (state.day === lastEvening && state.minute < 19 * 60))) {
      tableFold = el("details", "mail-forward");
      tableFold.append(el("summary", "", "约居民下班碰头"));
      tablePlace = el("select");
      for (const place of ["中层食堂", "下层工具间", "上层资料室"]) tablePlace.add(new Option(place, place));
      tableDay = el("select");
      if (state.minute < 19 * 60) tableDay.add(new Option("今天 19:00", state.day));
      if (state.day < lastEvening) tableDay.add(new Option("明天 19:00", state.day + 1));
      tableFold.append(label("碰头地点", tablePlace), label("开始时间", tableDay));
      f.append(tableFold);
    }
  }
  const text = el("textarea");
  text.required = true;
  text.maxLength = 2000;
  text.rows = 4;
  let routeMail, requestedDeadline;
  if (isMail && state.mode === "campaign" && state.opening !== "photo") {
    const fold = el("details", "mail-forward");
    fold.append(el("summary", "", "托收件人转达"));
    const destination = el("select");
    const timing = el("select");
    function listRecipients() {
      const previous = destination.value;
      destination.replaceChildren(new Option("选择转交给谁", ""));
      for (const p of state.people.filter((p) => p.name !== select.value)) {
        destination.add(new Option(p.name + " · " + p.role, p.name));
      }
      if (previous !== select.value) destination.value = previous;
    }
    listRecipients();
    timing.add(new Option("不指定时刻", ""));
    for (const option of state.mailDeadlines || []) {
      timing.add(new Option(option.label, option.prefix));
    }
    requestedDeadline = () => fold.open && state.mailDeadlines?.find(item => item.prefix === timing.value);
    select.addEventListener("change", listRecipients);
    fold.append(label("转交给", destination), label("投信期限", timing));
    f.append(fold);
    routeMail = () => {
      if (!fold.open) return "";
      if (!destination.value) {
        destination.setCustomValidity("请选择一个人，或收起转达栏直接写私信。");
        destination.reportValidity();
        return null;
      }
      return "请" + timing.value + "替我转告" + destination.value + "：";
    };
    destination.onchange = () => destination.setCustomValidity("");
    fold.ontoggle = () => destination.setCustomValidity("");
  }
  f.append(label(isMail ? "信件正文" : "通告正文", text));
  if (isMail && state.mode === "campaign") {
    const starters = el("div", "letter-starters");
    const ideas = state.startingOpening === "archive" || original?.archiveAct
      ? archiveLetterOpenings(state, original) : letterOpenings(state.opening, original, state.inbox);
    for (const idea of ideas) {
      const draft = button(idea.label, "small-quiet", () => {
        if (text.value) return;
        text.value = idea.text;
        text.dispatchEvent(new Event("input"));
        text.focus();
      });
      draft.title = idea.text;
      starters.append(draft);
    }
    text.addEventListener("input", () => { starters.hidden = Boolean(text.value); });
    f.append(starters);
  }
  const actions = el("div", "dialog-actions");
  const submit = el(
    "button",
    "form-button primary",
    isMail ? "寄出私信" : "签名张贴",
  );
  submit.type = "submit";
  actions.append(
    button("取消", "secondary", () => dialog.close()),
    submit,
  );
  f.append(actions);
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!text.value.trim()) {
      text.setCustomValidity("请输入正文。");
      text.reportValidity();
      return;
    }
    const prefix = routeMail ? routeMail() : "";
    if (prefix === null) return;
    const message = prefix + text.value.trim();
    const deadline = requestedDeadline?.();
    if (message.length > 2000) {
      text.setCustomValidity("含收件人和期限的原信最多 2000 字。");
      text.reportValidity();
      return;
    }
    const meeting = tableFold?.open ? {gathering:{place:tablePlace.value, day:Number(tableDay.value)}} : {};
    const success = await act(
      isMail
        ? { type: "letter", to: select.value, text: message, ...(deadline ? {mailDeadline:deadline.due} : {}), ...(original ? {replyTo:original.id} : {}) }
        : { type: "notice", text: text.value.trim(), postedAt: boardSite?.value, ...meeting },
      { close: true, message: isMail ? "私信已寄出。" : "市长通告已张贴。" },
    );
    if (success) {
      if (original) {
        let reply = document.querySelector(`[data-reply="${original.id}"]`);
        if (!reply) {
          limit += 2;
          drawRecords();
          reply = document.querySelector(`[data-reply="${original.id}"]`);
        }
        const row = reply?.closest("[data-record]");
        if (row && Number.isFinite(rowTop)) window.scrollBy(0, row.getBoundingClientRect().top - rowTop);
        reply?.focus({preventScroll:true});
      } else if (isMail) follow(select.value);
      else {
        chooseTab("board");
        const table = state.board.at(-1)?.gathering;
        if (table) toast(`已张贴，第${table.day}天19:00在${table.place}留桌。`);
      }
    }
  });
  text.oninput = () => text.setCustomValidity("");
  body.append(f);
  text.focus();
}
$("notice").onclick = () => compose("notice");
$("letter").onclick = () => compose("letter");
let lampToLocate = null;
function locateLamp(kind, source) {
  dialog.close();
  document.querySelector('#floor-switch [data-floor="1"]')?.click();
  const object = document.querySelector('[data-object="' + kind + '"]');
  if (!object) return;
  lampToLocate = { kind, source, revision: state.revision };
  object.dataset.located = "";
  object.addEventListener(
    "blur",
    () => {
      delete object.dataset.located;
    },
    { once: true },
  );
  object.scrollIntoView({
    block: "nearest",
    inline: "center",
    behavior: "instant",
  });
  object.focus({ preventScroll: true });
}
function inspectLamps(kind) {
  const atBench = kind === "bench-lamps";
  const lamps = publicLamps(state.environment).filter(
    (lamp) => !atBench || lamp.place === lampBench,
  );
  showDialog(atBench ? "检修台上的手灯" : "工具间公用灯架");
  if (!lamps.length) {
    body.append(el("p", "dialog-hint", "架钩空着，没有带签的手灯。"));
    return;
  }
  const selectedSlip =
    lampToLocate?.kind === kind && lampToLocate.revision === state.revision
      ? lampToLocate.source
      : null;
  lampToLocate = null;
  // A slip may link to a public shop-floor action. Private mail and the earlier
  // conversation that led to a repair are not part of this physical record.
  const publicAction = (source) =>
    source
      ? state.events.find((e) => e.id === source && e.kind === "action")
      : null;
  const when = (day) => (Number.isInteger(day) ? "第 " + day + " 天　" : "");
  for (const [index, lamp] of lamps.entries()) {
    const made = publicAction(lamp.source),
      tested = publicAction(lamp.lastUse?.source);
    const slip = el("details", "lamp-slip");
    slip.open = selectedSlip ? lamp.source === selectedSlip : index === 0;
    const title = el(
      "summary",
      "",
      lamp.makers ? lamp.makers + "修的手灯" : "手灯",
    );
    if (lamp.source) title.append(el("small", "", "挂架记录 " + lamp.source));
    slip.append(title);
    const record = el("ol", "lamp-history");
    const entry = (day, text) => record.append(el("li", "", when(day) + text));
    entry(
      lamp.madeDay ?? made?.day,
      lamp.makers ? "两人在工具间签名挂架。" : "工具间挂架。",
    );
    if (lamp.place === lampBench) {
      if (Number.isInteger(lamp.movedDay))
        entry(lamp.movedDay, "从工具间移到下层检修台。");
      else entry(null, "现放在下层检修台。");
    } else if (lamp.place === lampRack) entry(null, "现挂在下层工具间。");
    else if (lamp.place) entry(null, "现放在" + lamp.place + "。");
    if (lamp.lastUse) {
      const day = lamp.lastUse.day ?? tested?.day;
      if (lamp.lastUse.job)
        entry(
          day,
          (tested?.from || "") +
            "在" +
            (tested?.place || lampBench) +
            "用它复测" +
            lamp.lastUse.job +
            "。",
        );
      else if (tested)
        entry(day, (tested.place ? tested.place + " · " : "") + tested.text);
      else if (day) entry(day, "记有一次验收。");
    }
    slip.append(record);
    if (lamp.place === lampBench) {
      const other = atBench ? "lamp-rack" : "bench-lamps";
      slip.append(
        button(
          atBench ? "定位工具间架签" : "定位检修台实物",
          "small-quiet",
          () => locateLamp(other, lamp.source),
        ),
      );
    }
    body.append(slip);
  }
}
function appendRepairLots(lots, receipts, priority, events) {
  const register = el("div", "repair-register");
  body.append(register);
  for (const lot of lots) {
    const opening = lot.source && receipts.find(
      ({ r }) => r.kind === "opening" && r.source === lot.source && r.day === lot.day,
    );
    const slip = el("details", "repair-lot");
    slip.dataset.source = lot.source || "";
    const summary = el("summary");
    const heading = el("span", "repair-lot-name", opening ? lot.job : "未分项工单");
    if (opening) {
      const label = lot.day === state.day ? "今日入架" : "第 " + lot.day + " 天入架";
      heading.prepend(el("small", "", label));
    }
    summary.append(heading, el("b", "lot-count", "余 " + lot.count + " 件"));
    slip.append(summary);
    if (opening) {
      slip.append(objectRecord(opening.e));
    } else {
      slip.append(el("p", "dialog-hint", "只保留了件数，来件名称和日期无原件可查。"));
    }
    if (opening && lot.source === priority?.chosen) {
      const due = priority.forDay ?? state.day;
      heading.append(el("small", "", due > state.day ? "已约明早点名优先" : "本班已签优先"));
      const order = events.findLast((e) =>
        e.kind === "report" && e.from === "市长" && e.to === "检修台" &&
        e.public === true && e.workPriority === lot.source && (priority.order ? e.id === priority.order : (e.forDay ?? e.day) === due)
      );
      if (order) slip.append(objectRecord(order));
    } else if (opening && priority?.eligible?.includes(lot.source)) {
      const due = priority.forDay ?? state.day;
      const label = due > state.day ? "预约明早优先" : "本班优先";
      const sign = button(label, "secondary", async () => {
        const ok = await act({ type: "prioritize", source: lot.source, forDay:due });
        if (!ok || !register.isConnected || !dialog.open) return;
        const opened = new Set(Array.from(register.querySelectorAll("details[open]"), (d) => d.dataset.source));
        const focusSource = document.activeElement.closest(".repair-lot")?.dataset.source;
        inspectStock("backlog", state.environment);
        for (const row of body.querySelectorAll(".repair-lot")) {
          row.open = opened.has(row.dataset.source);
          if (row.dataset.source === focusSource) row.querySelector("summary").focus({ preventScroll: true });
        }
      });
      slip.append(sign);
    }
    // Each signature may cover several lots. Show only the count that this
    // original actually signed off against the selected lot.
    for (const { r, e } of receipts) {
      if (r.kind !== "roll" && r.kind !== "verified") continue;
      const matched = (e.repairs || []).filter(
        (part) => part.source === lot.source && part.day === lot.day && part.job === lot.job,
      );
      if (!matched.length) continue;
      const quantity = matched.reduce((total, part) => total + part.count, 0);
      slip.append(el("p", "stock-source", "本批已签收 " + quantity + " 件"), objectRecord(e));
    }
    register.append(slip);
  }
}
function benchSignature(report, visible) {
  if (!report?.repairSigner || !report.repairs?.length) return null;
  const signed = visible.get(report.because);
  if (signed?.kind !== "action" || signed.from !== report.repairSigner ||
      signed.place !== "下层检修台" || signed.day !== report.day || !signed.repairs?.length) return null;
  const slip = el("details", "closing-documents bench-signature");
  const items = report.repairs.map((r) => (r.job || "未分项工件") + " " + r.count + " 件");
  slip.append(el("summary", "", report.time + "　" + signed.from + "签收 · " + items.join("、")));
  slip.append(objectRecord(signed));
  const order = visible.get(report.priorityOrder);
  if (order?.kind === "report" && order.public === true && order.from === "市长" && order.to === "检修台")
    slip.append(objectRecord(order));
  return slip;
}
function inspectStock(kind, env) {
  const harvest = kind === "harvest";
  const count = harvest ? env.wilted : env.backlog;
  const refs = env.records?.[harvest ? "harvest" : "bench"] || [];
  // A general inbox search could turn a private question into a work ticket.
  // Only resolve the original event IDs vouched for by the field or workshop.
  const visible = new Map(state.events.map((e) => [e.id, e]));
  const receipts = refs
    .map((r) => ({ r, e: visible.get(r.source) }))
    .filter(
      ({ e }) =>
        e &&
        ((e.to === "市长" && (e.kind === "letter" || e.kind === "report")) ||
          (e.kind === "action" &&
            e.trainingAction === "verified" &&
            e.place === "下层泵房")),
    )
    .reverse();
  showDialog(harvest ? "青菜畦 · 收成簿" : "检修台 · 待修工单");
  body.append(
    el(
      "p",
      "level-reading",
      harvest ? "累计失收 " + count + " 畦" : "待修 " + count + " 件",
    ),
  );
  const lots = harvest ? [] : env.repairQueue || [];
  const today = receipts.find(({ r, e }) => r.kind === "roll" && e.day === state.day);
  const signature = today && benchSignature(today.e, visible);
  if (signature) body.append(signature);
  if (lots.length) appendRepairLots(lots, receipts, env.workPriority, state.events);
  if (!receipts.length) {
    const text =
      harvest && count === 0
        ? "尚无失收回报。"
        : "这份存档保留了数量，未找到对应原件。";
    body.append(el("p", "dialog-hint", text));
    return;
  }
  const original = ({ r, e }) => {
    const block = el("div", "stock-original");
    const title = {
      harvest: "寄给市长的收成回报",
      opening: "寄给市长的晨间清点",
      roll: "检修台点名验收",
      verified: "泵房签收原件",
    }[r.kind];
    block.append(el("p", "stock-source", title), objectRecord(e));
    if (r.kind === "roll" && e !== today?.e) {
      const earlier = benchSignature(e, visible);
      if (earlier) block.append(earlier);
    }
    return block;
  };
  const latest = receipts[0].r;
  if (!harvest && (latest.count !== count || latest.day !== state.day))
    body.append(
      el("p", "dialog-hint", "原件只记到上次清点，当前数量以台架为准。"),
    );
  else if (
    !harvest &&
    latest.kind === "verified" &&
    receipts[1]?.r.count === count + 1
  )
    body.append(
      el(
        "p",
        "dialog-hint",
        "上次清点待修 " + (count + 1) + " 件，随后泵房签收 1 件。",
      ),
    );
  if (!lots.length) body.append(original(receipts[0]));
  const otherReceipts = lots.length ? receipts : receipts.slice(1);
  if (otherReceipts.length) {
    const history = el("details", "closing-documents");
    const title = lots.length ? "全台清点与签收" : "较早原件";
    history.append(
      el("summary", "", title + "（" + otherReceipts.length + "）"),
    );
    for (const item of otherReceipts) history.append(original(item));
    body.append(history);
  }
  if (harvest && receipts.length < count)
    body.append(
      el(
        "p",
        "dialog-hint",
        "可查回报 " + receipts.length + " 份。其余失收只有累计数。",
      ),
    );
}
scene.onInspectRoom = name => guide.sawRoom(name);
scene.roomActions = name => {
  if (name !== "上层档案室" || !state?.inbox.some(e => e.archiveAct === "opening")) return [];
  return [{ label:"翻保管登记", inspect:() => {
    showDialog("合影保管登记");
    const entries = state.events.filter(e => e.archiveAct &&
      (e.from === "市长" && e.to === "档案值班员" || e.from === "档案值班员" && e.to === "市长"));
    for (const entry of entries) body.append(objectRecord(entry));
    if (!ended()) body.append(button("写信问值班员", "secondary", () => compose("letter", "档案值班员")));
  }}];
};
scene.onInspect=(kind,floor)=>{
  if (kind === "lamp-rack" || kind === "bench-lamps") {
    inspectLamps(kind);
    return;
  }
  const env=state.environment;if(!env)return;
  if(kind==="harvest" || kind==="backlog"){inspectStock(kind,env);guide.inspected(kind);return;}
  if(kind==="water"){
    showDialog("灌溉明渠 · 水尺");
    const readout=el("p","level-reading",env.water+" / 6 格");
    const meter=el("div","level-meter");meter.setAttribute("aria-hidden","true");for(let i=0;i<6;i++)meter.append(el("i",i<env.water?"filled":""));
    body.append(readout,meter);
    const report=state.inbox.findLast(e=>e.to==="市长"&&e.day===state.day&&e.meter===env.water);
    if(report)body.append(objectRecord(report));
    guide.inspected(kind);
    return;
  }
  const stage=env.board;
  showDialog(["","下层","中层","上层"][floor]+"换班板");
  for (const entry of boardPapers(state.board, floor, stage)) {
    body.append(objectRecord(entry));
  }
  if(stage==="takeover"){
    const receipt=state.events.findLast(e=>e.day===state.day&&e.kind==="report"&&e.text.startsWith("18时交班实录"));
    if(receipt)body.append(objectRecord(receipt));
  }
  if(!body.children.length)body.append(el("p","dialog-hint","换班板上还没有公开记录。"));
};
function objectRecord(e){const quote=el("blockquote","object-record");quote.append(letterText(e),el("footer","",e.from+"　　第 "+e.day+" 天 "+e.time));return quote;}
function newGame(initial = state?.mode || "campaign") {
  if (pending) return;
  showDialog("新开局");
  let mode = state.liveModel === false ? "campaign" : initial;
  const f = el("form"),
    options = el("div", "radio-line");
  const choices = [
    ["shift", "接手排班", "第 2 天 08:13 · 排班切片"],
    ["campaign", "市长任期", "第 1 天 · 从头上任"],
  ];
  const opening = el("select");
  opening.add(new Option("正式开始", "formal"));
  opening.add(new Option("新手教学", "tutorial"));
  opening.add(new Option("旧版随机场景", "seed"));
  if (state.sceneOpenings?.includes("archive")) opening.add(new Option("档案室的合影 · 两天试玩", "archive"));
  opening.add(new Option("旧照片 · 十分钟试玩", "photo"));
  opening.add(new Option("常规交班 · 蓄水四格", "routine"));
  opening.add(new Option("旧机房交班 · 两张待修工签", "oldworks"));
  opening.add(new Option("爆管次日 · 蓄水一格，三人欠休", "rupture"));
  const openingField = label("上任时的地堡", opening);
  const profiles = el("select");
  profiles.add(new Option("随种子变化", "varied"));
  profiles.add(new Option("经典人物设定", "classic"));
  const profileField = label("居民性格与状态", profiles);
  function setMode(m) {
    mode = m;
    openingField.hidden = profileField.hidden = m !== "campaign";
    for (const child of options.children)
      child.setAttribute("aria-pressed", String(child.dataset.mode === m));
  }
  for (const [value, title, detail] of choices) {
    const choice = button(title, "", () => setMode(value));
    choice.dataset.mode = value;
    if (value === "shift" && state.liveModel === false) choice.disabled = true;
    choice.append(el("span", "", choice.disabled ? "需要本机 Qwen 模型环境" : detail));
    options.append(choice);
  }
  setMode(mode);
  f.append(options, openingField, profileField);
  const seed = el("input");
  seed.type = "number";
  seed.min = "0";
  seed.max = "4294967295";
  seed.step = "1";
  seed.placeholder = "随机";
  f.append(label("世界种子（可选）", seed));
  f.append(button("沿用本局设置 · " + state.seed, "small-quiet", () => {
    setMode(state.mode);
    if (state.mode === "campaign") {
      opening.value = state.startingOpening ?? state.opening;
      profiles.value = state.profiles ?? "classic";
    }
    seed.value = String(state.seed);
  }));
  f.append(
    el("p", "dialog-hint", "开启后会替换当前进度。已保存的存档可随时读回。"),
  );
  const actions = el("div", "dialog-actions");
  const submit = el("button", "form-button primary", "开始");
  submit.type = "submit";
  actions.append(
    button("取消", "secondary", () => dialog.close()),
    submit,
  );
  f.append(actions);
  f.onsubmit = (e) => {
    e.preventDefault();
    const cmd = { type: "new", mode };
    if (mode === "campaign") {
      cmd.opening = opening.value;
      cmd.profiles = profiles.value;
    }
    if (seed.value !== "") cmd.seed = Number(seed.value);
    act(cmd, { close: true, message: "新一局已开始。" });
  };
  body.append(f);
}
function confirmAction(title, text, action, submitTitle, message) {
  showDialog(title);
  body.append(el("p", "dialog-hint", text));
  const actions = el("div", "dialog-actions");
  const b = button(submitTitle, "form-button primary", () =>
    act({ type: action }, { close: true, message }),
  );
  b.setAttribute("data-busy", "");
  actions.append(
    button("取消", "secondary", () => dialog.close()),
    b,
  );
  body.append(actions);
}
$("new").onclick = () => offerEntry(true);
$("entry-custom").onclick = () => newGame();
$("rewind").onclick = showRewind;
$("save").onclick = () =>
  state.canLoad
    ? confirmAction(
        "覆盖存档",
        "用当前进度替换已保存的进度。",
        "save",
        "覆盖存档",
        "进度已保存。",
      )
    : act({ type: "save" }, { message: "进度已保存。" });
$("load").onclick = () =>
  confirmAction(
    "读取存档",
    "将回到上次保存时的地堡和时钟。",
    "load",
    "读取存档",
    "已恢复存档。",
  );
connect();
