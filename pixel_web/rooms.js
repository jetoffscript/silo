// Twenty-pixel tiles leave enough space for the doors, paths and individual tools
// to read in a single overview. Room furnishings sit along the service walls.
import {
  lampBench,
  publicLamps,
  paintLampRack,
  paintBenchLamps,
} from "./workshop.js";
import { paintHarvest, paintRepairQueue } from "./stock.js";
import { paintMayorNotices } from "./bulletin.js";
import { paintArchitecture, paintFlumeWater } from "./architecture.js";
import { painter, random } from "./sprites.js";
import {
  shaftWorkshop,
  pottingBench,
  floorCharacter,
  archiveRunner,
  trellis,
  driveTrain,
  readingNook,
  archiveShelves,
  patchBay,
  bunkCurtains,
  hallFinish,
  greenhouseWall,
  serviceWall,
} from "./scenery.js";
export const TILE = 20;
export const departments = { 1: "机械部", 2: "农场", 3: "IT 部" };
const schemes = {
  1: {
    deck: ["#615445", "#685948", "#625647"],
    stone: "#34352e",
    cap: "#575345",
    edge: "#958771",
    metal: "#827662",
    pipe: "#bb7c50",
    stripe: "#c5a269",
    light: "#ffcb81",
  },
  2: {
    deck: ["#53604b", "#58664f", "#56644e"],
    stone: "#293a32",
    cap: "#455747",
    edge: "#849278",
    metal: "#78866b",
    pipe: "#95ad83",
    stripe: "#aaae76",
    light: "#dee9a0",
  },
  3: {
    deck: ["#415959", "#465e5d", "#425b59"],
    stone: "#253439",
    cap: "#3c5155",
    edge: "#758e8d",
    metal: "#718a87",
    pipe: "#84b6b3",
    stripe: "#91bcb2",
    light: "#b2e5d5",
  },
};
const ink = "#202b28",
  iron = "#67756d",
  chrome = "#a5afa0",
  tan = "#b78e60",
  cream = "#dfd1ad";
