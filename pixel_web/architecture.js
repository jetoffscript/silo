// Floor finishes are flush. Every solid object is clipped to the exact
// footprint the simulation uses for the building, including the long aisles.
import { random } from "./sprites.js";
import { clipLamp } from "./lamp-light.js";
import {
  driveTrain,
  shaftWorkshop,
  patchBay,
  readingNook,
  floorCharacter,
} from "./scenery.js";

const deck = { 1: "#625a4c", 2: "#5c6954", 3: "#516365" };
const finishes = {
  foundry: "#656351",
  grate: "#54594b",
  "pump-deck": "#646554",
  service: "#706853",
  soil: "#635f47",
  kitchen: "#767d65",
  quay: "#727b61",
  bridge: "#899077",
  parquet: "#696052",
  registry: "#726e61",
  runner: "#526761",
  linoleum: "#636e64",
};

function tile(g, col, row, size, floor, finish) {
  const x = col * size,
    y = row * size;
  const rng = random(floor * 2130 + row * 109 + col);
  g.r(x, y, size, size, finishes[finish] || deck[floor]);
  g.r(
    x,
    y,
    size,
    size,
    ["#cfbc8c04", "#18271c06", "#cad4ad06"][(col * 3 + row * 7) % 3],
  );
  if (finish === "parquet") {
    for (let j = 0; j < 4; j++) {
      g.r(x, y + j * 5, size, 1, "#4a4b3e6b");
      g.r(x + ((j * 7 + row * 3) % 18), y + j * 5, 1, 5, "#49493f6b");
    }
  } else if (finish === "grate" || finish === "bridge") {
    for (let j = 0; j < size; j += 4) {
      g.r(x, y + j, size, 1, finish === "bridge" ? "#485a4d" : "#444a40");
      g.r(x, y + j + 1, size, 1, finish === "bridge" ? "#99a38a" : "#707262");
    }
  } else if (finish === "runner") {
    if ((col + row) % 3 === 0) g.r(x + 5, y + 6, 3, 1, "#a29a7280");
  } else {
    if (row % 2 === 0) g.r(x, y, size, 1, "#243d3026");
    if ((row + col) % 4 === 0) g.r(x, y, 1, size, "#293b3029");
    for (let j = 0; j < 7; j++)
      g.r(x + rng() * 16, y + rng() * 18, 2 + rng() * 3, 1, "#bcc7a320");
  }
}

function wall(g, level, col, row, size) {
  const x = col * size,
    y = row * size,
    grid = level.tiles,
    f = level.floor;
  const adjacent = (dx, dy) =>
    ["#", undefined].includes(grid[row + dy]?.[col + dx]);
  const palette = {
    1: ["#313731", "#555649", "#87806a", "#30372f", "#a58862"],
    2: ["#314539", "#576858", "#92a48a", "#344d3f", "#a6b191"],
    3: ["#33494a", "#546968", "#a3b2a0", "#324947", "#aba989"],
  }[f];
  const [side, top, rim, shadow, trim] = palette;
  g.r(x, y, size, size, top);
  if (!adjacent(0, -1)) {
    g.r(x, y, size, 2, side);
    g.r(x, y + 2, size, 1, rim);
  }
  if (!adjacent(0, 1)) {
    g.r(x, y + size - 6, size, 6, side);
    g.r(x, y + size - 7, size, 2, rim);
    g.r(x, y + size - 1, size, 1, shadow);
    if ((col + row) % 4 === 1) g.r(x + 6, y + size - 5, 7, 1, trim);
  }
  if (!adjacent(-1, 0)) {
    g.r(x, y, 3, size, side);
    g.r(x + 3, y, 1, size, rim);
  }
  if (!adjacent(1, 0)) {
    g.r(x + size - 3, y, 3, size, side);
    g.r(x + size - 4, y, 1, size, trim);
  }
  // Structural joins follow the direction of each wall; leave the faces quiet.
  if (adjacent(1, 0) && adjacent(-1, 0) && col % 3 === 1) {
    g.r(x + 8, y + 3, 2, size - 10, side);
    g.r(x + 10, y + 4, 1, size - 12, rim);
  } else if (adjacent(0, 1) && adjacent(0, -1) && row % 3 === 1) {
    g.r(x + 5, y + 10, size - 9, 2, side);
    g.r(x + 6, y + 12, size - 11, 1, rim);
  }
}

