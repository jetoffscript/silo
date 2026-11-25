// Indoor lighting follows the public shift clock. Lamps are steady, with hard
// room boundaries; the aisle and doorways remain legible at every hour.
import { painter } from "./sprites.js";
import { TILE } from "./rooms.js";
import { clipLamp } from "./lamp-light.js";
export function lightingPhase(time) {
  if (typeof time !== "string" || !/^\d{2}:\d{2}$/.test(time)) return "day";
  const hour = Number(time.slice(0, 2));
  return hour >= 20 || hour < 6 ? "night" : hour >= 18 ? "handover" : "day";
}
function roomBounds(site, tiles) {
  let left = site.x,
    right = site.x,
    top = site.y,
    bottom = site.y;
  while (tiles[site.y]?.[left - 1] === ".") left--;
  while (tiles[site.y]?.[right + 1] === ".") right++;
  while (tiles[top - 1]?.[site.x] === ".") top--;
  while (tiles[bottom + 1]?.[site.x] === ".") bottom++;
  return [
    left * TILE,
    top * TILE,
    (right - left + 1) * TILE,
    (bottom - top + 1) * TILE,
  ];
}
function glow(g, x, y, radius, color) {
  const gradient = g.c.createRadialGradient(x, y, 2, x, y, radius);
  gradient.addColorStop(0, color + "70");
  gradient.addColorStop(0.5, color + "3a");
  gradient.addColorStop(1, color + "00");
  g.c.fillStyle = gradient;
  g.c.fillRect(x - radius, y - radius, radius * 2, radius * 2);
}
function workLamp(g, x, y, color) {
  g.r(x - 6, y - 1, 13, 4, "#34392d");
  g.r(x - 5, y, 11, 2, color);
  g.r(x - 3, y + 2, 7, 1, "#d8c391");
}
function taskLights(g, level, night) {
  // Recover the colour of the lit surfaces from the cool overhead dimmer.
  // Only existing electric fixtures illuminate the floor. This pass adds no
  // activity, faults or people to the scene.
  const settings = {
    pump: [0.5, 0.35, 47, 0.8, "#d1c19a"],
    "archive-stack": [0.5, 0.5, 44, 0.4, "#c4b998"],
    reading: [0.7, 0.4, 37, 0.65, "#e2c68d"],
  };
  for (const fixture of level.fixtures || []) {
    const setting = settings[fixture.kind];
    if (!setting) continue;
    const [across, down, radius, depth, tint] = setting;
    const x = (fixture.x + fixture.w * across) * TILE;
    const y = (fixture.y + fixture.h * down) * TILE;
    g.c.save();
    clipLamp(g.c, level.tiles, x, y, radius, TILE);
    // A hooded strip above the spines washes down the shelf, like the
    // shaded reading lamp over the folio. The rear wall stays in shadow.
    g.c.beginPath();
    g.c.rect(x - radius, fixture.y * TILE + 2, radius * 2, radius * 2);
    g.c.clip();
    g.c.translate(x, y);
    g.c.scale(1, depth);
    const mask = g.c.createRadialGradient(0, 0, 3, 0, 0, radius);
    mask.addColorStop(0, "#000");
    mask.addColorStop(0.45, "#000b");
    mask.addColorStop(1, "#0000");
    g.c.globalCompositeOperation = "destination-out";
    g.c.fillStyle = mask;
    g.c.fillRect(-radius, -radius, radius * 2, radius * 2);
    g.c.globalCompositeOperation = "source-over";
    g.c.globalAlpha = night ? 0.35 : 0.2;
    glow(g, 0, 0, radius, tint);
    g.c.restore();
  }
}
export function lightLayer(level, width, height, phase) {
  if (phase === "day") return null;
  const canvas = document.createElement("canvas");
  canvas.width = width * TILE;
  canvas.height = height * TILE;
  const g = painter(canvas),
    night = phase === "night";
  g.r(0, 0, canvas.width, canvas.height, night ? "#101d3850" : "#192f362a");
  taskLights(g, level, night);
  for (const site of level.sites) {
    const dining = site.name === "中层食堂",
      rest = site.name === "下层休息室";
    if (!dining && !rest) continue;
    const room = level.surfaces?.find(
      (s) =>
        s.kind === (dining ? "kitchen" : "linoleum") &&
        s.x <= site.x &&
        site.x < s.x + s.w &&
        s.y <= site.y &&
        site.y < s.y + s.h,
    );
    const [x, y, w, h] = room
      ? [room.x, room.y, room.w, room.h].map((n) => n * TILE)
      : roomBounds(site, level.tiles);
    g.c.save();
    g.c.beginPath();
    g.c.rect(x, y, w, h);
    g.c.clip();
    if (dining) {
      // Two shaded electric table lamps make the canteen visible from the aisle.
      const tableX = site.x * TILE + 8,
        tableY = (site.y - 1) * TILE + 8;
      g.r(x, y, w, h, night ? "#ad814721" : "#a8784314");
      glow(g, tableX, tableY, 48, night ? "#f3bc79" : "#c39b69");
      workLamp(g, tableX - 12, tableY - 2, "#f8d49a");
      workLamp(g, tableX + 19, tableY - 1, "#f6d39c");
    } else {
      // Rest-room overheads dim. A reading lamp and door light stay on.
      g.r(x, y, w, h, night ? "#161f343c" : "#242b361a");
      const lampX = x + 11,
        lampY = y + 20;
      glow(g, lampX, lampY, 32, "#e5b875");
      g.r(lampX - 1, lampY, 2, 7, "#988c6f");
      g.r(lampX - 4, lampY + 6, 8, 2, "#685f48");
      g.poly(
        [
          [lampX - 2, lampY - 5],
          [lampX + 2, lampY - 5],
          [lampX + 5, lampY],
          [lampX - 5, lampY],
        ],
        "#dec28b",
      );
    }
    g.c.restore();
  }
  // Low aisle lights lie in the door jambs, outside the path through each door.
  level.tiles.forEach((row, y) => {
    Array.from(row).forEach((tile, x) => {
      if (tile !== "+") return;
      for (const offset of [1, 17]) {
        const sideDoor =
          level.fixtures && row[x - 1] !== "#" && row[x + 1] !== "#";
        const lx = x * TILE + (sideDoor ? 9 : offset);
        const ly = y * TILE + (sideDoor ? offset : 9);
        g.r(lx, ly, sideDoor ? 4 : 2, sideDoor ? 2 : 4, "#b0d5b2");
        g.r(lx, ly, 2, 1, "#d2e1ba");
      }
    });
  });
  return canvas;
}