function block(g, x, y, w, h, top, side, edge = ink, glint = null) {
  g.r(x + 2, y + 3, w, h + 1, "#15232157");
  g.shade(x, y, w, h, edge, top, glint || chrome);
  g.r(x + 1, y + h - 4, w - 2, 3, side);
  g.r(x + 2, y + 1, w - 4, 1, glint || chrome);
}
function pipe(g, x, y, w, h, horizontal, color) {
  g.r(x + 1, y + 2, w, h, "#222e2a99");
  g.r(x, y, w, h, ink);
  g.r(x + 1, y + 1, w - 2, h - 2, color);
  if (horizontal) {
    g.r(x + 2, y + 1, w - 4, 1, "#c5bca2");
    for (let i = 5; i < w - 1; i += 16) {
      g.r(x + i, y - 1, 3, h + 2, "#48554b");
      g.r(x + i, y, 1, h, "#a5ad99");
    }
  } else {
    g.r(x + 1, y + 1, 1, h - 2, "#bab6a0");
    for (let j = 6; j < h - 1; j += 15) {
      g.r(x - 1, y + j, w + 2, 3, "#48554b");
      g.r(x, y + j, w, 1, "#a5ad99");
    }
  }
}
function wheel(g, x, y, rad = 10) {
  g.oval(x + 1, y + 2, rad + 1, rad, "#29342f");
  g.oval(x, y, rad, rad, "#c18f61");
  g.oval(x, y, rad - 2, rad - 2, "#4e5144");
  for (let i = 0; i < 6; i++) {
    const ang = (i * Math.PI) / 3;
    g.line(
      x,
      y,
      x + Math.cos(ang) * (rad - 2),
      y + Math.sin(ang) * (rad - 2),
      "#c49b69",
      2,
    );
  }
  g.oval(x, y, 3, 3, "#51493c");
  g.r(x - 1, y - 1, 2, 2, "#d9b77d");
}
function paper(g, x, y) {
  g.r(x, y, 7, 5, "#cabd99");
  g.r(x + 1, y + 1, 5, 1, "#797c68");
  g.r(x + 1, y + 3, 3, 1, "#91907a");
}
function terminal(g, x, y) {
  block(g, x, y, 18, 15, "#737f73", "#49554c");
  g.r(x + 2, y + 2, 14, 8, "#223c37");
  g.r(x + 3, y + 3, 12, 5, "#548572");
  g.r(x + 4, y + 4, 7, 1, "#9ce0ad");
  g.r(x + 4, y + 6, 4, 1, "#8bcb9e");
  g.r(x + 11, y + 9, 3, 1, "#c4bc88");
  g.r(x + 4, y + 11, 9, 2, "#a1a797");
}
function desk(g, x, y, w = 52, screen = false) {
  block(g, x, y, w, 17, "#8d795c", "#5b5646", "#28322b", "#c1ae87");
  for (let i = 5; i < w - 5; i += 10) g.r(x + i, y + 3, 5, 1, "#a38b69");
  g.r(x + 3, y + 17, 3, 3, "#384239");
  g.r(x + w - 6, y + 17, 3, 3, "#384239");
  if (screen) terminal(g, x + 4, y - 5);
  else paper(g, x + 5, y + 5);
  if (w >= 32) paper(g, x + w - 14, y + 4);
  g.r(x + w / 2, y + 6, 4, 4, "#d6bc86");
  g.r(x + w / 2 + 1, y + 6, 2, 2, "#574e3f");
}
function bench(g, x, y, w) {
  block(g, x, y, w, 13, "#84664e", "#554d3e", "#34372d", "#b69773");
  g.r(x + 2, y + 6, w - 4, 1, "#665743");
  g.r(x + 4, y + 13, 3, 3, "#3e493d");
  g.r(x + w - 7, y + 13, 3, 3, "#3e493d");
}
function bed(g, x, y, w = 17, h = 36) {
  block(g, x, y, w, h, "#777f69", "#4d584a");
  g.r(x + 2, y + 2, w - 4, 7, "#c3c2a5");
  g.r(x + 4, y + 3, w - 8, 1, "#d8d3b5");
  g.r(x + 2, y + 11, w - 4, h - 16, "#778c74");
  g.r(x + 3, y + 12, w - 6, 2, "#9eac8e");
  g.r(x + 3, y + h - 10, w - 6, 1, "#617661");
}
function box(g, x, y, w = 17, h = 13, kind = 0) {
  const line = ["#a28962", "#91977a", "#879598"][kind % 3];
  block(
    g,
    x,
    y,
    w,
    h,
    ["#826b4c", "#686e58", "#607171"][kind % 3],
    "#514d3f",
    ink,
    line,
  );
  g.r(x + 3, y + 2, 2, h - 5, line);
  g.r(x + w - 5, y + 2, 2, h - 5, line);
  g.r(x + 6, y + 4, 4, 3, cream);
}
function bookcase(g, x, y, w, variant = 0) {
  block(g, x, y, w, 20, "#595a48", "#454a3e");
  for (let row = 0; row < 2; row++) {
    for (let i = 0; i < (w - 5) / 4; i++) {
      const k = (i + row + variant) % 5;
      g.r(
        x + 3 + i * 4,
        y + 2 + row * 8,
        3,
        5 + (k % 2),
        ["#a79774", "#7a8c7a", "#a17860", "#8a9b9b", "#b7ae89"][k],
      );
      g.r(x + 3 + i * 4, y + 4 + row * 8, 2, 1, "#d2c396");
    }
    g.r(x + 1, y + 8 + row * 8, w - 2, 2, "#7c765f");
  }
}
function pots(g, x, y, w, style) {
  block(g, x, y, w, 15, "#544e36", "#695d41", "#3d4934", "#a6976a");
  for (let i = 5; i <= w - 4; i += 7) {
    const xx = x + i,
      yy = y + 7 + (i % 3);
    for (const [dx, dy, col] of [
      [-4, -3, "#53824e"],
      [1, -4, "#88b76c"],
      [-2, -8, "#709d58"],
      [-1, -5, "#a1bc74"],
    ]) {
      g.poly(
        [
          [xx, yy],
          [xx + dx, yy + dy + 2],
          [xx + dx - 1, yy + dy - 2],
          [xx + dx + 2, yy + dy - 2],
        ],
        col,
      );
    }
    if (style === 1) {
      g.r(xx - 1, yy - 3, 3, 3, "#d49255");
      g.r(xx, yy - 3, 1, 1, "#f2bc76");
    }
    if (style === 2) g.r(xx - 2, yy - 6, 3, 2, "#d3bd73");
  }
}
function tank(g, x, y, rx = 11, ry = 15) {
  g.oval(x + 2, y + 3, rx, ry, "#23332d6b");
  g.oval(x, y, rx, ry, ink);
  g.oval(x, y, rx - 1, ry - 1, "#728f86");
  g.oval(x - 1, y - 4, rx - 2, ry - 6, "#96aaa0");
  g.oval(x - 1, y - 5, rx - 5, ry - 9, "#526963");
  g.r(x - 4, y - 6, 6, 2, "#aebdaf");
  g.r(x - rx + 3, y, 2, ry - 4, "#a8b4a2");
  g.r(x - rx + 1, y + 6, rx * 2 - 2, 2, "#526c60");
}
function cabinets(g, x, y, w, n = 3) {
  for (let i = 0; i < n; i++) {
    const dx = x + i * w;
    block(g, dx, y, w - 1, 22, "#69766a", "#4d5b50");
    for (let j = 0; j < 2; j++) {
      g.r(dx + 2, y + 3 + j * 8, w - 5, 6, "#879082");
      g.r(dx + w / 2 - 3, y + 4 + j * 8, 5, 2, "#515b4e");
    }
  }
}
function turbine(g, x, y, rad) {
  g.oval(x + 1, y + 3, rad + 1, rad, "#26322a85");
  g.oval(x, y, rad, rad, ink);
  g.oval(x, y, rad - 1, rad - 1, "#9eaa97");
  g.oval(x, y, rad - 3, rad - 3, "#344741");
  for (let n = 0; n < 7; n++) {
    const a = (n * Math.PI * 2) / 7;
    const p = (r, aa) => [
      x + Math.round(Math.cos(a + aa) * r),
      y + Math.round(Math.sin(a + aa) * r),
    ];
    g.poly(
      [p(3, 0), p(rad - 4, -0.15), p(rad - 5, 0.45), p(5, 0.65)],
      "#728a7c",
    );
  }
  g.oval(x, y, 3, 3, "#a5b1a0");
}
function lamp(g, x, y, w, col) {
  g.r(x - 1, y, w + 2, 4, "#2d3a2d");
  g.r(x, y + 1, w, 1, "#9ba28a");
  g.r(x + 1, y + 2, w - 2, 2, col);
  g.poly(
    [
      [x, y + 4],
      [x + w, y + 4],
      [x + w + 5, y + 12],
      [x - 5, y + 12],
    ],
    col + "11",
  );
}
function canal(g, x, y, w) {
  block(g, x, y, w, 25, "#677d72", "#596a5c");
  g.r(x + 3, y + 3, w - 6, 17, "#315d5d");
  g.r(x + 4, y + 6, w - 8, 10, "#497b76");
  for (let i = 5; i < w - 5; i += 11) {
    g.r(x + i, y + 6 + (i % 8), 7, 1, "#88b1a0");
    g.r(x + i + 3, y + 8 + (i % 7), 3, 1, "#6f9d91");
  }
  pipe(g, x + 4, y - 2, w - 9, 5, true, "#879f87");
  wheel(g, x + w - 10, y + 4, 4);
}
function board(g, x, y) {
  block(g, x, y, 24, 13, "#877c57", "#514e3d", ink, "#bfb48a");
  for (let n = 0; n < 3; n++) paper(g, x + 2 + 7 * n, y + 3 + (n % 2));
}
const designs = {
  机械部: shaftWorkshop,
  机械部夜班室: (g, x, y, w) => {
    bed(g, x, y, 18, 33);
    bed(g, x + 23, y, 18, 33);
    bunkCurtains(g, x, y);
    cabinets(g, x + w - 23, y, 12, 2);
  },
  机械部工具间: (g, x, y, w) => {
    block(g, x, y, w, 19, "#8b7858", "#59573f");
    for (let j = 0; j < 8; j++) {
      const d = x + 4 + j * 7;
      g.r(d, y + 4, 2, 6 + (j % 4), "#aab1a1");
      g.r(d - 1, y + 3, 4, 2, j % 2 ? "#504e3d" : "#c0955d");
    }
    box(g, x + w - 15, y + 23, 13, 11);
  },
  下层泵房: driveTrain,
  下层工单室: (g, x, y, w) => {
    desk(g, x, y, w - 26);
    cabinets(g, x + w - 25, y, 12, 2);
    board(g, x, y + 24);
  },
  下层仪表间: (g, x, y, w) => {
    block(g, x, y, w, 24, "#7d8974", "#505d50");
    for (let i = 0; i < 4; i++) {
      let xx = x + 7 + i * ((w - 12) / 4);
      g.oval(xx, y + 8, 5, 5, ink);
      g.oval(xx, y + 8, 4, 4, "#cfc7a2");
      g.line(xx, y + 8, xx + 2 - i, y + 5, "#794e3c");
      g.r(xx - 3, y + 16, 3, 2, "#ba8253");
      g.r(xx + 2, y + 16, 3, 2, "#a2b378");
    }
  },
  下层休息室: (g, x, y, w) => {
    bed(g, x, y, 18, 32);
    bench(g, x + 24, y + 3, w - 26);
    paper(g, x + 32, y + 6);
  },
  下层库房: (g, x, y, w) => {
    for (let i = 0; i < 4; i++) box(g, x + i * 20, y + (i % 2) * 4, 19, 15, i);
    box(g, x + w - 18, y + 23);
  },
  农场值班室: pottingBench,
  中层食堂: (g, x, y, w) => {
    block(g, x, y, w, 13, "#8d9180", "#5e6e5d");
    for (let i = 0; i < 3; i++) {
      g.oval(x + 9 + i * 12, y + 5, 4, 3, "#d4cdb0");
      g.oval(x + 9 + i * 12, y + 5, 2, 2, "#a18362");
    }
    desk(g, x + 4, y + 23, w - 22);
    bench(g, x + 8, y + 44, w - 31);
  },
  中层水渠: (g, x, y, w) => {
    canal(g, x, y + 1, w);
    tank(g, x + w - 8, y + 42, 7, 10);
    pipe(g, x + w - 9, y + 22, 4, 18, false, "#98a280");
  },
  中层苗圃: (g, x, y, w) => trellis(g, x, y, w, "seed"),
  中层仓房: (g, x, y, w) => {
    for (let i = 0; i < 4; i++) box(g, x + i * 19, y + 1, 17, 16, i % 2);
    box(g, x, y + 20, 18, 13);
    box(g, x + w - 22, y + 20, 20, 12, 1);
  },
  中层种植区: (g, x, y, w) => trellis(g, x, y, w, "fruit"),
  中层种子库: (g, x, y, w) => {
    bookcase(g, x, y, w, 2);
    for (let i = 0; i < 3; i++) box(g, x + i * 17, y + 21, 15, 10, 1);
  },
  中层值班室: (g, x, y, w) => {
    desk(g, x, y, w - 26);
    cabinets(g, x + w - 24, y + 1, 12, 2);
    pots(g, x + 1, y + 28, 18, 0);
  },
  上层档案室: archiveShelves,
  上层登记台: (g, x, y, w) => {
    desk(g, x, y, w, true);
    cabinets(g, x + w - 23, y + 23, 12, 2);
  },
  上层灯具间: (g, x, y, w) => {
    block(g, x, y, w, 17, "#657969", "#48584d");
    for (let i = 0; i < 3; i++) lamp(g, x + 4 + i * 17, y + 4, 13, "#ede1a4");
    box(g, x + 2, y + 23, 23, 14, 2);
  },
  上层线路间: patchBay,
  上层文书室: (g, x, y, w) => {
    desk(g, x, y, w - 17);
    bookcase(g, x + w - 16, y, 16);
    paper(g, x + 18, y + 2);
  },
  上层仓房: (g, x, y, w) => {
    cabinets(g, x, y, 16, 3);
    box(g, x + w - 22, y + 5, 22, 18, 2);
    box(g, x + 5, y + 26, 20, 11, 2);
  },
  上层接线台: (g, x, y, w) => {
    desk(g, x, y, w, true);
    terminal(g, x + 28, y - 4);
    g.r(x + 7, y + 20, 1, 5, "#9d916c");
  },
  上层资料室: (g, x, y, w) => {
    bookcase(g, x, y, w - 20, 3);
    readingNook(g, x, y + 25, w - 4);
  },
};
function floorTile(g, x, y, scheme, seed, hall) {
  const rng = random(seed);
  const px = x * TILE,
    py = y * TILE;
  const base = hall ? "#545e52" : scheme.deck[seed % 3];
  g.r(px, py, TILE, TILE, base);
  g.r(px, py, 20, 1, "#c5c9aa18");
  g.r(px, py, 1, 20, "#ddd6b017");
  g.r(px + 19, py, 1, 20, "#23332c35");
  g.r(px, py + 19, 20, 1, "#23332c40");
  for (let i = 0; i < 5; i++) {
    const xx = px + 3 + Math.floor(rng() * 14),
      yy = py + 3 + Math.floor(rng() * 14);
    g.r(
      xx,
      yy,
      1 + Math.floor(rng() * 4),
      1,
      i % 2 ? "#26382e22" : "#d0c9a21a",
    );
  }
  if (hall) {
    g.r(px, py + 4, 20, 1, "#afb39d19");
    if (y === 8 || y === 10) {
      const yy = y === 8 ? py + 4 : py + 15;
      g.r(px, yy, 20, 2, "#303c33");
      g.r(px, yy, 13, 1, scheme.stripe);
      g.r(px + 15, yy, 4, 1, scheme.stripe);
    }
  }
}
function barrier(g, x, y, tiles, p) {
  const px = x * TILE,
    py = y * TILE;
  const wall = (dx, dy) => tiles[y + dy]?.[x + dx] === "#";
  const vertical = wall(0, 1) || wall(0, -1);
  g.r(px, py, TILE, TILE, p.stone);
  g.r(px + 1, py + 1, 18, 14, p.cap);
  g.r(px + 1, py + 1, 18, 1, p.edge);
  g.r(px + 1, py + 2, 1, 12, "#b7bd9d38");
  g.r(px + 1, py + 14, 18, 1, "#1e2928");
  g.r(px + 2, py + 16, 16, 1, "#b7b9a02d");
  if (!wall(0, 1)) {
    g.r(px, py + 18, 20, 2, "#1b2625");
    g.r(px + 1, py + 20, 18, 3, "#15211f42");
  }
  if (wall(1, 0) || wall(-1, 0)) {
    g.r(px, py + 4, 20, 5, "#303e37");
    g.r(px, py + 3, 20, 2, p.metal);
    g.r(px + 2, py + 2, 3, 8, p.cap);
    g.r(px + 2, py + 2, 1, 7, p.edge);
    g.r(px + 15, py + 11, 2, 2, p.stone);
  } else if (vertical) {
    g.r(px + 5, py, 6, 20, "#303b33");
    g.r(px + 5, py, 2, 20, p.metal);
    g.r(px + 4, py + 8, 8, 3, p.cap);
    g.r(px + 4, py + 8, 8, 1, p.edge);
  }
}
function door(g, x, y, p) {
  const px = x * TILE,
    py = y * TILE;
  g.r(px, py + 14, 20, 3, "#354239");
  g.r(px + 1, py + 14, 18, 1, "#b7ba98");
  for (let i = 1; i < 19; i += 5)
    g.line(px + i, py + 15, px + i + 2, py + 13, p.stripe);
  g.r(px, py + 1, 2, 12, p.cap);
  g.r(px + 18, py + 1, 2, 12, p.cap);
  g.r(px + 1, py + 2, 2, 3, "#b8d5a8");
  g.r(px + 17, py + 2, 2, 3, "#b8d5a8");
}
function stair(g, x, y, p) {
  const px = x * TILE,
    py = y * TILE;
  block(g, px - 4, py - 2, 28, 23, "#34403a", "#2a332d");
  for (let n = 0; n < 7; n++) {
    g.r(px - 1, py + n * 3, 21, 2, n % 2 ? "#83907b" : "#899681");
    g.r(px, py + n * 3, 19, 1, "#b2bea5");
  }
  pipe(g, px - 3, py - 2, 3, 23, false, p.stripe);
  pipe(g, px + 20, py - 2, 3, 23, false, p.stripe);
}
const shortName = (name) =>
  name
    .replace(/^(上层|中层|下层)/, "")
    .replace(/^机械部(?=.+)/, "")
    .replace(/^农场值班室$/, "值班室");
