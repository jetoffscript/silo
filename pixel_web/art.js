import {
  arrangeFeet,
  stairStep,
  CrowdNames,
  CrowdPicker,
  tappedPeople,
} from "./crowd.js";
import { planPassing, passingOffset } from "./passing.js";
import { markFollowPath } from "./follow-route.js";
import { boardPapers } from "./bulletin.js";
import { roomPlan, RoomWatch } from "./room-watch.js";
import { walkFrame } from "./stride.js";
import { lightingPhase, lightLayer } from "./shift-light.js";
import {
  visiblePairs,
  drawReceivedItem,
  documentGesture,
} from "./interactions.js";
import { painter, personSprite, hash } from "./sprites.js";
import { TILE, buildFloor, departments, environmentLayer } from "./rooms.js";
import { icon } from "./icons.js";
export { portrait } from "./sprites.js";
const same = (a, b) =>
  a && b && a.floor === b.floor && a.x === b.x && a.y === b.y;
const directions = ["east", "south", "west", "south"];
const labels = { 1: "下层", 2: "中层", 3: "上层" };
const elapsed = () => performance.now();
function travelPose(route, tick, initial) {
  if (!route?.length) return null;
  const i = Math.min(Math.floor(tick), route.length - 1),
    p = route[i],
    q = route[Math.min(i + 1, route.length - 1)];
  const frac = Math.min(1, tick - i);
  const facing = (a, b) =>
    a.x < b.x
      ? "east"
      : a.x > b.x
        ? "west"
        : a.y < b.y
          ? "south"
          : a.y > b.y
            ? "north"
            : null;
  let face = facing(p, q);
  if (!face && i > 0) face = facing(route[i - 1], p);
  if (!face) face = initial;
  return {
    floor: p.floor,
    x: p.x + (q.x - p.x) * frac,
    y: p.y + (q.y - p.y) * frac,
    facing: face,
    moving: i < route.length - 1,
    stepX: p.floor === q.floor ? q.x - p.x : 0,
    stepY: p.floor === q.floor ? q.y - p.y : 0,
    phase: walkFrame(tick, p, q),
  };
}
function dutyLabel(event) {
  if (!event || event.kind !== "action") return "";
  const text = event.text;
  if (/接过值班钥匙|签收.+班表/.test(text)) return "接钥匙";
  if (/点名到场|到联班岗位|接过清淤班/.test(text)) return "到岗";
  if (text === "留在原岗") return "原岗";
  return "";
}
function arrangeClock(scroll, roomPanel) {
  const monitor = scroll.parentElement;
  const clock = monitor.querySelector(".timebar");
  const floors = monitor.querySelector(".floor-controls");
  const desktop = matchMedia("(min-width: 761px)");
  function place() {
    const follow = monitor.querySelector(".follow-bar");
    const active = (clock.contains(document.activeElement) || follow?.contains(document.activeElement))
      && document.activeElement;
    if (desktop.matches) floors.before(clock);
    else roomPanel.after(clock);
    if (follow) clock.after(follow);
    if (active) active.focus({ preventScroll: true });
  }
  desktop.addEventListener("change", place);
  place();
}
export class SiloMap {
  constructor(canvas, container, tags, onPick) {
    this.canvas = canvas;
    this.g = painter(canvas);
    this.container = container;
    this.tags = tags;
    this.onPick = onPick;
    this.buttons = new Map();
    this.signs = new Map();
    this.layers = new Map();
    this.lightLayers = new Map();
    this.phase = null;
    this.socialPoses = new Map();
    this.objectButtons = new Map();
    this.objectAreas = new Map();
    this.environmentKey = null;
    this.objects = document.createElement("div");
    this.objects.id = "map-objects";
    this.canvas.parentElement.append(this.objects);
    this.faces = new Map();
    this.routes = new Map();
    this.passes = new Map();
    this.selected = "";
    this.floor = 2;
    this.floorViews = new Map();
    this.roomPlans = new Map();
    this.roomWatch = new RoomWatch(canvas.parentElement.parentElement, (name, keyboard) => {
      this.onPick(name);
      if (keyboard) this.buttons.get(name)?.focus({ preventScroll: true });
    });
    arrangeClock(canvas.parentElement.parentElement, this.roomWatch.panel);
    this.canvas.addEventListener("click", (event) => {
      const name = this.roomUnderPointer(event);
      if (name) this.inspectRoom(name);
    });
    this.people = [];
    this.frames = new Map();
    this.counts = new Map();
    this.lastEvents = new Map();
    this.duties = new Map();
    this.workGestures = new Map();
    this.replay = false;
    this.installCaptions();
    this.running = false;
    this.raf = 0;
    this.end = 0;
    this.stillRoute = false;
    this.worldTick = "";
    this.mapKey = "";
    this.tabs = document.getElementById("floor-switch");
    this.walkable = new Map();
    this.installCrowdControls();
    this.installKeyboard();
    this.tabs.addEventListener("click", (e) => {
      const b = e.target.closest("[data-floor]");
      if (!b) return;
      this.onManualFloor?.();
      this.setFloor(Number(b.dataset.floor), true);
      this.draw();
    });
    document.getElementById("replay-path").addEventListener("click", (event) => {
      this.onReplay?.();
      this.rewind(event.currentTarget);
    });
  }
  installCrowdControls() {
    const stage = this.canvas.parentElement;
    this.crowdNames = new CrowdNames(stage);
    this.crowdPicker = new CrowdPicker(
      stage,
      (name) => this.onPick(name),
      () => {
        if (this.freezeAt !== null && this.replay) {
          const pause = elapsed() - this.freezeAt;
          this.start += pause;
          this.end += pause;
        }
        this.freezeAt = null;
        this.draw();
      },
    );
    this.freezeAt = null;
    this.pointed = "";
    const redraw = () => {
      if (!this.replay && this.frames.size) this.draw();
    };
    stage.addEventListener("pointermove", (e) => {
      if (e.pointerType !== "mouse") return;
      const room = e.target === this.canvas ? this.roomUnderPointer(e) : null;
      this.pointAtRoom(room);
      const el = e.target.closest(".resident-hit, .crowd-name");
      const name = el?.dataset.name || el?.dataset.labelFor || "";
      if (this.pointed !== name) {
        this.pointed = name;
        redraw();
      }
    });
    stage.addEventListener("pointerleave", () => {
      this.pointAtRoom(null);
      this.pointed = "";
      redraw();
    });
    stage.addEventListener("focusin", redraw);
    stage.addEventListener("focusout", () => queueMicrotask(redraw));
    this.roomWatch.panel.addEventListener("pointerover", (event) => {
      if (event.pointerType !== "mouse") return;
      this.pointed = event.target.closest(".room-person")?.dataset.name || "";
      redraw();
    });
    this.roomWatch.panel.addEventListener("pointerleave", () => {
      this.pointed = "";
      redraw();
    });
    this.roomWatch.panel.addEventListener("focusin", redraw);
    this.roomWatch.panel.addEventListener("focusout", () => queueMicrotask(redraw));
    this.namesObserver = new MutationObserver(redraw);
    this.namesObserver.observe(this.container, {
      attributes: true,
      attributeFilter: ["class"],
    });
    stage.parentElement.addEventListener("scroll", redraw, { passive: true });
  }
  pickAt(event, name) {
    // A keyboard click selects the focused person's native button. For a
    // pointer, resolve the actual people under the tap in the painted frame.
    if (!event.detail || !this.drawnPeople?.length) {
      this.onPick(name);
      return;
    }
    const rect = this.canvas.getBoundingClientRect(),
      scale = rect.width / this.canvas.width;
    const x = event.clientX - rect.left,
      y = event.clientY - rect.top;
    const hits = tappedPeople(
      this.drawnPeople,
      { x: x / scale, y: y / scale },
      scale,
    );
    if (hits.length < 2) {
      this.onPick(hits[0] || name);
      return;
    }
    this.onReplay?.();
    this.freezeAt = elapsed();
    cancelAnimationFrame(this.raf);
    this.crowdPicker.open(hits, x, y, event.currentTarget);
    this.draw();
  }
  roomUnderPointer(event) {
    const bounds = this.canvas.getBoundingClientRect();
    const x = Math.floor((event.clientX - bounds.left) * this.width / bounds.width);
    const y = Math.floor((event.clientY - bounds.top) * this.height / bounds.height);
    return this.roomPlans.get(this.floor)?.at(x, y);
  }
  pointAtRoom(name) {
    if ((this.hoveredRoom?.dataset.room || "") === (name || "")) return;
    this.hoveredRoom?.classList.remove("room-hover");
    this.hoveredRoom = this.signs.get(this.floor)?.find((s) => name && s.dataset.room === name);
    this.hoveredRoom?.classList.add("room-hover");
    this.canvas.style.cursor = this.hoveredRoom ? "pointer" : "";
  }
  inspectRoom(name, keyboard = false) {
    const sign = this.signs.get(this.floor)?.find((s) => s.dataset.room === name);
    const floor = this.floor;
    const tools = (this.objectAreas.get(floor) || []).filter(item => item.room === name)
      .map(item => ({label: item.label, inspect: () => this.onInspect?.(item.kind, floor)}));
    tools.push(...(this.roomActions?.(name) || []));
    this.roomWatch.open(name, sign, this.roomPlans.get(floor), this.drawnPeople || [], keyboard, tools);
    this.onInspectRoom?.(name);
  }
  installKeyboard() {
    const panel = this.canvas.parentElement;
    panel.tabIndex = 0;
    panel.setAttribute("role", "group");
    panel.setAttribute(
      "aria-label",
      "楼层地图。方向键选人，回车跟随，Tab 可选房间，上下翻页切层。",
    );
    const hint = document.createElement("span");
    hint.id = "map-navigation-hint";
    hint.hidden = true;
    hint.textContent = "方向键选人　回车跟随　Tab 选房间　PgUp / PgDn 切层";
    panel.append(hint);
    panel.addEventListener("focusin", (e) => {
      hint.hidden = !e.target.matches(":focus-visible");
    });
    panel.addEventListener("focusout", (e) => {
      if (!panel.contains(e.relatedTarget)) hint.hidden = true;
    });
    const switchBy = (delta) => {
      const next = Math.min(3, Math.max(1, this.floor + delta));
      if (next === this.floor) return;
      this.onManualFloor?.();
      this.setFloor(next, true);
      this.draw();
      panel.focus({ preventScroll: true });
    };
    panel.addEventListener("keydown", (e) => {
      if (
        e.altKey ||
        e.ctrlKey ||
        e.metaKey ||
        e.target.closest(".map-object, .crowd-pick, .room-sign")
      )
        return;
      if (e.key === "PageUp" || e.key === "PageDown") {
        e.preventDefault();
        switchBy(e.key === "PageUp" ? 1 : -1);
        return;
      }
      const arrows = {
        ArrowLeft: [-1, 0],
        ArrowRight: [1, 0],
        ArrowUp: [0, -1],
        ArrowDown: [0, 1],
      };
      if (!arrows[e.key] && !(e.key === "Enter" && e.target === panel)) return;
      e.preventDefault();
      const visible = [...this.buttons.values()].filter((b) => !b.hidden);
      const active = e.target.closest(".resident-hit");
      if (e.key === "Enter") {
        const b =
          visible.find((b) => b.dataset.name === this.selected) || visible[0];
        if (b) b.click();
        return;
      }
      let next;
      if (active) {
        const [dx, dy] = arrows[e.key],
          x = active.offsetLeft,
          y = active.offsetTop;
        let best = Infinity;
        for (const b of visible) {
          const a = b.offsetLeft - x,
            c = b.offsetTop - y;
          const forward = a * dx + c * dy;
          if (forward <= 0) continue;
          const score = Math.abs(a * dy - c * dx) * 2 + Math.hypot(a, c);
          if (score < best) {
            next = b;
            best = score;
          }
        }
      } else
        next =
          visible.find((b) => b.dataset.name === this.selected) ||
          visible.sort(
            (a, b) => a.offsetTop - b.offsetTop || a.offsetLeft - b.offsetLeft,
          )[0];
      if (next) {
        next.focus({ preventScroll: true });
        this.reveal(next.dataset.name);
        hint.hidden = false;
      }
    });
    this.tabs.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      e.preventDefault();
      const keys = Array.from(this.tabs.children);
      let idx = keys.indexOf(e.target.closest("button"));
      if (idx < 0) return;
      idx =
        e.key === "Home"
          ? 0
          : e.key === "End"
            ? keys.length - 1
            : (idx + (e.key === "ArrowRight" ? 1 : -1) + keys.length) %
              keys.length;
      keys[idx].click();
      keys[idx].focus();
    });
  }
  installCaptions() {
    this.caption = document.createElement("span");
    this.caption.className = "walk-caption";
    this.caption.hidden = true;
    const outer = this.canvas.parentElement.parentElement;
    this.canvas.parentElement.append(this.caption);
    const pin = () => {
      this.caption.style.left = outer.scrollLeft + 7 + "px";
      this.caption.style.width = Math.max(150, outer.clientWidth - 92) + "px";
      const status = document.getElementById("route-status");
      if (status)
        status.style.right =
          Math.max(
            6,
            outer.scrollWidth - outer.scrollLeft - outer.clientWidth + 6,
          ) + "px";
    };
    outer.addEventListener("scroll", pin, { passive: true });
    this.overlayResize = new ResizeObserver(() => {
      pin();
      if (this.frames.size && !this.replay) this.draw();
    });
    this.overlayResize.observe(outer);
  }
  timelineTime(tick) {
    return (
      tick * this.ms +
      (this.holds || [])
        .filter((h) => h.tick < tick)
        .reduce((a, h) => a + h.ms, 0)
    );
  }
  syncPauses() {
    const ticks = [...new Set((this.walkEvents || []).map((e) => e.tick))].sort(
      (a, b) => a - b,
    );
    const waits = new Map(ticks.map((tick) => [tick, this.fast ? 130 : 760]));
    const track = this.routes.get(this.selected) || [];
    for (let i = 1; i < track.length; i++)
      if (track[i].floor !== track[i - 1].floor) {
        for (const t of [i - 1, i])
          waits.set(t, Math.max(waits.get(t) || 0, this.fast ? 90 : 320));
      }
    this.holds = [...waits]
      .sort((a, b) => a[0] - b[0])
      .map(([tick, ms]) => ({ tick, ms }));
    this.end = this.start + this.timelineTime(this.longest + 0.001);
  }
  playbackTick(now) {
    let t = now - this.start;
    for (const hold of this.holds || []) {
      if (t < hold.tick * this.ms) break;
      if (t < hold.tick * this.ms + hold.ms) return hold.tick;
      t -= hold.ms;
    }
    return Math.max(0, t / this.ms);
  }
  restoreFloorView(f) {
    const scroll = this.canvas.parentElement.parentElement;
    if (scroll.scrollWidth <= scroll.clientWidth) return;
    const previous = this.floorViews.get(f);
    if (previous !== undefined) {
      scroll.scrollLeft = previous * scroll.scrollWidth;
      return;
    }
    const level = this.mapData.floors.find((level) => level.floor === f);
    const kind = { 1: "engine-pit", 2: "reservoir", 3: "archive-stack" }[f];
    const landmark = level.fixtures?.find((object) => object.kind === kind);
    scroll.scrollLeft = landmark
      ? ((landmark.x + landmark.w / 2) / this.width) * scroll.scrollWidth -
        scroll.clientWidth / 2
      : 0;
  }
  setFloor(f, manual = false) {
    if (!this.frames.has(f)) return;
    if (f !== this.floor) {
      this.pointAtRoom(null);
      this.crowdPicker.close(false);
      this.roomWatch.close();
    }
    if (manual && this.floor !== f) {
      const scroll = this.canvas.parentElement.parentElement;
      if (scroll.scrollWidth > scroll.clientWidth)
        this.floorViews.set(this.floor, scroll.scrollLeft / scroll.scrollWidth);
      this.restoreFloorView(f);
    }
    this.floor = f;
    for (const b of this.tabs.children)
      b.setAttribute("aria-pressed", String(+b.dataset.floor === f));
    this.tags.replaceChildren(...(this.signs.get(f) || []));
    this.objects.replaceChildren(...(this.objectButtons.get(f) || []));
    this.container.dataset.floor = String(f);
  }
  setEnvironment(environment, postings = []) {
    if (!this.mapData) return;
    const env = environment
        ? {
            water: environment.water,
            backlog: environment.backlog,
            wilted: environment.wilted,
            harvestedLossToday: environment.harvestedLossToday,
            board: environment.board,
            mayorNotices: [1, 2, 3].map(floor =>
              boardPapers(postings, floor, environment.board).filter(e => e.from === "市长" && e.tag === "notice").length),
            lamps: environment.lamps,
          }
        : null,
      key = JSON.stringify(env);
    if (key === this.environmentKey) return;
    this.environmentKey = key;
    for (const floor of this.mapData.floors) {
      const result = environmentLayer(floor, this.width, this.height, env);
      this.layers.set(floor.floor, result.canvas);
      this.objectAreas.set(floor.floor, result.objects);
      const buttons = result.objects.map((o) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "map-object";
        b.dataset.object = o.kind;
        b.title = o.label;
        b.setAttribute("aria-label", o.label);
        b.style.left = (o.x / this.canvas.width) * 100 + "%";
        b.style.top = (o.y / this.canvas.height) * 100 + "%";
        b.style.width = (o.w / this.canvas.width) * 100 + "%";
        b.style.height = (o.h / this.canvas.height) * 100 + "%";
        b.onclick = () => this.onInspect?.(o.kind, floor.floor);
        return b;
      });
      this.objectButtons.set(floor.floor, buttons);
    }
    this.objects.replaceChildren(...(this.objectButtons.get(this.floor) || []));
    this.draw();
  }
  setMap(map) {
    const key = JSON.stringify(map);
    if (key === this.mapKey) return;
    this.mapKey = key;
    this.mapData = map;
    this.walkable = new Map(
      (map?.floors || []).map((l) => [
        l.floor,
        {
          tiles: l.tiles,
          blocked: new Set((l.obstacles || []).map((p) => p.join(","))),
        },
      ]),
    );
    this.phase = null;
    this.environmentKey = null;
    this.layers.clear();
    this.objectButtons.clear();
    this.objectAreas.clear();
    this.frames.clear();
    this.floorViews.clear();
    this.pointAtRoom(null);
    this.signs.clear();
    this.roomPlans.clear();
    this.roomWatch.close();
    this.tabs.replaceChildren();
    if (!map?.floors?.length) {
      this.tags.replaceChildren();
      const msg = document.createElement("span");
      msg.className = "map-wait";
      msg.textContent = "正在等待楼层平面图，请重新启动本机试玩服务。";
      this.tags.append(msg);
      return;
    }
    this.width = map.width;
    this.height = map.height;
    this.canvas.width = this.width * TILE;
    this.canvas.height = this.height * TILE;
    this.canvas.parentElement.style.aspectRatio =
      this.width + "/" + this.height;
    for (const f of map.floors) {
      const result = buildFloor(f, this.width, this.height);
      this.frames.set(f.floor, result.canvas);
      this.roomPlans.set(f.floor, roomPlan(f));
      const signs = new Map(result.signs.map((s) => [s.name, s]));
      this.signs.set(
        f.floor,
        f.sites.map((site) => {
          const s = signs.get(site.name);
          const n = document.createElement("button");
          n.type = "button";
          n.className = s ? "room-sign" : "room-sign room-sign-quiet";
          n.textContent = s?.text || site.name;
          n.title = "查看" + site.name + "里的人";
          n.dataset.room = site.name;
          n.setAttribute("aria-label", n.title);
          n.setAttribute("aria-expanded", "false");
          n.setAttribute("aria-controls", this.roomWatch.panel.id);
          n.style.left = ((s?.x ?? (site.x + .5) * TILE) / this.canvas.width) * 100 + "%";
          n.style.top = ((s?.y ?? (site.y + .5) * TILE) / this.canvas.height) * 100 + "%";
          n.onclick = (event) => this.inspectRoom(site.name, event.detail === 0);
          return n;
        }),
      );
      for (const sign of result.signs.filter((s) => !f.sites.some((site) => site.name === s.name))) {
        const label = document.createElement("span");
        label.className = "room-sign room-sign-static";
        label.textContent = sign.text;
        label.style.left = (sign.x / this.canvas.width) * 100 + "%";
        label.style.top = (sign.y / this.canvas.height) * 100 + "%";
        this.signs.get(f.floor).push(label);
      }
    }
    for (const f of [3, 2, 1]) {
      const b = document.createElement("button");
      b.type = "button";
      b.dataset.floor = String(f);
      const marker = document.createElement("b");
      marker.textContent = "0" + f;
      const title = document.createElement("span");
      const prefix = document.createElement("span");
      prefix.className = "level-name";
      prefix.textContent = labels[f] + " · ";
      title.append(prefix, document.createTextNode(departments[f]));
      b.setAttribute("aria-label", labels[f] + " " + departments[f]);
      b.append(marker, title);
      this.tabs.append(b);
    }
    this.setFloor(this.floor);
    this.restoreFloorView(this.floor);
  }
  update(people, reset, map, stamp, fast = false) {
    this.setMap(map);
    const changed =
      reset ||
      stamp !== this.worldTick ||
      people.some(
        (p) =>
          !same(
            this.people.find((old) => old.name === p.name)?.position,
            p.position,
          ),
      );
    if (changed) this.crowdPicker.close(false);
    this.people = people;
    if (reset) {
      this.faces.clear();
      this.routes.clear();
      this.replay = false;
      this.end = 0;
      this.setFloor(2);
      this.restoreFloorView(2);
    }
    if (changed) {
      this.worldTick = stamp;
      this.routes = new Map(
        people
          .filter((p) => Array.isArray(p.route) && p.route.length)
          .map((p) => [p.name, p.route]),
      );
      this.passes = planPassing(this.routes, map);
      this.longest = Math.max(
        0,
        ...Array.from(this.routes.values(), (r) => r.length - 1),
      );
      this.stillRoute = false;
      this.walkEvents = [];
      if (!reset && this.longest) this.begin(fast);
      else this.replay = false;
    }
    for (const p of people) {
      let el = this.buttons.get(p.name);
      if (!el) {
        el = document.createElement("button");
        el.type = "button";
        el.className = "resident-hit";
        el.dataset.name = p.name;
        el.addEventListener("click", (event) => this.pickAt(event, p.name));
        this.container.append(el);
        this.buttons.set(p.name, el);
      }
      el.title = p.name + " · " + p.role + " · " + p.place;
      el.setAttribute("aria-label", "跟随" + p.name + "，" + p.place);
      el.setAttribute("aria-pressed", String(p.name === this.selected));
      el.classList.toggle("selected", p.name === this.selected);
    }
    document.getElementById("replay-path").disabled = !this.longest;
    this.draw();
  }
  begin(fast) {
    this.start = elapsed();
    this.fast = fast;
    this.ms = fast
      ? Math.min(100, 520 / this.longest)
      : Math.max(58, Math.min(145, 4700 / this.longest));
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      this.stillRoute = Boolean(this.selected);
      this.replay = false;
      this.end = 0;
      return;
    }
    this.syncPauses();
    this.replay = true;
  }
  rewind(trigger) {
    this.crowdPicker.close(false);
    if (!this.longest) return;
    this.begin(false);
    this.draw();
    if (this.replay || this.routes.get(this.selected)?.length > 1) return;
    // A reduced-motion replay shows one true path at rest. If nobody with
    // a path is followed yet, let the player choose whose steps to examine.
    const walkers = Array.from(this.routes, ([name, path]) => path.length > 1 ? name : null).filter(Boolean);
    const camera = this.canvas.parentElement.parentElement;
    this.crowdPicker.open(walkers, camera.scrollLeft + camera.clientWidth - 40, 0, trigger, name => {
      this.stillRoute = true;
      this.onPick(name);
    });
  }
  remaining() {
    return this.replay ? Math.max(0, this.end - elapsed()) : 0;
  }
  observe(events, day, time) {
    this.socialPoses = visiblePairs(events, this.people, day, time);
    const phase = lightingPhase(time);
    if (this.mapData && this.phase !== phase) {
      this.phase = phase;
      this.lightLayers.clear();
      for (const level of this.mapData.floors)
        this.lightLayers.set(
          level.floor,
          lightLayer(level, this.width, this.height, phase),
        );
    }
    // Walk dialogues carry their intermediate clock and two exact tile positions.
    // Recover the matching journey on reload using the preceding half-hour.
    const minutes = (text) => {
      const [h, m] = text.split(":").map(Number);
      return h * 60 + m;
    };
    const finish = minutes(time);
    const walk = events.filter((e) => {
      if (!e.duringWalk || e.day !== day || !e.positions || e.tick == null)
        return false;
      const age = finish - minutes(e.time);
      if (age < 0 || age > 30) return false;
      return [e.from, e.to].every((name, i) => {
        const path = this.routes.get(name);
        return (
          path?.length &&
          same(path[Math.min(e.tick, path.length - 1)], e.positions[i])
        );
      });
    });
    this.walkEvents = walk;
    if (this.replay) this.syncPauses();
    this.lastEvents.clear();
    this.duties.clear();
    this.workGestures.clear();
    for (const e of events) {
      if (e.day !== day || e.time !== time || e.kind !== "action") continue;
      const person = this.people.find((p) => p.name === e.from);
      if (!person || (e.place && e.place !== person.place)) continue;
      if (dutyLabel(e)) this.duties.set(e.from, e);
      const gesture = documentGesture(e);
      if (gesture) this.workGestures.set(e.from, gesture);
    }
    for (const e of events)
      if (
        e.day === day &&
        e.time === time &&
        ["letter", "report", "talk"].includes(e.kind)
      ) {
        const name = this.buttons.has(e.from)
          ? e.from
          : this.buttons.has(e.to)
            ? e.to
            : null;
        if (name) this.lastEvents.set(name, e);
      }
    this.draw();
  }
  select(name) {
    this.selected = name || "";
    if (!this.selected) this.stillRoute = false;
    for (const [n, b] of this.buttons) {
      b.classList.toggle("selected", n === name);
      b.setAttribute("aria-pressed", String(n === name));
    }
    if (name) {
      const p = this.people.find((p) => p.name === name);
      if (p?.position) this.setFloor(p.position.floor);
    }
    this.draw();
  }
  reveal(name) {
    const b = this.buttons.get(name);
    if (!b) return;
    const scroll = this.canvas.parentElement.parentElement;
    if (scroll.scrollWidth > scroll.clientWidth)
      scroll.scrollLeft = b.offsetLeft - scroll.clientWidth / 2;
  }
  draw() {
    cancelAnimationFrame(this.raf);
    const now = this.freezeAt ?? elapsed();
    if (!this.frames.size) {
      for (const b of this.buttons.values()) b.hidden = true;
      return;
    }
    if (now >= this.end) this.replay = false;
    const tick = this.replay ? this.playbackTick(now) : Infinity;
    const all = [];
    for (const p of this.people) {
      if (!p.position) continue;
      const initial = this.faces.get(p.name) || directions[hash(p.name) % 4];
      let pose = { ...p.position, facing: initial };
      const route = this.routes.get(p.name);
      if (route?.length > 1) {
        pose = travelPose(
          route,
          this.replay ? tick : route.length - 1,
          initial,
        );
        if (!this.replay) this.faces.set(p.name, pose.facing);
      }
      const side =
        this.replay && pose.moving
          ? passingOffset(this.passes.get(p.name), tick)
          : { x: 0, y: 0 };
      all.push({
        p,
        pose,
        passingSide:
          side.y > 0.055 || side.x > 0.055
            ? "right"
            : side.y < -0.055 || side.x < -0.055
              ? "left"
              : "",
        nearCrossing: side.nearCrossing,
        footX: (pose.x + 0.5 + side.x) * TILE,
        footY:
          (pose.y + 0.7 + side.y) * TILE +
          (this.replay ? stairStep(route, tick) : 0),
      });
    }
    const follow = all.find((o) => o.p.name === this.selected);
    if (follow && follow.pose.floor !== this.floor)
      this.setFloor(follow.pose.floor);
    const g = this.g;
    g.c.drawImage(this.frames.get(this.floor), 0, 0);
    if (this.layers.has(this.floor))
      g.c.drawImage(this.layers.get(this.floor), 0, 0);
    const lighting = this.lightLayers.get(this.floor);
    if (lighting) g.c.drawImage(lighting, 0, 0);
    let stair = null;
    const followedRoute = follow ? this.routes.get(follow.p.name) : null;
    if (
      followedRoute?.length > 1 &&
      ((this.replay && follow.pose.moving) || this.stillRoute)
    ) {
      const tiles = this.mapData.floors.find(
        (level) => level.floor === this.floor,
      ).tiles;
      stair = markFollowPath(
        g,
        followedRoute,
        this.replay ? tick : followedRoute.length - 1,
        tiles,
        this.replay,
      );
    }
    this.tabs.querySelectorAll("button").forEach((b) => {
      const floor = Number(b.dataset.floor);
      b.classList.toggle(
        "stair-origin",
        Boolean(stair && floor === stair.before.floor),
      );
      b.classList.toggle(
        "stair-goal",
        Boolean(stair && floor === stair.after.floor),
      );
    });
    const visible = all.filter((o) => o.pose.floor === this.floor);
    for (const [name, b] of this.buttons) {
      b.hidden = !visible.some((o) => o.p.name === name);
      if (b.hidden) b.dataset.gesture = "";
    }
    arrangeFeet(visible, this.walkable.get(this.floor), TILE);
    this.drawnPeople = visible;
    this.roomWatch.update(visible);
    const onWalk = this.replay
      ? (this.walkEvents || []).filter((e) => Math.floor(tick) === e.tick)
      : [];
    for (const {
      p,
      pose,
      footX: x,
      footY: y,
      passingSide,
      nearCrossing,
      neighbors,
    } of visible) {
      // At a busy threshold a trailing heel leaves a short print in the
      // genuine direction of travel. Parked residents never draw a trail.
      if (neighbors && (pose.stepX || pose.stepY) && this.replay) {
        const dx = -pose.stepX,
          dy = -pose.stepY;
        const step = pose.phase === 1 || pose.phase === 4 ? 1 : -1;
        g.r(
          x + dx * 7 + dy * step * 2,
          y + dy * 6 + dx * step,
          2,
          1,
          "#d3c99b99",
        );
        g.r(
          x + dx * 11 - dy * step * 2,
          y + dy * 9 - dx * step,
          2,
          1,
          "#c7c39a66",
        );
      }
      g.oval(Math.round(x), Math.round(y), 7, 2, "#17271f68");
      if (p.name === this.selected) {
        g.oval(Math.round(x), Math.round(y), 8, 3, "#edcf79");
        g.oval(Math.round(x), Math.round(y), 6, 2, "#4e604e");
      }
      const duty =
        !this.replay || !pose.moving ? this.duties.get(p.name) : null;
      if (duty) {
        g.r(x - 6, y + 1, 13, 2, "#90b981");
        g.r(x - 7, y, 1, 2, "#90b981");
        g.r(x + 7, y, 1, 2, "#90b981");
      }
      let social = this.socialPoses.get(p.name);
      if (
        social &&
        (pose.moving ||
          visible.find((o) => o.p.name === social.partner)?.pose.moving)
      )
        social = null;
      const facing = social?.facing || pose.facing;
      const gesture =
        social?.gesture || (!pose.moving ? this.workGestures.get(p.name) : "");
      personSprite(
        g,
        p.name,
        x,
        y,
        pose.moving ? pose.phase : duty || social?.gesture === "speak" ? 3 : 0,
        facing,
        passingSide ? "pass" : gesture,
      );
      if (social?.item)
        drawReceivedItem(
          g,
          x + (facing === "west" ? -8 : 8),
          y - 8,
          social.item,
        );
      const b = this.buttons.get(p.name);
      b.dataset.gesture = gesture || "";
      b.dataset.crowded = String(Boolean(neighbors));
      b.dataset.passingSide = nearCrossing ? passingSide : "";
      b.style.left = (x / this.canvas.width) * 100 + "%";
      b.style.top = (y / this.canvas.height) * 100 + "%";
      b.dataset.facing = facing;
      if (this.replay && p.name === this.selected) {
        const scroll = this.canvas.parentElement.parentElement;
        if (scroll.scrollWidth > scroll.clientWidth)
          scroll.scrollLeft = b.offsetLeft - scroll.clientWidth / 2;
      }
      const e =
        onWalk.find((e) => e.from === p.name) ||
        duty ||
        (!this.replay || !pose.moving ? this.lastEvents.get(p.name) : null);
      const key = e ? String(e.id) : "";
      if (b.dataset.event !== key) {
        b.dataset.event = key;
        b.replaceChildren();
        if (e) {
          const sign = document.createElement("span");
          sign.className = "activity-sign " + e.kind;
          sign.append(
            icon(
              e.kind === "talk"
                ? "talk"
                : e.kind === "letter"
                  ? "mail"
                  : "file",
            ),
          );
          if (duty && e === duty) {
            sign.replaceChildren(
              icon("check"),
              document.createTextNode(dutyLabel(duty)),
            );
            b.title = p.name + " · " + duty.text;
            b.setAttribute("aria-label", "跟随" + p.name + "，" + duty.text);
          }
          b.append(sign);
        }
      }
    }
    const area = this.canvas.parentElement.parentElement;
    const width = this.canvas.clientWidth;
    this.crowdNames.place(visible, {
      width,
      height: this.canvas.clientHeight,
      scale: width / this.canvas.width,
      left: area.scrollLeft,
      right: area.scrollLeft + area.clientWidth,
      show: this.container.classList.contains("show-names"),
      highlight: document.activeElement?.dataset.name || this.pointed,
      selected: this.selected,
      marks: this.buttons,
      speakers: new Set(onWalk.flatMap((e) => [e.from, e.to])),
      objects: this.objectAreas.get(this.floor) || [],
      pick: (name) => this.onPick(name),
    });
    const spoken =
      onWalk.find(
        (e) =>
          e.point?.floor === this.floor &&
          (e.from === this.selected || e.to === this.selected),
      ) ||
      onWalk.find((e) => e.point?.floor === this.floor) ||
      (!this.replay && this.duties.get(this.selected));
    this.caption.hidden = !spoken;
    if (spoken) {
      const speaker = spoken.to
        ? spoken.from + " → " + spoken.to
        : spoken.text.startsWith(spoken.from)
          ? ""
          : spoken.from;
      this.caption.textContent = [spoken.time, speaker, spoken.text]
        .filter(Boolean)
        .join("　");
      this.caption.title = spoken.text;
    }
    const status = document.getElementById("route-status");
    const routeLabel = this.replay
      ? follow && follow.pose.moving
        ? stair
          ? "0" + stair.before.floor + " → 0" + stair.after.floor
          : "→ " + follow.p.place
        : "行程回放"
      : this.stillRoute && followedRoute?.length > 1
        ? "行程 · " + follow.p.place
        : "";
    if (status.textContent !== routeLabel) status.textContent = routeLabel;
    if (this.replay && this.freezeAt === null)
      this.raf = requestAnimationFrame(() => this.draw());
  }
}
