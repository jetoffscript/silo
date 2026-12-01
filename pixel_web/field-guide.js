// The tour points at the room, object and order buttons used in ordinary play.
const stops = {
  intro: ["欢迎来到 18 号地堡", "美剧《Silo》（《羊毛战记》，又名《末日地堡》）里，人们世代住在地下，靠不同楼层的居民维持生活。我们从这个设定出发，给 24 名居民各自的见闻、来信和信任关系，又给市长出了一道题：机械部要借人修泵，农场的水渠谁来守？先去三层走一圈，再签你的班表。", "从上层开始"],
  archive: ["上层 · IT 部", "档案室保存文书，接线台负责通信。点亮框里的档案室，看看此刻有谁在里面。", "定位档案室"],
  water: ["中层 · 农场", "水渠给菜畦供水。把农场的人借出去之前，先点亮框里的水尺，读一下今天的蓄水。", "定位水尺"],
  backlog: ["下层 · 机械部", "机械部想借人做检修。点检修台上的工单，看还有几件待修，再决定肯借多久。", "定位工单"],
  order: ["市长办公桌 · 签班表", "", "定位班表"],
  done: ["班表已签发", "接下来点「一步」到现场看点名，再对照交班记录：谁照约到了，谁留在原岗？", "结束指引"],
  unavailable: ["回到当前值班", "完整巡查需要十天任期里的水尺、检修工单和待签班表。想走完这一程，可在「新开局」选择十天任期的常规交班。", "结束指引"],
};
const floors = {archive: 3, water: 2, backlog: 1};
const targets = {archive: '[data-room="上层档案室"]', water: '[data-object="water"]', backlog: '[data-object="backlog"]', order: '#orders [data-order="one"], #orders [data-order="extend"]'};
const seenKey = "silo-map-tour-v2";

export function installFieldGuide(scene, {pause, floor, enterDesk, state}) {
  const get = id => document.getElementById(id);
  const panel = get("field-guide"), toggle = get("open-guide"), next = get("guide-next");
  const mapAnchor = document.querySelector(".floor-controls");
  let step = "", archiveRead = false, reading = "";
  const readings = {};

  function locate() {
    if (floors[step]) floor(floors[step]);
    const target = targets[step] && document.querySelector(targets[step]);
    if (!target) return show("unavailable");
    target.scrollIntoView({block: "nearest", inline: "center"});
    target.focus({preventScroll: true});
  }
  function show(name) {
    step = name;
    const onDesk = name === "order" || name === "done";
    if (onDesk) {
      enterDesk();
      get("orders").before(panel);
    } else mapAnchor.before(panel);
    document.body.dataset.tour = name;
    panel.hidden = false;
    toggle.setAttribute("aria-expanded", "true");
    const [title, copy, label] = stops[name];
    get("guide-title").textContent = title;
    get("guide-copy").textContent = name === "order"
      ? `你查到水渠蓄水 ${readings.water} / 6 格，检修台有 ${readings.backlog} 件待修。读一读两种借班期限，亲自选一项。签下的安排会进入本局的公开记录。`
      : copy;
    next.textContent = label;
    if (targets[name]) locate();
    else panel.scrollIntoView({block: "nearest"});
  }
  function close() {
    if (!step) return;
    step = reading = "";
    archiveRead = false;
    panel.hidden = true;
    mapAnchor.before(panel);
    delete document.body.dataset.tour;
    toggle.setAttribute("aria-expanded", "false");
    try { localStorage.setItem(seenKey, "1"); } catch {}
  }
  function open() {
    pause();
    if (step) { panel.scrollIntoView({block: "center"}); next.focus(); return; }
    show("intro");
  }
  toggle.onclick = open;
  get("guide-skip").onclick = () => { close(); toggle.focus(); };
  next.onclick = () => {
    if (step === "intro") show("archive");
    else if (step === "archive" && archiveRead) show("water");
    else if (targets[step]) locate();
    else { close(); toggle.focus(); }
  };
  get("dialog").addEventListener("close", () => {
    if (!reading || reading !== step || get("dialog").open) return;
    reading = "";
    if (step === "water") show("backlog");
    else if (state().opening === "photo" || !document.querySelector(targets.order)) show("unavailable");
    else show("order");
  });
  return {
    close,
    offer() {
      try { if (localStorage.getItem(seenKey)) return; } catch {}
      if (!step) open();
    },
    sawRoom(name) {
      if (step !== "archive" || name !== "上层档案室") return;
      archiveRead = true;
      get("guide-copy").textContent = "房间观察列出了此刻在场的居民。接下来去农场看看，今天的水够不够用。";
      next.textContent = "去中层读水尺";
    },
    inspected(kind) {
      if (kind !== step) return;
      readings[kind] = state().environment[kind];
      reading = kind;
    },
    committed(cmd) {
      if (step === "order" && cmd.type === "order" && ["one", "extend"].includes(cmd.id)) show("done");
    },
  };
}