// Locate each workshop from the wall grid. Signs and props follow the same room
// rectangle as the simulation, including when different floors have new plans.
function roomAt(s, tiles) {
  let left = s.x,
    right = s.x,
    top = s.y,
    bottom = s.y;
  while (tiles[s.y][left - 1] === ".") left--;
  while (tiles[s.y][right + 1] === ".") right++;
  while (tiles[top - 1]?.[s.x] === ".") top--;
  while (tiles[bottom + 1]?.[s.x] === ".") bottom++;
  return { left, right, top, bottom };
}
function lightPool(g, x, y, color, radius) {
  const c = g.c;
  const grad = c.createRadialGradient(x, y, 3, x, y, radius);
  grad.addColorStop(0, color + "22");
  grad.addColorStop(0.55, color + "0d");
  grad.addColorStop(1, color + "00");
  c.fillStyle = grad;
  c.fillRect(x - radius, y - radius, radius * 2, radius * 2);
}
export function buildFloor(data, width, height) {
  const canvas = document.createElement("canvas");
  canvas.width = width * TILE;
  canvas.height = height * TILE;
  const g = painter(canvas),
    p = schemes[data.floor],
    tiles = data.tiles,
    signs = [];
  if (data.fixtures) {
    const signs = paintArchitecture(g, data, TILE, {
      stair,
      scheme: p,
      bed,
      box,
      desk,
      bench,
      paper,
      pipe,
      gauge,
      pressureVessel,
      bulletin,
      paintLampRack,
    });
    return { canvas, signs };
  }
  const rng = random(2249 + data.floor);
  for (let y = 0; y < height; y++)
    for (let x = 0; x < width; x++)
      floorTile(g, x, y, p, Math.floor(rng() * 100000), y >= 8 && y <= 10);
  for (let y = 0; y < height; y++)
    for (let x = 0; x < width; x++) {
      const tile = tiles[y][x];
      if (tile === "#") {
        const across = tiles[y][x - 1] === "#" || tiles[y][x + 1] === "#";
        if (data.floor === 2) greenhouseWall(g, x, y, TILE, across);
        else if (data.floor === 3) serviceWall(g, x, y, TILE, across);
        else barrier(g, x, y, tiles, p);
      } else if (tile === "+") door(g, x, y, p);
      else if (tile === "=") stair(g, x, y, p);
    }
  floorCharacter(g, data, TILE);
  for (const s of data.sites) {
    const design = designs[s.name];
    if (!design) continue;
    const a = roomAt(s, tiles);
    const x = a.left * TILE + 5,
      y = a.top * TILE + 6,
      w = (a.right - a.left + 1) * TILE - 10;
    g.r(x - 2, y - 4, w + 4, 5, "#20312878");
    pattern(g, s, a, p);
    design(g, x, y, w);
    extraFurnishings(g, s, a, p);
    const center = ((a.left + a.right + 1) * TILE) / 2;
    const lampWidth = /种植区|苗圃/.test(s.name)
      ? w - 12
      : /档案室|资料室/.test(s.name)
        ? 14
        : 24;
    lamp(g, center - lampWidth / 2, a.top * TILE - 5, lampWidth, p.light);
    lightPool(g, center, y + 12, p.light, 57);
    signs.push({
      name: s.name,
      text: shortName(s.name),
      x: center,
      y: (a.bottom + 1) * TILE - 6,
    });
    // Perimeter fittings leave the free approach from each doorway clearly visible.
    if (s.name === "中层食堂") {
      /* The seats flank the table at the diners' actual meeting site. */ bench(
        g,
        s.x * TILE - 3,
        (s.y + 1) * TILE - 5,
        40,
      );
      desk(g, s.x * TILE - 7, (s.y - 1) * TILE + 1, 47);
      g.oval(s.x * TILE + 7, (s.y - 1) * TILE + 8, 4, 3, cream);
      g.oval(s.x * TILE + 26, (s.y - 1) * TILE + 8, 4, 3, cream);
    }
    if (s.name === "下层泵房")
      pipe(g, (a.right + 1) * TILE - 12, y + 24, 6, 48, false, p.pipe);
  }
  const commons = sharedSpace(g, data);
  hallFinish(g, data.floor, TILE, width);
  const landing = tiles.findIndex((row) => row.includes("="));
  if (landing >= 0) stair(g, tiles[landing].indexOf("="), landing, p);
  signs.push(...commons);

  const shade = g.c.createRadialGradient(
    canvas.width * 0.5,
    canvas.height * 0.48,
    canvas.height * 0.25,
    canvas.width * 0.5,
    canvas.height * 0.48,
    canvas.width * 0.58,
  );
  shade.addColorStop(0, "#10201900");
  shade.addColorStop(0.67, "#111d1610");
  shade.addColorStop(1, "#101a1777");
  g.c.fillStyle = shade;
  g.c.fillRect(0, 0, canvas.width, canvas.height);
  return { canvas, signs };
}
function lampCone(g, x, y, w, h, col) {
  for (let i = 0; i < 3; i++) {
    const spread = 14 - i * 4,
      depth = h - i * 8;
    g.poly(
      [
        [x - w / 2 + i * 2, y],
        [x + w / 2 - i * 2, y],
        [x + w / 2 + spread, y + depth],
        [x - w / 2 - spread, y + depth],
      ],
      col + ["09", "09", "0e"][i],
    );
  }
}
function hose(g, x, y, radius) {
  g.oval(x, y, radius, radius - 2, "#323d31");
  g.oval(x, y, radius - 2, radius - 4, "#948866");
  g.oval(x, y, radius - 4, radius - 6, "#4b5644");
  g.oval(x, y, radius - 6, Math.max(2, radius - 8), "#928566");
  g.line(x + radius - 3, y + 3, x + radius + 5, y + 9, "#97865f", 2);
  g.r(x + radius + 5, y + 9, 3, 2, "#afb3a0");
}
function hazard(g, x, y, w) {
  g.r(x, y, w, 3, "#454a3c");
  for (let i = 0; i < w - 3; i += 7)
    g.line(x + i, y + 2, x + i + 2, y, "#a99b66", 2);
}
function pattern(g, s, a, p) {
  const left = a.left * TILE,
    top = a.top * TILE,
    w = (a.right - a.left + 1) * TILE,
    h = (a.bottom - a.top + 1) * TILE;
  const c = g.c;
  const fill = (col) => g.r(left, top, w, h, col);
  if (/食堂|夜班室|休息室/.test(s.name)) {
    fill("#aa86652b");
    for (let yy = top + 2; yy < top + h - 2; yy += 8) {
      g.r(left + 1, yy, w - 2, 1, "#3f493b47");
      const offset = yy % 3 === 0 ? 8 : 18;
      for (let xx = left + offset; xx < left + w; xx += 31)
        g.r(xx, yy + 1, 1, 6, "#2d3f332a");
    }
  } else if (/苗圃|种植区/.test(s.name)) {
    fill("#36613255");
    for (let j = 0; j < 5; j++) {
      g.r(left + 3, top + 7 + j * 22, w - 6, 1, "#73946033");
      g.r(left + 3, top + 8 + j * 22, w - 6, 2, "#37493244");
    }
  } else if (/泵房|仪表|水渠|接线台|线路/.test(s.name)) {
    fill(s.name.includes("水渠") ? "#4b9eaa37" : "#39434244");
    for (let yy = top + 4; yy < top + h; yy += 20)
      for (let xx = left + 3; xx < left + w; xx += 20) {
        g.r(xx, yy, 2, 1, "#a0a68e55");
        g.r(xx + 1, yy + 1, 1, 1, "#32413677");
      }
  } else if (/档案|资料|文书/.test(s.name)) {
    fill("#8c79572b");
    g.r(left + 5, top + 5, w - 10, h - 10, "#9c91711c");
  }
  if (/档案室|资料室/.test(s.name)) archiveRunner(g, left, top, w, h);
  const shade = c.createLinearGradient(left, top, left + w, top + h);
  shade.addColorStop(0, "#16281e50");
  shade.addColorStop(0.45, "#21352a00");
  shade.addColorStop(1, "#172a2158");
  c.fillStyle = shade;
  c.fillRect(left, top, w, h);
  g.r(left, top, 3, h, "#1b2a2460");
  g.r(left, top, w, 3, "#1b2a2460");
  g.r(left + w - 2, top + 3, 2, h - 3, "#b4c1a318");
  g.r(left + 2, top + h - 3, w - 4, 2, "#6d7a641e");
  lampCone(g, left + w * 0.53, top, 24, h * 0.88, p.light);
}
function extraFurnishings(g, s, a, p) {
  const x = a.left * TILE + 3,
    y = a.top * TILE + 4,
    w = (a.right - a.left + 1) * TILE - 6,
    h = (a.bottom - a.top + 1) * TILE - 8;
  const east = x + w - 16,
    south = y + h - 19;
  if (/档案室|资料室|种子库/.test(s.name)) {
    bookcase(g, x + 1, y + 38, 12, 2);
    bookcase(g, east + 2, y + 38, 13, 1);
    box(g, east + 1, south - 3, 14, 11, 1);
  }
  if (/机械部$|工单室|文书室|登记台|值班室/.test(s.name)) {
    cabinets(g, east + 1, y + 46, 13, 1);
    desk(g, x + 1, south - 3, 27);
    paper(g, x + 8, south + 1);
    g.r(x + 16, y + 35, 9, 6, "#465b4a");
    g.r(x + 16, y + 34, 9, 2, "#9a9375");
  }
  if (/泵房/.test(s.name)) {
    pipe(g, x + 2, y + 20, 6, 68, false, "#937051");
    pipe(g, x + 6, y + 81, 27, 5, true, "#a3825d");
    wheel(g, x + 5, y + 60, 6);
    hazard(g, x + 12, south + 2, 35);
    tank(g, east - 2, south - 1, 9, 13);
  }
  if (/工具间|仪表间|灯具间|线路间|接线台/.test(s.name)) {
    hose(g, x + 8, y + 56, 8);
    block(g, east, south - 6, 14, 20, "#748275", "#526454");
    g.r(east + 2, south - 4, 10, 5, "#345650");
    g.r(east + 4, south - 3, 6, 2, "#8db793");
    hazard(g, x + 1, south + 4, 23);
  }
  if (/水渠/.test(s.name)) {
    pipe(g, x - 1, y + 23, 5, h - 32, false, "#90a39b");
    g.r(x + 5, y + 28, 8, h - 38, "#577f76");
    g.r(x + 5, y + 28, 2, h - 38, "#96b4a1");
    for (let yy = y + 32; yy < y + h - 12; yy += 8)
      g.r(x + 8, yy, 4, 1, "#a1bdab");
    wheel(g, x + 6, south, 5);
    hose(g, east - 1, y + 53, 8);
  }
  if (/库房|仓房/.test(s.name)) {
    box(g, x, y + 45, 17, 15, 1);
    box(g, x + 3, y + 56, 16, 11, 0);
    box(g, east, south - 4, 15, 13, 2);
    box(g, east - 16, south, 14, 10, 1);
  }
  if (/夜班室|休息室/.test(s.name)) {
    bench(g, x + 1, south, 26);
    box(g, east, y + 45, 13, 11);
    g.r(x + 5, y + 51, 16, 13, "#8c77574b");
    g.r(x + 5, y + 51, 16, 1, "#aea07c");
  }
  if (s.name === "中层食堂") {
    cabinetFood(g, east, south);
    bench(g, x + 3, south, 22);
  }
  if (/夜班室|休息室|登记台|食堂|工单室/.test(s.name)) {
    lamp(g, x + w - 16, y + 21, 12, p.light);
    lightPool(g, x + w - 11, y + 27, p.light, 27);
  }
}
function cabinetFood(g, x, y) {
  block(g, x, y, 16, 14, "#89917b", "#5c6858");
  g.oval(x + 6, y + 5, 4, 3, "#342f24");
  g.oval(x + 6, y + 4, 3, 2, "#b38752");
  g.r(x + 11, y + 3, 2, 6, "#c2bea0");
}
// The service mains occupy the two stair antechambers and the solid wall above
// the corridor. At each doorway the main turns beneath a grated walking deck.
function wallRuns(data, row) {
  const spans = [];
  let start = null;
  for (let x = 1; x < data.tiles[row].length; x++) {
    if (data.tiles[row][x] === "#" && x < data.tiles[row].length - 1) {
      if (start === null) start = x;
    } else if (start !== null) {
      spans.push({ x: start * TILE, w: (x - start) * TILE });
      start = null;
    }
  }
  return spans;
}
function beam(g, x, y, w, color) {
  g.r(x, y, w, 3, "#24302d");
  g.r(x + 1, y, w - 2, 1, color);
}
function bridge(g, x, y, w, h) {
  g.r(x, y, w, h, "#445750");
  for (let i = 1; i < w; i += 4) {
    g.r(x + i, y + 1, 2, h - 2, "#83988a");
    g.r(x + i, y + 1, 1, h - 2, "#bbc2a8");
  }
  g.r(x, y, w, 1, "#b4b293");
  g.r(x, y + h - 1, w, 1, "#34473d");
}
function pressureVessel(g, x, y, w, h) {
  const mid = x + w / 2,
    rx = w / 2;
  g.oval(mid + 2, y + h + 2, rx, 5, "#1e292675");
  g.r(x + 1, y + 8, w - 2, h - 10, "#373e33");
  g.oval(mid, y + h - 3, rx - 1, 5, "#3b4338");
  g.r(x + 2, y + 6, w - 4, h - 10, "#ae7351");
  g.oval(mid, y + h - 5, rx - 2, 5, "#906049");
  g.oval(mid, y + 6, rx - 2, 6, "#ce956d");
  g.oval(mid, y + 5, rx - 6, 3, "#95775d");
  g.r(x + 3, y + 10, 3, h - 18, "#cd9970");
  g.r(x + w - 7, y + 10, 3, h - 19, "#87563e");
  for (const d of [12, h - 13]) {
    g.r(x, y + d, w, 4, "#3a473c");
    g.r(x + 1, y + d, w - 2, 1, "#b7ae93");
    g.r(x + 2, y + d + 2, w - 4, 1, "#768273");
  }
  g.r(mid - 3, y - 1, 6, 4, "#999780");
}
function gauge(g, x, y, rad, angle) {
  g.oval(x, y, rad + 1, rad + 1, "#2e3931");
  g.oval(x, y, rad, rad, "#b2b3a0");
  g.oval(x, y, rad - 2, rad - 2, "#d9cba7");
  for (let i = 0; i < 6; i++) {
    const a = 2.6 + i * 0.75;
    g.r(
      x + Math.round(Math.cos(a) * (rad - 3)),
      y + Math.round(Math.sin(a) * (rad - 3)),
      1,
      1,
      "#685f49",
    );
  }
  g.line(
    x,
    y,
    x + Math.cos(angle) * (rad - 3),
    y + Math.sin(angle) * (rad - 3),
    "#a95436",
  );
  g.r(x, y, 2, 1, "#6c6c53");
}
function mechanicalMain(g, runs) {
  const yy = 7 * TILE;
  for (const { x, w } of runs) {
    pipe(g, x, yy + 4, w, 8, true, "#bc7954");
    g.r(x, yy + 6, w, 1, "#cc9369");
    if (w >= 49) {
      const mid = x + Math.floor(w / 2);
      g.r(mid - 2, yy + 4, 4, 9, "#53594b");
      wheel(g, mid, yy + 2, 5);
    }
  }
  for (const y of [24]) {
    const x = 13 * TILE + 3;
    pipe(g, x, y + 54, 52, 7, true, "#a96e4b");
    g.r(x + 1, y + 59, 3, 14, "#705b46");
    pressureVessel(g, x + 4, y + 4, 20, 43);
    pressureVessel(g, x + 28, y + 2, 20, 44);
    pipe(g, x + 10, y + 43, 5, 14, false, "#ad7953");
    pipe(g, x + 35, y + 44, 5, 13, false, "#ad7953");
    gauge(g, x + 14, y + 24, 5, -1);
    gauge(g, x + 38, y + 22, 5, -1.8);
    wheel(g, x + 25, y + 57, 6);
    hazard(g, x + 1, y + 74, 49);
    lightPool(g, x + 25, y + 32, "#ffb576", 44);
  }
  const lower = 13 * TILE + 2;
  block(g, lower, 245, 54, 51, "#867662", "#454b3f");
  pipe(g, lower + 3, 251, 48, 7, true, "#af7754");
  for (let j = 0; j < 3; j++) {
    gauge(g, lower + 10 + j * 17, 269, 7, -1.9 + j * 0.7);
    g.r(lower + 7 + j * 17, 283, 5, 3, j % 2 ? "#d4b378" : "#adbe8b");
  }
  pipe(g, lower + 9, 297, 6, 22, false, "#a77a56");
  pipe(g, lower + 40, 297, 6, 22, false, "#a77a56");
  hazard(g, lower + 1, 324, 51);
  for (let x = 41; x < 530; x += 80) {
    g.r(x, 10 * TILE + 11, 30, 4, "#414a3e");
    for (let i = 2; i < 30; i += 5)
      g.line(x + i, 10 * TILE + 14, x + i + 3, 10 * TILE + 11, "#b69b63");
  }
}
function current(g, x, y, w, h, rng) {
  g.r(x, y, w, h, "#295b5c");
  g.r(x, y + 1, w, 2, "#537f73");
  for (let i = 0; i < w / 4; i++) {
    const xx = x + Math.floor(rng() * (w - 5)),
      yy = y + 3 + Math.floor(rng() * Math.max(1, h - 6));
    g.r(xx, yy, 2 + Math.floor(rng() * 5), 1, i % 3 ? "#6f9c88" : "#a0b49b");
  }
}
function farmMain(g, runs) {
  const rng = random(521);
  const yy = 7 * TILE;
  for (const { x, w } of runs) {
    g.r(x, yy + 1, w, 17, "#465648");
    g.r(x, yy + 1, w, 2, "#a5ad8a");
    current(g, x, yy + 3, w, 11, rng);
    g.r(x, yy + 14, w, 2, "#8a977b");
    g.r(x, yy + 17, w, 2, "#36463a");
  }
  for (const x of [3, 8, 14, 18, 24]) bridge(g, x * TILE, yy + 1, 20, 16);
  for (const y of [25]) {
    const x = 13 * TILE + 3;
    block(g, x, y, 52, 66, "#84947b", "#45594a");
    for (let j = 0; j < 2; j++) {
      let cx = x + 4 + j * 23;
      current(g, cx, y + 4, 21, 53, rng);
      for (let k = 0; k < 8; k++) {
        const px = cx + 3 + ((k * 7) % 18),
          py = y + 6 + ((k * 11) % 43);
        g.r(px, py, 4, 2, "#6c9363");
        g.r(px + 1, py - 1, 2, 1, "#aac092");
      }
    }
    bridge(g, x + 1, y + 30, 50, 7);
    pipe(g, x + 3, y + 60, 46, 4, true, "#8da18b");
    wheel(g, x + 41, y + 58, 5);
    pots(g, x + 3, y + 76, 44, 0);
    lightPool(g, x + 22, y + 38, "#c8ffbb", 49);
  }
  const l = 13 * TILE + 3;
  block(g, l, 248, 52, 62, "#7d937a", "#465547");
  for (let j = 0; j < 3; j++) {
    const y = 252 + j * 18;
    current(g, l + 3, y, 46, 13, rng);
    pots(g, l + 5, y + 4, 40, j === 1 ? 1 : 0);
  }
  canal(g, l + 1, 315, 50);
}
function capsule(g, x, y, vertical) {
  const w = vertical ? 4 : 8,
    h = vertical ? 8 : 4;
  g.r(x, y, w, h, "#605747");
  g.r(x + 1, y + 1, w - 2, h - 2, "#d9b87c");
  g.r(x + 1, y + 1, w - 2, 1, "#f1dca4");
  g.r(
    x + (vertical ? 0 : 2),
    y + (vertical ? 2 : 0),
    vertical ? w : 1,
    vertical ? 1 : h,
    "#876f55",
  );
}
function pneumaticMain(g, runs) {
  const yy = 7 * TILE;
  for (const { x, w } of runs) {
    for (const dy of [2, 10]) {
      g.r(x, yy + dy, w, 6, "#253e41");
      g.r(x, yy + dy + 1, w, 3, "#719a9c");
      g.r(x, yy + dy + 1, w, 1, "#b5c9b2");
      for (let i = 4; i < w; i += 24) {
        g.r(x + i, yy + dy - 1, 3, 8, "#526867");
        g.r(x + i, yy + dy, 1, 6, "#afbab0");
      }
    }
    if (w > 50) capsule(g, x + w - 14, yy + 10, false);
  }
  for (const y of [23]) {
    const x = 13 * TILE + 3;
    block(g, x, y, 52, 67, "#526764", "#354b49");
    for (let j = 0; j < 3; j++) {
      const px = x + 4 + j * 15;
      g.r(px, y + 3, 12, 48, "#2c4242");
      g.r(px + 2, y + 5, 8, 40, "#729698");
      g.r(px + 3, y + 6, 5, 39, "#4e7e83");
      g.r(px + 3, y + 6, 1, 39, "#b1c2b7");
      capsule(g, px + 5, y + 9 + j * 9, true);
      g.r(px, y + 3, 12, 3, "#899c90");
      g.r(px, y + 44, 12, 5, "#88978b");
      g.r(px + 2, y + 51, 8, 6, "#a2b0a0");
      g.r(px + 4, y + 53, 4, 2, "#46584d");
      g.r(px + 4, y + 60, 4, 2, j === 2 ? "#ecc38b" : "#acc6a3");
    }
    bookcase(g, x + 1, y + 74, 49);
    lightPool(g, x + 25, y + 24, "#a7e7eb", 45);
  }
  const l = 13 * TILE + 3;
  block(g, l, 249, 52, 56, "#67776c", "#4b574d");
  for (let j = 0; j < 4; j++)
    for (let i = 0; i < 4; i++) {
      const x = l + 3 + i * 12,
        y = 252 + j * 12;
      g.r(x, y, 10, 9, "#334842");
      g.r(x + 1, y + 1, 8, 6, "#879388");
      g.r(x + 3, y + 3, 4, 2, "#d0bc92");
    }
  desk(g, l + 2, 313, 48);
  paper(g, l + 23, 316);
}
function sharedSpace(g, data) {
  const lev = data.floor,
    runs = wallRuns(data, 7);
  const p = schemes[lev];
  [null, mechanicalMain, farmMain, pneumaticMain][lev](g, runs);
  // The gangway stays clear across all floors; tramlines and drainage remain flush with the deck.
  for (let x = 26; x < 535; x += 20) {
    beam(
      g,
      x,
      10 * TILE + 16,
      15,
      lev === 1 ? "#978a6b" : lev === 2 ? "#90a78d" : "#7ca2a0",
    );
    if (x % 40 === 26) lightPool(g, x, 8 * TILE + 11, p.light, 24);
  }
  for (const [x, y] of [
    [20, 8 * TILE + 8],
    [532, 8 * TILE + 8],
  ])
    for (let j = 0; j < 3; j++) {
      g.r(x, y + j * 13, 7, 7, "#36473a");
      for (let i = 0; i < 3; i++)
        g.r(x + 1 + i * 2, y + 1 + j * 13, 1, 4, "#97a28a");
    }
  const c = g.c;
  c.save();
  c.font = "bold 20px monospace";
  c.fillStyle = "#c6cdb53c";
  c.fillText("0" + lev, 36, 8 * TILE + 35);
  c.restore();
  return [
    {
      name: ["", "蓄压管廊", "灌溉明渠", "气动邮站"][lev],
      text: ["", "蓄压管廊", "灌溉明渠", "气动邮站"][lev],
      x: 14.5 * TILE,
      y: 6 * TILE + 11,
    },
  ];
}
// A gauge and a wetted reservoir wall share the observable six-step reading.
export function paintReservoir(g, level, x = 13 * TILE + 3, y = 25) {
  block(g, x, y, 52, 66, "#899e8b", "#44594b");
  const innerX = x + 4,
    innerY = y + 4,
    w = 35,
    h = 54;
  g.r(innerX, innerY, w, h, "#333c35");
  g.r(innerX + 1, innerY + 1, w - 2, h - 2, "#7e7764");
  for (let j = 0; j < 6; j++) {
    const yy = innerY + 2 + j * 9;
    g.r(innerX + 2, yy, w - 4, 1, "#a59d83");
    g.r(innerX + 2, yy + 1, w - 4, 1, "#6c6b59");
    for (let i = 0; i < 3; i++)
      g.r(innerX + 4 + ((i * 9 + j * 3) % 26), yy + 4, 2, 1, "#a09678");
  }
  const fill = level * 9,
    waterY = innerY + h - fill;
  if (fill) {
    g.r(innerX + 1, waterY, w - 2, fill, "#35686a");
    g.r(innerX + 3, waterY + 1, w - 6, Math.max(1, fill - 2), "#48847e");
    g.r(innerX + 1, waterY, w - 2, 2, "#b6ddd1");
    for (let j = 4; j < fill - 1; j += 6) {
      const xx = innerX + 3 + ((j * 5) % 17);
      g.r(xx, waterY + j, 8, 1, "#83b3a4");
      g.r(xx + 9, waterY + j - 1, 3, 1, "#9dbdac");
    }
  } else {
    g.line(innerX + 7, innerY + 44, innerX + 15, innerY + 47, "#554e41");
    g.line(innerX + 15, innerY + 47, innerX + 11, innerY + 50, "#554e41");
  }
  const meterX = x + 41;
  g.r(meterX - 1, innerY, 8, h, "#253b36");
  for (let j = 0; j < 6; j++) {
    const yy = innerY + 2 + (5 - j) * 9;
    g.r(meterX, yy, 5, 6, j < level ? "#e4db9e" : "#6d7468");
    if (j >= level) g.r(meterX + 1, yy + 1, 3, 4, "#27372f");
    g.r(meterX - 3, yy + 2, 2, 1, "#ded2a6");
  }
  pipe(g, x + 3, y + 60, 47, 4, true, "#8da18b");
  wheel(g, x + 42, y + 58, 4);
}
function bulletin(g, stage, x, y) {
  g.r(x + 5, y + 12, 4, 25, "#454d3f");
  g.r(x + 34, y + 12, 4, 25, "#454d3f");
  g.r(x + 5, y + 12, 1, 24, "#a69a7a");
  g.r(x + 34, y + 12, 1, 24, "#a69a7a");
  // Pinned memo, long petition, sealed resolution and handed-over keys have
  // distinct silhouettes and line patterns even on a monochrome display.
  const w = 43,
    h = stage === "routine" || stage === "frame" ? 17 : 25;
  block(g, x, y, w, h, "#8c7858", "#554d3c", "#28372d", "#c2b394");
  g.r(x + 3, y + 3, w - 6, h - 7, "#706347");
  if (stage === "frame") return;
  if (stage === "routine") {
    paper(g, x + 6, y + 4);
    paper(g, x + 18, y + 5);
    g.r(x + 31, y + 5, 5, 3, "#a59870");
  } else if (stage === "petition") {
    g.r(x + 9, y + 2, 25, 25, "#aea081");
    g.r(x + 8, y + 1, 25, 24, "#dfd0a9");
    g.r(x + 17, y + 1, 5, 2, "#4c5948");
    g.r(x + 12, y + 6, 16, 2, "#686952");
    g.r(x + 12, y + 10, 13, 1, "#918c71");
    for (let j = 0; j < 3; j++)
      for (let i = 0; i < 2; i++) {
        const px = x + 12 + i * 9,
          py = y + 13 + j * 3;
        g.line(px, py + 1, px + 2, py - 1, "#77624b");
        g.r(px + 2, py, 3 + i, 1, "#77624b");
      }
  } else {
    for (let i = 0; i < 2; i++) {
      const px = x + 4 + i * 19;
      g.r(px + 1, y + 3, 16, 21, "#9e8b69");
      g.r(px, y + 2, 16, 20, "#dbcfac");
      g.r(px + 6, y + 2, 4, 2, "#50604e");
      for (let j = 0; j < 3; j++)
        g.r(px + 3, y + 6 + j * 3, 10 - j, 1, "#77785f");
    }
    g.r(x + 29, y + 14, 7, 6, "#9a5948");
    g.r(x + 30, y + 15, 5, 4, "#d7b595");
    g.r(x + 32, y + 15, 1, 4, "#995b49");
    if (stage === "takeover") {
      for (let i = 0; i < 2; i++) {
        const kx = x + 9 + i * 16;
        g.r(kx - 4, y - 4, 8, 8, "#34463c");
        g.r(kx - 3, y - 3, 6, 6, "#e3c071");
        g.r(kx - 1, y - 1, 2, 2, "#4b5446");
        g.r(kx - 1, y + 3, 3, 11, "#e5c87f");
        g.r(kx + 1, y + 10, 4, 2, "#daba6f");
      }
    }
  }
}
export function environmentLayer(data, width, height, env) {
  const canvas = document.createElement("canvas");
  canvas.width = width * TILE;
  canvas.height = height * TILE;
  const g = painter(canvas),
    objects = [];
  if (data.floor === 1) {
    const lamps = publicLamps(env);
    const rail = data.fixtures?.find((f) => f.kind === "lamp-rack");
    const tools = data.sites.find((s) => s.name === "机械部工具间");
    if (rail) {
      objects.push(
        paintLampRack(
          g,
          rail.x * TILE + 3,
          rail.y * TILE + 3,
          rail.w * TILE - 6,
          lamps,
        ),
      );
    } else if (tools) {
      const room = roomAt(tools, data.tiles);
      const width = (room.right - room.left + 1) * TILE - 12;
      objects.push(
        paintLampRack(
          g,
          room.left * TILE + 6,
          room.top * TILE + 6,
          width,
          lamps,
        ),
      );
    }
    const bench = data.sites.find((s) => s.name === lampBench);
    const onBench = lamps.filter((lamp) => lamp.place === lampBench);
    const worktable = data.fixtures?.find((f) => f.kind === "workbench");
    let queue;
    if (worktable && Number.isInteger(env?.backlog) && env.backlog >= 0) {
      queue = paintRepairQueue(g, worktable, TILE, env.backlog, onBench.length > 0);
      objects.push(queue);
    }
    if (bench && onBench.length) {
      const x = worktable
        ? (worktable.x + worktable.w - 2) * TILE + 4
        : (bench.x + 1) * TILE + 4;
      const y = worktable ? worktable.y * TILE + 5 : (bench.y - 1) * TILE + 1;
      const lamp = paintBenchLamps(g, x, y, onBench);
      if (queue) lamp.h = Math.min(lamp.h, queue.y - lamp.y);
      objects.push(lamp);
    }
  }
  const boardFixture = data.fixtures?.find((f) => f.kind === "board");
  if (!env) {
    const site = data.sites.find((s) => s.name.endsWith("换班板"));
    if (boardFixture)
      bulletin(
        g,
        "routine",
        boardFixture.x * TILE + 5,
        boardFixture.y * TILE + 2,
      );
    else if (site) board(g, site.x * TILE - 2, (site.y - 1) * TILE + 4);
    for (const item of objects) if (item.kind === "lamp-rack") item.room = "机械部工具间";
    return { canvas, objects };
  }
  if (
    data.floor === 2 &&
    Number.isInteger(env.water) &&
    env.water >= 0 &&
    env.water <= 6
  ) {
    for (const flume of (data.fixtures || []).filter((f) => f.kind === "flume"))
      paintFlumeWater(g, flume, TILE, env.water);
    const basin = data.fixtures?.find((f) => f.kind === "reservoir");
    const x = basin ? basin.x * TILE + 4 : 13 * TILE + 3;
    const y = basin ? basin.y * TILE + 4 : 25;
    paintReservoir(g, env.water, x, y);
    objects.push({
      kind: "water",
      x,
      y,
      w: 52,
      h: 66,
      label: "查看明渠水尺，" + env.water + " / 6 格",
    });
  }
  const greens = data.fixtures?.find((f) => f.kind === "greens");
  if (greens && Number.isInteger(env.wilted) && env.wilted >= 0)
    objects.push(
      paintHarvest(
        g,
        greens,
        TILE,
        env.wilted,
        env.harvestedLossToday === true,
      ),
    );
  const site = data.sites.find((s) => s.name.endsWith("换班板"));
  if (
    site &&
    ["routine", "petition", "resolution", "takeover"].includes(env.board)
  ) {
    const x = boardFixture ? boardFixture.x * TILE + 5 : site.x * TILE,
      y = boardFixture ? boardFixture.y * TILE + 2 : (site.y - 2) * TILE - 3;

    bulletin(g, env.board, x, y);
    const posted = env.mayorNotices?.[data.floor - 1] || 0;
    if (posted)
      paintMayorNotices(g, x + 30, y + (env.board === "routine" ? 4 : 10), posted);
    const label = {
      routine: "本层换班板",
      petition: "公开联名申诉",
      resolution: "公开接管决议",
      takeover: "接管交班记录",
    }[env.board];
    objects.push({
      kind: "board",
      x,
      y: y - 3,
      w: 43,
      h: 30,
      label: "查看" + label + (posted ? `，${posted}份市长通告` : ""),
    });
  }
  const rooms = {"lamp-rack": "机械部工具间", "bench-lamps": lampBench, backlog: lampBench,
    water: "中层水渠", harvest: "中层种植区", board: site?.name};
  for (const item of objects) item.room = rooms[item.kind];
  return { canvas, objects };
}
