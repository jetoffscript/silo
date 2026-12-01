// The lesson advances on a completed action. Report text comes from the local world.
export function mayorLesson() {
  const card = document.querySelector("#lesson");
  const title = card.querySelector("h2"), copy = card.querySelector("p");
  const next = card.querySelector(".lesson-next");
  let index = -1, target, world;
  const locked = [];
  const report = sender => [...world.events].reverse().find(e =>
    e.kind === "report" && e.to === "市长" && e.from === sender && e.day === 1);
  const row = event => '#journal [data-record="' + event?.id + '"]';
  const steps = [
    ["你今天接任地堡市长", "居民几代人都生活在地下。上层维护线路和档案，中层种粮，下层维护机器。你有十二天任期：即使有人质疑你，只要泵房和水渠没有同时脱离市政调度，地堡就还能照常交班。", "#floor-switch", null],
    ["去中层看看，食物从哪里来", "点「中层 · 农场」。居民吃的菜长在苗床里，每天浇灌都要消耗水渠里的蓄水。", '#floor-switch [data-floor="2"]', "floor2"],
    ["谁给苗床留水？", "看中层地图上的水渠。林禾是这里的灌溉工，她当班时能为水渠补水。下午两点，巡水的人会把用了多少、补进多少、还剩多少报给你。", ".map-scroll", null],
    ["再去下层看看，谁来修泵", "点「下层 · 机械部」。农场要按时浇水，供水设备也得有人修。今天泵的进水口垫圈漏油，检修台在等人拆检。", '#floor-switch [data-floor="1"]', "floor1"],
    ["两个岗位都需要人", "下层检修台想临时借几个人，林禾也在名单上。她如果从中层水渠去下层修泵，农场今天就会少一份补水。部门之间约好只借一班，晚班回原岗。作为市长，你可以批准借调，也可以让人留守。", ".map-scroll", null],
    ["先听当事人怎么说", "现在是第一天早上八点，人还在各自的岗位。决定借谁以前，先点「来信」读读林禾的请求。", '[data-record-tab="inbox"]', "inbox"],
    ["林禾担心什么？", "这是林禾单独写给你的信。她希望有人照看水渠，晚上还能回原岗。其他居民不会自动知道她对你说了什么。", () => row(world.inbox.find(e => e.from === "林禾")), null],
    ["找到写信的人", "点林禾的头像，地图会切到她所在的楼层。", '[data-resident="林禾"].resident-card', "resident"],
    ["看看她在哪里", "林禾在中层照料水渠，下层检修台想借她去修泵。你可以在地图上跟踪一个人，再决定怎样用人。", ".map-scroll", null],
    ["签一班借调单", "点「按约借一班」。这道命令允许白班借人，约定晚班归岗。居民收到后会自己决定是否到场。", '[data-order="one"]', "signed"],
    ["让时间走到点名", "班表已经发出，现在仍是 08:00。点「到 09:00 看点名」，让居民行动一次。", "#first-rollcall", "roll"],
    ["打开现场记录", "现在是 09:00。检修台已把实际到场和验收结果送回来，点「现场」。", '[data-record-tab="live"]', "live"],
    ["核对实际到岗的人", () => report("检修台").text + " 这张报告让你核对命令实际落实了多少。", () => row(report("检修台")), null],
    ["看看晚班交给谁", "点「到交班」。时间会推进到 18:00，沿途的工作、私信和居民决定照常结算。", "#fast", "handoff"],
    ["读交班结果", () => report("交班登记台").text + " 看接班人，也看他照谁的班表值守。", () => row(report("交班登记台")), null],
    ["开始第二天", "点「到次日」，你会收到新一班的工作消息。昨天签过的命令和居民经历会留在这一局。", "#fast-day", "morning"],
    ["轮到你当市长了", "今天还在熟悉期。你可以写私信问一个人，也可以发通告让更多人知道。想等到危机再决定，就点「到突发事件」。守住两处关键岗位的市政调度，完成十二天任期。", "#fast-incident", null],
  ];
  function unlock() {
    for (const node of locked.splice(0)) node.inert = false;
    target?.classList.remove("lesson-target");
  }
  function end() {
    unlock(); index = -1; target = null; card.hidden = true;
    document.body.classList.remove("in-lesson");
  }
  function position() {
    if (!target || card.hidden) return;
    const r = target.getBoundingClientRect(), h = card.offsetHeight, w = card.offsetWidth;
    const left = Math.max(8, Math.min(r.left, innerWidth - w - 8));
    const top = r.bottom + h + 20 <= innerHeight ? r.bottom + 10 :
      r.top >= h + 18 ? r.top - h - 10 : r.top + r.height / 2 < innerHeight / 2 ? innerHeight - h - 8 : 8;
    Object.assign(card.style, {left:left+"px", top:top+"px"});
  }
  function show() {
    unlock();
    const step = steps[index];
    if (!step) return end();
    target = document.querySelector(typeof step[2] === "function" ? step[2]() : step[2]);
    if (!target) return end();
    card.hidden = false;
    card.querySelector("small").textContent = '新手教学　' + (index+1) + ' / ' + steps.length;
    title.textContent = step[0]; copy.textContent = typeof step[1] === "function" ? step[1]() : step[1];
    next.hidden = !!step[3]; next.textContent = index === steps.length-1 ? "开始自由游玩" : "继续";
    target.classList.add("lesson-target");
    for(let node=target; node!==document.body; node=node.parentElement) {
      for(const sibling of node.parentElement.children) {
        if(sibling!==node && sibling!==card && sibling.id!=="toast" && !(sibling instanceof HTMLDialogElement) && !sibling.inert){
          sibling.inert=true; locked.push(sibling);
        }
      }
    }
    target.scrollIntoView({block:"center",inline:"nearest",behavior:"instant"});
    position();
    (step[3] ? target : next).focus({preventScroll:true});
  }
  function advance() { index++; show(); }
  document.querySelector("#floor-switch").addEventListener("click", event => {
    const floor = event.target.closest("[data-floor]")?.dataset.floor;
    if (index >= 0 && steps[index][3] === "floor" + floor) advance();
  });
  next.onclick=advance;
  card.querySelector(".lesson-skip").onclick=end;
  addEventListener("resize",position);
  addEventListener("scroll",position,true);
  return {
    get active(){return index>=0;},
    begin(snapshot){end();world=snapshot; document.body.classList.add("in-lesson");advance();},
    update(snapshot){world=snapshot;},
    did(action){if(index>=0 && steps[index][3]===action) advance();},
    end,
  };
}