function threshold(g, level, col, row, size) {
  const x = col * size,
    y = row * size;
  const eastWest =
    level.tiles[row]?.[col - 1] === "#" || level.tiles[row]?.[col + 1] === "#";
  g.c.save();
  g.c.translate(x, y);
  if (!eastWest) {
    g.c.translate(size, 0);
    g.c.rotate(Math.PI / 2);
  }
  g.r(0, 5, size, 9, "#596458");
  g.r(0, 6, size, 1, "#a4a993");
  for (const dx of [0, 17]) {
    g.shade(dx, 1, 3, 16, "#37463c", "#818870", "#beb79b");
    g.r(dx, 4, 3, 2, "#c8d4a0");
  }
  g.r(4, 13, 12, 1, "#38493f");
  g.c.restore();
}

function turbinePit(g, x, y, w, h) {
  const hull = (inset, col) => {
    const l = x + inset,
      t = y + inset,
      r = x + w - inset - 1,
      b = y + h - inset - 1,
      k = 10;
    g.poly(
      [
        [l + k, t],
        [r - k, t],
        [r, t + k],
        [r, b - k],
        [r - k, b],
        [l + k, b],
        [l, b - k],
        [l, t + k],
      ],
      col,
    );
  };
  hull(0, "#26322d");
  hull(2, "#bb8f63");
  hull(4, "#645c49");
  hull(7, "#2e3932");
  for (let i = 11; i < w - 10; i += 9) {
    g.r(x + i, y + 4, 4, 2, "#c0a67d");
    g.r(x + i, y + h - 7, 4, 2, "#9a805a");
  }
  const cy = y + Math.round(h * 0.49);
  g.shade(x + 9, cy - 5, w - 18, 11, "#2a342d", "#827966", "#b39f7a");
  for (const [i, rad] of [
    [0, 24],
    [1, 15],
    [2, 10],
  ]) {
    const cx = Math.round(x + w * (0.3 + i * 0.25));
    g.oval(cx + 2, cy + 3, rad + 1, rad, "#202c27");
    g.oval(cx, cy, rad, rad, "#c28e62");
    g.oval(cx, cy, rad - 2, rad - 2, "#666f5c");
    g.oval(cx, cy, rad - 5, rad - 5, "#37443c");
    for (let blade = 0; blade < 8; blade++) {
      const a = (blade * Math.PI) / 4;
      g.poly(
        [
          [cx + Math.round(Math.cos(a) * 4), cy + Math.round(Math.sin(a) * 4)],
          [
            cx + Math.round(Math.cos(a + 0.1) * (rad - 5)),
            cy + Math.round(Math.sin(a + 0.1) * (rad - 5)),
          ],
          [
            cx + Math.round(Math.cos(a + 0.52) * (rad - 7)),
            cy + Math.round(Math.sin(a + 0.52) * (rad - 7)),
          ],
        ],
        blade % 2 ? "#c49a6f" : "#9e7a58",
      );
    }
    g.oval(cx, cy, 4, 4, "#b2ab8a");
    g.r(cx - 1, cy - 1, 3, 2, "#4a5548");
  }
  for (const dx of [10, w - 21])
    g.shade(x + dx, y + h - 16, 11, 7, "#303b31", "#7d7458", "#bda16a");
}

