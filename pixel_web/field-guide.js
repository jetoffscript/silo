const floors = [
  {
    floor: 3, label: "上层", title: "上层 · IT 部", intro: "地堡的档案和通信集中在这里。点图上的房间牌认路。",
    places: [
      ["上层档案室", "档案室", "纸本档案存放在这里。《旧照片》开局里，这里是两处可以约人看原件的地点之一。"],
      ["上层接线台", "接线台", "线路值守的工作地点。进房间看谁在岗，点名单中的居民就能跟随。"],
      ["上层换班板", "换班板", "三层各有一块换班板。十天任期里，点板面能读到本层公开的通告和联名。"],
    ],
  },
  {
    floor: 2, label: "中层", title: "中层 · 农场", intro: "水渠灌溉菜畦，食堂也是居民约见和递东西的地方。",
    places: [
      ["中层水渠", "水渠", "在十天任期里，打开水渠，点水尺就能看到当前蓄水还有几格。"],
      ["中层种植区", "种植区", "农场在这里种菜。十天任期里可以查青菜畦的收成记录，看缺水有没有造成失收。"],
      ["中层食堂", "食堂", "居民可能约在这里见面。到了约定时间，打开食堂就能核对谁真的到了。"],
    ],
  },
  {
    floor: 1, label: "下层", title: "下层 · 机械部", intro: "机械部要维持水泵运转，也要安排人手检修。来借班的人会不会到岗，要到现场看。",
    places: [
      ["下层检修台", "检修台", "这里接检修班。十天任期里可以点工单看积压，也可以点房间里的居民跟随当班的人。"],
      ["机械部工具间", "工具间", "修好的公用手灯挂在这里。点灯架看架签，查灯在哪儿、谁留下了记录。"],
      ["下层泵房", "泵房", "这是交接钥匙的岗位。到交班时，把这里的值守情况和交班报告对着看。"],
    ],
  },
];
const seenKey = "silo-field-guide-v1";

export function installFieldGuide(scene, {pause, visit, desk}) {
  const get = id => document.getElementById(id);
  const dialog = get("field-guide"), map = get("guide-map"), places = get("guide-places");
  const canvas = map.querySelector("canvas"), detail = get("guide-detail");
  const stops = [...floors.map(page => page.label), "上任"];
  let step = 0, room = "", offered = false, resumeAt = 0;

  function selectPlace(place) {
    room = place[0];
    for (const pin of places.children) pin.setAttribute("aria-pressed", String(pin.dataset.room === room));
    detail.textContent = place[2];
    get("guide-visit").textContent = "去" + place[1] + "现场";
  }
  function render(index) {
    step = index;
    const page = floors[index];
    const heading = get("guide-heading");
    for (const [i, tab] of Array.from(get("guide-stops").children).entries()) {
      if (i === index) tab.setAttribute("aria-current", "step");
      else tab.removeAttribute("aria-current");
    }
    heading.textContent = page?.title || "市长的第一班";
    get("guide-intro").textContent = page?.intro || "你的任期有十天。你签班表，居民自己决定去哪里。要是泵房和水渠都把钥匙交给联席班，任期就会提前结束。";
    map.hidden = detail.hidden = get("guide-visit").hidden = !page;
    get("guide-actions").hidden = Boolean(page);
    get("guide-next").textContent = page ? "下一站 · " + stops[index + 1] : "去市长办公桌";
    places.replaceChildren();
    if (page) {
      const frame = scene.frames.get(page.floor);
      canvas.width = frame.width;
      canvas.height = frame.height;
      const context = canvas.getContext("2d");
      context.drawImage(frame, 0, 0);
      const layer = scene.layers.get(page.floor);
      if (layer) context.drawImage(layer, 0, 0);
      const sites = scene.mapData.floors.find(level => level.floor === page.floor).sites;
      for (const place of page.places) {
        const site = sites.find(site => site.name === place[0]);
        if (!site) continue;
        const pin = document.createElement("button");
        pin.type = "button";
        pin.textContent = place[1];
        pin.dataset.room = place[0];
        pin.style.left = 100 * (site.x + 0.5) / scene.width + "%";
        pin.style.top = 100 * (site.y + 0.5) / scene.height + "%";
        pin.onclick = () => selectPlace(place);
        places.append(pin);
      }
      const first = page.places.find(([name]) => name === places.firstElementChild?.dataset.room);
      if (first) selectPlace(first);
      else detail.hidden = get("guide-visit").hidden = true;
    }
    heading.focus({preventScroll: true});
  }
  for (const [index, label] of stops.entries()) {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.textContent = label;
    tab.onclick = () => render(index);
    get("guide-stops").append(tab);
  }
  function open() {
    if (dialog.open || floors.some(page => !scene.frames.has(page.floor))) return;
    pause();
    offered = true;
    dialog.showModal();
    render(resumeAt);
    resumeAt = 0;
    get("open-guide").textContent = "新手指引";
  }
  get("open-guide").onclick = open;
  get("guide-skip").onclick = () => dialog.close();
  get("guide-visit").onclick = () => {
    resumeAt = step + 1;
    get("open-guide").textContent = "继续指引";
    dialog.close();
    visit(floors[step].floor, room);
  };
  get("guide-next").onclick = () => {
    if (step < floors.length) render(step + 1);
    else { dialog.close(); desk(); }
  };
  dialog.addEventListener("close", () => { try { localStorage.setItem(seenKey, "1"); } catch {} });
  return { offer() {
    if (offered) return;
    try { if (localStorage.getItem(seenKey)) return; } catch {}
    open();
  } };
}
