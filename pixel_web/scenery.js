// Local pixel coordinates in these vignettes start at the upper service wall.
// Tall equipment grows along the wall; the central workstation and doorway stay clear.
import { random } from "./sprites.js";
const cream = "#e2d7aa";
function cropLeaf(g, x, y, dx, dy, halfWidth, fill, vein) {
  const len = Math.hypot(dx, dy),
    nx = (-dy / len) * halfWidth,
    ny = (dx / len) * halfWidth;
  const tip = [x + dx, y + dy];
  g.poly(
    [
      [x, y],
      [x + dx * 0.33 + nx, y + dy * 0.33 + ny],
      [x + dx * 0.7 + nx * 0.55, y + dy * 0.7 + ny * 0.55],
      tip,
      [x + dx * 0.57 - nx, y + dy * 0.57 - ny],
    ],
    fill,
  );
  g.line(x, y, x + dx * 0.8, y + dy * 0.8, vein);
}
function sprout(g, x, y, h, kind, rng) {
  const dir = rng() > 0.5 ? 1 : -1,
    wide = kind === "fruit",
    seed = kind === "seed";
  g.line(x, y, x + dir * 2, y - h, "#487348", 2);
  cropLeaf(
    g,
    x,
    y - 1,
    -h * 0.86,
    -h * 0.42,
    wide ? 3 : 2,
    "#416e44",
    "#80a35b",
  );
  cropLeaf(
    g,
    x,
    y - 1,
    h * 0.86,
    -h * 0.64,
    wide ? 3.5 : 2,
    "#609149",
    "#adc36d",
  );
  cropLeaf(
    g,
    x,
    y - h * 0.4,
    dir * h * 0.74,
    -h * 0.68,
    wide ? 3 : 2,
    "#77a154",
    "#b8cf82",
  );
  if (wide) {
    cropLeaf(
      g,
      x,
      y - h * 0.5,
      -dir * h * 0.52,
      -h * 0.45,
      3,
      "#598552",
      "#95b873",
    );
    g.r(x - 3, y - 4, 4, 4, "#b66744");
    g.r(x - 2, y - 4, 2, 1, "#eaa46c");
  }
  if (seed) g.r(x - 1, y - h, 2, 2, "#d1ca85");
}
export function trellis(g, x, y, w, kind) {
  const rng = random(kind === "fruit" ? 614 : 932);
  const tall = kind === "fruit";
  // A service aisle runs between two planted beds. Nothing spans the approach.
  g.r(x + 4, y + 4, w - 8, 2, "#495b45");
  g.r(x + 4, y + 5, w - 8, 1, "#a9ad79");
  for (const side of [0, 1]) {
    const left = side ? x + w - 19 : x + 1;
    const yy = y + (side ? 6 : 2);
    // Row lighting is strongest at the wall-mounted growing strip.
    const bloom = g.c.createRadialGradient(
      left + 8,
      yy + 8,
      1,
      left + 8,
      yy + 8,
      29,
    );
    bloom.addColorStop(0, "#c7ed9350");
    bloom.addColorStop(1, "#afd78600");
    g.c.fillStyle = bloom;
    g.c.fillRect(left - 20, yy - 2, 57, 40);
    g.r(left, yy + 6, 17, 67, "#4b4632");
    g.r(left + 1, yy + 7, 15, 64, "#594c36");
    for (let j = 0; j < 5; j++)
      g.r(left + 4 + (j % 2) * 4, yy + 10 + j * 12, 4, 1, "#8e7a4f");
    g.r(left + 1, yy + 7, 1, 64, "#ad9766");
    g.r(left + 15, yy + 7, 1, 64, "#93815b");
    for (let row = 0; row < 5; row++) {
      const rootX = left + 8 + (row % 2 ? 2 : -1);
      const h = (tall ? 11 : 7) + Math.floor(rng() * 4);
      sprout(g, rootX, yy + 16 + row * 13, h, kind, rng);
    }
  }
  for (let i = 0; i < (tall ? 4 : 6); i++) {
    const xx = x + 22 + (i * (w - 42)) / (tall ? 4 : 6);
    sprout(g, xx, y + 16, 4 + rng() * 4, kind, rng);
  }
}
function branchWire(g, points, col) {
  for (let n = 1; n < points.length; n++) {
    const [ax, ay] = points[n - 1],
      [bx, by] = points[n];
    g.line(ax, ay + 1, bx, by + 1, "#23332f", 2);
    g.line(ax, ay, bx, by, col);
  }
}
function flywheel(g, x, y, rad) {
  g.oval(x + 2, y + 3, rad + 1, rad, "#2f372e");
  g.oval(x, y, rad, rad, "#484b3d");
  g.oval(x, y, rad - 2, rad - 2, "#b1885b");
  g.oval(x, y, rad - 5, rad - 5, "#363c32");
  for (let n = 0; n < 8; n++) {
    const a = (n * Math.PI) / 4;
    g.line(
      x + Math.cos(a) * 4,
      y + Math.sin(a) * 4,
      x + Math.cos(a) * (rad - 5),
      y + Math.sin(a) * (rad - 5),
      "#9f8965",
      2,
    );
  }
  g.oval(x, y, 4, 4, "#737768");
  g.r(x - 1, y - 1, 2, 2, "#d9c494");
}
export function driveTrain(g, x, y, w) {
  const a = [x + 19, y + 21],
    b = [x + w - 19, y + 16];
  g.r(x + 1, y + 30, w - 3, 8, "#4b4c3c");
  g.r(x + 1, y + 31, w - 3, 2, "#777760");
  g.r(x + 8, y + 35, 15, 4, "#7c765b");
  g.r(x + w - 25, y + 35, 15, 4, "#7c765b");
  flywheel(g, ...a, 17);
  flywheel(g, ...b, 11);
  branchWire(
    g,
    [
      [a[0], a[1] - 17],
      [b[0], b[1] - 11],
    ],
    "#514e3c",
  );
  branchWire(
    g,
    [
      [a[0], a[1] + 17],
      [b[0], b[1] + 11],
    ],
    "#a79669",
  );
  g.line(a[0], a[1], b[0], b[1], "#7c806a", 3);
  g.r(x + w - 13, y + 18, 12, 5, "#ad916b");
  g.r(x + w - 11, y + 19, 12, 1, "#d6af7e");
  for (let j = 0; j < 3; j++) g.r(x + 19 + j * 12, y + 36, 4, 2, "#b39c73");
}
export function readingNook(g, x, y, w) {
  g.poly(
    [
      [x + 2, y + 5],
      [x + 22, y + 3],
      [x + 37, y + 9],
      [x + 35, y + 17],
      [x + 16, y + 16],
      [x + 2, y + 12],
    ],
    "#7b624e",
  );
  g.r(x + 3, y + 6, 20, 7, "#a08568");
  g.r(x + 8, y + 6, 8, 4, "#bc995f");
  g.r(x + 4, y + 13, 3, 4, "#524c3d");
  g.r(x + 28, y + 14, 3, 4, "#524c3d");
  // An open folio has a stitched spine and a turned corner, distinct from the archive spines.
  const lx = x + w - 10,
    ly = y + 6;
  g.r(lx + 4, ly - 12, 2, 11, "#73735d");
  g.line(lx + 4, ly - 12, lx - 2, ly - 14, "#bdaf87", 2);
  g.poly(
    [
      [lx - 5, ly - 15],
      [lx, ly - 15],
      [lx + 3, ly - 10],
      [lx - 8, ly - 10],
    ],
    "#9c8156",
  );
  g.r(lx - 7, ly - 10, 9, 2, "#efd994");
  g.oval(x + w - 16, y + 12, 13, 8, "#4a4637");
  g.oval(x + w - 16, y + 10, 13, 7, "#98795b");
  const cx = x + w - 15,
    cy = y + 6;
  g.poly(
    [
      [cx - 10, cy + 1],
      [cx - 4, cy],
      [cx, cy + 2],
      [cx, cy + 9],
      [cx - 10, cy + 7],
    ],
    cream,
  );
  g.poly(
    [
      [cx, cy + 2],
      [cx + 7, cy],
      [cx + 10, cy + 2],
      [cx + 9, cy + 8],
      [cx, cy + 9],
    ],
    "#cabf9a",
  );
  g.r(cx, cy + 2, 1, 7, "#8a8167");
  g.r(cx - 8, cy + 3, 5, 1, "#9b987d");
  g.r(cx + 3, cy + 3, 4, 1, "#938c71");
  g.r(cx + 8, cy + 1, 2, 2, "#e9dcab");
  g.r(x + w - 17, y + 19, 3, 4, "#62523f");
}
export function archiveShelves(g, x, y, w) {
  const tones = [
    "#a67960",
    "#607e78",
    "#a49368",
    "#8b926e",
    "#789f96",
    "#896c61",
  ];
  const rng = random(w + 315);
  function shelf(xx, yy, ww) {
    g.r(xx, yy + 2, ww, 17, "#3e4536");
    g.r(xx + 1, yy, ww - 2, 2, "#b2a282");
    g.r(xx + 1, yy + 14, ww - 2, 3, "#967959");
    let off = 3;
    while (off < ww - 5) {
      const wid = 2 + Math.floor(rng() * 4),
        h = 6 + Math.floor(rng() * 6);
      g.r(
        xx + off,
        yy + 14 - h,
        wid,
        h,
        tones[Math.floor(rng() * tones.length)],
      );
      g.r(xx + off, yy + 14 - h + 2, Math.max(1, wid - 1), 1, "#d0c7a0");
      off += wid + 1;
    }
  }
  shelf(x, y, w - 4);
  shelf(x, y + 17, Math.floor(w * 0.58));
  shelf(x, y + 34, 15);
  readingNook(g, x + 18, y + 26, w - 20);
}
export function patchBay(g, x, y, w) {
  const portY = y + 20;
  g.r(x + 1, y, w - 2, 22, "#2c4141");
  g.r(x + 2, y + 1, w - 4, 15, "#536b68");
  for (let row = 0; row < 2; row++)
    for (let j = 0; j < 6; j++) {
      const px = x + 5 + j * 7,
        py = y + 4 + row * 5;
      g.r(px, py, 4, 3, "#253a36");
      g.r(px + 1, py, 2, 1, j % 3 ? "#b2bda3" : "#c6a177");
    }
  for (let n = 0; n < 4; n++) {
    const sx = x + 7 + n * 10,
      ex = x + w - 10 + n * 2;
    branchWire(
      g,
      [
        [sx, portY - 6],
        [sx, portY + 4 + n * 4],
        [sx + 8, portY + 8 + n * 4],
        [ex - 5, portY + 8 + n * 4],
        [ex, portY + 4 + n * 4],
        [ex, portY - 2],
      ],
      ["#9ea787", "#a8946f", "#6bafac", "#7a8f99"][n],
    );
    g.r(sx - 1, portY - 6, 3, 3, "#c0b58e");
  }
}
export function bunkCurtains(g, x, y) {
  for (let b = 0; b < 2; b++) {
    const xx = x + 2 + b * 23;
    g.r(xx - 1, y - 1, 21, 2, "#8d967c");
    for (let i = 0; i < 4; i++) {
      const h = 8 + (i % 3) * 3;
      g.r(xx + i * 3, y + 1, 3, h, i % 2 ? "#728f81" : "#527366");
    }
    g.line(xx + 1, y + 9, xx + 10, y + 12, "#b2ad87");
  }
  g.r(x + 32, y + 38, 3, 6, "#855944");
  g.r(x + 34, y + 42, 4, 2, "#654b3a");
}
export function hallFinish(g, floor, T, width) {
  const y = 8 * T,
    W = (width - 1) * T;
  if (floor === 1) {
    // Flush mesh floor: large plates and a longitudinal drive chase.
    for (let xx = T + 4; xx < W - 5; xx += 37) {
      g.r(xx, y + 37, 32, 11, "#475044");
      for (let j = 0; j < 5; j++)
        g.line(xx + j * 6, y + 46, xx + 6 + j * 6, y + 39, "#78816a");
      g.r(xx, y + 48, 32, 1, "#9b9375");
    }
  } else if (floor === 2) {
    // Paired maintenance planks follow the water channel.
    for (let xx = T + 2; xx < W - 2; xx += 24) {
      g.r(xx, y + 28, 23, 7, "#79765d");
      g.r(xx + 1, y + 29, 21, 1, "#979174");
      g.r(xx + 3, y + 33, 11, 1, "#656c54");
      g.r(xx + 1, y + 29, 1, 2, "#60664e");
    }
  } else {
    // Painted routes trace cable ducts set flush into the archive floor.
    for (let i = 0; i < 3; i++)
      branchWire(
        g,
        [
          [T + 1, y + 36 + i * 3],
          [6 * T, y + 36 + i * 3],
          [6.5 * T, y + 26 + i * 3],
          [20 * T, y + 26 + i * 3],
          [21 * T, y + 36 + i * 3],
          [W - 1, y + 36 + i * 3],
        ],
        ["#768d85", "#7c9795", "#829c89"][i],
      );
  }
}
export function greenhouseWall(g, x, y, T, across) {
  // A continuous ribbed glazing strip, translucent along its centre, with a
  // structural post every third tile. Ends of the strip never close a doorway.
  const px = x * T,
    py = y * T;
  g.r(px, py, T, T, "#344638");
  if (across) {
    g.r(px, py + 2, T, 11, "#59765f");
    g.r(px, py + 3, T, 4, "#6f8d73");
    g.r(px, py + 8, T, 2, "#91a58a");
    g.r(px, py + 14, T, 3, "#455a44");
    g.r(px, py + 17, T, 2, "#2d3e34");
    if (x % 3 === 0) {
      g.r(px + 2, py + 1, 3, 15, "#425746");
      g.r(px + 2, py + 1, 1, 15, "#a4ae88");
    }
  } else {
    // Internal greenhouse partitions are unpainted wired glass over a low sill.
    // Reflections change across the continuous pane rather than repeating per post.
    if (x > 0 && x < 27) {
      g.r(px, py, T, T, "#455d49");
      g.r(px + 2, py, 14, T, "#617e67");
      g.r(px + 4, py, 3, T, "#75927a");
      g.r(px + 14, py, 2, T, "#384e3e");
      const light = y % 2 ? 2 : 6;
      g.line(px + 2, py + light + 9, px + 11, py + light, "#8ca78b");
      if (y % 3 === 0) {
        g.r(px + 1, py + 15, 17, 3, "#475f48");
        g.r(px + 2, py + 15, 15, 1, "#a2b18b");
      }
      return;
    }
    g.r(px + 3, py, 12, T, "#52715c");
    g.r(px + 4, py, 3, T, "#81977d");
    g.r(px + 11, py, 2, T, "#77937c");
    if (y % 3 === 2) {
      g.r(px + 1, py + 7, 16, 3, "#344d3c");
      g.r(px + 2, py + 7, 15, 1, "#93a286");
    }
  }
}
export function serviceWall(g, x, y, T, across) {
  const px = x * T,
    py = y * T;
  g.r(px, py, T, T, "#2f4546");
  if (across) {
    g.r(px, py + 3, T, 11, "#425a5d");
    for (const d of [5, 9]) g.r(px, py + d, T, 1, "#789497");
    g.r(px, py + 14, T, 2, "#233738");
    if (x % 4 === 1) {
      g.r(px + 2, py + 2, 5, 13, "#33484a");
      g.r(px + 2, py + 3, 1, 11, "#93a8a2");
    }
  } else {
    if ((x === 6 && y < 7) || (x === 21 && y > 11)) {
      // A bookcase recessed into the archive partition has a timber rather than metal edge.
      const tones = ["#85927b", "#aa8d6c", "#698e86", "#997864"];
      g.r(px + 2, py, 15, T, "#444d40");
      g.r(px + 2, py, 2, T, "#aa8965");
      for (let i = 0; i < 3; i++) {
        const yy = py + 1 + i * 6,
          wide = 7 + ((y + i) % 4);
        g.r(px + 4, yy, wide, 5, tones[(y * 3 + i) % 4]);
        g.r(px + 6, yy + 1, 1, 3, "#d4c59a");
      }
      g.r(px + 3, py + 18, 14, 2, "#9c8260");
      g.r(px + 15, py, 2, T, "#655e49");
      return;
    }
    g.r(px + 3, py, 12, T, "#405a5a");
    for (const d of [5, 8, 13]) g.r(px + d, py, 1, T, "#879b95");
    if (y % 3 === 1) g.r(px + 3, py + 8, 13, 3, "#304547");
  }
}