function cropBed(g, kind, x, y, w, h, seed) {
  const rng = random(seed);
  const young = kind === "nursery",
    fruit = kind === "vines";
  g.shade(x, y, w, h, "#374a36", "#71664b", "#a49772");
  g.r(x + 3, y + 3, w - 6, h - 7, "#514a36");
  const edge = young ? "#a7a778" : "#929273";
  g.r(x + 2, y + 3, 2, h - 6, edge);
  g.r(x + w - 4, y + 3, 2, h - 6, edge);
  for (let yy = y + 11; yy < y + h - 3; yy += young ? 13 : 16) {
    for (const column of [0, 1]) {
      const cx =
        x + Math.round(w * (column ? 0.66 : 0.33)) + Math.floor(rng() * 3) - 1;
      const cy = yy + column * 2;
      // Distinguish broad seedling rosettes, staked vine shoots and layered
      // brassicas by shape at one-pixel scale, including under night lighting.
      if (fruit) {
        g.r(cx, cy - 8, 2, 18, "#a28e60");
        g.r(cx - 1, cy - 6, 2, 10, "#72965d");
      }
      for (let j = 0; j < (young ? 4 : 6); j++) {
        const a = (j * Math.PI) / (young ? 2 : 3) + 0.22;
        const lx = cx + Math.round(Math.cos(a) * (young ? 3 : 5)),
          ly = cy + Math.round(Math.sin(a) * (young ? 2 : 4));
        g.oval(
          lx,
          ly,
          young ? 3 : 4,
          young ? 2 : 3,
          j % 2 ? "#779b63" : "#567e52",
        );
        g.r(lx - 1, ly - 1, young ? 2 : 3, 1, j % 2 ? "#afba7b" : "#92b577");
      }
      g.r(cx, cy - 1, 2, 3, "#bcc58d");
      if (fruit) {
        g.oval(cx + 4, cy + 3, 2, 2, "#ad7953");
        g.r(cx + 3, cy + 2, 2, 1, "#cd9b65");
      }
    }
  }
  for (let yy = y + 5; yy < y + h; yy += 24)
    g.r(x + w - 3, yy, 2, 3, "#c5c59b");
}

function shelf(g, x, y, w, h, seed) {
  const rng = random(seed),
    tones = ["#82927a", "#a68062", "#b2a077", "#66857b", "#9d7867"];
  g.shade(x, y, w, h, "#393e36", "#625846", "#a29574");
  for (let dx = 4; dx < w - 4; ) {
    const width = 3 + Math.floor(rng() * 4),
      hh = 7 + Math.floor(rng() * 4);
    g.r(
      x + dx,
      y + h - 4 - hh,
      width,
      hh,
      tones[Math.floor(rng() * tones.length)],
    );
    g.r(x + dx, y + h - 2 - hh, width - 1, 1, "#d1c7a4");
    if (dx % 4 === 0) g.r(x + dx + 1, y + h - 6, 2, 2, "#ded1af");
    dx += width + 1;
  }
  g.r(x + 1, y + h - 4, w - 2, 2, "#a59067");
  g.r(x + 2, y + h - 2, w - 4, 1, "#514f3e");
}

function trough(g, x, y, w, h) {
  g.shade(x, y, w, h, "#374e44", "#6a7564", "#a0ac8d");
  g.r(x + 4, y + 1, w - 8, h - 2, "#625f4f");
  for (let j = 4; j < h - 2; j += 8) {
    const dx = 6 + ((j * 7) % (w - 17));
    g.r(x + dx, y + j, 7, 1, "#817967");
    g.r(x + dx - 2, y + j + 1, 3, 1, "#726d5b");
  }
  g.r(x + 1, y + 1, 2, h - 2, "#afaf86");
  g.r(x + w - 4, y + 1, 2, h - 2, "#929d7f");
}

function screwCarriage(g, x, y, w) {
  // The cutter meets the underside of the shaft. Its shavings drop into the pan.
  const carriage = x + Math.floor(w * 0.56);
  g.shade(x + 15, y + 31, w - 30, 7, "#424337", "#585447", "#8e8166");
  for (const [dx, dy] of [[0, 1], [4, 0], [10, 2], [13, 0]]) {
    g.r(carriage - 14 + dx, y + 33 + dy, 3, 1, "#c6ad81");
    g.r(carriage - 12 + dx, y + 32 + dy, 1, 1, "#dbcc9f");
  }
  g.shade(carriage - 9, y + 23, 17, 6, "#594d3b", "#a06b44", "#c79c64");
  g.shade(carriage - 4, y + 20, 8, 6, "#584d3e", "#b48d59", "#ead4a2");
  g.line(carriage - 3, y + 20, carriage - 7, y + 17, "#d8cfb1", 2);
  g.oval(carriage + 5, y + 28, 4, 3, "#495447");
  g.r(carriage + 3, y + 27, 5, 2, "#b1a385");
  g.r(carriage + 6, y + 26, 2, 2, "#ded1ab");
}

