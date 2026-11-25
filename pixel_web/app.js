import { lampBench, lampRack, publicLamps } from "./workshop.js";
import {EncounterView,witnessed} from "./encounter.js";
import { updatePerspective, showSource, termDocuments } from "./perspective.js";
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
const scene = new SiloMap($("map"), $("residents"), $("floor-tags"), follow);
const encounters=new EncounterView(document.querySelector(".map-scroll"),document.querySelector(".floor-controls"),returnToPresent);
let encounterTrigger=null;
function returnToPresent(){if(!encounters.event)return;const id=encounters.event.id;encounters.close();scene.draw();const trigger=encounterTrigger?.isConnected?encounterTrigger:[...document.querySelectorAll(".encounter-link")].find(b=>b.dataset.event===String(id));encounterTrigger=null;if(trigger)trigger.focus({preventScroll:true});}
function inspectEncounter(id,trigger){
  const event=state.events.find(e=>e.id===id);if(!event||!witnessed(event,state.map))return;
  stop();encounterTrigger=trigger;encounters.open(event,state.map,scene.frames);
}
const dialog = $("dialog"),
  body = $("dialog-body"),
  conn = $("connection");
const types = {
  action: ["现场动作", "action"],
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
let entryChecked=false;
function dismissEntry(){
  $("entry").hidden=true;
  $("workspace").classList.remove("choosing-entry");
  // This marks the choice only. The saved and currently running worlds stay on the server.
  try{sessionStorage.setItem("silo-entry-seen","1")}catch{}
}
function offerEntry(){
  if(entryChecked)return;
  entryChecked=true;
  if(state.resumed||state.revision!==0||state.mode!=="shift"||ended())return;
  try{if(sessionStorage.getItem("silo-entry-seen"))return}catch{}
  $("entry-load").hidden=!state.canLoad;
  $("entry").hidden=false;
  $("workspace").classList.add("choosing-entry");
}
$("entry-skip").onclick=dismissEntry;
$("entry-shift").onclick=dismissEntry;
$("entry-campaign").onclick=()=>act({type:"new",mode:"campaign",opening:"routine"});
$("entry-load").onclick=()=>act({type:"load"},{message:"已恢复上次存档。"});
$("first-rollcall").onclick=()=>act({type:"advance",target:"step"});
function showFirstMorning(){
  const dawn=state.mode==="campaign"&&state.day===1&&state.minute===480&&!ended();
  const note=dawn&&state.inbox.find(e=>e.kind==="letter"&&e.from==="林禾"&&e.to==="市长");
  const quote=$("first-letter");quote.hidden=!note;
  if(note){quote.replaceChildren(el("p","",note.text),el("footer","",note.from+"　"+note.time))}
  $("first-rollcall").hidden=!dawn;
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
    if (opts.close && dialog.open) dialog.close();
    apply(data, cmd.type === "new" || cmd.type === "load");
    if (opts.message) toast(opts.message);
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
    controls();
  }
  return ok;
}
function rememberReadingPosition() {
  if (!state) return;
  const reading = {mode:state.mode, seed:state.seed, revision:state.revision,
    name:selected, floor:scene.floor, tab, day:recordDay, limit};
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
function apply(data, reset) {
  const old = state;
  const reading = !old ? previousReading(data) : null;
  state = data;
  if(encounters.event&&(reset||!data.events.some(e=>e.id===encounters.event.id&&e.duringWalk)))returnToPresent();
  if(!$("entry").hidden && (data.revision>0||data.resumed))dismissEntry();
  updatePerspective(state, (value) => act({type: "perspective", value}));
  if (reset) {
    stop();
    selected = "";
    tab = "live";
    recordDay = 0;
    limit = 5;
    scene.select("");
    $("journal").replaceChildren();
  }
  $("people-count").textContent = `${state.people.length} 位居民`;
  $("day").textContent = `第 ${state.day} 天`;
  $("clock").textContent = state.time;
  $("brief").textContent = state.briefing;
  const title = document.querySelector(".paper-title h3");
  title.textContent = state.shiftComplete
    ? "点名报告"
    : state.outcome
      ? "任期结算"
      : "交接备忘";
  scene.update(state.people, reset, state.map, state.day + "/" + state.time, Boolean(run && run.mode !== "play"));
  scene.setEnvironment(state.environment);
  scene.observe(state.events, state.day, state.time);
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
    recordDay = Number(reading.day) || 0;
    limit = Math.max(5, Math.min(Number(reading.limit) || 5, data.events.length));
  }
  drawShortcuts();
  drawOrders();
  showFirstMorning();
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
  if (root.children.length && root.dataset.mode === state.mode) return;
  root.dataset.mode = state.mode;
  root.replaceChildren();
  for (const p of [...state.people]
    .filter((p) => p.role.includes("代表"))
    .sort((a, b) => b.floor - a.floor)) {
    const b = button("", "resident-card", () => follow(p.name));
    b.title = `跟随${p.name}，${p.role}`;
    b.append(portrait(p.name), el("strong", "", p.name));
    root.append(b);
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
function drawOrders() {
  const root = $("orders");
  root.replaceChildren();
  const signed =
    state.mode === "campaign"
      ? state.board.filter((e) => e.day === state.day && e.tag === "order")
      : [];
  const proposalChoices = new Set();
  for (const proposal of state.proposals || []) {
    const actionable = (proposal.choices || []).filter((choice) => state.orders.some((order) => order.id === choice.id));
    if (!actionable.length) continue;
    for (const choice of actionable) proposalChoices.add(choice.id);
    root.append(button("办理" + proposal.from + "的提案", "order-choice", () => openProposal(proposal), "mail"));
  }
  for (const order of state.orders) {
    if (proposalChoices.has(order.id)) continue;
    const isLoan = ["one", "extend"].includes(order.id);
    const revising = signed.some((e) =>
      isLoan === Boolean(e.loanMode || e.text.includes("借至第")),
    );
    const b = button(
      (revising ? "更正为：" : "") + order.label,
      "order-choice",
      () =>
        act({ type: "order", id: order.id }, { message: "正式指令已签发。" }),
    );
    b.dataset.order = order.id;
    b.append(glyph("chevron"));
    root.append(b);
  }
  if (!state.orders.length) {
    let text = state.mode === "shift" && state.liveModel === false
      ? "本机模型未启用，可查阅本班记录，或新开十天任期。" : "当前没有待签指令。";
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
  showDialog("任期结算");
  const out = state.outcome;
  if (!out) return;
  const title = el("h3", "outcome-title");
  title.append(glyph("flag"), document.createTextNode(out.title));
  body.append(title, el("p", "outcome-copy", out.text));
  const [latest, ...related] = termDocuments(state);
  if (latest) body.append(objectRecord(latest));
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
  actions.append(
    button("同一开局再试", "secondary", () =>
      act({type: "new", mode: state.mode, seed: state.seed, opening: state.opening}, {close: true, message: "同一种子的第一天已打开。"})
    ),
    button("查看值班记录", "secondary", () => {
      dialog.close();
      chooseTab("live");
    }),
    button("新开局", "form-button primary", () => newGame("campaign")),
  );
  body.append(actions);
}
function controls() {
  if (!state) return;
  const over = ended() || (state.mode === "shift" && state.liveModel === false);
  $("save").disabled = pending;
  $("first-rollcall").disabled=pending||over;
  $("entry-skip").disabled=pending;
  $("load").disabled = pending || !state.canLoad;
  $("new").disabled = pending;
  $("load").title = state.canLoad ? "恢复已保存的进度" : "还没有存档";
  for (const id of ["notice", "letter", "step", "fast", "fast-day"])
    $(id).disabled = pending || over;
  for (const b of document.querySelectorAll(
    "#orders button,button[data-busy],#dialog-body button[type=submit]",
  ))
    b.disabled = pending || (b.hasAttribute("data-world") && over);
  $("fast-day").hidden = state.mode === "shift";
  $("play").disabled = over || (!run && pending);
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
  if (ended() || pending) return;
  if (state.mode === "shift" && mode === "shift" && !state.nextShift) {
    toast("班表仍待签发。请签发正式排班，或点“一步”继续观察。");
    return;
  }
  const next = state.nextShift;
  const target = mode === "shift" && next ? stamp(next) : null;
  const token = (run = { mode, target, day: state.day });
  scene.running = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  scene.draw();
  controls();
  async function tick() {
    if (run !== token) return;
    const prev = stamp(state);
    const previousBulletins = new Set(state.board.map((item) => item.id));
    const previousChoices = new Set((state.proposals || []).flatMap((p) => p.choices?.length ? [p.source] : []));
    if (!(await act({ type: "advance", target: "step" }, { continuous: true })))
      return;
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
    if (run !== token) return;
    if (
      ended() ||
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
    timer = setTimeout(tick, Math.max(scene.remaining(),mode === "play" ? 1200 : 260));
  }
  timer = setTimeout(tick, mode === "play" ? 400 : 150);
}
$("play").addEventListener("click", () => (run ? stop() : start("play")));
$("step").addEventListener("click", () =>
  act({ type: "advance", target: "step" }),
);
$("fast").addEventListener("click", () => start("shift"));
$("fast-day").addEventListener("click", () => start("day"));
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop();
});
window.addEventListener("pagehide", stop);
document.addEventListener("keydown", (e) => {
  if (
    e.code === "Space" &&
    !e.repeat &&
    !dialog.open &&
    !e.altKey &&
    !e.metaKey &&
    !e.ctrlKey &&
    !e.target.closest("button,input,select,textarea,[contenteditable]") &&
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
  $("names").setAttribute("aria-label", on ? "隐藏居民姓名" : "显示居民姓名");
});
function chooseTab(value) {
  tab = value;
  recordDay = 0;
  limit = 5;
  drawRecords();
}
$("record-day").onchange = () => {
  recordDay = Number($("record-day").value);
  limit = 5;
  drawRecords();
};
function followed(e) {
  const list = (v) =>
    Array.isArray(v)
      ? v.map(String)
      : String(v || "")
          .split(/[、，,；;]/)
          .map((s) => s.trim());
  return list(e.from).includes(selected) || list(e.to).includes(selected);
}
function drawRecords() {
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
  let list;
  if (tab === "board") list = state.board;
  else if (tab === "inbox") list = state.inbox;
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
  const scope = [state.perspective, tab, tab === "follow" ? selected : "", recordDay].join("|");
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
          inbox: "市长桌上还没有来信。",
          board: "公告栏上还没有张贴通告。",
        }[tab],
      ),
    );
    return;
  }
  const sources = new Map(state.events.map((e) => [e.id, e]));
  for (const id of opened.keys()) limit = Math.max(limit, newest.findIndex((e) => String(e.id) === id) + 1);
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
    content.append(el("p", "log-text", e.text));
    if (e.gathering) {
      content.append(el("p", "proposal-result", `已留桌 · 第${e.gathering.day}天 19:00　${e.gathering.place}`));
    }
    showSource(content, e, sources);
    const proposal = state.proposals?.find((item) => item.source === e.id);
    if (proposal?.choices?.some((choice) => state.orders.some((order) => order.id === choice.id))) {
      content.append(button("答复这份提案", "small-quiet", () => openProposal(proposal)));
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
      const b=button("回看这次路遇","encounter-link small-quiet",()=>inspectEncounter(e.id,b),"eye");
      b.dataset.event=String(e.id);b.setAttribute("aria-label","回看第"+e.day+"天 "+e.time+" "+e.from+"与"+e.to+"的路遇");content.append(b)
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
  n.append(input);
  return n;
}
function compose(kind, recipient = "") {
  if (ended() || pending) return;
  const isMail = kind === "letter";
  showDialog(isMail ? "写私信" : "发布公开通告");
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
    f.append(label("收件人", select));
  } else {
    f.append(
      el(
        "p",
        "dialog-hint",
        state.mode === "shift"
          ? "通告将以市长名义贴在中层农场门口。排班须在办公桌单独签发。"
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
    if (state.day < 9 || (state.day === 9 && state.minute < 19 * 60)) {
      tableFold = el("details", "mail-forward");
      tableFold.append(el("summary", "", "约居民下班碰头"));
      tablePlace = el("select");
      for (const place of ["中层食堂", "下层工具间", "上层资料室"]) tablePlace.add(new Option(place, place));
      tableDay = el("select");
      if (state.minute < 19 * 60) tableDay.add(new Option("今天 19:00", state.day));
      if (state.day < 9) tableDay.add(new Option("明天 19:00", state.day + 1));
      tableFold.append(label("碰头地点", tablePlace), label("开始时间", tableDay));
      f.append(tableFold);
    }
  }
  const text = el("textarea");
  text.required = true;
  text.maxLength = 2000;
  text.rows = 4;
  let routeMail;
  if (isMail && state.mode === "campaign") {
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
    for (const [caption, prefix] of [["不指定时刻", ""], ["今天中午前", "在今天中午前"],
      ["今天交班前", "在今天晚班交接前"], ["明天中午前", "在明天中午前"]]) {
      timing.add(new Option(caption, prefix));
    }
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
    if (message.length > 2000) {
      text.setCustomValidity("含收件人和期限的原信最多 2000 字。");
      text.reportValidity();
      return;
    }
    const meeting = tableFold?.open ? {gathering:{place:tablePlace.value, day:Number(tableDay.value)}} : {};
    const success = await act(
      isMail
        ? { type: "letter", to: select.value, text: message }
        : { type: "notice", text: text.value.trim(), postedAt: boardSite?.value, ...meeting },
      { close: true, message: isMail ? "私信已寄出。" : "市长通告已张贴。" },
    );
    if (success) {
      if (isMail) follow(select.value);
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
scene.onInspect=(kind,floor)=>{
  if (kind === "lamp-rack" || kind === "bench-lamps") {
    inspectLamps(kind);
    return;
  }
  const env=state.environment;if(!env)return;
  if(kind==="water"){
    showDialog("灌溉明渠 · 水尺");
    const readout=el("p","level-reading",env.water+" / 6 格");
    const meter=el("div","level-meter");meter.setAttribute("aria-hidden","true");for(let i=0;i<6;i++)meter.append(el("i",i<env.water?"filled":""));
    body.append(readout,meter);
    const report=state.inbox.findLast(e=>e.day===state.day&&new RegExp("(?:还剩|蓄水|实测)"+env.water+"格").test(e.text));
    if(report)body.append(objectRecord(report));
    return;
  }
  const stage=env.board;
  showDialog(["","下层","中层","上层"][floor]+"换班板");
  const tag={petition:"petition",resolution:"resolution",takeover:"resolution"}[stage];
  const place = ["", "下层换班板", "中层换班板", "上层换班板"][floor];
  const local = state.board.filter((entry) => !entry.postedAt || entry.postedAt === place);
  const priority = tag && local.findLast((entry) => entry.tag === tag);
  if (priority) body.append(objectRecord(priority));
  for (const entry of local.filter((entry) => entry !== priority).slice(-3).reverse()) {
    body.append(objectRecord(entry));
  }
  if(stage==="takeover"){
    const receipt=state.events.findLast(e=>e.day===state.day&&e.kind==="report"&&e.text.startsWith("18时交班实录"));
    if(receipt)body.append(objectRecord(receipt));
  }
  if(!body.children.length)body.append(el("p","dialog-hint","换班板上还没有公开记录。"));
};
function objectRecord(e){const quote=el("blockquote","object-record");quote.append(el("p","",e.text),el("footer","",e.from+"　　第 "+e.day+" 天 "+e.time));return quote;}
function newGame(initial = "shift") {
  if (pending) return;
  if(!$("entry").hidden)dismissEntry();
  showDialog("新开局");
  let mode = state.liveModel === false ? "campaign" : initial;
  const f = el("form"),
    options = el("div", "radio-line");
  const choices = [
    ["shift", "接手排班", "第 2 天 08:13 · 排班切片"],
    ["campaign", "十天任期", "第 1 天 · 从头上任"],
  ];
  const opening = el("select");
  opening.add(new Option("随世界种子", "seed"));
  opening.add(new Option("常规交班 · 蓄水四格", "routine"));
  opening.add(new Option("爆管次日 · 蓄水一格，三人欠休", "rupture"));
  const openingField = label("上任时的地堡", opening);
  function setMode(m) {
    mode = m;
    openingField.hidden = m !== "campaign";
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
  f.append(options, openingField);
  const seed = el("input");
  seed.type = "number";
  seed.min = "0";
  seed.max = "4294967295";
  seed.step = "1";
  seed.placeholder = "随机";
  f.append(label("世界种子（可选）", seed));
  f.append(button("沿用本局种子 " + state.seed, "small-quiet", () => {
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
    if (mode === "campaign") cmd.opening = opening.value;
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
$("new").onclick = () => newGame();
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