export function shaftWorkshop(g, x, y, w) {
  // An exposed lathe has a helical workpiece, a tailstock and three feet.
  const cy = y + 18;
  g.r(x + 1, y + 27, w - 2, 5, "#3b443b");
  g.r(x + 2, y + 26, w - 4, 3, "#9c8862");
  for (const xx of [x + 3, x + w / 2 - 3, x + w - 12]) {
    g.r(xx, y + 32, 8, 7, "#5c6553");
    g.r(xx - 1, y + 38, 10, 2, "#384636");
  }
  g.poly(
    [
      [x + 2, y + 7],
      [x + 18, y + 5],
      [x + 22, y + 12],
      [x + 22, y + 25],
      [x + 1, y + 25],
    ],
    "#75806a",
  );
  flywheel(g, x + 14, cy, 10);
  g.r(x + 23, cy - 5, w - 43, 9, "#46574b");
  g.r(x + 23, cy - 4, w - 43, 7, "#797e69");
  g.r(x + 23, cy - 4, w - 43, 2, "#c4bc92");
  for (let xx = x + 27; xx < x + w - 23; xx += 5)
    g.line(xx, cy + 2, xx + 3, cy - 3, "#b9a278", 2);
  g.poly(
    [
      [x + w - 23, y + 17],
      [x + w - 18, y + 9],
      [x + w - 10, y + 9],
      [x + w - 6, y + 24],
      [x + w - 25, y + 24],
    ],
    "#89917b",
  );
  g.line(x + w - 19, y + 20, x + w - 7, y + 12, "#c6b891", 2);
  g.r(x + w - 12, cy - 1, 12, 3, "#5c695a");
  g.r(x + w - 3, cy - 5, 3, 11, "#aa9674");
}
export function pottingBench(g, x, y, w) {
  // Work tools flank a tray of cuttings under a single curved growing wire.
  const rng = random(31);
  g.r(x + 1, y + 19, w - 4, 6, "#967b55");
  g.r(x + 3, y + 24, w - 8, 3, "#5d6044");
  for (const xx of [x + 4, x + w - 11]) g.r(xx, y + 26, 4, 5, "#655f43");
  g.line(x + 3, y + 14, x + 7, y + 1, "#7c9067");
  g.line(x + 7, y + 1, x + w - 14, y - 2, "#7c9067");
  for (let i = 0; i < 5; i++) {
    const xx = x + 12 + i * 7;
    g.r(xx - 3, y + 14, 6, 5, "#9c7352");
    sprout(g, xx, y + 15, 5 + rng() * 4, "leaf", rng);
  }
  const xx = x + w - 21;
  g.poly(
    [
      [xx, y + 12],
      [xx + 10, y + 12],
      [xx + 13, y + 20],
      [xx - 2, y + 20],
    ],
    "#7faaa0",
  );
  g.r(xx + 1, y + 10, 8, 2, "#456e65");
  g.line(xx - 1, y + 16, xx - 5, y + 12, "#8cb1a2", 2);
  g.line(xx + 9, y + 13, xx + 14, y + 10, "#9ab4a6");
  g.line(xx + 14, y + 10, xx + 15, y + 15, "#9ab4a6");
}
export function floorCharacter(g, data, T) {
  const floor = data.floor;
  const tiles = data.tiles,
    W = tiles[0].length * T,
    H = tiles.length * T;
  // All projecting details here are clipped to actual wall tiles. Doorways,
  // collision geometry and the silhouettes of people in the aisles stay clear.
  const c = g.c;
  c.save();
  c.beginPath();
  for (let row = 0; row < tiles.length; row++)
    for (let col = 0; col < tiles[row].length; col++)
      if (tiles[row][col] === "#") c.rect(col * T, row * T, T, T);
  c.clip();
  if (floor === 1) {
    const corners = [
      [0, 0, 1, 1],
      [W, 0, -1, 1],
      [0, H, 1, -1],
      [W, H, -1, -1],
    ];
    for (const [x, y, dx, dy] of corners) {
      for (const h of [14, 20, 27])
        g.line(
          x + dx * 3,
          y + dy * h,
          x + dx * h,
          y + dy * 3,
          h === 20 ? "#a69873" : "#414d3e",
          3,
        );
    }
    for (const x of [0, 12 * T, 21 * T]) {
      g.r(x + 5, T, 6, T * 5, "#3e4538");
      g.r(x + 6, T, 2, T * 5, "#a07855");
      for (let j = 1; j < 6; j += 2) {
        const y = j * T + 13;
        g.line(x + 3, y - 6, x + 15, y + 6, "#a08d69", 3);
        g.line(x + 3, y - 4, x + 15, y + 8, "#4c5343", 2);
      }
    }
  } else if (floor === 2) {
    // Low pipe-hung tendrils trail unevenly along the glazing of the two crop wings.
    const rng = random(8403);
    for (const [x, y, len] of [
      [T, 0, 101],
      [5 * T, 11 * T, 115],
      [21 * T, 0, 108],
      [14 * T, H - T, 68],
    ]) {
      let last = [x, y + 8];
      for (let dx = 3; dx < len; dx += 3) {
        const py = y + 5 + Math.round(5 * Math.sin(dx / 18));
        g.line(last[0], last[1], x + dx, py, "#4c704c", 2);
        if (dx % 6 === 3) {
          const drop = 5 + rng() * 6;
          cropLeaf(g, x + dx, py, -5, drop, 2.5, "#4e784c", "#91aa6c");
          if (dx % 12 === 3)
            cropLeaf(g, x + dx, py, 7, 5, 2.5, "#789e5d", "#b2c67b");
        }
        last = [x + dx, py];
      }
    }
  } else {
    // Cables enter through the same sealed bulkhead before fanning out above the shelves.
    for (let i = 0; i < 4; i++) {
      const y = 3 + i * 3;
      branchWire(
        g,
        [
          [T / 2, 4 * T + i * 2],
          [T / 2, 1.4 * T + i * 2],
          [1.3 * T + i * 2, y],
          [5 * T - i * 3, y],
          [5.5 * T - i * 3, y + 3],
        ],
        ["#849a89", "#a89b72", "#648f93", "#a0ad93"][i],
      );
    }
  }
  c.restore();
}
export function archiveRunner(g, left, top, w, h) {
  const x = left + Math.floor(w * 0.2),
    y = top + Math.floor(h * 0.39),
    rw = Math.floor(w * 0.57),
    rh = Math.floor(h * 0.42);
  g.r(x + 1, y + 2, rw, rh, "#414738");
  g.r(x, y, rw, rh, "#635745");
  g.r(x + 1, y + 1, rw - 2, rh - 2, "#817458");
  g.r(x + 3, y + 3, rw - 6, rh - 6, "#69664e");
  g.r(x + 5, y + 5, rw - 10, rh - 10, "#806e57");
  for (let dx = 4; dx < rw - 1; dx += 4) {
    g.r(x + dx, y - 1, 2, 2, "#aaa184");
    g.r(x + dx, y + rh - 1, 2, 2, "#a09778");
  }
  for (const [xx, yy] of [
    [x + 8, y + 9],
    [x + rw - 9, y + 9],
    [x + 8, y + rh - 10],
    [x + rw - 9, y + rh - 10],
  ])
    g.poly(
      [
        [xx, yy - 3],
        [xx + 2, yy],
        [xx, yy + 3],
        [xx - 2, yy],
      ],
      "#aca17c",
    );
}