function archiveBay(g, x, y, w, h, seed) {
  shelf(g, x, y, w, h, seed);
  const rng = random(Math.imul(seed, 0x9e3779b1));
  const onLeft = rng() < 0.5;
  const left = onLeft ? x + 2 : x + w - 34;
  const stock = Math.floor(rng() * 3);
  g.r(left, y + 1, 32, h - 4, "#494738");
  if (stock === 0) {
    // Bound folios lie flat under their leather straps.
    for (const [dx, dy, width, cover] of [[1, 8, 28, "#a8745b"], [3, 4, 25, "#6b8882"]]) {
      g.r(left + dx, y + dy, width, 4, cover);
      g.r(left + dx + 2, y + dy + 1, width - 3, 2, "#c4bc9c");
      g.r(left + dx + 8, y + dy, 2, 4, "#766247");
    }
    return;
  }
  for (const dx of [1, 16]) {
    const top = stock === 1 ? 7 : 2;
    g.shade(left + dx, y + top, 15, h - top - 2, "#564c3a", "#9b7855", "#b59b76");
    g.r(left + dx + 3, y + top + 2, 8, 3, "#675b43");
    g.r(left + dx + 4, y + top + 2, 6, 2, "#d7cfab");
    g.r(left + dx + 6, y + h - 5, 4, 1, "#584d3a");
  }
  if (stock !== 1) return;
  // Rolled plans strapped with linen lie on the shallow drawers.
  for (const [dx, dy, width] of [[1, 4, 23], [5, 1, 25]]) {
    g.r(left + dx, y + dy, width, 4, "#b5a37d");
    g.r(left + dx, y + dy, width, 1, "#e0d2a8");
    g.r(left + dx + width - 2, y + dy + 1, 2, 2, "#776d55");
    g.r(left + dx + 9, y + dy, 3, 4, "#87644a");
  }
}

function leafScreen(g, x, y, width, h) {
  // A sloping leaf screen and its hooked rake at the downstream end.
  const rack = y + h - 29;
  for (let dx = 2; dx < width; dx += 5) {
    g.line(x + dx, rack + 2, x + dx - 1, rack + 12, "#344e45", 2);
    g.line(x + dx, rack + 2, x + dx - 1, rack + 12, "#a4a682");
  }
  for (const offset of [1, 12])
    g.shade(x - 3, rack + offset, width + 6, 3, "#425448", "#889074", "#c0b99a");
  g.line(x + width + 1, rack + 1, x + width - 3, rack - 16, "#b49d71", 2);
  g.r(x + width - 5, rack - 18, 6, 3, "#364f46");
  for (const dx of [-5, -3, 0])
    g.r(x + width + dx, rack - 20, 1, 3, "#b4baa0");
}

