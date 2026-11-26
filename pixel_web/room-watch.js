import { portrait } from "./sprites.js";

// The closed rooms end at their real doors. On the open decks the floor
// finishes delimit the foundry, library and crop beds. A board or workstation
// on a landing occupies only the area immediately around its anchor.
const openFinishes = {
  机械部: "foundry",
  中层水渠: "quay",
  中层苗圃: "soil",
  中层种植区: "soil",
  上层资料室: "parquet",
};
const inside = (r, x, y) =>
  x >= r.x && y >= r.y && x < r.x + r.w && y < r.y + r.h;
const adjacent = [
  [-1, 0],
  [1, 0],
  [0, -1],
  [0, 1],
];

export function roomPlan(level) {
  const width = level.tiles[0].length;
  const cell = (x, y) => y * width + x;
  const areas = new Map();
  for (const site of level.sites) {
    const finish = level.surfaces?.find(
      (r) => r.kind === openFinishes[site.name] && inside(r, site.x, site.y),
    );
    const isLanding = /换班板|交接台|农场门口|检修台/.test(site.name);
    const queue = [[site.x, site.y, 0]],
      visited = new Set();
    for (let i = 0; i < queue.length; i++) {
      const [x, y, distance] = queue[i],
        key = cell(x, y);
      if (visited.has(key) || level.tiles[y]?.[x] !== ".") continue;
      visited.add(key);
      if (finish && !inside(finish, x, y)) continue;
      if (isLanding && distance > 2) continue;
      if (
        finish?.kind === "quay" &&
        level.surfaces.some((r) => r.kind === "bridge" && inside(r, x, y))
      )
        continue;
      if (!areas.has(key) || areas.get(key).distance > distance)
        areas.set(key, { name: site.name, distance });
      for (const [dx, dy] of adjacent)
        queue.push([x + dx, y + dy, distance + 1]);
    }
  }
  return {
    floor: level.floor,
    at(x, y) {
      return level.tiles[y]?.[x] === "."
        ? areas.get(cell(x, y))?.name
        : undefined;
    },
  };
}

export function residentsHere(plan, name, people) {
  return people
    .filter(
      ({ pose }) =>
        pose.floor === plan.floor &&
        plan.at(Math.round(pose.x), Math.round(pose.y)) === name,
    )
    .sort(
      (a, b) =>
        a.pose.x - b.pose.x ||
        a.pose.y - b.pose.y ||
        a.p.name.localeCompare(b.p.name, "zh-CN"),
    )
    .map(({ p }) => p.name);
}

export class RoomWatch {
  constructor(scroll, follow) {
    this.follow = follow;
    this.panel = document.createElement("section");
    this.panel.className = "room-watch";
    this.panel.id = "room-watch";
    this.panel.hidden = true;
    this.title = document.createElement("h3");
    this.title.id = "room-watch-title";
    this.panel.setAttribute("aria-labelledby", this.title.id);
    this.list = document.createElement("div");
    this.list.className = "room-members";
    this.list.setAttribute("aria-live", "polite");
    this.closeButton = document.createElement("button");
    this.closeButton.type = "button";
    this.closeButton.className = "small-quiet";
    this.closeButton.setAttribute("aria-label", "关闭房间观察");
    this.closeButton.textContent = "×";
    this.closeButton.onclick = () => this.close(true);
    this.tools = document.createElement("div");
    this.tools.className = "room-tools";
    this.receipt = document.createElement("div");
    this.receipt.className = "room-receipt";
    this.panel.append(this.title, this.list, this.tools, this.closeButton, this.receipt);
    this.panel.onkeydown = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        this.close(true);
      }
    };
    scroll.after(this.panel);
  }
  clearReceipt() {
    this.receipt.replaceChildren();
  }
  showReceipt(records) {
    this.clearReceipt();
    for (const record of records) {
      const line = document.createElement("p");
      line.textContent = record.time + "　" + record.from + "　" + record.text;
      this.receipt.append(line);
    }
  }
  open(name, trigger, plan, people, keyboard, tools = []) {
    if (!name || !plan) return;
    if (this.trigger) this.trigger.setAttribute("aria-expanded", "false");
    this.clearReceipt();
    this.tools.replaceChildren();
    for (const item of tools) {
      const tool = document.createElement("button");
      tool.type = "button";
      tool.className = "small-quiet";
      tool.textContent = item.label;
      tool.onclick = item.inspect;
      this.tools.append(tool);
    }
    this.trigger = trigger;
    this.name = name;
    this.plan = plan;
    this.last = null;
    trigger?.setAttribute("aria-expanded", "true");
    this.title.textContent = name;
    this.panel.hidden = false;
    this.update(people);
    if (keyboard)
      (this.list.querySelector("button") || this.closeButton).focus({
        preventScroll: true,
      });
  }
  update(people) {
    if (!this.plan) return;
    const names = residentsHere(this.plan, this.name, people);
    // Arrange new arrivals in the order they stand in the room. Walking
    // across a neighbour must not move a focused button under a finger.
    const key = [...names].sort().join("|");
    if (key === this.last) return;
    this.last = key;
    const focused =
      this.list.contains(document.activeElement) &&
      document.activeElement.dataset.name;
    this.list.replaceChildren();
    for (const name of names) {
      const resident = document.createElement("button");
      resident.type = "button";
      resident.className = "room-person";
      resident.dataset.name = name;
      const face = portrait(name);
      face.setAttribute("aria-hidden", "true");
      resident.append(face, document.createTextNode(name));
      resident.setAttribute("aria-label", "跟随" + name);
      resident.onclick = (event) => {
        this.close(false);
        this.follow(name, event.detail === 0);
      };
      this.list.append(resident);
      if (name === focused) resident.focus({ preventScroll: true });
    }
    if (!names.length) this.list.textContent = "此刻无人。";
    if (focused && !names.includes(focused))
      this.closeButton.focus({ preventScroll: true });
  }
  close(restoreFocus = false) {
    if (!this.plan) return;
    this.plan = null;
    this.panel.hidden = true;
    this.title.textContent = "";
    this.list.replaceChildren();
    this.trigger?.setAttribute("aria-expanded", "false");
    if (restoreFocus && this.trigger?.isConnected)
      this.trigger.focus({ preventScroll: true });
    this.name = "";
    this.trigger = null;
  }
}
