// The reconstruction draws only the two witnessed positions. Static geography
// comes from the level plan; live people, changing gauges and bulletin sheets
// belong to the current scene and are deliberately absent from the record.
import { painter, personSprite } from "./sprites.js";
import { TILE, departments } from "./rooms.js";
import { lightingPhase, lightLayer } from "./shift-light.js";
import { walkFrame } from "./stride.js";
import { displayedKeepsake, drawReceivedItem } from "./interactions.js";
const eq = (a, b) =>
  a && b && a.floor === b.floor && a.x === b.x && a.y === b.y;
const valid = (p, map) =>
  p &&
  Number.isInteger(p.floor) &&
  Number.isInteger(p.x) &&
  Number.isInteger(p.y) &&
  map?.floors.some(
    (f) =>
      f.floor === p.floor && f.tiles[p.y]?.[p.x] && f.tiles[p.y][p.x] !== "#" &&
      !(f.obstacles || []).some(([x, y]) => p.x === x && p.y === y),
  );
export function witnessed(e, map) {
  if (e?.kind !== "talk" || typeof e.from !== "string" || typeof e.to !== "string" ||
      !Array.isArray(e.positions) || e.positions.length !== 2 || !e.positions.every(p => valid(p, map))) return false;
  const [a, b] = e.positions;
  if (a.floor !== b.floor) return false;
  if (e.duringWalk) return Math.abs(a.x - b.x) + Math.abs(a.y - b.y) <= 1;
  return Boolean(e.place && displayedKeepsake(e));
}
export function recordedApproach(event, map) {
  let tracks;
  if (event.duringWalk) {
    tracks = [event.approach?.[event.from], event.approach?.[event.to]];
  } else {
    if (!displayedKeepsake(event) || !Array.isArray(event.approach) || event.approach.length !== 2) return null;
    const paths = event.approach;
    if (!paths.every(path => Array.isArray(path) && path.length) || !paths.some(path => path.length === 1)) return null;
    const [a, b] = event.positions;
    if (a.floor !== b.floor || Math.abs(a.x - b.x) + Math.abs(a.y - b.y) !== 1) return null;
    if (paths.some(path => path.some(p => p?.floor !== a.floor))) return null;
    const length = Math.max(paths[0].length, paths[1].length);
    tracks = paths.map(path => path.length === 1 ? Array(length).fill(path[0]) : path);
  }
  if (
    tracks.some(
      (r, i) =>
        !Array.isArray(r) ||
        !r.length ||
        !eq(r.at(-1), event.positions[i]) ||
        !r.every((p) => valid(p, map)),
    )
  )
    return null;
  if (
    tracks[0].length !== tracks[1].length ||
    tracks.some((r) =>
      r.some((p, i) => {
        if (i === 0) return false;
        const q = r[i - 1];
        if (p.floor === q.floor)
          return Math.abs(p.x - q.x) + Math.abs(p.y - q.y) > 1;
        return (
          Math.abs(p.floor - q.floor) !== 1 ||
          p.x !== q.x ||
          p.y !== q.y ||
          map.floors.find((f) => f.floor === p.floor).tiles[p.y][p.x] !== "="
        );
      }),
    )
  )
    return null;
  return tracks.some((r) => r.some((p, i) => i && !eq(p, r[i - 1])))
    ? tracks
    : null;
}
function node(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text) n.textContent = text;
  return n;
}
function facing(dx, dy, rest) {
  if (dx) return dx > 0 ? "east" : "west";
  if (dy) return dy > 0 ? "south" : "north";
  return rest;
}
export class EncounterView {
  constructor(live, header, close) {
    this.live = live;
    this.header = header;
    this.root = node("section", "encounter-view");
    this.root.hidden = true;
    this.root.setAttribute("aria-label", "历史路遇");
    this.live.before(this.root);
    this.info = node("div", "encounter-head");
    this.heading = node("h3");
    this.info.append(this.heading);
    this.returnButton = node("button", "secondary", "返回当前现场");
    this.returnButton.type = "button";
    this.returnButton.onclick = close;
    this.info.append(this.returnButton);
    this.stage = node("div", "encounter-stage");
    this.canvas = node("canvas");
    this.canvas.setAttribute("aria-hidden", "true");
    this.g = painter(this.canvas);
    this.stage.append(this.canvas);
    this.tags = [0, 1].map(() => {
      const n = node("span", "encounter-name");
      this.stage.append(n);
      return n;
    });
    this.dialogue = node("div", "encounter-quote");
    this.place = node("p", "encounter-place");
    this.quote = node("p");
    this.play = node("button", "small-quiet", "重播这次路遇");
    this.play.type = "button";
    this.play.onclick = () => this.rewind(true);
    this.dialogue.append(this.place, this.quote, this.play);
    this.root.append(this.info, this.stage, this.dialogue);
    this.root.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close();
      }
    });
  }
  open(event, map, frames) {
    if (!witnessed(event, map)) return false;
    this.event = event;
    this.frames = frames;
    this.tracks = recordedApproach(event, map);
    const kind = event.duringWalk ? "路遇" : event.keepsakeAction === "inspect" ? "翻看旧物" : "出示旧物";
    this.root.setAttribute("aria-label", "回看" + kind);
    this.heading.textContent =
      "第 " + event.day + " 天 " + event.time + " · " + kind;
    const p = event.positions[0];
    this.place.textContent =
      "0" +
      p.floor +
      " " +
      departments[p.floor] +
      (event.place ? " · " + event.place : "") +
      (!this.tracks ? " · 静态站位" : "");
    this.quote.textContent =
      event.from + " 对 " + event.to + " 说：“" + event.text + "”";
    this.play.hidden = !this.tracks;
    this.header.hidden = true;
    this.live.hidden = true;
    this.root.hidden = false;
    const bounds = (p, extent, span) =>
      Math.max(0, Math.min(p - Math.floor(span / 2), extent - span));
    const q = event.positions[1];
    const framing = this.tracks && !event.duringWalk ? this.tracks.flat() : [p, q];
    const xs = framing.map(cell => cell.x), ys = framing.map(cell => cell.y);
    const left = Math.min(...xs), right = Math.max(...xs), top = Math.min(...ys), bottom = Math.max(...ys);
    const w = Math.min(Math.max(15, right - left + 6), map.width);
    const h = Math.min(Math.max(8, bottom - top + 5), map.height);
    this.left = bounds(Math.floor((left + right) / 2), map.width, w);
    this.top = bounds(Math.floor((top + bottom) / 2), map.height, h);
    this.canvas.width = w * TILE;
    this.canvas.height = h * TILE;
    this.floor = p.floor;
    const level = map.floors.find((floor) => floor.floor === p.floor);
    this.lighting = lightLayer(level, map.width, map.height, lightingPhase(event.time));
    this.tags[0].textContent = event.from;
    this.tags[1].textContent = event.to;
    this.returnButton.focus({ preventScroll: true });
    this.root.scrollIntoView({ block: "center", behavior: "instant" });
    this.rewind();
    return true;
  }
  rewind(advance = false) {
    cancelAnimationFrame(this.raf);
    this.start = performance.now();
    const length = this.tracks?.[0].length || 1;
    this.stillTick = matchMedia("(prefers-reduced-motion: reduce)").matches && advance
      ? ((this.stillTick ?? length - 1) + 1) % length
      : length - 1;
    this.draw();
  }
  draw() {
    const e = this.event;
    if (!e) return;
    const traj = this.tracks,
      max = traj ? traj[0].length - 1 : 0,
      reduced = matchMedia("(prefers-reduced-motion: reduce)").matches,
      stepMs = e.duringWalk ? 420 : Math.min(350, 2400 / Math.max(1, max)),
      tick = Math.min(
        max,
        reduced ? this.stillTick : (performance.now() - this.start) / stepMs,
      );
    const end = tick >= max;
    const replayLabel = reduced
      ? end ? "从第一步看" : `下一步（${tick + 2} / ${max + 1}）`
      : e.duringWalk ? "重播这次路遇" : "重看走近过程";
    if (this.play.textContent !== replayLabel) this.play.textContent = replayLabel;
    const poses = e.positions.map((p, i) => {
      const rest = i ? "west" : "east";
      if (end) {
        const partner = e.positions[1 - i];
        const dir = facing(partner.x - p.x, partner.y - p.y, rest);
        return { ...p, dir, phase: 0 };
      }
      const path = traj[i];
      const j = Math.min(Math.floor(tick), max),
        a = path[j],
        b = path[Math.min(j + 1, max)];
      const dir = facing(b.x - a.x, b.y - a.y, rest);
      return {
        floor: a.floor,
        x: a.x + (b.x - a.x) * (tick - j),
        y: a.y + (b.y - a.y) * (tick - j),
        dir,
        phase: walkFrame(tick, a, b),
      };
    });
    const g = this.g,
      c = this.canvas;
    g.c.imageSmoothingEnabled = false;
    for (const layer of [this.frames.get(this.floor), this.lighting]) {
      if (layer) g.c.drawImage(layer, this.left * TILE, this.top * TILE,
        c.width, c.height, 0, 0, c.width, c.height);
    }
    const ordered = poses
      .map((p, i) => ({ p, i }))
      .sort((a, b) => a.p.y - b.p.y);
    for (const { p, i } of ordered) {
      const tag = this.tags[i];
      tag.hidden = p.floor !== this.floor;
      if (tag.hidden) continue;
      const other = poses[1 - i],
        overlap =
          other.floor === p.floor &&
          Math.abs(other.x - p.x) < 0.75 &&
          Math.abs(other.y - p.y) < 0.75;
      const x = (p.x - this.left + 0.5) * TILE + (overlap ? (i ? 5 : -5) : 0),
        y = (p.y - this.top + 0.72) * TILE;
      g.oval(Math.round(x), Math.round(y), 7, 2, i ? "#bbcfaa" : "#f0cf81");
      const item = displayedKeepsake(e);
      const gesture = item ? (i ? (e.keepsakeAction === "inspect" ? "examine" : "receive") : "offer")
        : i ? "listen" : "speak";
      personSprite(g, i ? e.to : e.from, x, y, p.phase, p.dir, end ? gesture : "");
      if (item && end && i === 1) drawReceivedItem(g, x + (p.dir === "west" ? -8 : 8), y - 8, item);
      tag.style.left = (x / c.width) * 100 + "%";
      const closePair =
        Math.abs(other.x - p.x) < 1.7 && Math.abs(other.y - p.y) < 1.7;
      const below =
        closePair && (p.y > other.y || (p.y === other.y && i === 1));
      tag.style.top = ((y + (below ? 4 : -25)) / c.height) * 100 + "%";
      tag.classList.toggle("below", below);
    }
    if (!reduced && !end) this.raf = requestAnimationFrame(() => this.draw());
  }
  close() {
    if (!this.event) return;
    cancelAnimationFrame(this.raf);
    this.event = null;
    this.tracks = null;
    this.lighting = null;
    this.live.hidden = false;
    this.header.hidden = false;
    this.root.hidden = true;
    this.quote.textContent = "";
    this.place.textContent = "";
    this.heading.textContent = "";
    for (const tag of this.tags) tag.textContent = "";
    this.g.c.clearRect(0, 0, this.canvas.width, this.canvas.height);
  }
}