function renderFixture(g, fixture, size, a) {
  const { kind } = fixture,
    x = fixture.x * size,
    y = fixture.y * size,
    w = fixture.w * size,
    h = fixture.h * size;
  const xx = x + 3,
    yy = y + 3,
    ww = w - 6,
    hh = h - 6,
    seed = x * 7 + y;
  switch (kind) {
    case "engine-pit":
      turbinePit(g, xx, yy, ww, hh);
      break;
    case "lathe":
      shaftWorkshop(g, xx, y, ww);
      screwCarriage(g, xx, y, ww);
      break;
    case "pump": {
      const tankX = x + w - 23;
      a.pressureVessel(g, tankX, yy + 2, 17, hh - 10);
      a.pipe(g, xx + 9, yy, ww - 15, 5, true, "#ac835b");
      for (const dx of [7, ww - 13])
        a.pipe(g, xx + dx, yy, 5, hh - 7, false, "#8e8a6c");
      driveTrain(g, xx, yy + 12, ww - 18);
      break;
    }
    case "meters":
    case "instrument":
      g.shade(xx, yy, ww, hh, "#34473c", "#75816b", "#a4a889");
      for (let j = 0; j < Math.floor(ww / 13); j++)
        a.gauge(g, xx + 8 + j * 13, yy + 11, 6, -0.6 + j * 0.32);
      for (let j = 5; j < ww - 3; j += 8)
        g.r(xx + j, yy + hh - 6, 4, 2, "#d2b887");
      break;
    case "bunks":
      a.bed(g, xx, yy, 19, hh);
      a.bed(g, x + w - 22, yy + 1, 18, hh - 1);
      // Slippers, a thermos and two unevenly drawn privacy curtains.
      g.r(xx + 21, yy + hh - 5, 3, 5, "#aca781");
      g.r(xx + 25, yy + hh - 7, 3, 5, "#8a8a70");
      a.bench(g, xx + 22, yy + 7, 12);
      g.r(xx + 25, yy + 4, 4, 7, "#829689");
      g.r(xx + 25, yy + 3, 4, 2, "#c5bb91");
      for (let j = 0; j < 3; j++) {
        g.r(
          xx + j * 3,
          yy + 3,
          3,
          8 - j * 2,
          ["#818a75", "#a5aa8d", "#707f6b"][j],
        );
      }

      break;
    case "workbench":
    case "dispatch":
    case "exchange":
    case "document":
    case "registry":
      a.desk(g, xx, yy + 1, ww, kind === "registry");
      if (fixture.h > 1) {
        const cy = y + h - 11;
        g.shade(x + w / 2 - 6, cy - 3, 14, 9, "#3c463b", "#897359", "#b59a74");
        g.r(x + w / 2 - 7, cy + 3, 16, 3, "#5a5745");
        g.r(x + w / 2 - 5, cy + 6, 2, 3, "#3b453a");
      }
      if (kind === "dispatch" || kind === "document") {
        g.r(x + w - 16, y + 6, 4, 5, "#d1c29a");
        g.r(x + w - 12, y + 7, 2, 2, "#b7a989");
      }
      if (kind === "workbench") {
        g.shade(xx + 3, yy + 2, 13, 6, "#485548", "#73826e", "#b9b99b");
      }
      if (kind === "registry") {
        a.paper(g, xx + ww - 25, yy + 2);
        a.paper(g, xx + ww - 19, yy + 5);
      }
      break;
    case "crates":
    case "pantry":
      for (let r = 0; r < fixture.h; r++)
        for (let c = 0; c < fixture.w; c++)
          a.box(g, x + c * size + 2, y + r * size + 3, 16, 14, (r + c) % 3);
      break;
    case "flume":
      trough(g, x, y, w, h);
      if (fixture.h > 3) leafScreen(g, x + 4, y, w - 8, h);
      break;
    case "reservoir": // The gauge and its actual reading are drawn in the environment layer.
      g.shade(xx, yy, ww, hh, "#394e44", "#5b6f5c", "#a0ac8d");
      g.r(xx + 4, yy + 4, ww - 8, hh - 8, "#454f41");
      break;
    case "nursery":
    case "greens":
    case "vines":
      cropBed(g, kind, xx, y + 2, ww, h - 4, seed);
      break;
    case "dining-table":
      a.desk(g, xx, y + 1, ww);
      for (const dx of [31, 49]) {
        g.oval(x + dx, y + 7, 5, 3, "#dfd7b8");
        g.oval(x + dx, y + 7, 2, 2, "#a18a61");
      }
      break;
    case "dining-bench":
      a.bench(g, xx, y + 4, ww);
      break;
    case "galley":
    case "galley-back":
      g.shade(xx, yy, ww, hh, "#485849", "#929985", "#c1c3a2");
      for (let dx = 7; dx < ww - 7; dx += 17) {
        g.oval(
          xx + dx,
          yy + 6,
          5,
          4,
          kind === "galley" ? "#b8bd9c" : "#647766",
        );
        g.oval(
          xx + dx,
          yy + 6,
          3,
          2,
          kind === "galley" ? "#787c67" : "#b2b29a",
        );
      }
      break;
    case "seeds":
      shelf(g, xx, y + 2, ww, h - 4, seed);
      break;
    case "archive-stack":
      archiveBay(g, xx, y + 2, ww, h - 4, seed);
      break;
    case "reading":
      readingNook(g, xx, yy + 10, ww);
      break;
    case "patch":
    case "switchboard":
      patchBay(g, xx, yy, ww);
      break;
    case "lockers":
      for (let j = 0; j < fixture.w; j++) {
        const dx = x + j * size + 2;
        g.shade(dx, yy, 16, hh, "#3b5048", "#798d7c", "#b0b89c");
        g.r(dx + 3, yy + 5, 9, 1, "#4a6256");
        g.r(dx + 10, yy + 17, 3, 5, "#d1c7a0");
      }
      break;
    case "post-tubes":
      for (let j = 0; j < 3; j++) {
        const dx = x + 5 + j * 10;
        const end = y + h - 13 - j * 8;
        a.pipe(g, dx, y + 2, 5, end - y, false, "#b3a27c");
        g.shade(dx - 3, end - 4, 11, 10, "#40544b", "#8ca495", "#c4c8a5");
        g.r(dx - 1, end - 1, 7, 4, "#4c6256");
      }
      break;
    // The fixed frames remain recognisable in a historical scene. Papers and
    // portable lamps belong to the live environment, which owns their records.
    case "board":
      a.bulletin(g, "frame", x + 5, y + 2);
      break;
    case "lamp-rack":
      a.paintLampRack(g, xx, yy, ww, []);
      break;
  }
}

