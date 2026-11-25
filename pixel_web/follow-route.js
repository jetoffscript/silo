// Only render the segment that connects to the followed resident's current
// floor. A route can leave and later re-enter the same floor in one time step.
import { TILE } from "./rooms.js";
function segment(path, index) {
  const floor = path[index].floor;
  let start = index,
    end = index;
  while (start > 0 && path[start - 1].floor === floor) start--;
  while (end + 1 < path.length && path[end + 1].floor === floor) end++;
  return { start, end };
}
function corners(g, p, color, width = 15) {
  const x = (p.x + 0.5) * TILE,
    y = (p.y + 0.47) * TILE,
    h = width / 2;
  for (const dx of [-1, 1])
    for (const dy of [-1, 1]) {
      const xx = x + dx * h,
        yy = y + dy * h;
      g.line(xx, yy, xx - dx * 3, yy, color);
      g.line(xx, yy, xx, yy - dy * 3, color);
    }
}
function chevron(g, x, y, dx, dy, color) {
  g.line(x - dx * 3 + dy * 2, y - dy * 3 - dx * 2, x, y, color);
  g.line(x - dx * 3 - dy * 2, y - dy * 3 + dx * 2, x, y, color);
}
function pathDots(g, a, b, color) {
  const dx = b.x - a.x,
    dy = b.y - a.y;
  if (Math.abs(dx) + Math.abs(dy) !== 1) return;
  for (const fraction of [0.25, 0.5, 0.75]) {
    const x = (a.x + 0.5 + dx * fraction) * TILE,
      y = (a.y + 0.53 + dy * fraction) * TILE;
    g.r(x - 1, y - 1, 3, 3, "#233527bb");
    g.r(x, y, 1, 1, color);
  }
  chevron(
    g,
    (a.x + 0.5 + dx * 0.55) * TILE,
    (a.y + 0.53 + dy * 0.55) * TILE,
    dx,
    dy,
    color,
  );
}
function transferAt(path, tick) {
  for (
    let i = Math.max(1, Math.floor(tick) - 1);
    i < Math.min(path.length, Math.floor(tick) + 4);
    i++
  ) {
    const a = path[i - 1],
      b = path[i];
    if (a.floor !== b.floor && tick >= i - 2 && tick < i + 1.5)
      return { before: a, after: b };
  }
  return null;
}
function stairArrow(g, p, up) {
  const x = (p.x + 0.5) * TILE + 11,
    y = (p.y + 0.43) * TILE;
  g.r(x - 4, y - 7, 9, 14, "#26392dee");
  for (const offset of [-2, 2])
    chevron(g, x, y + offset, 0, up ? -1 : 1, "#f2cf81");
}
export function markFollowPath(g, path, tick, tiles, animated) {
  if (!path || path.length < 2) return null;
  const idx = Math.min(Math.floor(tick), path.length - 1);
  const { start, end } = segment(path, idx);
  // Late or reduced-motion reads get the real final floor segment at rest.
  const from = animated ? Math.max(start, idx - 4) : start;
  const to = animated ? Math.min(end, idx + 4) : end;
  for (let i = from; i < to; i++)
    pathDots(g, path[i], path[i + 1], i < idx ? "#abb494" : "#edce83");
  for (let i = idx; i <= to; i++)
    if (tiles[path[i].y]?.[path[i].x] === "+") {
      corners(g, path[i], "#d6c27c");
      break;
    }
  const stair = transferAt(path, tick);
  if (stair) {
    const source =
      stair.before.floor === path[idx].floor ? stair.before : stair.after;
    corners(g, source, "#f1cc7a", 20);
    stairArrow(g, source, stair.after.floor > stair.before.floor);
    return stair;
  }
  if (end === path.length - 1) corners(g, path[end], "#e6c67c");
  return null;
}