export function paintFlumeWater(g, fixture, size, reading) {
  const x = fixture.x * size + 4,
    y = fixture.y * size,
    width = fixture.w * size - 8,
    h = fixture.h * size;
  const extent = Math.round((width * reading) / 6),
    left = x + Math.floor((width - extent) / 2);
  if (extent > 0) {
    g.r(left, y, extent, h, "#3c6865");
    g.r(left + 1, y, Math.max(1, extent - 2), h, "#4c7e76");
    if (extent > 5) g.r(left + extent - 2, y, 1, h, "#84ac98");
    for (let yy = 3; yy < h; yy += 7) {
      const dx = (yy * 3) % Math.max(1, extent - 8);
      g.r(left + dx, y + yy, Math.min(6, extent - dx), 1, "#80aa99");
    }
  }
  if (fixture.h > 3) leafScreen(g, x, y, width, h);
}

function glow(g, x, y, radius, color) {
  const grad = g.c.createRadialGradient(x, y, 1, x, y, radius);
  grad.addColorStop(0, color + "40");
  grad.addColorStop(0.5, color + "20");
  grad.addColorStop(1, color + "00");
  g.c.fillStyle = grad;
  g.c.fillRect(x - radius, y - radius, radius * 2, radius * 2);
}

function fixturesAndLight(g, level, size, art) {
  const lights = {
    "engine-pit": ["#ffce85", 53],
    pump: ["#f4bb83", 45],
    lathe: ["#dbbd83", 32],
    reservoir: ["#c2d6ad", 34],
    nursery: ["#d6ef9f", 42],
    vines: ["#d7eaa2", 36],
    "dining-table": ["#f6ce93", 32],
    "archive-stack": ["#eacca0", 34],
    registry: ["#ead4a0", 33],
    reading: ["#f3d194", 38],
    patch: ["#add8cb", 26],
  };
  for (const f of level.fixtures) {
    const x = f.x * size,
      y = f.y * size,
      w = f.w * size,
      h = f.h * size;
    g.r(x + 3, y + h - 2, w - 5, 5, "#2533283a");
    g.r(x + w - 2, y + 3, 4, h - 3, "#20302722");
    g.c.save();
    g.c.beginPath();
    g.c.rect(x, y, w, h);
    g.c.clip();
    renderFixture(g, f, size, art);
    g.c.restore();
    const fixture = lights[f.kind];
    if (!fixture) continue;
    const [color, radius] = fixture;
    const wide = ["vines", "nursery"].includes(f.kind),
      lx = Math.floor(x + w / 2);
    const beam = wide
      ? w - 7
      : f.kind === "archive-stack"
        ? 12
        : Math.min(23, w - 6);
    const ly = y + 2;
    g.r(lx - beam / 2 - 1, ly - 1, beam + 2, 4, "#38483b");
    g.r(lx - beam / 2, ly, beam, 1, color);
    g.r(lx - beam / 2 + 1, ly + 1, beam - 2, 1, "#c4c2a1");
    g.c.save();
    clipLamp(g.c, level.tiles, lx, ly + 3, radius, size);
    glow(g, lx, ly + 3, radius, color);
    g.c.restore();
  }
}

function serviceRuns(g, level, size) {
  const tubes = {
    1: ["#4d473c", "#b1835b", "#cfab7b"],
    2: ["#384f41", "#809178", "#acb38d"],
    3: ["#344f4e", "#769691", "#a7b5a4"],
  }[level.floor];
  // Uninterrupted spans can carry service pipes. Stop at doors, corners and
  // open crossings rather than running a pipe through the middle of a room.
  level.tiles.forEach((row, ry) => {
    for (let c = 0; c < row.length; ) {
      if (row[c] !== "#") {
        c++;
        continue;
      }
      let end = c + 1;
      while (row[end] === "#") end++;
      if (end - c >= 4) {
        const px = c * size + 6,
          py = ry * size + 7,
          w = (end - c) * size - 12;
        g.r(px, py, w, 5, tubes[0]);
        g.r(px + 1, py + 1, w - 2, 2, tubes[1]);
        g.r(px + 2, py, w - 4, 1, tubes[2]);
        for (let dx = 11; dx < w - 4; dx += 37) {
          g.r(px + dx, py - 2, 3, 8, tubes[0]);
          g.r(px + dx, py - 1, 1, 6, tubes[2]);
        }
      }
      c = end;
    }
  });
  floorCharacter(g, level, size);
}

const signFixtures = {
  1: [
    ["机械部", "lathe"],
    ["机械部工具间", "lamp-rack"],
    ["下层泵房", "pump"],
    ["下层检修台", "workbench"],
  ],
  2: [
    ["中层食堂", "dining-table"],
    ["中层水渠", "reservoir"],
    ["中层苗圃", "nursery"],
    ["中层种植区", "vines"],
  ],
  3: [
    ["上层档案室", "archive-stack"],
    ["上层登记台", "registry"],
    ["上层线路间", "patch"],
    ["上层资料室", "reading"],
  ],
};

export function paintArchitecture(g, level, size, art) {
  const surfaceAt = (x, y) =>
    level.surfaces.findLast(
      (s) => s.x <= x && x < s.x + s.w && s.y <= y && y < s.y + s.h,
    )?.kind;
  level.tiles.forEach((row, y) =>
    Array.from(row).forEach((ch, x) => {
      tile(g, x, y, size, level.floor, surfaceAt(x, y));
      if (ch === "#") wall(g, level, x, y, size);
      if (ch === "+") threshold(g, level, x, y, size);
      if (ch === "=") art.stair(g, x, y, art.scheme);
    }),
  );
  serviceRuns(g, level, size);
  fixturesAndLight(g, level, size, art);
  const W = level.tiles[0].length * size,
    H = level.tiles.length * size;
  const shade = g.c.createRadialGradient(
    W * 0.5,
    H * 0.52,
    H * 0.22,
    W * 0.5,
    H * 0.5,
    W * 0.6,
  );
  shade.addColorStop(0, "#18302700");
  shade.addColorStop(0.7, "#14251e0d");
  shade.addColorStop(1, "#101c187a");
  g.c.fillStyle = shade;
  g.c.fillRect(0, 0, W, H);
  return signFixtures[level.floor].map(([name, kind]) => {
    const f = level.fixtures.find((o) => o.kind === kind);
    return {
      name,
      text: name.replace(/^(上层|中层|下层|机械部(?=.+))/, ""),
      x: (f.x + f.w / 2) * size,
      y: f.y * size - 4,
    };
  });
}
